from __future__ import annotations

import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import pytesseract
from PIL import Image, ImageEnhance, ImageFilter, ImageStat
from pdf2image import convert_from_path

from .mistral_ocr import mistral_available, ocr_with_mistral


def extract_images_from_pdf(pdf_path: str | Path) -> List[Image.Image]:
    images = convert_from_path(str(pdf_path), dpi=300)
    return images


def image_from_file(file_path: str | Path) -> Image.Image:
    return Image.open(file_path)


def analyze_image_quality(image: Image.Image) -> Dict[str, float]:
    """Analyse la qualité de l'image pour choisir le meilleur preprocessing"""
    # Convertir en niveaux de gris pour l'analyse
    gray = image.convert('L')
    
    # Calculer les statistiques
    stat = ImageStat.Stat(gray)
    
    # Calculer la variance (mesure de contraste)
    variance = stat.var[0]
    
    # Calculer la luminosité moyenne
    brightness = stat.mean[0]
    
    # Détecter si l'image est floue (variance des gradients)
    try:
        import cv2
        import numpy as np
        
        gray_array = np.array(gray)
        laplacian_var = cv2.Laplacian(gray_array, cv2.CV_64F).var()
        sharpness = laplacian_var
    except ImportError:
        # Approximation simple sans OpenCV
        edges = gray.filter(ImageFilter.FIND_EDGES)
        edge_stat = ImageStat.Stat(edges)
        sharpness = edge_stat.var[0]
    
    return {
        'contrast': variance / 255.0,  # Normalisé 0-1
        'brightness': brightness / 255.0,  # Normalisé 0-1
        'sharpness': min(sharpness / 100.0, 1.0)  # Normalisé approximatif
    }


def adaptive_preprocess_image(image: Image.Image) -> Image.Image:
    """Preprocessing adaptatif basé sur l'analyse de qualité d'image"""
    # Analyser la qualité de l'image
    quality = analyze_image_quality(image)
    
    print(f"[OCR] Qualité détectée - Contraste: {quality['contrast']:.2f}, Luminosité: {quality['brightness']:.2f}, Netteté: {quality['sharpness']:.2f}")
    try:
        # === MÉTHODE AVANCÉE AVEC OPENCV ===
        import cv2
        import numpy as np
        
        # Convertir PIL vers OpenCV
        image_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        
        # === ÉTAPE 1: Redimensionnement adaptatif ===
        height, width = image_cv.shape[:2]
        
        # Résolution cible basée sur la netteté
        if quality['sharpness'] < 0.3:  # Image floue
            target_width = 2500  # Résolution plus haute pour compenser
        else:
            target_width = 2000  # Résolution standard
            
        if width < target_width:
            scale_factor = target_width / width
            new_width = int(width * scale_factor)
            new_height = int(height * scale_factor)
            # Utiliser INTER_CUBIC pour images floues, INTER_LANCZOS pour les autres
            interpolation = cv2.INTER_CUBIC if quality['sharpness'] < 0.3 else cv2.INTER_LANCZOS4
            image_cv = cv2.resize(image_cv, (new_width, new_height), interpolation=interpolation)
        
        # === ÉTAPE 2: Conversion en niveaux de gris ===
        gray = cv2.cvtColor(image_cv, cv2.COLOR_BGR2GRAY)
        
        # === ÉTAPE 3: Réduction du bruit adaptative ===
        if quality['contrast'] < 0.3:  # Image avec peu de contraste
            # Plus de débruitage
            denoised = cv2.fastNlMeansDenoising(gray, h=10, templateWindowSize=7, searchWindowSize=21)
        else:
            # Débruitage léger
            denoised = cv2.fastNlMeansDenoising(gray, h=3, templateWindowSize=7, searchWindowSize=21)
        
        # === ÉTAPE 4: Amélioration du contraste adaptatif ===
        if quality['contrast'] < 0.2:
            # Amélioration forte pour images avec faible contraste
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
        elif quality['brightness'] < 0.3 or quality['brightness'] > 0.8:
            # Amélioration modérée pour images trop sombres ou trop claires
            clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8,8))
        else:
            # Amélioration légère pour images équilibrées
            clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8,8))
        enhanced = clahe.apply(denoised)
        
        # === ÉTAPE 5: Binarisation adaptative intelligente ===
        if quality['contrast'] > 0.4:
            # Image avec bon contraste: binarisation simple
            _, binary = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            combined = binary
        else:
            # Image avec faible contraste: méthodes combinées
            binary1 = cv2.adaptiveThreshold(enhanced, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
            binary2 = cv2.adaptiveThreshold(enhanced, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 11, 2)
            combined = cv2.bitwise_and(binary1, binary2)
        
        # === ÉTAPE 6: Morphologie pour nettoyer ===
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1,1))
        cleaned = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel)
        
        # Convertir de retour vers PIL
        result_image = Image.fromarray(cleaned)
        
    except ImportError:
        # === FALLBACK: MÉTHODE SIMPLE AVEC PIL SEULEMENT ===
        result_image = image.convert("L")
        
        # Redimensionner si nécessaire (adaptatif)
        width, height = result_image.size
        target_width = 2000 if quality['sharpness'] < 0.3 else 1800
        if width < target_width:
            scale_factor = target_width / width
            new_width = int(width * scale_factor)
            new_height = int(height * scale_factor)
            result_image = result_image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Améliorer le contraste (adaptatif)
        from PIL import ImageEnhance
        if quality['contrast'] < 0.3:
            enhancer = ImageEnhance.Contrast(result_image)
            result_image = enhancer.enhance(2.0)  # Plus fort pour faible contraste
        elif quality['contrast'] < 0.5:
            enhancer = ImageEnhance.Contrast(result_image)
            result_image = enhancer.enhance(1.5)
        # Pas d'amélioration si contraste déjà bon
    
    # === ÉTAPE FINALE: Amélioration adaptative avec PIL ===
    from PIL import ImageEnhance
    
    # Netteté finale adaptative
    if quality['sharpness'] < 0.4:
        sharpness_enhancer = ImageEnhance.Sharpness(result_image)
        final_image = sharpness_enhancer.enhance(1.8)  # Plus fort pour images floues
    else:
        sharpness_enhancer = ImageEnhance.Sharpness(result_image)
        final_image = sharpness_enhancer.enhance(1.1)  # Léger pour images nettes
    
    return final_image


def preprocess_image(image: Image.Image) -> Image.Image:
    """Point d'entrée pour le preprocessing - utilise la version adaptative"""
    return adaptive_preprocess_image(image)


def detect_text_language(sample_text: str) -> str:
    """Détecte automatiquement la langue du texte OCR"""
    # Mots français courants dans les factures
    french_words = {
        'facture', 'devis', 'client', 'fournisseur', 'montant', 'total', 'tva', 'ht', 'ttc',
        'date', 'numéro', 'adresse', 'téléphone', 'email', 'paiement', 'échéance', 'siret',
        'société', 'entreprise', 'service', 'produit', 'quantité', 'prix', 'devise', 'euros'
    }
    
    # Mots anglais courants dans les factures
    english_words = {
        'invoice', 'quote', 'client', 'customer', 'supplier', 'amount', 'total', 'tax', 'vat',
        'date', 'number', 'address', 'phone', 'email', 'payment', 'due', 'company',
        'business', 'service', 'product', 'quantity', 'price', 'currency', 'dollars'
    }
    
    # Mots arabes/MENA courants
    arabic_words = {
        'فاتورة', 'عميل', 'مورد', 'مبلغ', 'مجموع', 'ضريبة', 'تاريخ', 'رقم', 'عنوان',
        'هاتف', 'شركة', 'خدمة', 'منتج', 'كمية', 'سعر', 'درهم', 'ريال'
    }
    
    sample_lower = sample_text.lower()
    
    french_count = sum(1 for word in french_words if word in sample_lower)
    english_count = sum(1 for word in english_words if word in sample_lower)
    arabic_count = sum(1 for word in arabic_words if word in sample_text)
    
    # Détecter les caractères arabes
    arabic_chars = len([c for c in sample_text if '\u0600' <= c <= '\u06FF'])
    
    print(f"[OCR] Détection langue - FR: {french_count}, EN: {english_count}, AR: {arabic_count} chars: {arabic_chars}")
    
    if arabic_chars > 10 or arabic_count > 0:
        return "ara+eng+fra"  # Arabe + langues de fallback
    elif french_count >= english_count and french_count > 0:
        return "fra+eng"
    elif english_count > 0:
        return "eng+fra"
    else:
        return "eng+fra"  # Par défaut


def ocr_image_local(image: Image.Image, lang: Optional[str] = None) -> str:
    """OCR multi-méthodes optimisé avec détection automatique de langue"""
    
    # Preprocessing adaptatif
    processed = preprocess_image(image)
    
    # Si pas de langue spécifiée, faire une première passe pour la détecter
    if lang is None:
        # OCR rapide pour détecter la langue
        quick_config = '--oem 3 --psm 3'
        quick_text = pytesseract.image_to_string(processed, lang='eng+fra', config=quick_config)
        lang = detect_text_language(quick_text)
        print(f"[OCR] Langue détectée: {lang}")
    
    # === MÉTHODE 1: OCR Standard optimisé ===
    
    # Stockage des résultats avec scores de confiance
    ocr_results = []
    
    # Configuration OCR optimisée pour les factures et devis
    config_general = '--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzàâäçéèêëïîôöùûüÿñæœç .,/-:()[]{}@€$%+&'
    
    try:
        # Obtenir le texte ET les données de confiance
        data_general = pytesseract.image_to_data(processed, lang=lang, config=config_general, output_type=pytesseract.Output.DICT)
        text_general = pytesseract.image_to_string(processed, lang=lang, config=config_general)
        
        # Calculer le score de confiance moyen
        confidences = [int(conf) for conf in data_general['conf'] if int(conf) > 0]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        ocr_results.append({
            'text': text_general,
            'confidence': avg_confidence,
            'method': 'general',
            'word_count': len([w for w in text_general.split() if len(w) > 2])
        })
        
    except Exception as e:
        print(f"[OCR] Erreur méthode générale: {e}")
        ocr_results.append({
            'text': '',
            'confidence': 0,
            'method': 'general',
            'word_count': 0
        })
    
    # === MÉTHODE 2: OCR spécialisé pour les données tabulaires ===
    config_table = '--oem 3 --psm 6'
    try:
        data_table = pytesseract.image_to_data(processed, lang=lang, config=config_table, output_type=pytesseract.Output.DICT)
        text_table = pytesseract.image_to_string(processed, lang=lang, config=config_table)
        
        confidences = [int(conf) for conf in data_table['conf'] if int(conf) > 0]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        ocr_results.append({
            'text': text_table,
            'confidence': avg_confidence,
            'method': 'table',
            'word_count': len([w for w in text_table.split() if len(w) > 2])
        })
    except Exception as e:
        print(f"[OCR] Erreur méthode tabulaire: {e}")
    
    # === MÉTHODES ADDITIONNELLES ===
    additional_methods = [
        ('blocks', '--oem 3 --psm 3'),
        ('single_line', '--oem 3 --psm 7'),
        ('sparse', '--oem 3 --psm 11')
    ]
    
    for method_name, config in additional_methods:
        try:
            data = pytesseract.image_to_data(processed, lang=lang, config=config, output_type=pytesseract.Output.DICT)
            text = pytesseract.image_to_string(processed, lang=lang, config=config)
            
            confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0
            
            ocr_results.append({
                'text': text,
                'confidence': avg_confidence,
                'method': method_name,
                'word_count': len([w for w in text.split() if len(w) > 2])
            })
        except Exception as e:
            print(f"[OCR] Erreur méthode {method_name}: {e}")
    
    # Sélectionner le meilleur résultat basé sur confiance et longueur
    if not ocr_results:
        return ""
    
    # Trier par score combiné (confiance * longueur)
    for result in ocr_results:
        # Score combiné: confiance + bonus pour longueur
        length_bonus = min(result['word_count'] / 50.0, 1.0) * 20  # Max 20 points bonus
        result['combined_score'] = result['confidence'] + length_bonus
        
    # Trier par score combiné
    ocr_results.sort(key=lambda x: x['combined_score'], reverse=True)
    
    best_result = ocr_results[0]
    print(f"[OCR] Meilleur résultat: {best_result['method']} (confiance: {best_result['confidence']:.1f}, score: {best_result['combined_score']:.1f})")
    
    # Combiner intelligemment les lignes uniques de tous les résultats
    all_lines = set()
    
    # Ne prendre que les résultats avec une confiance raisonnable
    good_results = [r for r in ocr_results if r['confidence'] > 30]
    
    if not good_results:
        good_results = ocr_results  # Fallback: prendre tous les résultats
    
    for result in good_results:
        for line in result['text'].split('\n'):
            line = line.strip()
            if line and len(line) > 2:  # Ignorer les lignes trop courtes
                all_lines.add(line)
    
    # Commencer avec le meilleur texte et ajouter les lignes manquantes
    final_lines = best_result['text'].split('\n')
    
    # Ajouter les lignes uniques des autres résultats
    existing_content = best_result['text'].lower()
    for line in sorted(all_lines, key=len, reverse=True):
        if line.lower() not in existing_content and len(line) > 5:
            final_lines.append(line)
    
    final_text = '\n'.join([l for l in final_lines if l.strip()])
    
    return final_text


def clean_and_validate_text(text: str) -> str:
    """Nettoie et valide le texte OCR"""
    # Supprimer les caractères de contrôle et les espaces excédentaires
    cleaned = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
    
    # Normaliser les espaces
    cleaned = re.sub(r' +', ' ', cleaned)
    cleaned = re.sub(r'\n +', '\n', cleaned)
    cleaned = re.sub(r' +\n', '\n', cleaned)
    
    # Supprimer les lignes vides multiples
    cleaned = re.sub(r'\n\n+', '\n\n', cleaned)
    
    # Corriger les problèmes courants d'OCR
    corrections = {
        r'\b0(?=[A-Z])': 'O',  # 0 -> O devant majuscule
        r'\bl(?=[0-9])': '1',   # l -> 1 devant chiffre
        r'\bO(?=[0-9])': '0',   # O -> 0 devant chiffre
        r'\s*[|\\/_]\s*': ' ',  # Caractères parasites
    }
    
    for pattern, replacement in corrections.items():
        cleaned = re.sub(pattern, replacement, cleaned)
    
    return cleaned.strip()


def process_page_ocr(page_data: Tuple[int, Image.Image, Path]) -> Tuple[int, str]:
    """Traite une page OCR - fonction pour traitement parallèle"""
    i, page, tmpdir = page_data
    
    if mistral_available():
        tmp_img = tmpdir / f"invoice_page_{os.getpid()}_{i}.png"
        page.save(tmp_img)
        text = ocr_with_mistral(tmp_img)
    else:
        text = ocr_image_local(page)
    
    # Nettoyer le texte
    text = clean_and_validate_text(text)
    return i, text


def ocr_file_to_text(input_path: str | Path) -> Tuple[str, Path | None]:
    input_path = Path(input_path)
    if input_path.suffix.lower() == ".pdf":
        pages = extract_images_from_pdf(input_path)
        all_text: List[str] = []
        last_image_path: Path | None = None
        tmpdir = Path(tempfile.gettempdir())
        
        # Traitement parallèle pour les PDFs multi-pages
        if len(pages) > 1 and not mistral_available():  # Seulement pour OCR local
            print(f"[OCR] Traitement parallèle de {len(pages)} pages")
            
            # Préparer les données pour le traitement parallèle
            page_data = [(i, page, tmpdir) for i, page in enumerate(pages)]
            
            # Utiliser ThreadPoolExecutor pour traitement parallèle
            with ThreadPoolExecutor(max_workers=min(4, len(pages))) as executor:
                future_to_page = {executor.submit(process_page_ocr, data): data[0] for data in page_data}
                
                # Collecter les résultats dans l'ordre
                results = {}
                for future in as_completed(future_to_page):
                    try:
                        page_idx, text = future.result()
                        results[page_idx] = text
                    except Exception as e:
                        page_idx = future_to_page[future]
                        print(f"[OCR] Erreur page {page_idx}: {e}")
                        results[page_idx] = ""
                
                # Assembler les textes dans l'ordre
                all_text = [results.get(i, "") for i in range(len(pages))]
            
            # Sauver la première page pour l'image de référence
            if pages:
                last_image_path = tmpdir / f"invoice_page_{os.getpid()}_0.png"
                pages[0].save(last_image_path)
                
        else:
            # Traitement séquentiel pour une seule page ou avec Mistral
            for i, page in enumerate(pages):
                if mistral_available():
                    tmp_img = tmpdir / f"invoice_page_{os.getpid()}_{i}.png"
                    page.save(tmp_img)
                    text = ocr_with_mistral(tmp_img)
                    if i == 0:
                        last_image_path = tmp_img
                else:
                    text = ocr_image_local(page)
                    if i == 0:
                        last_image_path = tmpdir / f"invoice_page_{os.getpid()}_{i}.png"
                        page.save(last_image_path)
                
                # Nettoyer le texte
                text = clean_and_validate_text(text)
                all_text.append(text)
                
        return "\n".join(all_text), last_image_path
    else:
        image = image_from_file(input_path)
        if mistral_available():
            # Ensure PNG path for API
            tmpdir = Path(tempfile.gettempdir())
            tmp_img = tmpdir / f"invoice_{os.getpid()}.png"
            image.save(tmp_img)
            text = ocr_with_mistral(tmp_img)
            return text, tmp_img
        else:
            text = ocr_image_local(image)
            text = clean_and_validate_text(text)
            return text, Path(input_path)

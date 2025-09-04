"""OCR Puissant pour Factures - Extraction Précise"""
import os
import re
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple
from decimal import Decimal
from datetime import datetime

import pytesseract
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from pdf2image import convert_from_path


def enhance_image_for_ocr(image: Image.Image) -> Image.Image:
    """Amélioration poussée de l'image pour OCR optimal"""
    # Convertir en RGB si nécessaire
    if image.mode not in ('RGB', 'L'):
        image = image.convert('RGB')
    
    # Redimensionner pour résolution optimale (300 DPI equivalent)
    width, height = image.size
    if width < 2000:
        ratio = 2000 / width
        new_size = (int(width * ratio), int(height * ratio))
        image = image.resize(new_size, Image.Resampling.LANCZOS)
    
    # Conversion en niveaux de gris
    if image.mode != 'L':
        image = image.convert('L')
    
    # Égalisation d'histogramme pour améliorer le contraste
    image = ImageOps.equalize(image)
    
    # Amélioration du contraste
    enhancer = ImageEnhance.Contrast(image)
    image = enhancer.enhance(2.0)
    
    # Amélioration de la netteté
    enhancer = ImageEnhance.Sharpness(image)
    image = enhancer.enhance(1.5)
    
    # Filtre pour réduire le bruit
    image = image.filter(ImageFilter.MedianFilter(3))
    
    return image


def powerful_ocr(file_path: str) -> str:
    """OCR puissant avec multiple configurations"""
    file_path = Path(file_path)
    
    try:
        # Traiter PDF ou image
        if file_path.suffix.lower() == '.pdf':
            pages = convert_from_path(str(file_path), dpi=300)
            if not pages:
                return ""
            
            all_text = []
            for page in pages:
                enhanced = enhance_image_for_ocr(page)
                text = extract_text_multiple_methods(enhanced)
                if text.strip():
                    all_text.append(text)
            
            return "\n".join(all_text)
        else:
            image = Image.open(file_path)
            enhanced = enhance_image_for_ocr(image)
            return extract_text_multiple_methods(enhanced)
            
    except Exception as e:
        print(f"Erreur OCR: {e}")
        return ""


def extract_text_multiple_methods(image: Image.Image) -> str:
    """Extraction avec plusieurs méthodes OCR"""
    results = []
    
    # Méthode 1: Configuration par défaut
    try:
        config1 = '--oem 3 --psm 6'
        text1 = pytesseract.image_to_string(image, lang='fra+eng+ara', config=config1)
        if text1.strip():
            results.append(('default', text1, len(text1)))
    except:
        pass
    
    # Méthode 2: Pour blocs de texte
    try:
        config2 = '--oem 3 --psm 3'
        text2 = pytesseract.image_to_string(image, lang='fra+eng+ara', config=config2)
        if text2.strip():
            results.append(('blocks', text2, len(text2)))
    except:
        pass
    
    # Méthode 3: Pour données structurées
    try:
        config3 = '--oem 3 --psm 11'
        text3 = pytesseract.image_to_string(image, lang='fra+eng+ara', config=config3)
        if text3.strip():
            results.append(('structured', text3, len(text3)))
    except:
        pass
    
    # Méthode 4: Sans whitelist pour caractères spéciaux
    try:
        config4 = '--oem 3 --psm 6'
        text4 = pytesseract.image_to_string(image, lang='fra+eng', config=config4)
        if text4.strip():
            results.append(('special', text4, len(text4)))
    except:
        pass
    
    # Prendre le résultat le plus long et le plus complet
    if results:
        best = max(results, key=lambda x: x[2])
        print(f"[OCR] Meilleure méthode: {best[0]} ({best[2]} chars)")
        return best[1]
    
    return ""


def extract_invoice_data(text: str) -> Dict[str, str]:
    """Extraction avancée des données de facture"""
    data = {}
    text_clean = text.strip()
    text_lower = text_clean.lower()
    
    # === NUMÉRO DE FACTURE ===
    invoice_patterns = [
        r'(?:facture|invoice|bill|n°|no|num)\.?\s*[:\-]?\s*([a-z0-9\-/_]+)',
        r'([a-z]{2,3}\d{6,8}[\-_]?\d{3,4})',  # FA202409-001, DV202408-0005
        r'(?:ref|référence)\.?\s*[:\-]?\s*([a-z0-9\-/_]+)',
        r'\b([a-z]{1,3}[\-_]?\d{4,8}[\-_]?\d{2,4})\b'
    ]
    
    for pattern in invoice_patterns:
        matches = re.findall(pattern, text_lower, re.IGNORECASE)
        for match in matches:
            if len(match) >= 5 and not match.isdigit():
                data['invoice_number'] = match.upper()
                break
        if 'invoice_number' in data:
            break
    
    # === MONTANT TOTAL ===
    amount_patterns = [
        r'(?:total|net\s+à\s+payer|montant\s+total|total\s+ttc|amount\s+due|grand\s+total)\s*[:\-]?\s*([0-9\s\.,]+)',
        r'([0-9]{1,6}[,\.]\d{2})\s*(?:€|eur|dh|mad|usd|\$|dhs?)\b',
        r'(?:€|dh|mad|\$)\s*([0-9\s\.,]+)',
        r'\b([0-9]{2,6}[,\.]\d{2})\s*$'  # Montant en fin de ligne
    ]
    
    for pattern in amount_patterns:
        matches = re.findall(pattern, text_lower, re.MULTILINE)
        for match in matches:
            # Nettoyer le montant
            amount_clean = re.sub(r'[^\d,.]', '', match)
            amount_clean = amount_clean.replace(',', '.')
            try:
                amount = float(amount_clean)
                if 1 <= amount <= 999999:  # Montant raisonnable
                    data['total_amount'] = str(amount)
                    break
            except:
                continue
        if 'total_amount' in data:
            break
    
    # === DATE DE FACTURE ===
    date_patterns = [
        r'(?:date|émission|invoice\s+date|date\s+facture)\s*[:\-]?\s*([0-9]{1,2}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{2,4})',
        r'(?:le\s+)?([0-9]{1,2})\s+(janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+([0-9]{4})',
        r'\b([0-9]{1,2}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{2,4})\b'
    ]
    
    months_fr = {
        'janvier': '01', 'février': '02', 'mars': '03', 'avril': '04',
        'mai': '05', 'juin': '06', 'juillet': '07', 'août': '08', 
        'septembre': '09', 'octobre': '10', 'novembre': '11', 'décembre': '12'
    }
    
    for pattern in date_patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            if isinstance(match, tuple) and len(match) == 3:  # Format "15 janvier 2024"
                day, month, year = match
                if month in months_fr:
                    data['invoice_date'] = f"{year}-{months_fr[month]}-{day.zfill(2)}"
                    break
            else:  # Format numérique
                date_str = match if isinstance(match, str) else match[0]
                parts = re.split(r'[\/\-\.]', date_str)
                if len(parts) == 3:
                    try:
                        if len(parts[2]) == 4:  # DD/MM/YYYY
                            data['invoice_date'] = f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                        elif len(parts[0]) == 4:  # YYYY/MM/DD
                            data['invoice_date'] = f"{parts[0]}-{parts[1].zfill(2)}-{parts[2].zfill(2)}"
                        else:  # DD/MM/YY
                            year = "20" + parts[2] if int(parts[2]) < 50 else "19" + parts[2]
                            data['invoice_date'] = f"{year}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                        break
                    except:
                        continue
        if 'invoice_date' in data:
            break
    
    # === FOURNISSEUR ===
    lines = text_clean.split('\n')
    for i, line in enumerate(lines[:8]):  # Chercher dans les 8 premières lignes
        line = line.strip()
        if 5 <= len(line) <= 60:
            # Éviter certains mots
            exclude = ['facture', 'invoice', 'date', 'client', 'bill', 'total', 'amount']
            if not any(word in line.lower() for word in exclude):
                # Ligne avec des mots-clés d'entreprise
                if re.search(r'\b(sarl|sas|sa|ltd|inc|llc|solutions|services|consulting|group|company)\b', line, re.IGNORECASE):
                    data['vendor_name'] = line.title()
                    break
                # Ligne en majuscules (souvent nom d'entreprise)
                elif line.isupper() and ' ' in line:
                    data['vendor_name'] = line.title()
                    break
    
    # === EMAIL ===
    email_match = re.search(r'\b([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})\b', text_lower)
    if email_match:
        data['vendor_email'] = email_match.group(1)
    
    # === TÉLÉPHONE ===
    phone_patterns = [
        r'(?:tél|tel|phone|mobile)\s*[:\-]?\s*([+0-9\s\-\.()]{8,20})',
        r'([+]?[0-9]{2,4}[\s\-\.]?[0-9\s\-\.()]{6,15})',
        r'([0-9]{2,4}[\s\-\.][0-9\s\-\.]{6,12})'
    ]
    
    for pattern in phone_patterns:
        match = re.search(pattern, text)
        if match:
            phone = re.sub(r'[^\d+\-\s\.]', '', match.group(1))
            if len(re.sub(r'[^\d]', '', phone)) >= 8:  # Au moins 8 chiffres
                data['vendor_phone'] = phone.strip()
                break
    
    # === CLIENT ===
    client_patterns = [
        r'(?:client|customer|bill\s+to|facturé\s+à)\s*[:\-]?\s*([A-ZÀ-Ÿ][A-Za-zÀ-ÿ\s&,\.]{5,50})',
        r'(?:destiné|adressé)\s+à\s*[:\-]?\s*([A-ZÀ-Ÿ][A-Za-zÀ-ÿ\s&,\.]{5,50})'
    ]
    
    for pattern in client_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            client = match.group(1).strip()
            if len(client) > 5:
                data['client_name'] = client
                break
    
    # === DEVISE ===
    if '€' in text or 'eur' in text_lower:
        data['currency'] = 'EUR'
    elif 'dh' in text_lower or 'mad' in text_lower or 'dirham' in text_lower:
        data['currency'] = 'MAD'
    elif '$' in text or 'usd' in text_lower or 'dollar' in text_lower:
        data['currency'] = 'USD'
    else:
        data['currency'] = 'EUR'  # Par défaut
    
    # === MONTANTS DÉTAILLÉS ===
    # Montant HT
    ht_patterns = [
        r'(?:sous\s+total|subtotal|montant\s+ht|hors\s+taxe)\s*[:\-]?\s*([0-9\s\.,]+)',
        r'([0-9,\.]+)\s*(?:ht|hors\s+taxe)'
    ]
    
    for pattern in ht_patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            amount_clean = re.sub(r'[^\d,.]', '', match)
            amount_clean = amount_clean.replace(',', '.')
            try:
                amount = float(amount_clean)
                if 1 <= amount <= 999999:
                    data['subtotal_ht'] = str(amount)
                    break
            except:
                continue
        if 'subtotal_ht' in data:
            break
    
    # TVA
    tva_patterns = [
        r'(?:tva|tax|taxe|vat)\s*[:\-]?\s*([0-9\s\.,]+)',
        r'([0-9,\.]+)\s*(?:tva|tax)'
    ]
    
    for pattern in tva_patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            amount_clean = re.sub(r'[^\d,.]', '', match)
            amount_clean = amount_clean.replace(',', '.')
            try:
                amount = float(amount_clean)
                if 1 <= amount <= 99999:
                    data['tax_amount'] = str(amount)
                    break
            except:
                continue
        if 'tax_amount' in data:
            break
    
    return data


def extract_invoice_lines(text: str) -> List[Dict[str, str]]:
    """Extraction des lignes de produits/services"""
    lines = []
    text_lines = text.split('\n')
    
    for line in text_lines:
        line = line.strip()
        if len(line) < 15:
            continue
        
        # Éviter les en-têtes et totaux
        exclude_words = ['total', 'tva', 'subtotal', 'facture', 'invoice', 'date', 'client', 'fournisseur', 'signature']
        if any(word in line.lower() for word in exclude_words):
            continue
        
        # Patterns pour lignes de produits
        line_patterns = [
            # Description + Quantité + Prix + Total
            r'^(.{10,80}?)\s+([0-9]+(?:[,\.][0-9]+)?)\s+([0-9\s,\.]+)\s+([0-9\s,\.]+)\s*$',
            # Description + Prix à la fin
            r'^(.{10,80}?)\s+([0-9\s,\.]+[0-9]{2})\s*(?:€|eur|dh|mad|\$)?\s*$',
            # Avec séparateurs
            r'^(.{10,60}?)\s*[\||\-|:]\s*([0-9\s,\.]+)\s*[\||\-]?\s*([0-9\s,\.]+)?\s*$'
        ]
        
        for pattern in line_patterns:
            match = re.match(pattern, line)
            if match:
                groups = match.groups()
                description = groups[0].strip()
                
                # Valider la description
                if len(description) < 10 or description.isdigit():
                    break
                
                # Nettoyer les montants
                def clean_amount(val):
                    if not val:
                        return '0'
                    clean = re.sub(r'[^\d,.]', '', val)
                    clean = clean.replace(',', '.')
                    try:
                        return str(float(clean))
                    except:
                        return '0'
                
                if len(groups) == 4:  # Description + Qté + Prix + Total
                    quantity = clean_amount(groups[1]) or '1'
                    unit_price = clean_amount(groups[2])
                    line_total = clean_amount(groups[3])
                elif len(groups) == 3:  # Description + Prix + Total (ou Prix seul)
                    quantity = '1'
                    unit_price = clean_amount(groups[1])
                    line_total = clean_amount(groups[2]) if groups[2] else unit_price
                else:  # Description + Prix
                    quantity = '1'
                    unit_price = clean_amount(groups[1])
                    line_total = unit_price
                
                if float(unit_price) > 0:
                    lines.append({
                        'description': description,
                        'quantity': quantity,
                        'unit_price': unit_price,
                        'line_total': line_total
                    })
                    # Encoder en UTF-8 pour éviter l'erreur Unicode
                    try:
                        safe_desc = description[:40].encode('utf-8', errors='ignore').decode('utf-8')
                        print(f"[LIGNE] {safe_desc}... - {unit_price} EUR")
                    except:
                        print(f"[LIGNE] Article détecté - {unit_price} EUR")
                break
    
    return lines


def process_invoice_advanced(file_path: str) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    """Traitement complet et avancé d'une facture"""
    print(f"[OCR] Début traitement: {Path(file_path).name}")
    
    # OCR puissant
    text = powerful_ocr(file_path)
    print(f"[OCR] Texte extrait: {len(text)} caractères")
    
    if not text.strip():
        return {}, []
    
    # Extraction des données
    data = extract_invoice_data(text)
    lines = extract_invoice_lines(text)
    
    print(f"[EXTRACTION] Données: {list(data.keys())}")
    print(f"[EXTRACTION] Lignes: {len(lines)}")
    
    return data, lines
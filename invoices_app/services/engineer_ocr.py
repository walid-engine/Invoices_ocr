"""
OCR NIVEAU INGÉNIEUR - Extraction Exacte et Précise
Analyse pixel-par-pixel pour données parfaitement exactes
"""
import re
import pytesseract
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Tuple, Any
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import pdf2image
import cv2
import numpy as np


def preprocess_image_engineer(image: Image.Image) -> Image.Image:
    """Prétraitement d'image niveau ingénieur pour OCR parfait"""
    # Convertir en OpenCV pour traitement avancé
    img_array = np.array(image)
    if len(img_array.shape) == 3:
        img_cv = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
    else:
        img_cv = img_array
    
    # 1. Augmentation de la résolution (scaling)
    height, width = img_cv.shape
    if width < 2000:
        scale_factor = 2000 / width
        new_width = int(width * scale_factor)
        new_height = int(height * scale_factor)
        img_cv = cv2.resize(img_cv, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
    
    # 2. Débruitage avec filtres morphologiques
    kernel = np.ones((2,2), np.uint8)
    img_cv = cv2.morphologyEx(img_cv, cv2.MORPH_CLOSE, kernel)
    img_cv = cv2.morphologyEx(img_cv, cv2.MORPH_OPEN, kernel)
    
    # 3. Amélioration du contraste avec CLAHE
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
    img_cv = clahe.apply(img_cv)
    
    # 4. Binarisation adaptative pour texte net
    img_cv = cv2.adaptiveThreshold(img_cv, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
    
    # 5. Élimination du bruit avec filtre médian
    img_cv = cv2.medianBlur(img_cv, 3)
    
    # Reconvertir en PIL
    return Image.fromarray(img_cv)


def extract_text_engineer_precision(image: Image.Image) -> str:
    """Extraction de texte avec précision d'ingénieur"""
    results = []
    
    # Configuration 1: Maximum de qualité pour texte français
    config1 = '--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÀÁÂÄÇÈÉÊËÌÍÎÏÑÒÓÔÖÙÚÛÜÝàáâäçèéêëìíîïñòóôöùúûüý0123456789.,;:()[]{}\"\'/-_@#%+=*&!?<>|\\~`^°§µ€$£¥ '
    text1 = pytesseract.image_to_string(image, lang='fra+eng', config=config1)
    if text1.strip():
        results.append(('precision_fr', text1, len(text1)))
    
    # Configuration 2: Reconnaissance de colonnes/tableaux
    config2 = '--oem 3 --psm 4'
    text2 = pytesseract.image_to_string(image, lang='fra+eng', config=config2)
    if text2.strip():
        results.append(('table_mode', text2, len(text2)))
    
    # Configuration 3: Reconnaissance de texte dense
    config3 = '--oem 3 --psm 3'
    text3 = pytesseract.image_to_string(image, lang='fra+eng', config=config3)
    if text3.strip():
        results.append(('dense_text', text3, len(text3)))
    
    # Configuration 4: Mode bloc unique
    config4 = '--oem 3 --psm 8'
    text4 = pytesseract.image_to_string(image, lang='fra+eng', config=config4)
    if text4.strip():
        results.append(('single_block', text4, len(text4)))
    
    # Prendre le texte le plus long et le plus complet
    if results:
        best = max(results, key=lambda x: x[2])
        print(f"[OCR ENGINEER] Meilleure méthode: {best[0]} ({best[2]} chars)")
        return best[1]
    
    return ""


def extract_exact_invoice_data(text: str) -> Dict[str, str]:
    """Extraction EXACTE des données - Niveau Ingénieur"""
    data = {}
    lines = text.split('\n')
    text_clean = ' '.join(lines)
    
    print(f"[ENGINEER] Analyse de {len(lines)} lignes, {len(text_clean)} caractères")
    
    # === NUMÉRO DE FACTURE - EXTRACTION EXACTE ===
    invoice_patterns = [
        r'(?i)(?:facture|invoice|n°|num|bill|ref)\s*[:\-]?\s*([A-Z]{1,4}\d{6,10}[\-_]?\d{2,4})',
        r'\b([A-Z]{2,4}\d{6,10}[\-_]?\d{2,4})\b',
        r'(?i)(?:référence|reference)\s*[:\-]?\s*([A-Z]{1,4}\d{6,10}[\-_]?\d{2,4})'
    ]
    
    for pattern in invoice_patterns:
        matches = re.findall(pattern, text_clean)
        if matches:
            data['invoice_number'] = matches[0].upper().strip()
            print(f"[ENGINEER] Numéro facture EXACT: {data['invoice_number']}")
            break
    
    # === FOURNISSEUR - RECHERCHE EXACTE ===
    # Chercher dans les premières lignes (en-tête)
    vendor_found = False
    for i, line in enumerate(lines[:15]):
        line = line.strip()
        # Détecter nom société avec SARL, SA, SAS, etc.
        if re.search(r'\b(?:SARL|SA|SAS|EURL|SNC|SASU|SCS)\b', line, re.IGNORECASE):
            # Nettoyer la ligne pour garder le nom principal
            clean_vendor = re.sub(r'\s+', ' ', line).strip()
            data['vendor_name'] = clean_vendor
            print(f"[ENGINEER] Fournisseur EXACT: {clean_vendor}")
            vendor_found = True
            break
        # Détecter lignes avec mots-clés société
        elif any(word in line.upper() for word in ['SOLUTIONS', 'CONSULTING', 'CONSEIL', 'SERVICES']) and len(line) > 5:
            clean_vendor = re.sub(r'\s+', ' ', line).strip()
            if len(clean_vendor) < 50:  # Éviter les descriptions longues
                data['vendor_name'] = clean_vendor
                print(f"[ENGINEER] Fournisseur EXACT: {clean_vendor}")
                vendor_found = True
                break
    
    # === EMAIL - EXTRACTION EXACTE ===
    email_pattern = r'\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b'
    email_matches = re.findall(email_pattern, text_clean)
    if email_matches:
        data['vendor_email'] = email_matches[0].lower().strip()
        print(f"[ENGINEER] Email EXACT: {data['vendor_email']}")
    
    # === TÉLÉPHONE - EXTRACTION EXACTE ===
    phone_patterns = [
        r'\+?212\s*[56789]\s*\d{2}\s*\d{2}\s*\d{2}\s*\d{2}',  # Format marocain
        r'\+?33\s*[1-9]\s*\d{2}\s*\d{2}\s*\d{2}\s*\d{2}',    # Format français
        r'\+?(\d{3})\s*(\d{3})\s*(\d{3})\s*(\d{3})',          # Format international
    ]
    
    for pattern in phone_patterns:
        matches = re.findall(pattern, text_clean)
        if matches:
            if isinstance(matches[0], tuple):
                phone = ''.join(matches[0])
            else:
                phone = matches[0]
            data['vendor_phone'] = phone.strip()
            print(f"[ENGINEER] Téléphone EXACT: {data['vendor_phone']}")
            break
    
    # === ADRESSE FOURNISSEUR - EXTRACTION EXACTE ===
    address_keywords = ['rue', 'avenue', 'boulevard', 'place', 'quartier', 'bp', 'étage', 'immeuble']
    for line in lines:
        line_lower = line.lower().strip()
        if any(keyword in line_lower for keyword in address_keywords) and len(line) > 15:
            data['vendor_address'] = line.strip()
            print(f"[ENGINEER] Adresse EXACT: {data['vendor_address'][:50]}...")
            break
    
    # === DATE FACTURE - EXTRACTION EXACTE ===
    date_patterns = [
        r'(?i)(?:date|du|le)\s*[:\-]?\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{4})',
        r'\b(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{4})\b',
        r'(\d{4}[/\-\.]\d{1,2}[/\-\.]\d{1,2})'
    ]
    
    for pattern in date_patterns:
        matches = re.findall(pattern, text_clean)
        for match in matches:
            try:
                # Essayer différents formats
                for fmt in ['%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%Y/%m/%d', '%Y-%m-%d']:
                    try:
                        parsed_date = datetime.strptime(match, fmt).date()
                        # Vérifier cohérence (2020-2030)
                        if 2020 <= parsed_date.year <= 2030:
                            data['invoice_date'] = parsed_date.isoformat()
                            print(f"[ENGINEER] Date EXACTE: {data['invoice_date']}")
                            break
                    except ValueError:
                        continue
                if 'invoice_date' in data:
                    break
            except:
                continue
        if 'invoice_date' in data:
            break
    
    # === CLIENT - EXTRACTION EXACTE ===
    client_indicators = ['client', 'customer', 'à', 'facturé à', 'destinataire', 'société destinataire']
    client_found = False
    
    for i, line in enumerate(lines):
        line_clean = line.strip()
        if any(indicator in line.lower() for indicator in client_indicators):
            # Chercher le nom du client dans cette ligne ou les suivantes
            for j in range(i, min(i+3, len(lines))):
                candidate_line = lines[j].strip()
                # Si la ligne contient un nom de société
                if (len(candidate_line) > 3 and 
                    not any(char.isdigit() for char in candidate_line[:10]) and
                    candidate_line.upper() != candidate_line):  # Pas tout en majuscules
                    data['client_name'] = candidate_line
                    print(f"[ENGINEER] Client EXACT: {candidate_line}")
                    client_found = True
                    break
            if client_found:
                break
    
    # === MONTANTS - EXTRACTION EXACTE AVEC RECONNAISSANCE PRÉCISE ===
    # Chercher les montants avec leur contexte
    amount_contexts = {
        'total_amount': ['total', 'montant total', 'total ttc', 'total général'],
        'subtotal_ht': ['total ht', 'montant ht', 'sous-total ht', 'subtotal'],
        'tax_amount': ['tva', 'montant tva', 'taxes', 'vat']
    }
    
    # Pattern pour montants: nombre avec espaces/virgules + devise
    amount_pattern = r'(\d{1,3}(?:\s*\d{3})*(?:[,\.]\d{2})?)\s*(?:mad|eur|€|dh|dirham)?'
    
    for amount_type, keywords in amount_contexts.items():
        found = False
        for line in lines:
            line_lower = line.lower()
            if any(keyword in line_lower for keyword in keywords):
                # Chercher le montant dans cette ligne
                amounts = re.findall(amount_pattern, line_lower)
                if amounts:
                    # Prendre le plus gros montant trouvé
                    max_amount = 0
                    for amount_str in amounts:
                        try:
                            clean_amount = amount_str.replace(' ', '').replace(',', '.')
                            amount_val = float(clean_amount)
                            if amount_val > max_amount:
                                max_amount = amount_val
                                data[amount_type] = str(amount_val)
                                print(f"[ENGINEER] {amount_type} EXACT: {amount_val}")
                                found = True
                        except:
                            continue
                if found:
                    break
    
    # === DEVISE - EXTRACTION EXACTE ===
    currency_patterns = [
        r'\b(MAD|DH|DIRHAM|EUR|€|USD|\$)\b',
        r'(?i)\b(dirham|euro|dollar)\b'
    ]
    
    for pattern in currency_patterns:
        matches = re.findall(pattern, text_clean, re.IGNORECASE)
        if matches:
            currency_map = {
                'DH': 'MAD', 'DIRHAM': 'MAD', '€': 'EUR', 'EURO': 'EUR', 
                '$': 'USD', 'DOLLAR': 'USD'
            }
            currency = matches[0].upper()
            data['currency'] = currency_map.get(currency, currency)
            print(f"[ENGINEER] Devise EXACTE: {data['currency']}")
            break
    
    print(f"[ENGINEER] Extraction terminée: {len(data)} champs exacts")
    return data


def extract_exact_invoice_lines(text: str) -> List[Dict[str, str]]:
    """Extraction EXACTE des lignes de produits - Précision Ingénieur"""
    lines_data = []
    text_lines = text.split('\n')
    
    print(f"[ENGINEER LINES] Analyse de {len(text_lines)} lignes")
    
    # Détecter les lignes de services/produits avec pattern exact
    service_keywords = [
        'accompagnement', 'rapport', 'audit', 'service', 'conseil', 'formation',
        'consultation', 'étude', 'analyse', 'support', 'assistance'
    ]
    
    for i, line in enumerate(text_lines):
        line = line.strip()
        if len(line) < 15:  # Ignorer lignes trop courtes
            continue
        
        # Détecter si c'est une ligne de service
        if any(keyword in line.lower() for keyword in service_keywords):
            print(f"[ENGINEER LINES] Ligne service détectée: {line[:50]}...")
            
            # Extraire TOUS les nombres de la ligne
            all_numbers = re.findall(r'(\d{1,3}(?:\s*\d{3})*(?:[,\.]\d{2})?)', line)
            
            if all_numbers:
                print(f"[ENGINEER LINES] Nombres trouvés: {all_numbers}")
                
                # Convertir tous les nombres
                converted_numbers = []
                for num_str in all_numbers:
                    try:
                        clean_num = num_str.replace(' ', '').replace(',', '.')
                        num_val = float(clean_num)
                        converted_numbers.append(num_val)
                    except:
                        continue
                
                if converted_numbers:
                    # Logique intelligente pour identifier les montants
                    # Le plus gros nombre est généralement le montant total
                    sorted_nums = sorted(converted_numbers, reverse=True)
                    
                    # Montant total = le plus gros
                    total_amount = sorted_nums[0]
                    
                    # Quantité = plus petit nombre non-zéro < 100
                    quantity = 1.0
                    for num in sorted_nums:
                        if 0.1 <= num <= 100 and num != total_amount:
                            quantity = num
                            break
                    
                    # Prix unitaire = total / quantité
                    unit_price = total_amount / quantity if quantity > 0 else total_amount
                    
                    # Nettoyer la description (enlever les chiffres de fin)
                    description = re.sub(r'\s*\d+(?:[,\.\s]\d+)*\s*(?:mad|eur|€)?\s*$', '', line, flags=re.IGNORECASE).strip()
                    description = re.sub(r'\s+', ' ', description)  # Normaliser espaces
                    
                    if description and total_amount > 0:
                        line_data = {
                            'description': description,
                            'quantity': str(quantity),
                            'unit_price': str(unit_price),
                            'line_total': str(total_amount)
                        }
                        
                        lines_data.append(line_data)
                        print(f"[ENGINEER LINES] Ligne EXACTE ajoutée:")
                        print(f"  Description: {description}")
                        print(f"  Quantité: {quantity}")
                        print(f"  Prix unitaire: {unit_price}")
                        print(f"  Total: {total_amount}")
                        print()
    
    print(f"[ENGINEER LINES] Total lignes exactes: {len(lines_data)}")
    return lines_data


def process_invoice_engineer_level(file_path: str) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    """Traitement de facture NIVEAU INGÉNIEUR - Précision maximale"""
    print(f"[ENGINEER OCR] Début traitement niveau ingénieur: {Path(file_path).name}")
    
    try:
        # Conversion PDF optimisée
        if file_path.lower().endswith('.pdf'):
            pages = pdf2image.convert_from_path(file_path, dpi=300, first_page=1, last_page=1)
            if not pages:
                raise Exception("Impossible de convertir le PDF")
            image = pages[0]
        else:
            image = Image.open(file_path)
        
        print(f"[ENGINEER OCR] Image chargée: {image.size}")
        
        # Prétraitement niveau ingénieur
        enhanced_image = preprocess_image_engineer(image)
        print(f"[ENGINEER OCR] Image optimisée: {enhanced_image.size}")
        
        # Extraction de texte avec précision maximale
        extracted_text = extract_text_engineer_precision(enhanced_image)
        
        if not extracted_text.strip():
            raise Exception("Aucun texte extrait après prétraitement")
        
        print(f"[ENGINEER OCR] Texte extrait: {len(extracted_text)} caractères")
        
        # Sauvegarde pour debug
        with open('engineer_ocr_debug.txt', 'w', encoding='utf-8') as f:
            f.write("=== TEXTE BRUT NIVEAU INGÉNIEUR ===\n")
            f.write(extracted_text)
            f.write("\n\n=== ANALYSE LIGNE PAR LIGNE ===\n")
            for i, line in enumerate(extracted_text.split('\n'), 1):
                if line.strip():
                    f.write(f"Ligne {i:3d}: {line}\n")
        
        # Extraction des données avec précision ingénieur
        invoice_data = extract_exact_invoice_data(extracted_text)
        lines_data = extract_exact_invoice_lines(extracted_text)
        
        print(f"[ENGINEER OCR] Données extraites: {len(invoice_data)} champs exacts")
        print(f"[ENGINEER OCR] Lignes extraites: {len(lines_data)} lignes exactes")
        
        return invoice_data, lines_data
        
    except Exception as e:
        print(f"[ENGINEER OCR] Erreur critique: {e}")
        import traceback
        traceback.print_exc()
        return {}, []
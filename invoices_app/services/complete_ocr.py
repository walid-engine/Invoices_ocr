"""OCR Complet - Extraction de TOUS les Champs Obligatoires"""
import re
import pytesseract
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, List, Tuple, Any
from PIL import Image, ImageEnhance, ImageFilter
import pdf2image


def enhance_image_complete(image: Image.Image) -> Image.Image:
    """Amélioration d'image complète pour OCR optimal"""
    # Convertir en niveaux de gris si nécessaire
    if image.mode != 'L':
        image = image.convert('L')
    
    # Redimensionner pour améliorer la résolution
    width, height = image.size
    if width < 1500:
        new_width = 1500
        new_height = int(height * (new_width / width))
        image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
    
    # Améliorer le contraste
    enhancer = ImageEnhance.Contrast(image)
    image = enhancer.enhance(2.0)
    
    # Améliorer la netteté
    enhancer = ImageEnhance.Sharpness(image)
    image = enhancer.enhance(1.5)
    
    # Appliquer un filtre de débruitage
    image = image.filter(ImageFilter.MedianFilter(size=3))
    
    return image


def extract_text_ultra_complete(image: Image.Image) -> str:
    """Extraction ultra complète avec plusieurs configurations OCR"""
    results = []
    
    # Configuration 1: Détection de documents standards
    try:
        config1 = '--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,:/()-_@+% '
        text1 = pytesseract.image_to_string(image, lang='fra+eng', config=config1)
        if text1.strip():
            results.append(('standard', text1))
    except:
        pass
    
    # Configuration 2: Pour texte dense
    try:
        config2 = '--oem 3 --psm 3'
        text2 = pytesseract.image_to_string(image, lang='fra+eng+ara', config=config2)
        if text2.strip():
            results.append(('dense', text2))
    except:
        pass
    
    # Configuration 3: Pour chiffres et montants
    try:
        config3 = '--oem 3 --psm 8 -c tessedit_char_whitelist=0123456789.,€$%MAD'
        text3 = pytesseract.image_to_string(image, lang='eng', config=config3)
        if text3.strip():
            results.append(('numbers', text3))
    except:
        pass
    
    # Combiner tous les résultats
    combined_text = ""
    for method, text in results:
        combined_text += f"\n=== {method.upper()} ===\n" + text
    
    # Prendre le texte le plus long comme base
    if results:
        main_text = max(results, key=lambda x: len(x[1]))[1]
        print(f"[OCR] Texte principal extrait: {len(main_text)} caractères")
        return main_text
    
    return ""


def extract_all_invoice_fields(text: str) -> Dict[str, Any]:
    """Extraction COMPLÈTE de tous les champs obligatoires"""
    data = {}
    text_lines = text.split('\n')
    text_clean = text.replace('\n', ' ').strip()
    text_lower = text_clean.lower()
    
    print(f"[EXTRACTION] Analyse du texte ({len(text_clean)} chars)")
    
    # === 1. NUMÉRO DE FACTURE ===
    invoice_patterns = [
        r'(?:facture|invoice|n°|num|bill)\.?\s*[:\-]?\s*([a-z0-9\-/_]{5,20})',
        r'([a-z]{2,4}\d{6,8}[\-_]?\d{2,4})',
        r'(?:ref|référence)\.?\s*[:\-]?\s*([a-z0-9\-/_]{5,20})',
        r'\b([a-z]{1,3}[\-_]?\d{4,8}[\-_]?\d{2,4})\b'
    ]
    
    for pattern in invoice_patterns:
        matches = re.findall(pattern, text_lower, re.IGNORECASE)
        if matches:
            data['invoice_number'] = matches[0].upper().strip()
            print(f"[EXTRACTION] Numéro trouvé: {data['invoice_number']}")
            break
    
    # === 2. DATE DE FACTURE ===
    date_patterns = [
        r'(?:date|du|le)\.?\s*[:\-]?\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
        r'(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
        r'(\d{2,4}[/\-\.]\d{1,2}[/\-\.]\d{1,2})'
    ]
    
    for pattern in date_patterns:
        matches = re.findall(pattern, text_clean)
        for match in matches:
            try:
                # Essayer différents formats de date
                for fmt in ['%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%Y/%m/%d', '%Y-%m-%d']:
                    try:
                        parsed_date = datetime.strptime(match, fmt).date()
                        if 2020 <= parsed_date.year <= 2030:  # Vérification de cohérence
                            data['invoice_date'] = parsed_date.isoformat()
                            print(f"[EXTRACTION] Date trouvée: {data['invoice_date']}")
                            break
                    except ValueError:
                        continue
                if 'invoice_date' in data:
                    break
            except:
                continue
    
    # === 3. FOURNISSEUR/VENDEUR ===
    vendor_patterns = [
        r'(?:société|company|sarl|sa|sas|entreprise|fournisseur)\s*[:\-]?\s*([a-z\s&,\.]{3,50})',
        r'^([A-Z][A-Za-z\s&,\.]{2,30}(?:SARL|SA|SAS|LLC|LTD)?)$',
        r'(?:de|from)\s*[:\-]?\s*([a-z\s&,\.]{3,30})',
    ]
    
    for line in text_lines[:10]:  # Chercher dans les 10 premières lignes
        line = line.strip()
        if len(line) > 3 and len(line) < 50:
            # Si ligne contient des majuscules et ressemble à un nom de société
            if re.match(r'^[A-Z][A-Za-z\s&,\.]+$', line):
                data['vendor_name'] = line.strip()
                print(f"[EXTRACTION] Fournisseur trouvé: {data['vendor_name']}")
                break
    
    # === 4. EMAIL ===
    email_pattern = r'\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b'
    email_matches = re.findall(email_pattern, text_clean)
    if email_matches:
        data['vendor_email'] = email_matches[0].lower()
        print(f"[EXTRACTION] Email trouvé: {data['vendor_email']}")
    
    # === 5. TÉLÉPHONE ===
    phone_patterns = [
        r'(?:tél|tel|phone|mobile)\.?\s*[:\-]?\s*([\+]?\d{2,3}[\s\-\.]?\d{3,4}[\s\-\.]?\d{3,4}[\s\-\.]?\d{2,4})',
        r'\+?(\d{10,15})',
        r'(\d{3,4}[\s\-\.]\d{2,4}[\s\-\.]\d{2,4}[\s\-\.]\d{2,4})'
    ]
    
    for pattern in phone_patterns:
        matches = re.findall(pattern, text_clean, re.IGNORECASE)
        for match in matches:
            clean_phone = re.sub(r'[\s\-\.]', '', match)
            if len(clean_phone) >= 8:
                data['vendor_phone'] = match.strip()
                print(f"[EXTRACTION] Téléphone trouvé: {data['vendor_phone']}")
                break
        if 'vendor_phone' in data:
            break
    
    # === 6. ADRESSE FOURNISSEUR ===
    address_indicators = ['rue', 'avenue', 'boulevard', 'place', 'quartier', 'bp', 'casablanca', 'rabat', 'marrakech']
    for line in text_lines:
        line_lower = line.lower().strip()
        if any(indicator in line_lower for indicator in address_indicators) and len(line) > 10:
            data['vendor_address'] = line.strip()
            print(f"[EXTRACTION] Adresse fournisseur trouvée: {data['vendor_address'][:50]}...")
            break
    
    # === 7. MONTANT TOTAL ===
    amount_patterns = [
        r'(?:total|montant|amount)\.?\s*[:\-]?\s*([\d\s,\.]+)\s*(?:mad|eur|€|\$)?',
        r'([\d\s,\.]{3,15})\s*(?:mad|eur|€|\$)',
        r'(?:ttc|ht)\.?\s*[:\-]?\s*([\d\s,\.]+)',
    ]
    
    max_amount = 0
    for pattern in amount_patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            try:
                # Nettoyer le montant
                clean_amount = re.sub(r'[^\d,\.]', '', match)
                clean_amount = clean_amount.replace(',', '.')
                
                if clean_amount and '.' in clean_amount:
                    amount = float(clean_amount)
                    if 10 <= amount <= 1000000:  # Montant raisonnable
                        if amount > max_amount:
                            max_amount = amount
                            data['total_amount'] = str(amount)
                            print(f"[EXTRACTION] Montant trouvé: {amount}")
            except:
                continue
    
    # === 8. DEVISE ===
    currency_patterns = [
        r'\b(MAD|EUR|USD|€|\$)\b',
        r'(?:dirham|euro|dollar)',
    ]
    
    for pattern in currency_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            currency_map = {'€': 'EUR', '$': 'USD', 'DIRHAM': 'MAD'}
            currency = matches[0].upper()
            data['currency'] = currency_map.get(currency, currency)
            print(f"[EXTRACTION] Devise trouvée: {data['currency']}")
            break
    
    # === 9. CLIENT ===
    client_patterns = [
        r'(?:client|customer|à|facturé à|bill to)\s*[:\-]?\s*([a-z\s&,\.]{3,50})',
        r'(?:destinataire|recipient)\s*[:\-]?\s*([a-z\s&,\.]{3,50})',
    ]
    
    for pattern in client_patterns:
        matches = re.findall(pattern, text_lower)
        if matches:
            data['client_name'] = matches[0].strip().title()
            print(f"[EXTRACTION] Client trouvé: {data['client_name']}")
            break
    
    # === 10. MONTANT HT ===
    ht_patterns = [
        r'(?:ht|hors taxe)\.?\s*[:\-]?\s*([\d\s,\.]+)',
        r'(?:subtotal|sous-total)\.?\s*[:\-]?\s*([\d\s,\.]+)',
    ]
    
    for pattern in ht_patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            try:
                clean_amount = re.sub(r'[^\d,\.]', '', match).replace(',', '.')
                if clean_amount:
                    amount = float(clean_amount)
                    if 10 <= amount <= 1000000:
                        data['subtotal_ht'] = str(amount)
                        print(f"[EXTRACTION] Montant HT trouvé: {amount}")
                        break
            except:
                continue
    
    # === 11. TVA ===
    tax_patterns = [
        r'(?:tva|tax|vat)\.?\s*[:\-]?\s*([\d\s,\.]+)',
        r'(\d+(?:[,\.]\d+)?)\s*%',
    ]
    
    for pattern in tax_patterns:
        matches = re.findall(pattern, text_lower)
        for match in matches:
            try:
                clean_amount = re.sub(r'[^\d,\.]', '', match).replace(',', '.')
                if clean_amount:
                    amount = float(clean_amount)
                    if 0 <= amount <= 100000:
                        data['tax_amount'] = str(amount)
                        print(f"[EXTRACTION] TVA trouvée: {amount}")
                        break
            except:
                continue
    
    print(f"[EXTRACTION] Champs extraits: {list(data.keys())}")
    return data


def extract_complete_invoice_lines(text: str) -> List[Dict[str, Any]]:
    """Extraction complète des lignes de produits/services"""
    lines = []
    text_lines = text.split('\n')
    
    print(f"[LIGNES] Analyse de {len(text_lines)} lignes de texte")
    
    for i, line in enumerate(text_lines):
        line = line.strip()
        if len(line) < 10:  # Ignorer les lignes trop courtes
            continue
        
        # Chercher des lignes qui ressemblent à des services/produits
        if any(word in line.lower() for word in ['accompagnement', 'rapport', 'audit', 'service', 'conseil', 'formation']):
            
            # Extraire tous les nombres de la ligne
            numbers = re.findall(r'(\d+(?:[,\.]\d+)?)', line)
            
            if numbers:
                # Convertir les nombres trouvés
                converted_numbers = []
                for num in numbers:
                    try:
                        clean_num = num.replace(',', '.')
                        converted_numbers.append(float(clean_num))
                    except:
                        continue
                
                if converted_numbers:
                    # Trier les nombres pour identifier montant et quantité
                    sorted_numbers = sorted(converted_numbers, reverse=True)
                    
                    # Le plus gros nombre (sauf s'il est énorme) est probablement le montant
                    amount = sorted_numbers[0]
                    if amount > 10000:  # Si très gros, prendre le deuxième
                        amount = sorted_numbers[1] if len(sorted_numbers) > 1 else sorted_numbers[0]
                    
                    # Chercher la quantité (généralement un petit nombre)
                    quantity = 1.0
                    for num in sorted_numbers:
                        if 0.1 <= num <= 20 and num != amount and num < amount / 10:
                            quantity = num
                            break
                    
                    # Nettoyer la description (enlever les chiffres à la fin)
                    description = re.sub(r'\d+(?:[,\.]\d+)?\s*(?:mad|eur|€|\$)?\s*$', '', line).strip()
                    description = re.sub(r'[\d,\.\s]+$', '', description).strip()
                    
                    if description and amount > 0:
                        unit_price = amount / quantity if quantity > 0 else amount
                        
                        line_data = {
                            'description': description,
                            'quantity': str(quantity),
                            'unit_price': str(unit_price),
                            'line_total': str(amount)
                        }
                        
                        lines.append(line_data)
                        print(f"[LIGNES] Ligne ajoutée: {description[:40]}... - Qty: {quantity}, Prix: {unit_price}, Total: {amount}")
    
    print(f"[LIGNES] Total lignes extraites: {len(lines)}")
    return lines


def process_invoice_ultra_complete(file_path: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Traitement ultra-complet d'une facture avec extraction maximale"""
    print(f"[OCR COMPLET] Début traitement: {Path(file_path).name}")
    
    try:
        # Conversion PDF vers image
        if file_path.lower().endswith('.pdf'):
            pages = pdf2image.convert_from_path(file_path, dpi=300)
            if pages:
                image = pages[0]  # Première page
            else:
                raise Exception("Impossible de convertir le PDF")
        else:
            image = Image.open(file_path)
        
        # Amélioration de l'image
        enhanced_image = enhance_image_complete(image)
        
        # Extraction du texte
        extracted_text = extract_text_ultra_complete(enhanced_image)
        
        if not extracted_text.strip():
            raise Exception("Aucun texte extrait")
        
        print(f"[OCR COMPLET] Texte extrait: {len(extracted_text)} caractères")
        
        # Extraction des données
        invoice_data = extract_all_invoice_fields(extracted_text)
        lines_data = extract_complete_invoice_lines(extracted_text)
        
        print(f"[OCR COMPLET] Données extraites: {len(invoice_data)} champs")
        print(f"[OCR COMPLET] Lignes extraites: {len(lines_data)} lignes")
        
        return invoice_data, lines_data
        
    except Exception as e:
        print(f"[OCR COMPLET] Erreur: {e}")
        return {}, []
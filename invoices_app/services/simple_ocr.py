"""OCR Simple et Efficace - Version fonctionnelle"""
import os
import re
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple
from decimal import Decimal

import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
from pdf2image import convert_from_path


def simple_ocr(file_path: str) -> str:
    """OCR simple qui marche vraiment"""
    file_path = Path(file_path)
    
    if file_path.suffix.lower() == '.pdf':
        # Convertir PDF en image (première page seulement)
        images = convert_from_path(str(file_path), dpi=300, first_page=1, last_page=1)
        if not images:
            return ""
        image = images[0]
    else:
        # Ouvrir l'image directement
        image = Image.open(file_path)
    
    # Améliorer l'image pour OCR
    if image.mode != 'L':
        image = image.convert('L')  # Niveaux de gris
    
    # Améliorer contraste et netteté
    enhancer = ImageEnhance.Contrast(image)
    image = enhancer.enhance(2.0)
    
    enhancer = ImageEnhance.Sharpness(image)
    image = enhancer.enhance(1.5)
    
    # OCR avec Tesseract
    try:
        # Configuration simple qui fonctionne
        config = '--oem 3 --psm 6'
        text = pytesseract.image_to_string(image, lang='fra+eng', config=config)
        
        if len(text.strip()) < 50:
            # Essayer avec une autre configuration
            config = '--oem 3 --psm 3'
            text = pytesseract.image_to_string(image, lang='fra+eng', config=config)
        
        return text.strip()
    except Exception as e:
        print(f"Erreur OCR: {e}")
        return ""


def extract_data(text: str) -> Dict[str, str]:
    """Extraction des données principales"""
    data = {}
    text_lower = text.lower()
    
    # Numéro de facture
    patterns = [
        r'(?:facture|invoice|n°?)\s*[:\-]?\s*([a-z0-9\-/]{3,20})',
        r'([a-z]{2}\d{6}\-\d{4})',  # Format FA202409-0001
    ]
    for pattern in patterns:
        match = re.search(pattern, text_lower)
        if match:
            data['invoice_number'] = match.group(1).upper()
            break
    
    # Montant total
    patterns = [
        r'(?:total|net à payer|montant total)\s*[:\-]?\s*([0-9\s,\.]+)',
        r'([0-9]{1,6}[,\.]\d{2})\s*(?:€|eur|dh|mad|\$)?'
    ]
    for pattern in patterns:
        matches = re.findall(pattern, text_lower)
        if matches:
            amount_str = matches[0]
            # Nettoyer le montant
            amount_clean = re.sub(r'[^\d,.]', '', amount_str)
            amount_clean = amount_clean.replace(',', '.')
            try:
                amount = float(amount_clean)
                if 1 <= amount <= 999999:  # Montant raisonnable
                    data['total_amount'] = str(amount)
                    break
            except:
                continue
    
    # Date de facture
    patterns = [
        r'(?:date|émission)\s*[:\-]?\s*([0-9]{1,2}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{2,4})',
        r'([0-9]{1,2}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{4})'
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            date_str = match.group(1)
            # Convertir au format YYYY-MM-DD
            parts = re.split(r'[\/\-\.]', date_str)
            if len(parts) == 3:
                if len(parts[2]) == 4:  # DD/MM/YYYY
                    data['invoice_date'] = f"{parts[2]}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                else:  # DD/MM/YY
                    year = "20" + parts[2] if int(parts[2]) < 50 else "19" + parts[2]
                    data['invoice_date'] = f"{year}-{parts[1].zfill(2)}-{parts[0].zfill(2)}"
                break
    
    # Nom du fournisseur (première ligne non-vide en majuscules)
    lines = text.strip().split('\n')
    for line in lines[:5]:
        line = line.strip()
        if len(line) > 5 and len(line) < 50:
            # Éviter les mots comme "FACTURE"
            if not any(word in line.upper() for word in ['FACTURE', 'INVOICE', 'DATE', 'CLIENT']):
                data['vendor_name'] = line.title()
                break
    
    # Email
    email_match = re.search(r'([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})', text_lower)
    if email_match:
        data['vendor_email'] = email_match.group(1)
    
    # Téléphone
    phone_match = re.search(r'(?:tel|phone|tél)\s*[:\-]?\s*([+0-9\s\-\.]{8,15})', text_lower)
    if phone_match:
        data['vendor_phone'] = phone_match.group(1).strip()
    
    # Devise
    if '€' in text or 'eur' in text_lower:
        data['currency'] = 'EUR'
    elif '$' in text or 'usd' in text_lower:
        data['currency'] = 'USD'
    elif 'dh' in text_lower or 'mad' in text_lower:
        data['currency'] = 'MAD'
    else:
        data['currency'] = 'EUR'  # Par défaut
    
    return data


def extract_lines(text: str) -> List[Dict[str, str]]:
    """Extraction des lignes de produits"""
    lines = []
    text_lines = text.split('\n')
    
    for line in text_lines:
        line = line.strip()
        if len(line) < 15:
            continue
        
        # Éviter les en-têtes et totaux
        if any(word in line.lower() for word in ['total', 'tva', 'subtotal', 'facture', 'date']):
            continue
        
        # Pattern simple : description + montant à la fin
        match = re.search(r'^(.{10,60}?)\s+([0-9\s,\.]+[0-9]{2})\s*(?:€|eur|dh|\$)?\s*$', line)
        if match:
            description = match.group(1).strip()
            amount_str = match.group(2)
            
            # Nettoyer le montant
            amount_clean = re.sub(r'[^\d,.]', '', amount_str)
            amount_clean = amount_clean.replace(',', '.')
            
            try:
                amount = float(amount_clean)
                if 1 <= amount <= 99999:  # Montant raisonnable
                    lines.append({
                        'description': description,
                        'quantity': '1',
                        'unit_price': str(amount),
                        'line_total': str(amount)
                    })
            except:
                continue
    
    return lines


def process_invoice(file_path: str) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    """Traitement complet d'une facture"""
    # OCR
    text = simple_ocr(file_path)
    
    # Extraction des données
    data = extract_data(text)
    lines = extract_lines(text)
    
    return data, lines
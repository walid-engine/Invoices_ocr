from __future__ import annotations

import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Tuple, Any

from .mistral_ocr import mistral_available, analyze_invoice_with_mistral


def extract_amount(text: str) -> str:
    """Extraction précise des montants"""
    if not text:
        return ""
    
    # Nettoyer le texte
    cleaned = re.sub(r'[^\d,.\s]', ' ', str(text))
    
    # Patterns pour les montants
    patterns = [
        r'(\d{1,6}[,\.]\d{2})',  # Format: 1234.56 ou 1234,56
        r'(\d{1,6})\s*[,\.]\s*(\d{2})',  # Format: 1234 . 56
        r'(\d+)',  # Nombre entier
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, cleaned)
        if matches:
            if isinstance(matches[0], tuple):
                # Cas avec espaces: "1234 . 56"
                return f"{matches[0][0]}.{matches[0][1]}"
            else:
                # Cas normal: "1234.56"
                amount = matches[0].replace(',', '.')
                if '.' in amount:
                    return amount
                else:
                    # Nombre entier, ajouter .00
                    return f"{amount}.00"
    
    return ""


def extract_date(text: str) -> str:
    """Extraction précise des dates"""
    if not text:
        return ""
    
    # Patterns de dates
    patterns = [
        r'(\d{1,2})[\/\-\.](\d{1,2})[\/\-\.](\d{4})',  # DD/MM/YYYY
        r'(\d{4})[\/\-\.](\d{1,2})[\/\-\.](\d{1,2})',  # YYYY/MM/DD
        r'(\d{1,2})\s+(janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+(\d{4})',  # DD mois YYYY
    ]
    
    months_fr = {
        'janvier': '01', 'février': '02', 'mars': '03', 'avril': '04',
        'mai': '05', 'juin': '06', 'juillet': '07', 'août': '08',
        'septembre': '09', 'octobre': '10', 'novembre': '11', 'décembre': '12'
    }
    
    for pattern in patterns:
        match = re.search(pattern, text.lower())
        if match:
            if len(match.groups()) == 3:
                if match.group(2) in months_fr:
                    # Format français: "15 janvier 2024"
                    day = match.group(1).zfill(2)
                    month = months_fr[match.group(2)]
                    year = match.group(3)
                    return f"{year}-{month}-{day}"
                else:
                    # Format numérique
                    if len(match.group(1)) == 4:  # YYYY/MM/DD
                        return f"{match.group(1)}-{match.group(2).zfill(2)}-{match.group(3).zfill(2)}"
                    else:  # DD/MM/YYYY
                        return f"{match.group(3)}-{match.group(2).zfill(2)}-{match.group(1).zfill(2)}"
    
    return ""


def extract_invoice_number(text: str) -> str:
    """Extraction précise du numéro de facture"""
    patterns = [
        r'(?:facture|invoice|bill|n[°o])\s*[:\-]?\s*([A-Z0-9\-/]{3,20})',
        r'([A-Z]{2}\d{6}\-\d{4})',  # Format: FA202506-0003
        r'(?:ref|référence)\s*[:\-]?\s*([A-Z0-9\-/]{3,20})',
        r'\b([A-Z0-9]{2,}\-[A-Z0-9]{3,})\b',  # Format ABC-123
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            number = match.group(1).strip()
            if len(number) >= 3 and not number.isdigit():  # Pas juste des chiffres
                return number
    
    return ""


def extract_company_name(text: str) -> str:
    """Extraction du nom de l'entreprise fournisseur"""
    lines = text.strip().split('\n')
    
    # Chercher dans les premières lignes
    for i, line in enumerate(lines[:6]):
        line = line.strip()
        if len(line) < 3 or len(line) > 60:
            continue
            
        # Mots-clés d'entreprise
        company_keywords = [
            r'\b(sarl|sas|sa|ltd|solutions|consulting|group|company|corp|inc|llc|gmbh|s\.p\.r\.l|s\.n\.c)\b',
            r'\b(entreprise|société|business|services|technologies|systems)\b'
        ]
        
        for keyword_pattern in company_keywords:
            if re.search(keyword_pattern, line, re.IGNORECASE):
                return line.title()
        
        # Ligne en majuscules (souvent le nom d'entreprise)
        if line.isupper() and 5 <= len(line) <= 40:
            # Éviter les mots comme "FACTURE", "CLIENT"
            skip_words = ['facture', 'client', 'date', 'invoice', 'bill', 'total']
            if not any(word in line.lower() for word in skip_words):
                return line.title()
    
    return ""


def enhanced_regex_extraction(ocr_text: str) -> Dict[str, str]:
    """Extraction regex améliorée et précise"""
    print("[ENHANCED_PARSER] Extraction regex améliorée")
    
    data = {}
    text_lower = ocr_text.lower()
    
    # Extraction du numéro de facture
    invoice_num = extract_invoice_number(ocr_text)
    if invoice_num:
        data['invoice_number'] = invoice_num
        print(f"[REGEX] Numéro facture: {invoice_num}")
    
    # Extraction des montants
    patterns = {
        'total_amount': [
            r'(?:total|net\s+à\s+payer|montant\s+total|amount\s+due)\s*[:\-]?\s*([0-9\s,\.]+)',
            r'([0-9]{1,6}[,\.]\d{2})\s*(?:€|eur|dh|mad|usd|\$)?\s*$'
        ],
        'subtotal_ht': [
            r'(?:sous\s+total|subtotal|ht|hors\s+taxe)\s*[:\-]?\s*([0-9\s,\.]+)',
        ],
        'tax_amount': [
            r'(?:tva|tax|taxe)\s*[:\-]?\s*([0-9\s,\.]+)',
        ]
    }
    
    for field, pattern_list in patterns.items():
        for pattern in pattern_list:
            matches = re.findall(pattern, text_lower, re.MULTILINE)
            if matches:
                amount = extract_amount(matches[0])
                if amount and float(amount) > 0:
                    data[field] = amount
                    print(f"[REGEX] {field}: {amount}")
                    break
    
    # Extraction des dates
    date_patterns = {
        'invoice_date': [
            r'(?:date|date\s+facture|émission)\s*[:\-]?\s*([0-9\/\-\.]{8,12})',
            r'(?:le\s+)?([0-9]{1,2}\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+[0-9]{4})',
        ]
    }
    
    for field, pattern_list in date_patterns.items():
        for pattern in pattern_list:
            match = re.search(pattern, text_lower)
            if match:
                date_str = extract_date(match.group(1))
                if date_str:
                    data[field] = date_str
                    print(f"[REGEX] {field}: {date_str}")
                    break
    
    # Extraction des noms
    vendor_name = extract_company_name(ocr_text)
    if vendor_name:
        data['vendor_name'] = vendor_name
        print(f"[REGEX] Nom fournisseur: {vendor_name}")
    
    # Extraction email et téléphone
    email_pattern = r'([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})'
    email_match = re.search(email_pattern, text_lower)
    if email_match:
        data['vendor_email'] = email_match.group(1)
        print(f"[REGEX] Email: {email_match.group(1)}")
    
    phone_pattern = r'(?:tél|phone|mobile)\s*[:\-]?\s*([+0-9\s\-\.\(\)]{8,15})'
    phone_match = re.search(phone_pattern, text_lower)
    if phone_match:
        data['vendor_phone'] = phone_match.group(1).strip()
        print(f"[REGEX] Téléphone: {phone_match.group(1).strip()}")
    
    return data


def extract_line_items_enhanced(ocr_text: str) -> List[Dict[str, str]]:
    """Extraction améliorée des lignes de facture"""
    print("[ENHANCED_PARSER] Extraction des lignes de facture")
    
    lines = []
    text_lines = ocr_text.split('\n')
    
    for line in text_lines:
        line = line.strip()
        if len(line) < 10:  # Trop courte
            continue
        
        # Mots à éviter (en-têtes, totaux)
        skip_words = ['total', 'tva', 'subtotal', 'signature', 'conditions', 'paiement', 
                     'date', 'invoice', 'facture', 'client', 'fournisseur']
        if any(word in line.lower() for word in skip_words):
            continue
        
        # Patterns pour lignes de produit
        patterns = [
            # Description + quantité + prix + total
            r'^(.{5,60}?)\s+([0-9]+(?:[,\.][0-9]+)?)\s+([0-9\s,\.]+)\s+([0-9\s,\.]+)\s*$',
            # Description + montant
            r'^(.{5,80}?)\s+([0-9\s,\.]+[0-9]{2})\s*(?:€|eur|dh|mad|\$)?\s*$',
            # Avec séparateurs
            r'^(.{5,60}?)\s*[\|\-]\s*([0-9\s,\.]+)\s*[\|\-]\s*([0-9\s,\.]+)\s*$',
        ]
        
        for pattern in patterns:
            match = re.match(pattern, line)
            if match:
                description = match.group(1).strip()
                
                # Valider la description
                if len(description) < 5 or description.isdigit():
                    break
                
                if len(match.groups()) >= 4:  # Description + quantité + prix + total
                    quantity = extract_amount(match.group(2)) or "1"
                    unit_price = extract_amount(match.group(3))
                    line_total = extract_amount(match.group(4))
                elif len(match.groups()) >= 3:  # Description + prix + total
                    quantity = "1"
                    unit_price = extract_amount(match.group(2))
                    line_total = extract_amount(match.group(3))
                else:  # Description + montant
                    quantity = "1"
                    unit_price = extract_amount(match.group(2))
                    line_total = unit_price
                
                if unit_price and float(unit_price) > 0:
                    lines.append({
                        'description': description,
                        'quantity': quantity,
                        'unit_price': unit_price,
                        'line_total': line_total or unit_price
                    })
                    print(f"[REGEX] Ligne: {description[:30]}... - {unit_price}€")
                break
    
    return lines


def enhanced_parse_invoice(ocr_text: str) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    """Parser principal amélioré combinant IA et regex optimisés"""
    print("\n=== ENHANCED PARSER ===")
    print(f"Texte OCR: {len(ocr_text)} caractères")
    
    invoice_data = {}
    line_items = []
    
    # === ÉTAPE 1: ESSAI AVEC MISTRAL AI ===
    ai_success = False
    if mistral_available():
        print("[INFO] Analyse avec Mistral AI...")
        try:
            ai_result = analyze_invoice_with_mistral(ocr_text)
            if ai_result and isinstance(ai_result, dict):
                print("[OK] Analyse IA réussie")
                ai_success = True
                
                # Mapping des champs IA
                ai_mapping = {
                    "numero_facture": "invoice_number",
                    "date_facture": "invoice_date",
                    "nom_client": "client_name", 
                    "nom_fournisseur": "vendor_name",
                    "email_fournisseur": "vendor_email",
                    "telephone_fournisseur": "vendor_phone",
                    "montant_ht": "subtotal_ht",
                    "montant_tva": "tax_amount",
                    "montant_total": "total_amount",
                    "devise": "currency",
                }
                
                for ai_key, our_key in ai_mapping.items():
                    value = ai_result.get(ai_key)
                    if value and str(value).strip() and str(value) != "null":
                        if our_key in ["subtotal_ht", "tax_amount", "total_amount"]:
                            clean_value = extract_amount(str(value))
                            if clean_value:
                                invoice_data[our_key] = clean_value
                        else:
                            invoice_data[our_key] = str(value).strip()
                        print(f"[IA] {our_key}: {invoice_data[our_key]}")
                
                # Lignes de facture IA
                ai_lines = ai_result.get("lignes_facture", [])
                if ai_lines:
                    for line in ai_lines:
                        if isinstance(line, dict) and line.get("description"):
                            line_items.append({
                                'description': str(line.get("description", "")).strip(),
                                'quantity': extract_amount(str(line.get("quantite", "1"))) or "1",
                                'unit_price': extract_amount(str(line.get("prix_unitaire", "0"))),
                                'line_total': extract_amount(str(line.get("montant_ligne", "0")))
                            })
                    print(f"[IA] {len(line_items)} lignes extraites")
                    
        except Exception as e:
            print(f"[ERREUR] IA: {e}")
    
    # === ÉTAPE 2: COMPLÉTER AVEC REGEX AMÉLIORÉES ===
    print("[INFO] Complétion avec regex améliorées...")
    regex_data = enhanced_regex_extraction(ocr_text)
    
    # Fusionner en privilégiant l'IA mais en complétant avec regex
    for key, value in regex_data.items():
        if not invoice_data.get(key) or len(str(value)) > len(str(invoice_data.get(key, ""))):
            invoice_data[key] = value
    
    # Lignes de facture regex si IA n'a pas trouvé
    if not line_items:
        line_items = extract_line_items_enhanced(ocr_text)
    
    print(f"\n=== RÉSULTATS ===")
    print(f"Méthode: {'IA + Regex' if ai_success else 'Regex seule'}")
    print(f"Champs: {list(invoice_data.keys())}")
    print(f"Lignes: {len(line_items)}")
    print("==================\n")
    
    return invoice_data, line_items
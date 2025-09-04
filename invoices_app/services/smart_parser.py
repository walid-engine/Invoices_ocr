from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Tuple

from .mistral_ocr import mistral_available, analyze_invoice_with_mistral

def lines_to_dataframe(lines: List[Dict[str, str]]):
    """Convertit les lignes en DataFrame pandas pour compatibilité"""
    import pandas as pd
    if not lines:
        return pd.DataFrame(columns=["description", "quantity", "unit_price", "line_total"])
    df = pd.DataFrame(lines)
    for col in ["quantity", "unit_price"]:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    if "line_total" not in df:
        df["line_total"] = df["quantity"] * df["unit_price"]
    return df[["description", "quantity", "unit_price", "line_total"]]


def clean_amount(value: str) -> str:
    """Nettoie et normalise les montants"""
    if not value:
        return ""
    # Supprimer espaces, remplacer virgules par points
    cleaned = re.sub(r'\s+', '', str(value))
    cleaned = cleaned.replace(',', '.')
    # Extraire seulement les chiffres et le point décimal
    match = re.search(r'(\d+(?:\.\d{1,2})?)', cleaned)
    return match.group(1) if match else ""


def clean_date(value: str) -> str:
    """Nettoie et normalise les dates"""
    if not value:
        return ""
    
    # Dictionnaire des mois français
    months_fr = {
        'janvier': '01', 'février': '02', 'mars': '03', 'avril': '04',
        'mai': '05', 'juin': '06', 'juillet': '07', 'août': '08',
        'septembre': '09', 'octobre': '10', 'novembre': '11', 'décembre': '12',
        'jan': '01', 'fév': '02', 'mar': '03', 'avr': '04',
        'mai': '05', 'jun': '06', 'jul': '07', 'aoû': '08',
        'sep': '09', 'oct': '10', 'nov': '11', 'déc': '12'
    }
    
    # Si c'est une date avec mois en français
    for month_fr, month_num in months_fr.items():
        if month_fr in value.lower():
            # Format: "15 janvier 2024"
            match = re.search(r'(\d{1,2})\s+' + month_fr + r'\s+(\d{4})', value.lower())
            if match:
                day = match.group(1).zfill(2)
                year = match.group(2)
                return f"{year}-{month_num}-{day}"
    
    # Si c'est une date numérique, la nettoyer
    cleaned = re.sub(r'[^\d\/\-\.]', '', value)
    if re.match(r'\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}', cleaned):
        return cleaned
    
    return value


def smart_parse_invoice(ocr_text: str) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    """Parser intelligent qui combine IA et regex pour une extraction optimale"""
    
    print("\n=== SMART PARSER HYBRIDE ===")
    print(f"Texte OCR reçu ({len(ocr_text)} caractères)")
    
    # Initialiser les structures de données
    invoice_data = {}
    line_items = []
    
    # === ÉTAPE 1: ESSAYER L'IA MISTRAL SI DISPONIBLE ===
    ai_success = False
    if mistral_available():
        print("[INFO] Tentative d'analyse avec l'IA Mistral...")
        try:
            ai_result = analyze_invoice_with_mistral(ocr_text)
            if ai_result and isinstance(ai_result, dict):
                print("[OK] Analyse IA réussie!")
                ai_success = True
                
                # Mapper les résultats IA vers notre structure
                mapping = {
                    "numero_facture": "invoice_number",
                    "date_facture": "invoice_date", 
                    "nom_client": "client_name",
                    "adresse_client": "client_address",
                    "nom_fournisseur": "vendor_name",
                    "adresse_fournisseur": "vendor_address",
                    "telephone_fournisseur": "vendor_phone",
                    "email_fournisseur": "vendor_email",
                    "identifiant_fiscal": "vendor_tax_id",
                    "montant_ht": "subtotal_ht",
                    "montant_tva": "tax_amount",
                    "montant_total": "total_amount",
                    "devise": "currency",
                    "mode_paiement": "payment_method",
                    "rib": "bank_rib",
                    "date_echeance": "due_date"
                }
                
                for ai_key, our_key in mapping.items():
                    ai_value = ai_result.get(ai_key)
                    if ai_value and ai_value != "null" and str(ai_value).strip():
                        if our_key in ["subtotal_ht", "tax_amount", "total_amount"]:
                            invoice_data[our_key] = clean_amount(str(ai_value))
                        else:
                            invoice_data[our_key] = str(ai_value).strip()
                        print(f"[OK] IA - {our_key}: {invoice_data[our_key]}")
                
                # Traiter les lignes de facture
                ai_lines = ai_result.get("lignes_facture", [])
                if ai_lines and isinstance(ai_lines, list):
                    for line in ai_lines:
                        if isinstance(line, dict) and line.get("description"):
                            line_items.append({
                                "description": str(line.get("description", "")).strip(),
                                "quantity": clean_amount(str(line.get("quantite", "1"))),
                                "unit_price": clean_amount(str(line.get("prix_unitaire", "0"))),
                                "line_total": clean_amount(str(line.get("montant_ligne", "0")))
                            })
                    print(f"[OK] IA - {len(line_items)} lignes extraites")
                
            else:
                print("[ERREUR] Réponse IA vide ou invalide")
        except Exception as e:
            print(f"[ERREUR] Échec analyse IA: {e}")
    else:
        print("[INFO] IA Mistral non disponible, utilisation des regex")
    
    # === ÉTAPE 2: COMPLÉTER AVEC LES REGEX POUR LES CHAMPS MANQUÉS ===
    print("\n[INFO] Complétion avec regex pour les champs manqués...")
    
    lower_text = ocr_text.lower()
    
    # Patterns regex améliorés et étendus pour une meilleure extraction
    patterns = {
        "invoice_number": [
            r"(?:facture|bl/facture|invoice|bill|n[°o])\s*[:\-]?\s*([A-Z0-9\-/]{3,})",
            r"([A-Z]{2}\d{6}\-\d{4})",  # FA202506-0003
            r"n[°o]?\s*([A-Z0-9\-/]{3,})",
            r"(?:ref|reference)\s*[:\-]?\s*([A-Z0-9\-/]{3,})",
            r"([A-Z0-9]{3,}\-[A-Z0-9]{3,})",  # Format ABC-123
        ],
        "client_name": [
            r"client\s*[:\n]?\s*([A-Z\u00C0-\u017F][A-Z\u00C0-\u017F\s&,\.]{3,50})",
            r"(?:destiné|facturé|bill\s+to)\s+à\s*[:\n]?\s*([A-Z\u00C0-\u017F][A-Z\u00C0-\u017F\s&,\.]{3,50})",
            r"(?:customer|client)\s*[:\n]?\s*([A-Z\u00C0-\u017F][A-Z\u00C0-\u017F\s&,\.]{3,50})",
        ],
        "total_amount": [
            r"(?:total|net\s+à\s+payer|montant\s+total|amount\s+due|grand\s+total)\s*[:\-]?\s*([0-9\s,\.]{3,})\s*(?:€|eur|dh|mad|usd|\$)?",
            r"([0-9]{2,}\s*[,\.]\s*[0-9]{2})\s*(?:€|eur|dh|mad|usd|\$)?\s*$",
            r"(?:€|\$|dh|mad)\s*([0-9\s,\.]{3,})",
            r"([0-9]+[,\.][0-9]{2})\s*(?:€|eur|dh|mad|usd|\$)",
        ],
        "subtotal_ht": [
            r"(?:sous\s+total|subtotal|ht|hors\s+taxe)\s*[:\-]?\s*([0-9\s,\.]+)",
            r"([0-9\s,\.]+)\s*(?:€|eur|dh|mad|usd|\$)?\s*(?:ht|hors\s+taxe)",
        ],
        "tax_amount": [
            r"(?:tva|tax|taxe)\s*[:\-]?\s*([0-9\s,\.]+)",
            r"([0-9\s,\.]+)\s*(?:€|eur|dh|mad|usd|\$)?\s*(?:tva|tax)",
        ],
        "vendor_phone": [
            r"t[eé]l[eéphone]*\s*[:\-]?\s*([+0-9\s\-\.\(\)]{8,15})",
            r"([+]?[0-9]{2,4}[\s\-\.\(\)]*[0-9\s\-\.\(\)]{6,12})",
            r"phone\s*[:\-]?\s*([+0-9\s\-\.\(\)]{8,15})",
            r"mobile\s*[:\-]?\s*([+0-9\s\-\.\(\)]{8,15})",
        ],
        "vendor_email": [
            r"([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})",
            r"email\s*[:\-]?\s*([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})",
        ],
        "vendor_address": [
            r"(?:adresse|address)\s*[:\n]?\s*([A-Z\u00C0-\u017F0-9\s,\.\-]{10,100})",
            r"([A-Z\u00C0-\u017F0-9\s,\.\-]{10,100})\s*(?:rue|street|avenue|boulevard)",
        ],
        "client_address": [
            r"(?:adresse\s+client|client\s+address)\s*[:\n]?\s*([A-Z\u00C0-\u017F0-9\s,\.\-]{10,100})",
            r"(?:livraison|delivery)\s*[:\n]?\s*([A-Z\u00C0-\u017F0-9\s,\.\-]{10,100})",
        ],
        "invoice_date": [
            r"(?:date|date\s+de\s+facture|invoice\s+date|émission)\s*[:\-]?\s*([0-9]{1,2}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{2,4})",
            r"([0-9]{1,2}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{2,4})",
            r"([0-9]{4}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{1,2})",
            r"(?:le\s+)?([0-9]{1,2})\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+([0-9]{4})",
            r"(?:le\s+)?([0-9]{1,2})\s+(?:jan|fév|mar|avr|mai|jun|jul|aoû|sep|oct|nov|déc)\s+([0-9]{4})",
        ],
        "due_date": [
            r"(?:échéance|due\s+date|date\s+d'échéance)\s*[:\-]?\s*([0-9]{1,2}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{2,4})",
            r"([0-9]{1,2}[\/\-\.][0-9]{1,2}[\/\-\.][0-9]{2,4})\s*(?:échéance|due)",
        ],
        "payment_method": [
            r"(?:paiement|payment|mode\s+de\s+paiement)\s*[:\-]?\s*([A-Z\u00C0-\u017F\s]{3,50})",
            r"(?:virement|transfer|chèque|check|cash|espèces)",
        ],
        "currency": [
            r"([€$]|eur|usd|dh|mad|euro|dollar)",
            r"(?:devise|currency)\s*[:\-]?\s*([€$]|eur|usd|dh|mad)",
        ]
    }
    
    # Appliquer les regex avec validation pour éviter les données incorrectes
    for field, regexes in patterns.items():
        for pattern in regexes:
            match = re.search(pattern, lower_text, re.IGNORECASE | re.MULTILINE)
            if match:
                value = match.group(1).strip()
                
                # Validation spécifique par type de champ
                is_valid = True
                
                if field in ["total_amount", "subtotal_ht", "tax_amount"]:
                    value = clean_amount(value)
                    # Validation: doit être un nombre valide
                    if not value or not re.match(r'^\d+(\.\d{1,2})?$', value):
                        is_valid = False
                    # Validation: montant raisonnable (entre 0.01 et 999999.99)
                    elif float(value) < 0.01 or float(value) > 999999.99:
                        is_valid = False
                        
                elif field in ["invoice_date", "due_date"]:
                    value = clean_date(value)
                    # Validation: format de date valide
                    if not re.match(r'^\d{4}-\d{2}-\d{2}$|^\d{1,2}[\/\-\.]\d{1,2}[\/\-\.]\d{2,4}$', value):
                        is_valid = False
                        
                elif field == "vendor_phone":
                    # Validation: numéro de téléphone valide
                    if not re.match(r'^[+]?[0-9\s\-\.\(\)]{8,15}$', value):
                        is_valid = False
                        
                elif field == "vendor_email":
                    # Validation: email valide
                    if not re.match(r'^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$', value.lower()):
                        is_valid = False
                        
                elif field in ["client_name", "vendor_name"]:
                    # Validation: nom valide (pas de chiffres seuls, pas trop court)
                    if len(value) < 3 or re.match(r'^[0-9\s\-\.]+$', value):
                        is_valid = False
                        
                elif field == "invoice_number":
                    # Validation: numéro de facture valide
                    if len(value) < 3 or re.match(r'^[0-9\s\-\.]+$', value):
                        is_valid = False
                
                if is_valid and value and (not invoice_data.get(field) or len(value) > len(str(invoice_data.get(field, "")))):
                    invoice_data[field] = value
                    print(f"[OK] REGEX - {field}: {value}")
                    break
    
    # === ÉTAPE 3: EXTRACTION SPÉCIALE DU NOM FOURNISSEUR ===
    if not invoice_data.get("vendor_name"):
        lines = ocr_text.strip().split('\n')
        # Chercher dans les premières lignes (généralement le logo/nom)
        for line in lines[:8]:  # Augmenté à 8 lignes
            line = line.strip()
            # Pattern pour nom d'entreprise avec SARL, etc.
            company_patterns = [
                r'\b(sarl|sas|sa|ltd|solutions|consulting|group|company|corp|inc|llc|gmbh|s\.p\.r\.l|s\.n\.c)\b',
                r'\b(entreprise|company|firm|business|services|technologies|systems)\b'
            ]
            
            for pattern in company_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    if len(line) > 3 and len(line) < 60:
                        invoice_data["vendor_name"] = line.title()
                        print(f"[OK] REGEX - vendor_name: {line.title()}")
                        break
            
            if invoice_data.get("vendor_name"):
                break
                
            # Ligne en majuscules courte (souvent nom entreprise)
            if line.isupper() and 5 <= len(line) <= 40 and not any(x in line.lower() for x in ['facture', 'client', 'date', 'invoice', 'bill']):
                invoice_data["vendor_name"] = line.title()
                print(f"[OK] REGEX - vendor_name: {line.title()}")
                break
    
    # === ÉTAPE 4: EXTRACTION DES LIGNES SI L'IA N'A PAS RÉUSSI ===
    if not line_items:
        print("[INFO] Extraction regex des lignes de facture...")
        lines = ocr_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if len(line) < 5:  # Trop courte
                continue
                
            # Patterns améliorés pour lignes de facture
            patterns = [
                # Description + quantité + prix unitaire + total
                r'^(.{5,60}?)\s+([0-9]+(?:[,\.][0-9]+)?)\s+([0-9\s,\.]+)\s+([0-9\s,\.]+)\s*$',
                # Description + montant à la fin
                r'^(.{5,80}?)\s+([0-9\s,\.]+[0-9]{2})\s*(?:€|eur|dh|mad|usd|\$)?\s*$',
                # Description + prix unitaire
                r'^(.{5,60}?)\s+([0-9\s,\.]+[0-9]{2})\s*(?:€|eur|dh|mad|usd|\$)?\s*$',
                # Format avec séparateurs
                r'^(.{5,50}?)\s*[|\-]\s*([0-9]+(?:[,\.][0-9]+)?)\s*[|\-]\s*([0-9\s,\.]+)\s*[|\-]\s*([0-9\s,\.]+)\s*$',
            ]
            
            for pattern in patterns:
                match = re.search(pattern, line)
                if match and len(match.groups()) >= 2:
                    description = match.group(1).strip()
                    
                    # Vérifier que c'est vraiment une ligne de produit
                    skip_words = ['total', 'tva', 'signature', 'conditions', 'paiement', 'subtotal', 
                                'ht', 'ttc', 'net', 'amount', 'due', 'date', 'invoice', 'facture']
                    if not any(skip in description.lower() for skip in skip_words):
                        
                        if len(match.groups()) == 4:  # Description + quantité + prix + total
                            quantity = clean_amount(match.group(2))
                            unit_price = clean_amount(match.group(3))
                            line_total = clean_amount(match.group(4))
                            
                            if unit_price or line_total:
                                line_items.append({
                                    "description": description,
                                    "quantity": quantity or "1",
                                    "unit_price": unit_price,
                                    "line_total": line_total or unit_price
                                })
                                print(f"[OK] REGEX - ligne: {description[:30]}...")
                                break
                                
                        elif len(match.groups()) == 2:  # Description + montant
                            amount = clean_amount(match.group(2))
                            if amount:
                                line_items.append({
                                    "description": description,
                                    "quantity": "1",
                                    "unit_price": amount,
                                    "line_total": amount
                                })
                                print(f"[OK] REGEX - ligne: {description[:30]}...")
                                break
    
    print(f"\n=== RÉSUMÉ EXTRACTION ===")
    print(f"Méthode principale: {'IA Mistral' if ai_success else 'REGEX'}")
    print(f"Champs extraits: {list(invoice_data.keys())}")
    print(f"Lignes extraites: {len(line_items)}")
    print("=========================\n")
    
    return invoice_data, line_items
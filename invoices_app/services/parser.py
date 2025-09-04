from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Tuple

from pandas import DataFrame


INVOICE_NUMBER_PATTERNS = [
    r"invoice\s*#?\s*[:\-]?\s*([A-Z0-9\-/]{3,})",
    r"facture\s*#?\s*[:\-]?\s*([A-Z0-9\-/]{3,})",
    r"n[o°]\s*facture\s*[:\s]*([A-Z0-9\-/]{3,})",
    r"bl[\s/]*facture\s*[:\s]*([A-Z0-9\-/]{3,})",
    r"facture\s*[:\s]*([A-Z0-9\-/]{3,})",
    r"([A-Z]{2}\d{6}\-\d{4})",  # Pattern pour FA202506-0003
    r"([A-Z0-9\-/]{4,15})(?=\s|$)",  # Pattern générique numéro
    r"n°?\s*([A-Z0-9\-/]{3,})",  # Pattern simple n°
]

DATE_PATTERNS = [
    r"date\s*[:\s]*(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})",
    r"(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})",
    r"(\d{4}[\-/]\d{1,2}[\-/]\d{1,2})",
    r"le\s+(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})",
    r"du\s+(\d{1,2}[/\-]\d{1,2}[/\-]\d{4})",
]

TOTAL_PATTERNS = [
    r"total\s*ht\s*[:\-]?\s*([0-9\s]+[\.,][0-9]{1,2})",
    r"net\s*[aà]\s*payer\s*[:\-]?\s*([0-9\s]+[\.,][0-9]{1,2})",
    r"total\s*(ttc)?\s*[:\-]?\s*([0-9\s]+[\.,][0-9]{1,2})",
    r"montant\s*total\s*[:\-]?\s*([0-9\s]+[\.,][0-9]{1,2})",
    r"montant\s*net\s*[:\-]?\s*([0-9\s]+[\.,][0-9]{1,2})",
    r"total\s*[:\-]?\s*([0-9\s]+[\.,][0-9]{1,2})",
    r"([0-9]{1,3}(?:[\s\.]?[0-9]{3})*[\.,][0-9]{1,2})\s*\u20ac?\s*$",  # Montant seul en fin de ligne
    r"([0-9]+[\s\.,][0-9]{2,3})\s*(?:\u20ac|eur|dh|mad)?",  # Montant avec devise
]

CURRENCY_PATTERNS = [r"(EUR|€|USD|\$|MAD|[Dd]irham|DH|dh)"]


def normalize_amount(value: str) -> str:
    return value.replace(" ", "").replace(",", ".")


def extract_vendor_name_advanced(text: str) -> str:
    """Extraction intelligente du nom du fournisseur depuis logo, en-tête ou pied de page"""
    lines = text.strip().split('\n')
    
    # === MÉTHODE 1: Recherche en début de document (logo/en-tête) ===
    header_candidates = []
    for i, line in enumerate(lines[:8]):  # 8 premières lignes
        line_clean = line.strip()
        if len(line_clean) > 3 and not any(skip in line_clean.lower() for skip in 
                ['client', 'facture', 'date', 'bl/', 'n°', 'numero']):
            
            # Patterns pour noms d'entreprises
            if any(keyword in line_clean.lower() for keyword in 
                   ['sarl', 'sas', 'sa', 'ltd', 'inc', 'company', 'solutions', 'services', 
                    'consulting', 'group', 'technologies', 'system', 'digital', 'expert']):
                header_candidates.append((line_clean, i, 'keyword'))
            
            # Lignes en majuscules (souvent des noms d'entreprises)
            elif line_clean.isupper() and len(line_clean) > 4:
                header_candidates.append((line_clean, i, 'upper'))
            
            # Lignes avec des mots capitalisés
            elif re.match(r'^[A-Z][a-z]*(\s+[A-Z][a-z]*)*$', line_clean) and len(line_clean) > 5:
                header_candidates.append((line_clean, i, 'capitalized'))
    
    # === MÉTHODE 2: Recherche en fin de document (informations légales) ===
    footer_candidates = []
    for i, line in enumerate(lines[-10:]):  # 10 dernières lignes
        line_clean = line.strip()
        
        # Chercher les lignes avec informations légales d'entreprise
        if any(legal in line_clean.lower() for legal in ['sarl', 'sas', 'sa ', 'rc:', 'ice:', 'if:']):
            # Extraire le nom avant les infos légales
            company_match = re.search(r'^([A-Z][A-Z\s&]+)\s+(?:SARL|SAS|SA)', line_clean, re.IGNORECASE)
            if company_match:
                footer_candidates.append((company_match.group(1).strip(), len(lines)-10+i, 'legal'))
    
    # === MÉTHODE 3: Patterns spécifiques dans le texte ===
    pattern_candidates = []
    
    # Recherche par patterns contextuels
    context_patterns = [
        r'(?:de|from|par)\s*:\s*([A-Z][A-Za-z\s&]{5,30})',
        r'([A-Z][A-Za-z\s&]{5,30})\s*(?:vous|présente|facture)',
        r'société\s*([A-Z][A-Za-z\s&]{5,30})',
        r'entreprise\s*([A-Z][A-Za-z\s&]{5,30})',
    ]
    
    for pattern in context_patterns:
        matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
        for match in matches:
            candidate = match.group(1).strip()
            if len(candidate) > 4:
                pattern_candidates.append((candidate, 0, 'context'))
    
    # === ÉVALUATION ET SÉLECTION DU MEILLEUR CANDIDAT ===
    all_candidates = header_candidates + footer_candidates + pattern_candidates
    
    if not all_candidates:
        # Fallback: première ligne significative
        for line in lines[:5]:
            line_clean = line.strip()
            if len(line_clean) > 3 and line_clean.replace(' ', '').isalnum():
                return line_clean.title()
        return ""
    
    # Scorer les candidats
    scored_candidates = []
    for candidate, position, method in all_candidates:
        score = 0
        
        # Bonus pour les méthodes fiables
        if method == 'legal': score += 50
        elif method == 'keyword': score += 30
        elif method == 'upper': score += 20
        elif method == 'context': score += 25
        
        # Bonus pour position (en-tête ou pied)
        if position < 3: score += 15  # En-tête
        elif position > len(lines) - 5: score += 10  # Pied de page
        
        # Bonus pour longueur appropriée
        if 5 <= len(candidate) <= 40: score += 10
        
        # Malus pour les mots communs non-entreprises
        common_words = ['facture', 'invoice', 'client', 'date', 'total', 'montant']
        if any(word in candidate.lower() for word in common_words):
            score -= 20
        
        scored_candidates.append((score, candidate, method))
    
    # Retourner le candidat avec le meilleur score
    if scored_candidates:
        best_score, best_candidate, method = max(scored_candidates, key=lambda x: x[0])
        return best_candidate.strip().title()
    
    return ""


def extract_line_items_advanced(text: str) -> List[Dict[str, str]]:
    """Extraction avancée des lignes de facturation avec descriptions complètes"""
    lines_data = []
    text_lines = text.split('\n')
    
    # === PATTERNS AVANCÉS POUR LIGNES DE FACTURE ===
    patterns = [
        # Pattern 1: Description complète avec prix, quantité, remise, total
        r'^(.+?)\s+([0-9\s]+[,\.][0-9]{2})\s*€?\s*([0-9\s]*[,\.][0-9]{2})\s*([0-9\s]+[,\.][0-9]{2})\s*([0-9\s]+[,\.][0-9]{2})\s*$',
        
        # Pattern 2: Description avec quantité x prix = total  
        r'^(.+?)\s+([0-9]+(?:[,\.][0-9]+)?)\s*x\s*([0-9\s]+[,\.][0-9]{2})\s*=?\s*([0-9\s]+[,\.][0-9]{2})\s*$',
        
        # Pattern 3: Description simple avec montant final
        r'^([A-Za-zÀ-ÿ\s][A-Za-zÀ-ÿ\s:,().-]{10,})\s+([0-9\s]+[,\.][0-9]{2})\s*€?\s*$',
        
        # Pattern 4: Multi-ligne avec description étendue
        r'^([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ\s:,().-]{5,})\s*$'  # Juste description (chercher montant ligne suivante)
    ]
    
    i = 0
    while i < len(text_lines):
        line = text_lines[i].strip()
        
        # Ignorer les lignes d'en-tête ou de séparation
        if any(skip in line.lower() for skip in ['total', 'tva', 'ht', 'ttc', 'désignation', 'description', 
                                                 'prix', 'quantité', 'montant', 'qté', '----', '====',
                                                 'signature', 'conditions', 'paiement']):
            i += 1
            continue
        
        # Pattern 1: Ligne complète avec tous les éléments
        match1 = re.search(patterns[0], line)
        if match1 and len(match1.groups()) >= 4:
            description = match1.group(1).strip()
            unit_price = match1.group(2)
            total_amount = match1.group(len(match1.groups()))  # Dernier montant
            
            # Calculer quantité
            try:
                unit_p = float(normalize_amount(unit_price))
                total_a = float(normalize_amount(total_amount))
                qty = total_a / unit_p if unit_p > 0 else 1
            except:
                qty = 1
            
            if len(description) > 5:  # Description significative
                lines_data.append({
                    "description": clean_description(description),
                    "quantity": str(qty),
                    "unit_price": normalize_amount(unit_price),
                    "line_total": normalize_amount(total_amount)
                })
        
        # Pattern 2: Format quantité x prix
        elif re.search(patterns[1], line):
            match2 = re.search(patterns[1], line)
            if match2:
                description = match2.group(1).strip()
                quantity = match2.group(2)
                unit_price = match2.group(3)
                total_amount = match2.group(4)
                
                if len(description) > 5:
                    lines_data.append({
                        "description": clean_description(description),
                        "quantity": normalize_amount(quantity),
                        "unit_price": normalize_amount(unit_price),
                        "line_total": normalize_amount(total_amount)
                    })
        
        # Pattern 3: Description avec montant simple
        elif re.search(patterns[2], line):
            match3 = re.search(patterns[2], line)
            if match3:
                description = match3.group(1).strip()
                amount = match3.group(2)
                
                if len(description) > 8 and not any(exclude in description.lower() 
                                                   for exclude in ['total', 'sous-total', 'net à payer']):
                    lines_data.append({
                        "description": clean_description(description),
                        "quantity": "1",
                        "unit_price": normalize_amount(amount),
                        "line_total": normalize_amount(amount)
                    })
        
        # Pattern 4: Description multi-ligne (chercher montant ligne suivante)
        elif re.search(patterns[3], line) and i + 1 < len(text_lines):
            next_line = text_lines[i + 1].strip()
            amount_match = re.search(r'^([0-9\s]+[,\.][0-9]{2})\s*€?\s*$', next_line)
            
            if amount_match and len(line) > 8:
                description = line.strip()
                amount = amount_match.group(1)
                
                if not any(exclude in description.lower() for exclude in ['total', 'tva', 'ht']):
                    lines_data.append({
                        "description": clean_description(description),
                        "quantity": "1", 
                        "unit_price": normalize_amount(amount),
                        "line_total": normalize_amount(amount)
                    })
                i += 1  # Skip next line as it was the amount
        
        i += 1
    
    return lines_data


def clean_description(description: str) -> str:
    """Nettoie et améliore les descriptions extraites"""
    # Supprimer les caractères indésirables
    cleaned = re.sub(r'[^\w\s\-:,.()àâäçéèêëïîôöùûüÿñæœ]', ' ', description)
    
    # Normaliser les espaces
    cleaned = ' '.join(cleaned.split())
    
    # Capitaliser proprement
    return cleaned.strip().capitalize()


def parse_text(text: str) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    """Parsing complet et amélioré pour extraire tous les détails d'une facture"""
    print(f"\n=== DEBUG PARSER ===")
    print(f"Texte OCR reçu (100 premiers chars): {text[:100]}...")
    
    lower = text.lower()
    header: Dict[str, str] = {}

    # === INFORMATIONS DE BASE ===
    for pat in INVOICE_NUMBER_PATTERNS:
        m = re.search(pat, lower)
        if m:
            invoice_num = m.group(1).upper()
            header["invoice_number"] = invoice_num
            print(f"[OK] Numéro facture trouvé: {invoice_num}")
            break
    else:
        print("[ERREUR] Aucun numéro de facture trouvé")

    for pat in DATE_PATTERNS:
        m = re.search(pat, lower)
        if m:
            raw = m.group(1)
            print(f"[OK] Date brute trouvée: {raw}")
            try:
                if "/" in raw:
                    dt = datetime.strptime(raw, "%d/%m/%Y").date()
                else:
                    dt = datetime.strptime(raw, "%Y-%m-%d").date()
                header["invoice_date"] = dt.isoformat()
                print(f"[OK] Date formatée: {dt.isoformat()}")
            except Exception as e:
                print(f"[ERREUR] Erreur formatage date: {e}")
            break
    else:
        print("[ERREUR] Aucune date trouvée")

    for pat in TOTAL_PATTERNS:
        m = re.search(pat, lower)
        if m:
            raw = m.group(m.lastindex) if m.lastindex else m.group(1)
            normalized = normalize_amount(raw)
            header["total_amount"] = normalized
            print(f"[OK] Montant total trouvé: {raw} -> {normalized}")
            break
    else:
        print("[ERREUR] Aucun montant total trouvé")

    for pat in CURRENCY_PATTERNS:
        m = re.search(pat, text)
        if m:
            cur = m.group(1)
            if cur == "€":
                cur = "EUR"
            elif cur == "$":
                cur = "USD"
            elif cur == "Dirham":
                cur = "MAD"
            header["currency"] = cur
            break

    # === NOUVELLES EXTRACTIONS DÉTAILLÉES ===
    
    # Client name et address - patterns plus flexibles
    client_patterns = [
        r"client\s*[:\n]?\s*([A-Z][A-Z\s&,\.]+)",
        r"\bclient[:\s]+([A-ZÀ-ÿ][A-ZÀ-ÿ\s&,\.]+)",
        r"facturé\s*[aà]\s*[:\s]*([A-ZÀ-ÿ][A-ZÀ-ÿ\s&,\.]+)",
        r"destiné\s*[aà]\s*[:\s]*([A-ZÀ-ÿ][A-ZÀ-ÿ\s&,\.]+)",
    ]
    
    for pattern in client_patterns:
        client_match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
        if client_match:
            client_name = client_match.group(1).strip()
            if len(client_name) > 3:  # Vérifier longueur minimum
                header["client_name"] = client_name
                print(f"[OK] Nom client trouvé: {client_name}")
                break
    else:
        print("[ERREUR] Nom client non trouvé")
    
    # Adresse client - chercher après le nom du client
    addr_patterns = [
        r"([0-9]+[\s,]+[A-Z][A-Z\s,]+[A-Z]{2,})",  # Pattern adresse générique
        r"(.*ETAGE.*)",  # Pattern spécifique "ETAGE"
        r"([0-9]+[\s,]+PLACE[\s\w]+)",  # Pattern "PLACE"
    ]
    for pattern in addr_patterns:
        addr_match = re.search(pattern, text, re.MULTILINE)
        if addr_match:
            header["client_address"] = addr_match.group(1).strip()
            break
    
    # Informations du vendeur (bas de la facture)
    vendor_info_match = re.search(r"([A-Z]+\s+SARL[^,]*)", text)
    if vendor_info_match:
        header["vendor_company"] = vendor_info_match.group(1).strip()
    
    # Téléphone - patterns plus flexibles
    phone_patterns = [
        r"t[eé]l[eé]?phone[\s:]*([+0-9\-\s\.\(\)]+)",
        r"t[eé]l[\s:]*([+0-9\-\s\.\(\)]+)",
        r"phone[\s:]*([+0-9\-\s\.\(\)]+)",
        r"([+]?[0-9]{2,4}[\s\-\.\(\)]*[0-9\s\-\.\(\)]{8,})",
    ]
    
    for pattern in phone_patterns:
        phone_match = re.search(pattern, lower)
        if phone_match:
            phone = phone_match.group(1).strip()
            # Vérifier que c'est vraiment un numéro
            if len(re.sub(r'[^0-9]', '', phone)) >= 8:
                header["vendor_phone"] = phone
                print(f"[OK] Téléphone trouvé: {phone}")
                break
    else:
        print("[ERREUR] Téléphone non trouvé")
    
    # Email - patterns plus flexibles
    email_patterns = [
        r"[eé]?mail[\s:]*([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})",
        r"([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})",
        r"contact[\s:]*([a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})",
    ]
    
    for pattern in email_patterns:
        email_match = re.search(pattern, lower)
        if email_match:
            email = email_match.group(1).strip()
            header["vendor_email"] = email
            print(f"[OK] Email trouvé: {email}")
            break
    else:
        print("[ERREUR] Email non trouvé")
    
    # Adresse vendeur
    vendor_addr_match = re.search(r"adresse[\s:]*([^\\n]+)", lower)
    if vendor_addr_match:
        header["vendor_address"] = vendor_addr_match.group(1).strip()
    
    # Identifiants fiscaux (ICE, RC, IF)
    ice_match = re.search(r"ice[\s:]*([0-9]+)", lower)
    if ice_match:
        header["vendor_tax_id"] = f"ICE: {ice_match.group(1)}"
    
    rc_match = re.search(r"rc[\s:]*([0-9]+)", lower)
    if rc_match and "vendor_tax_id" in header:
        header["vendor_tax_id"] += f", RC: {rc_match.group(1)}"
    elif rc_match:
        header["vendor_tax_id"] = f"RC: {rc_match.group(1)}"
    
    # RIB
    rib_match = re.search(r"rib[\s:]*([0-9\s]+)", lower)
    if rib_match:
        header["bank_rib"] = rib_match.group(1).strip()
    
    # Montants détaillés
    # Total HT - patterns plus flexibles
    ht_patterns = [
        r"total\s*ht\s*[:\-]?\s*([0-9\s,\.]+[0-9]{2})",
        r"sous[\-\s]*total\s*[:\-]?\s*([0-9\s,\.]+[0-9]{2})",
        r"montant\s*ht\s*[:\-]?\s*([0-9\s,\.]+[0-9]{2})",
    ]
    
    for pattern in ht_patterns:
        ht_match = re.search(pattern, lower)
        if ht_match:
            ht_amount = normalize_amount(ht_match.group(1))
            header["subtotal_ht"] = ht_amount
            print(f"[OK] Total HT trouvé: {ht_amount}")
            break
    else:
        print("[ERREUR] Total HT non trouvé")
    
    # TVA - patterns plus flexibles
    tva_patterns = [
        r"montant\s*tva\s*[:\-]?\s*([0-9\s,\.]+[0-9]{2})",
        r"tva\s*[:\-]?\s*([0-9\s,\.]+[0-9]{2})",
        r"taxe\s*[:\-]?\s*([0-9\s,\.]+[0-9]{2})",
        r"([0-9\s,\.]+[0-9]{2})\s*tva",
    ]
    for pattern in tva_patterns:
        tva_match = re.search(pattern, lower)
        if tva_match:
            tva_amount = normalize_amount(tva_match.group(1))
            header["tax_amount"] = tva_amount
            print(f"[OK] TVA trouvée: {tva_amount}")
            break
    else:
        print("[ERREUR] TVA non trouvée")
    
    # Mode de paiement
    payment_patterns = [
        r"mode\s*de\s*(.+?)(?:date|$)",
        r"condition\s*du\s*r[eè]glement[:\s]*([^\\n]+)",
    ]
    for pattern in payment_patterns:
        payment_match = re.search(pattern, lower)
        if payment_match:
            header["payment_method"] = payment_match.group(1).strip()
            break

    # === EXTRACTION AVANCÉE DU NOM DU FOURNISSEUR ===
    vendor_name = extract_vendor_name_advanced(text)
    if vendor_name:
        header["vendor_name"] = vendor_name
        print(f"[OK] Nom fournisseur trouvé: {vendor_name}")
    else:
        print("[ERREUR] Nom fournisseur non trouvé")

    # === EXTRACTION AVANCÉE DES LIGNES DE FACTURATION ===
    lines = extract_line_items_advanced(text)
    print(f"[OK] Lignes extraites: {len(lines)} éléments")
    for i, line in enumerate(lines):
        print(f"  Ligne {i+1}: {line.get('description', 'N/A')[:50]}...")
    
    print(f"\n=== RÉSUMÉ EXTRACTION ===")
    print(f"Header extrait: {list(header.keys())}")
    print(f"Nombre de lignes: {len(lines)}")
    print(f"=========================\n")

    return header, lines


def lines_to_dataframe(lines: List[Dict[str, str]]) -> DataFrame:
    import pandas as pd
    if not lines:
        return pd.DataFrame(columns=["description", "quantity", "unit_price", "line_total"])
    df = pd.DataFrame(lines)
    for col in ["quantity", "unit_price"]:
        if col in df:
            df[col] = df[col].astype(float)
    if "line_total" not in df:
        df["line_total"] = df["quantity"] * df["unit_price"]
    return df[["description", "quantity", "unit_price", "line_total"]]

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
from pdf2image import convert_from_path

from .mistral_ocr import mistral_available, ocr_with_mistral


def fast_preprocess_image(image: Image.Image) -> Image.Image:
    """Preprocessing rapide et efficace pour OCR"""
    print(f"[FAST_OCR] Preprocessing image {image.size}")
    
    # Convertir en niveaux de gris
    if image.mode != 'L':
        image = image.convert('L')
    
    # Redimensionner si nécessaire (résolution optimale)
    width, height = image.size
    if width < 1600:
        scale_factor = 1600 / width
        new_width = int(width * scale_factor)
        new_height = int(height * scale_factor)
        image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        print(f"[FAST_OCR] Redimensionné vers {new_width}x{new_height}")
    
    # Amélioration du contraste
    enhancer = ImageEnhance.Contrast(image)
    image = enhancer.enhance(1.3)
    
    # Amélioration de la netteté
    sharpness_enhancer = ImageEnhance.Sharpness(image)
    image = sharpness_enhancer.enhance(1.1)
    
    return image


def fast_ocr_image(image: Image.Image) -> str:
    """OCR rapide et efficace optimisé pour les factures"""
    print("[FAST_OCR] Début OCR rapide")
    
    # Preprocessing rapide
    processed = fast_preprocess_image(image)
    
    # Configuration OCR optimisée pour vitesse et précision
    config = '--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzàâäçéèêëïîôöùûüÿñæœç .,/-:()[]{}@€$%+&'
    
    try:
        # Essayer avec la configuration principale
        text = pytesseract.image_to_string(processed, lang='fra+eng', config=config)
        
        if len(text.strip()) < 50:  # Si le texte est trop court, essayer une autre méthode
            print("[FAST_OCR] Texte court détecté, essai PSM 3")
            config_fallback = '--oem 3 --psm 3'
            text = pytesseract.image_to_string(processed, lang='fra+eng', config=config_fallback)
        
        print(f"[FAST_OCR] OCR terminé - {len(text)} caractères extraits")
        return clean_text_fast(text)
        
    except Exception as e:
        print(f"[FAST_OCR] Erreur: {e}")
        return ""


def clean_text_fast(text: str) -> str:
    """Nettoyage rapide et efficace du texte OCR"""
    if not text:
        return ""
    
    # Supprimer les caractères de contrôle
    text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)
    
    # Normaliser les espaces
    text = re.sub(r' +', ' ', text)
    text = re.sub(r'\n +', '\n', text)
    text = re.sub(r' +\n', '\n', text)
    
    # Supprimer les lignes vides multiples
    text = re.sub(r'\n\n+', '\n\n', text)
    
    # Corrections OCR courantes
    corrections = {
        r'\b0(?=[A-Z])': 'O',  # 0 -> O devant majuscule
        r'\bl(?=[0-9])': '1',   # l -> 1 devant chiffre  
        r'\bO(?=[0-9])': '0',   # O -> 0 devant chiffre
    }
    
    for pattern, replacement in corrections.items():
        text = re.sub(pattern, replacement, text)
    
    return text.strip()


def fast_ocr_file(input_path: str | Path) -> Tuple[str, Path | None]:
    """OCR rapide d'un fichier (PDF ou image)"""
    input_path = Path(input_path)
    print(f"[FAST_OCR] Traitement fichier: {input_path.name}")
    
    if input_path.suffix.lower() == ".pdf":
        # Extraire seulement la première page pour être plus rapide
        try:
            pages = convert_from_path(str(input_path), dpi=200, first_page=1, last_page=1)
            if not pages:
                return "", None
                
            page = pages[0]
            
            # Sauvegarder l'image temporaire
            tmpdir = Path(tempfile.gettempdir())
            tmp_img = tmpdir / f"fast_ocr_{os.getpid()}_0.png"
            page.save(tmp_img)
            
            # OCR avec Mistral si disponible, sinon OCR local rapide
            if mistral_available():
                print("[FAST_OCR] Utilisation Mistral AI")
                text = ocr_with_mistral(tmp_img)
            else:
                text = fast_ocr_image(page)
                
            return text, tmp_img
            
        except Exception as e:
            print(f"[FAST_OCR] Erreur PDF: {e}")
            return "", None
    else:
        # Image directe
        try:
            image = Image.open(input_path)
            
            if mistral_available():
                print("[FAST_OCR] Utilisation Mistral AI")
                # Convertir en PNG temporaire pour Mistral
                tmpdir = Path(tempfile.gettempdir())
                tmp_img = tmpdir / f"fast_ocr_{os.getpid()}.png"
                image.save(tmp_img)
                text = ocr_with_mistral(tmp_img)
                return text, tmp_img
            else:
                text = fast_ocr_image(image)
                return text, Path(input_path)
                
        except Exception as e:
            print(f"[FAST_OCR] Erreur image: {e}")
            return "", None
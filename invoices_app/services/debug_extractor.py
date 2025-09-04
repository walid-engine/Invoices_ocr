"""DÉBUGGEUR D'EXTRACTION - Voir exactement ce qui est extrait"""
from .precision_extractor import extract_precise_text
from pathlib import Path


def debug_extraction(pdf_path: str) -> None:
    """Debug complet de l'extraction"""
    print(f"\n=== DEBUG EXTRACTION ===")
    print(f"Fichier: {Path(pdf_path).name}")
    print("=" * 50)
    
    # Extraction du texte brut
    text = extract_precise_text(pdf_path)
    
    if not text:
        print("ERREUR: Aucun texte extrait!")
        return
    
    print(f"TEXTE EXTRAIT ({len(text)} caractères):")
    print("-" * 50)
    
    # Afficher le texte ligne par ligne avec numéros
    lines = text.split('\n')
    for i, line in enumerate(lines[:50], 1):  # Premières 50 lignes
        if line.strip():
            print(f"L{i:03d}: {line.strip()}")
    
    if len(lines) > 50:
        print(f"... et {len(lines) - 50} lignes supplémentaires")
    
    print("\n" + "=" * 50)
    print("FIN DEBUG EXTRACTION")
    print("=" * 50)


def save_debug_text(pdf_path: str) -> str:
    """Sauvegarder le texte extrait pour debug"""
    text = extract_precise_text(pdf_path)
    
    if text:
        debug_file = f"debug_extraction_{Path(pdf_path).stem}.txt"
        try:
            with open(debug_file, 'w', encoding='utf-8') as f:
                f.write(f"=== DEBUG EXTRACTION ===\n")
                f.write(f"Fichier: {Path(pdf_path).name}\n")
                f.write(f"Caractères: {len(text)}\n")
                f.write("=" * 50 + "\n\n")
                
                lines = text.split('\n')
                for i, line in enumerate(lines, 1):
                    if line.strip():
                        f.write(f"L{i:03d}: {line.strip()}\n")
            
            print(f"[DEBUG] Texte sauvé dans: {debug_file}")
            return debug_file
        except Exception as e:
            print(f"[DEBUG] Erreur sauvegarde: {e}")
    
    return ""
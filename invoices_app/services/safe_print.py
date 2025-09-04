"""Système d'impression sécurisé pour éviter les erreurs Unicode"""
import sys


def safe_print(message: str, encoding: str = 'utf-8') -> None:
    """Print sécurisé qui évite les erreurs Unicode"""
    try:
        print(message)
    except UnicodeEncodeError:
        # Fallback: remplacer caractères problématiques
        safe_message = message.encode('ascii', errors='replace').decode('ascii')
        print(safe_message)
    except Exception:
        # Fallback ultime: message générique
        print("[LOG MESSAGE - encoding issue]")


def setup_console_encoding():
    """Configure l'encoding de la console pour UTF-8"""
    try:
        if sys.platform.startswith('win'):
            import codecs
            sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer)
            sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer)
    except:
        pass  # Ignore si impossible


# Alias pour simplicité
sprint = safe_print
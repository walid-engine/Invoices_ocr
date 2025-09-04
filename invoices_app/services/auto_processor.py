from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable
from datetime import datetime

from django.core.management import call_command
from django.conf import settings

from ..models import Invoice


logger = logging.getLogger(__name__)


class AutoProcessor:
    """Système d'exécution automatique après traitement OCR"""
    
    def __init__(self):
        self.hooks: List[Callable] = []
        self.enabled = getattr(settings, 'AUTO_PROCESSOR_ENABLED', True)
        
    def add_hook(self, hook: Callable, priority: int = 50):
        """Ajoute un hook à exécuter automatiquement"""
        self.hooks.append((priority, hook))
        self.hooks.sort(key=lambda x: x[0])  # Trier par priorité
        
    def execute_hooks(self, invoice: Invoice, ocr_data: Dict[str, Any]):
        """Exécute tous les hooks enregistrés"""
        if not self.enabled:
            logger.info("[AUTO_PROCESSOR] Désactivé")
            return
            
        logger.info(f"[AUTO_PROCESSOR] Exécution de {len(self.hooks)} hooks pour facture {invoice.id}")
        
        for priority, hook in self.hooks:
            try:
                logger.info(f"[AUTO_PROCESSOR] Hook priorité {priority}: {hook.__name__}")
                hook(invoice, ocr_data)
            except Exception as e:
                logger.error(f"[AUTO_PROCESSOR] Erreur hook {hook.__name__}: {e}")
                
    def register_default_hooks(self):
        """Enregistre les hooks par défaut du système"""
        
        # Hook 1: Validation des données (haute priorité)
        def validate_data_hook(invoice: Invoice, ocr_data: Dict[str, Any]):
            """Valide les données extraites"""
            logger.info(f"[HOOK] Validation données facture {invoice.id}")
            
            issues = []
            if not invoice.invoice_number:
                issues.append("Numéro de facture manquant")
            if not invoice.vendor_name:
                issues.append("Nom fournisseur manquant")
            if not invoice.total_amount:
                issues.append("Montant total manquant")
                
            if issues:
                logger.warning(f"[HOOK] Validation - Issues détectées: {', '.join(issues)}")
            else:
                logger.info("[HOOK] Validation - Données complètes")
                
        # Hook 2: Vérification de cohérence (moyenne priorité)
        def coherence_check_hook(invoice: Invoice, ocr_data: Dict[str, Any]):
            """Vérifie la cohérence des montants"""
            logger.info(f"[HOOK] Vérification cohérence facture {invoice.id}")
            
            if invoice.subtotal_ht and invoice.tax_amount and invoice.total_amount:
                calculated_total = float(invoice.subtotal_ht) + float(invoice.tax_amount)
                actual_total = float(invoice.total_amount)
                
                if abs(calculated_total - actual_total) > 0.01:
                    logger.warning(f"[HOOK] Incohérence montants: HT({invoice.subtotal_ht}) + TVA({invoice.tax_amount}) != Total({invoice.total_amount})")
                else:
                    logger.info("[HOOK] Montants cohérents")
                    
        # Hook 3: Enrichissement automatique (basse priorité)
        def auto_enrichment_hook(invoice: Invoice, ocr_data: Dict[str, Any]):
            """Enrichit automatiquement les données"""
            logger.info(f"[HOOK] Enrichissement facture {invoice.id}")
            
            # Déduire la devise si manquante
            if not invoice.currency and invoice.total_amount:
                text = invoice.ocr_text.lower()
                if '€' in text or 'eur' in text:
                    invoice.currency = 'EUR'
                elif '$' in text or 'usd' in text:
                    invoice.currency = 'USD'
                elif 'dh' in text or 'mad' in text:
                    invoice.currency = 'MAD'
                else:
                    invoice.currency = 'EUR'  # Par défaut
                    
                logger.info(f"[HOOK] Devise déduite: {invoice.currency}")
                
            # Calculer la TVA si manquante
            if not invoice.tax_amount and invoice.subtotal_ht and invoice.total_amount:
                try:
                    calculated_tax = float(invoice.total_amount) - float(invoice.subtotal_ht)
                    if calculated_tax > 0:
                        invoice.tax_amount = calculated_tax
                        logger.info(f"[HOOK] TVA calculée: {invoice.tax_amount}")
                except (ValueError, TypeError):
                    pass
                    
            # Sauvegarder les modifications
            invoice.save()
            
        # Hook 4: Génération de rapports (basse priorité)
        def reporting_hook(invoice: Invoice, ocr_data: Dict[str, Any]):
            """Génère des statistiques et rapports"""
            logger.info(f"[HOOK] Génération rapport facture {invoice.id}")
            
            # Statistiques simples
            total_invoices = Invoice.objects.count()
            total_amount_sum = sum([float(inv.total_amount or 0) for inv in Invoice.objects.all()])
            
            logger.info(f"[HOOK] Stats - Total factures: {total_invoices}, Montant cumulé: {total_amount_sum:.2f}")
            
        # Hook 5: Nettoyage automatique (très basse priorité)
        def cleanup_hook(invoice: Invoice, ocr_data: Dict[str, Any]):
            """Nettoie les fichiers temporaires"""
            logger.info(f"[HOOK] Nettoyage facture {invoice.id}")
            
            # Nettoyer les fichiers temporaires OCR
            import tempfile
            import glob
            
            temp_dir = Path(tempfile.gettempdir())
            temp_files = glob.glob(str(temp_dir / f"invoice_*{invoice.id}*"))
            
            cleaned_count = 0
            for temp_file in temp_files:
                try:
                    Path(temp_file).unlink()
                    cleaned_count += 1
                except Exception:
                    pass
                    
            if cleaned_count > 0:
                logger.info(f"[HOOK] {cleaned_count} fichiers temporaires supprimés")
        
        # Enregistrer les hooks avec leurs priorités
        self.add_hook(validate_data_hook, priority=10)      # Haute priorité
        self.add_hook(coherence_check_hook, priority=30)    # Moyenne priorité  
        self.add_hook(auto_enrichment_hook, priority=50)    # Basse priorité
        self.add_hook(reporting_hook, priority=80)          # Très basse priorité
        self.add_hook(cleanup_hook, priority=90)            # Dernière priorité


# Instance globale
auto_processor = AutoProcessor()
auto_processor.register_default_hooks()


def execute_post_ocr_processing(invoice: Invoice, ocr_data: Optional[Dict[str, Any]] = None):
    """Point d'entrée principal pour l'exécution automatique post-OCR"""
    if ocr_data is None:
        ocr_data = {}
        
    logger.info(f"[AUTO_PROCESSOR] Démarrage traitement automatique pour facture {invoice.id}")
    
    try:
        auto_processor.execute_hooks(invoice, ocr_data)
        logger.info(f"[AUTO_PROCESSOR] Traitement terminé avec succès pour facture {invoice.id}")
    except Exception as e:
        logger.error(f"[AUTO_PROCESSOR] Erreur traitement facture {invoice.id}: {e}")


def add_custom_hook(hook: Callable, priority: int = 50):
    """Permet d'ajouter des hooks personnalisés depuis l'extérieur"""
    auto_processor.add_hook(hook, priority)
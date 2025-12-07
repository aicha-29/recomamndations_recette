"""
Service pour mettre à jour périodiquement les modèles TF-IDF
"""
import schedule
import time
import threading
from datetime import datetime
from .tfidf_service import MongoDBTFIDFService

class ModelUpdater:
    def __init__(self):
        self.tfidf_service = MongoDBTFIDFService()
        self.running = False
        
    def update_tfidf_model(self):
        """Met à jour le modèle TF-IDF avec les nouvelles recettes"""
        print(f"[{datetime.now()}] Mise à jour du modèle TF-IDF...")
        try:
            # Reconstruire le modèle
            self.tfidf_service._build_model()
            self.tfidf_service._save_model('tfidf_model.pkl')
            print(f"[{datetime.now()}] ✅ Modèle TF-IDF mis à jour")
        except Exception as e:
            print(f"[{datetime.now()}] ❌ Erreur lors de la mise à jour: {e}")
    
    def start(self):
        """Démarre le planificateur en arrière-plan"""
        self.running = True
        
        # Mettre à jour tous les jours à minuit
        schedule.every().day.at("00:00").do(self.update_tfidf_model)
        
        def run_scheduler():
            while self.running:
                schedule.run_pending()
                time.sleep(60)  # Vérifier toutes les minutes
        
        # Démarrer dans un thread séparé
        thread = threading.Thread(target=run_scheduler, daemon=True)
        thread.start()
        print("Planificateur de mise à jour TF-IDF démarré")
    
    def stop(self):
        """Arrête le planificateur"""
        self.running = False

# Instance globale
model_updater = ModelUpdater()
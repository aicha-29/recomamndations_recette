#!/usr/bin/env python3
"""
Script pour construire le modèle TF-IDF initial à partir de MongoDB
"""
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from backend.app.services.tfidf_service import MongoDBTFIDFService

def main():
    print("Construction du modèle TF-IDF...")
    service = MongoDBTFIDFService()
    print("✅ Modèle TF-IDF construit avec succès!")
    print(f"Nombre de recettes: {len(service.recipe_ids)}")
    print(f"Nombre de features: {service.tfidf_matrix.shape[1]}")

if __name__ == "__main__":
    main()
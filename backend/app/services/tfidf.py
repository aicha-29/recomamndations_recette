# mettre a jour de fichier lockup.json (en calculant tf-df des nouvelles recettes)

import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import pickle
import os

class TFIDFService:
    def __init__(self):
        self.vectorizer = None
        self.tfidf_matrix = None
        self.recipe_ids = []
        
    def load_data(self, csv_path: str):
        """Charge et prépare les données pour TF-IDF"""
        df = pd.read_csv(csv_path)
        
        # Créer une colonne de texte combiné pour chaque recette
        df['combined_text'] = df.apply(
            lambda row: f"{row.get('strCategory', '')} {row.get('strArea', '')} "
                       f"{' '.join(row.get('strTags', '').split(','))} "
                       f"{' '.join([row.get(f'strIngredient{i}', '') for i in range(1, 21) if pd.notna(row.get(f'strIngredient{i}', ''))])}",
            axis=1
        )
        
        self.recipe_ids = df['idMeal'].astype(str).tolist()
        
        # Vectorisation TF-IDF
        self.vectorizer = TfidfVectorizer(stop_words='english', max_features=5000)
        self.tfidf_matrix = self.vectorizer.fit_transform(df['combined_text'])
        
    def calculate_user_profile(self, liked_recipe_ids: List[str]) -> np.ndarray:
        """Calcule le profil vectoriel de l'utilisateur"""
        if not liked_recipe_ids:
            return None
        
        # Trouver les indices des recettes aimées
        liked_indices = []
        for recipe_id in liked_recipe_ids:
            try:
                idx = self.recipe_ids.index(recipe_id)
                liked_indices.append(idx)
            except ValueError:
                continue
        
        if not liked_indices:
            return None
        
        # Moyenne des vecteurs TF-IDF des recettes aimées
        user_vector = np.mean(self.tfidf_matrix[liked_indices].toarray(), axis=0)
        return user_vector
    
    def get_recommendations_from_profile(self, user_profile: np.ndarray, n_recommendations: int = 10) -> List[tuple]:
        """Trouve les recettes les plus similaires au profil utilisateur"""
        if user_profile is None:
            return []
        
        # Calculer la similarité cosinus
        similarities = cosine_similarity([user_profile], self.tfidf_matrix)[0]
        
        # Trier par similarité
        sorted_indices = np.argsort(similarities)[::-1]
        
        recommendations = []
        for idx in sorted_indices[:n_recommendations + 20]:  # Prendre plus pour filtrer ensuite
            recipe_id = self.recipe_ids[idx]
            recommendations.append((recipe_id, similarities[idx]))
        
        return recommendations
    
    def save_model(self, path: str):
        """Sauvegarde le modèle TF-IDF"""
        with open(path, 'wb') as f:
            pickle.dump({
                'vectorizer': self.vectorizer,
                'tfidf_matrix': self.tfidf_matrix,
                'recipe_ids': self.recipe_ids
            }, f)
    
    def load_model(self, path: str):
        """Charge un modèle TF-IDF sauvegardé"""
        with open(path, 'rb') as f:
            data = pickle.load(f)
            self.vectorizer = data['vectorizer']
            self.tfidf_matrix = data['tfidf_matrix']
            self.recipe_ids = data['recipe_ids']

tfidf_service = TFIDFService()
# backend/app/services/recommendations.py
import json
import os
from typing import List, Dict, Any
import numpy as np
from datetime import datetime, timedelta
from ..models.user import UserInDB
from ..models.recipe import RecipeBase
from pymongo import MongoClient
from bson import ObjectId
from .tfidf_service import tfidf_service

class RecommendationService:
    def __init__(self):
        # Connexion MongoDB
        self.client = MongoClient("mongodb+srv://aichasaaydi156_db_user:PYUiGCYZRmHLw9gq@recipycluster.xfanipy.mongodb.net/?retryWrites=true&w=majority")
        self.db = self.client.REcettesDB
        self.recipes_collection = self.db.recipes
        
        # Charger les recettes depuis MongoDB
        self.recipes = self._load_recipes()
    
    def debug_user_data(self, user_id: str):
        """Fonction de débogage pour voir les données utilisateur"""
        try:
            # Essayer d'abord avec ObjectId
            try:
                user_obj_id = ObjectId(user_id)
                user_doc = self.db.users.find_one({"_id": user_obj_id})
            except:
                # Sinon chercher par email
                user_doc = self.db.users.find_one({"email": user_id})
            
            if user_doc:
                print(f"\n🔍 Données utilisateur brutes pour {user_id}:")
                print(f"   liked_recipes: {user_doc.get('preferences', {}).get('liked_recipes', [])}")
                print(f"   time_spent: {user_doc.get('preferences', {}).get('time_spent', {})}")
                print(f"   profile_vector: {'présent' if user_doc.get('preferences', {}).get('profile_vector') else 'absent'}")
                if user_doc.get('preferences', {}).get('profile_vector'):
                    vec = user_doc['preferences']['profile_vector']
                    print(f"   taille du vecteur: {len(vec) if vec else 0}")
            else:
                print(f"⚠️ Utilisateur {user_id} non trouvé")
        except Exception as e:
            print(f"❌ Erreur lors du débogage: {e}")
    
    def _load_recipes(self) -> Dict[str, Dict[str, Any]]:
        """Charge toutes les recettes depuis MongoDB"""
        recipes_dict = {}
        try:
            for recipe in self.recipes_collection.find({}):
                # Utiliser l'ID string comme clé
                recipe_id = str(recipe.get('id') or str(recipe.get('_id', '')))
                if recipe_id:
                    recipes_dict[recipe_id] = recipe
            print(f"✅ {len(recipes_dict)} recettes chargées")
        except Exception as e:
            print(f"❌ Erreur lors du chargement des recettes: {e}")
        
        return recipes_dict
    
    def get_initial_recommendations(self, preferences: Dict[str, List[str]]) -> List[Dict[str, Any]]:
        """Recommandations pour la première connexion"""
        print(f"🎯 Génération de recommandations initiales")
        recommendations = []
        
        for recipe_id, recipe_data in self.recipes.items():
            score = 0
            reason_parts = []
            
            # Vérifier les catégories
            if preferences.get('categories') and recipe_data.get('category') in preferences['categories']:
                score += 3
                reason_parts.append(f"Catégorie: {recipe_data.get('category')}")
            
            # Vérifier les cuisines (areas)
            if preferences.get('areas') and recipe_data.get('area') in preferences['areas']:
                score += 2
                reason_parts.append(f"Cuisine: {recipe_data.get('area')}")
            
            # Vérifier les tags
            if preferences.get('tags'):
                recipe_tags = recipe_data.get('tags', [])
                common_tags = set(preferences['tags']) & set(recipe_tags)
                if common_tags:
                    score += len(common_tags) * 1.5
                    reason_parts.append(f"Tags: {', '.join(common_tags)}")
            
            if score > 0:
                recommendations.append({
                    'recipe': recipe_data,
                    'score': score,
                    'reason': '; '.join(reason_parts) if reason_parts else "Correspond à vos préférences"
                })
        
        # Trier par score décroissant
        recommendations.sort(key=lambda x: x['score'], reverse=True)
        
        print(f"✅ {len(recommendations)} recommandations initiales générées")
        return recommendations[:20]
    
    def update_user_profile(self, user: UserInDB) -> np.ndarray:
        """Met à jour le profil vectoriel de l'utilisateur"""
        print(f"🔄 Mise à jour du profil pour l'utilisateur {user.id} ({user.email})")
        
        try:
            # DEBUG: Afficher les données actuelles
            self.debug_user_data(user.id)
            
            # Calculer le nouveau profil
            user_profile = tfidf_service.calculate_user_profile(
                liked_recipe_ids=user.preferences.liked_recipes,
                time_spent=user.preferences.time_spent
            )
            
            if user_profile is not None:
                # Mettre à jour dans la base de données
                print(f"💾 Sauvegarde du profil dans la base de données...")
                tfidf_service.update_user_profile_in_db(user.id, user_profile)
                print(f"✅ Profil mis à jour avec succès (taille: {len(user_profile)})")
            else:
                print(f"⚠️ Impossible de calculer le profil (pas de recettes aimées?)")
            
            return user_profile
            
        except Exception as e:
            print(f"❌ Erreur lors de la mise à jour du profil: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_personalized_recommendations(self, user: UserInDB) -> List[Dict[str, Any]]:
        """Recommandations personnalisées basées sur TF-IDF"""
        print(f"🎯 Génération de recommandations personnalisées pour {user.id}")
        
        try:
            # Vérifier si l'utilisateur a des recettes aimées
            if not user.preferences.liked_recipes:
                print("⚠️ Pas de recettes aimées, retour aux recommandations initiales")
                return self.get_initial_recommendations({
                    'categories': user.preferences.categories,
                    'areas': user.preferences.areas,
                    'tags': user.preferences.tags
                })
            
            # Récupérer ou calculer le profil
            user_profile = None
            
            if user.preferences.profile_vector:
                # Utiliser le profil existant
                user_profile = np.array(user.preferences.profile_vector)
                print(f"📊 Utilisation du profil existant (taille: {len(user_profile)})")
                
                # Vérifier s'il faut mettre à jour (tous les jours)
                last_update = user.preferences.vector_last_updated
                if last_update:
                    time_since_update = datetime.utcnow() - last_update
                    if time_since_update > timedelta(hours=24):
                        print("🔄 Profil ancien, mise à jour...")
                        user_profile = self.update_user_profile(user)
                else:
                    print("🔄 Pas de date de mise à jour, recalcul...")
                    user_profile = self.update_user_profile(user)
            else:
                # Pas de profil, en créer un
                print("🔄 Pas de profil existant, création...")
                user_profile = self.update_user_profile(user)
            
            if user_profile is None:
                print("⚠️ Profil non disponible, fallback aux recommandations initiales")
                return self.get_initial_recommendations({
                    'categories': user.preferences.categories,
                    'areas': user.preferences.areas,
                    'tags': user.preferences.tags
                })
            
            # Récupérer les recettes similaires
            exclude_ids = user.preferences.liked_recipes + list(user.preferences.time_spent.keys())
            similar_recipes = tfidf_service.get_similar_recipes(
                user_profile=user_profile,
                exclude_recipe_ids=exclude_ids,
                limit=50
            )
            
            # Formater les résultats
            recommendations = []
            for recipe_id, similarity in similar_recipes:
                if recipe_id in self.recipes:
                    # Convertir la similarité en score (0-10)
                    score = similarity * 10
                    
                    # Récupérer les détails de la recette
                    recipe_data = self.recipes[recipe_id]
                    
                    # Formater la recette pour la réponse
                    recipe_details = self._format_recipe_for_response(recipe_data)
                    
                    recommendations.append({
                        'recipe': recipe_details,
                        'score': score,
                        'reason': f"Similaire à vos recettes aimées (score: {similarity:.3f})"
                    })
            
            # Si pas assez de recommandations, ajouter des recettes populaires
            if len(recommendations) < 10:
                print(f"⚠️ Seulement {len(recommendations)} recommandations, ajout de recettes populaires")
                remaining = 10 - len(recommendations)
                added = 0
                
                for recipe_id, recipe_data in self.recipes.items():
                    if recipe_id not in exclude_ids and recipe_id not in [r['recipe']['id'] for r in recommendations]:
                        recipe_details = self._format_recipe_for_response(recipe_data)
                        recommendations.append({
                            'recipe': recipe_details,
                            'score': 1.0,
                            'reason': "Recette populaire dans notre collection"
                        })
                        added += 1
                        if added >= remaining:
                            break
            
            # Limiter à 20 recommandations
            recommendations = recommendations[:20]
            print(f"✅ {len(recommendations)} recommandations générées")
            
            return recommendations
            
        except Exception as e:
            print(f"❌ Erreur lors de la génération des recommandations: {e}")
            import traceback
            traceback.print_exc()
            return self.get_initial_recommendations({
                'categories': user.preferences.categories,
                'areas': user.preferences.areas,
                'tags': user.preferences.tags
            })
    
    def _format_recipe_for_response(self, recipe_data: Dict[str, Any]) -> Dict[str, Any]:
        """Formate une recette pour la réponse API"""
        # Déterminer l'ID
        recipe_id = str(recipe_data.get('id') or str(recipe_data.get('_id', '')))
        
        # Extraire les tags
        tags_list = recipe_data.get('tags', [])
        tags = []
        if tags_list and isinstance(tags_list, list):
            tags = [str(tag).strip() for tag in tags_list if tag and str(tag).strip()]
        
        # Extraire les ingrédients
        ingredients = []
        ingredients_list = recipe_data.get('ingredients', [])
        measures_list = recipe_data.get('measures', [])
        
        if ingredients_list and isinstance(ingredients_list, list):
            for i in range(min(len(ingredients_list), len(measures_list or []))):
                ingredient = ingredients_list[i]
                measure = measures_list[i] if measures_list and i < len(measures_list) else ""
                if ingredient and str(ingredient).strip():
                    ingredients.append(f"{measure} {ingredient}".strip())
        
        # Formater les instructions
        instructions = recipe_data.get('instructions', '')
        if instructions:
            instructions = instructions.replace('\r\n', '\n').strip()
        
        return {
            'id': recipe_id,
            'name': recipe_data.get('name', 'Recette sans nom'),
            'category': recipe_data.get('category', ''),
            'area': recipe_data.get('area', ''),
            'tags': tags,
            'ingredients': ingredients,
            'instructions': instructions,
            'thumbnail': recipe_data.get('thumb', '')
        }

    # Alias pour compatibilité avec l'ancien code
    get_recommendations = get_personalized_recommendations

recommendation_service = RecommendationService()
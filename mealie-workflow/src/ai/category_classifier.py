"""AI Recipe Category Classifier using AI Provider abstraction.

This module provides intelligent recipe categorization using the configured
AI provider (Cascade, OpenAI, Anthropic, Mistral) to classify recipes into
Mealie categories and assign seasonality tags.
"""

import json
import logging
from typing import Dict, Any, List, Optional

from .factory import create_ai_provider
from .base import AIProvider

logger = logging.getLogger(__name__)


class CategoryClassifier:
    """Recipe category classifier using AI Provider abstraction.
    
    This class provides intelligent recipe categorization using the configured
    AI provider to classify recipes into Mealie categories (Entrée, Plat Principal,
    Dessert, Soupe, Salade, Accompagnement) and assign seasonality tags
    (hiver, printemps, été, automne).
    """
    
    # Valid Mealie categories
    VALID_CATEGORIES = [
        "Entrée",
        "Plat Principal",
        "Dessert",
        "Soupe",
        "Salade",
        "Accompagnement"
    ]
    
    # Valid seasonality tags
    VALID_SEASONS = ["hiver", "printemps", "été", "automne"]
    
    def __init__(self):
        """Initialize the Category Classifier with the configured provider."""
        try:
            self.ai_provider = create_ai_provider()
            logger.info(f"CategoryClassifier initialized with {self.ai_provider.__class__.__name__}")
        except Exception as e:
            logger.warning(f"Failed to initialize AI provider: {e}. Using mock provider.")
            from .providers.mock_provider import MockProvider
            self.ai_provider = MockProvider()
    
    def classify_recipe(self, recipe_data: Dict[str, Any]) -> Dict[str, Any]:
        """Classify a recipe into category and seasonality using AI.
        
        Args:
            recipe_data: Recipe data with at least 'name', optional 'description' and 'recipeIngredient'
            
        Returns:
            Dictionary with:
                - category: Mealie category name
                - seasonality: Season tag (hiver, printemps, été, automne)
                - confidence: Confidence score 0.0-1.0
                - reasoning: Brief explanation of the classification
        """
        name = recipe_data.get("name", "")
        description = recipe_data.get("description", "")
        ingredients = recipe_data.get("recipeIngredient", [])
        
        # Extract ingredient names for context
        ingredient_names = []
        if isinstance(ingredients, list):
            for ing in ingredients:
                if isinstance(ing, dict):
                    ingredient_names.append(ing.get("food", ing.get("display", "")))
                elif isinstance(ing, str):
                    ingredient_names.append(ing)
        
        ingredients_text = ", ".join(ingredient_names[:10])  # Limit to first 10 for context
        
        prompt = f"""Tu es un expert culinaire français. Classe cette recette dans l'une des catégories suivantes :
- Entrée (petit plat léger avant le plat principal, soupe, salade composée)
- Plat Principal (plat principal copieux : pâtes, riz, viande, poisson, raviolis, lasagnes, etc.)
- Dessert (gâteau, crêpes, fruits sucrés, glaces)
- Soupe (potages, veloutés)
- Salade (salade verte, salade composée légère)
- Accompagnement (garniture pour accompagner un plat principal)

Et attribue une saisonnalité : hiver, printemps, été, automne.

Recette : {name}
Description : {description}
Ingrédients : {ingredients_text}

Retourne UNIQUEMENT un objet JSON valide (sans markdown, sans explications) :
{{
  "category": "nom_catégorie_exact",
  "seasonality": "saison_exacte",
  "confidence": 0.0-1.0,
  "reasoning": "courte_explication_une_phrase"
}}

Les valeurs de category doivent être exactement l'une de : {', '.join(self.VALID_CATEGORIES)}
Les valeurs de seasonality doivent être exactement l'une de : {', '.join(self.VALID_SEASONS)}"""
        
        try:
            response = self.ai_provider.complete(prompt, temperature=0.3)
            
            # Parse JSON response
            try:
                result = json.loads(response.strip())
                
                # Validate category
                category = result.get("category", "")
                if category not in self.VALID_CATEGORIES:
                    logger.warning(f"Invalid category '{category}', defaulting to 'Plat Principal'")
                    category = "Plat Principal"
                
                # Validate seasonality
                seasonality = result.get("seasonality", "")
                if seasonality not in self.VALID_SEASONS:
                    logger.warning(f"Invalid seasonality '{seasonality}', defaulting to empty")
                    seasonality = ""
                
                return {
                    "category": category,
                    "seasonality": seasonality,
                    "confidence": float(result.get("confidence", 0.5)),
                    "reasoning": result.get("reasoning", "")
                }
                
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse AI response as JSON: {e}")
                return self._fallback_classification(recipe_data)
                
        except Exception as e:
            logger.warning(f"AI classification failed: {e}")
            return self._fallback_classification(recipe_data)
    
    def classify_batch(self, recipes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Classify a batch of recipes.
        
        Args:
            recipes: List of recipe data dictionaries
            
        Returns:
            List of classification results in the same order
        """
        results = []
        for recipe in recipes:
            result = self.classify_recipe(recipe)
            results.append(result)
        return results
    
    def _fallback_classification(self, recipe_data: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback classification using heuristics when AI fails.
        
        Args:
            recipe_data: Recipe data
            
        Returns:
            Default classification result
        """
        name = recipe_data.get("name", "").lower()
        description = recipe_data.get("description", "").lower()
        ingredients = recipe_data.get("recipeIngredient", [])
        
        # Extract ingredient names
        ingredient_names = []
        if isinstance(ingredients, list):
            for ing in ingredients:
                if isinstance(ing, dict):
                    ingredient_names.append(ing.get("food", "").lower())
                elif isinstance(ing, str):
                    ingredient_names.append(ing.lower())
        
        text = f"{name} {description} {' '.join(ingredient_names)}"
        
        # Simple heuristic rules
        category = "Plat Principal"  # Default
        seasonality = ""
        
        # Category heuristics
        if any(word in text for word in ["soupe", "velouté", "potage", "bouillon"]):
            category = "Soupe"
        elif any(word in text for word in ["salade", "crudités"]):
            category = "Salade"
        elif any(word in text for word in ["gâteau", "crêpe", "tarte", "dessert", "glace", "mousse"]):
            category = "Dessert"
        elif any(word in text for word in ["entrée", "apéritif", "tapas", "bruschetta"]):
            category = "Entrée"
        elif any(word in text for word in ["accompagnement", "purée", "riz", "pâtes", "légumes"]):
            # Check if it's a main ingredient dish or side
            if any(word in name for word in ["purée", "accompagnement"]):
                category = "Accompagnement"
        
        # Seasonality heuristics (simple)
        if any(word in text for word in ["citrouille", "potiron", "chou", "racine"]):
            seasonality = "automne"
        elif any(word in text for word in ["tomate", "courgette", "aubergine"]):
            seasonality = "été"
        elif any(word in text for word in ["asperge", "fraise", "radis"]):
            seasonality = "printemps"
        elif any(word in text for word in ["chou-fleur", "potimarron", "endive"]):
            seasonality = "hiver"
        
        return {
            "category": category,
            "seasonality": seasonality,
            "confidence": 0.3,  # Low confidence for fallback
            "reasoning": "Classification par heuristiques (IA non disponible)"
        }

#!/usr/bin/env python3
"""
Test AI classification using MCP Mealie directly
This script fetches recipes from Mealie via MCP and tests classification
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Set MISTRAL_API_KEY from Coolify service
os.environ["MISTRAL_API_KEY"] = "awjiGCLXRp6VFeJY70Qv2v0zN7FOuVE4"
os.environ["AI_PROVIDER"] = "mistral"
os.environ["MISTRAL_MODEL"] = "mistral-small-latest"

from ai.category_classifier import CategoryClassifier

def test_with_mcp_recipes():
    """Test classification using MCP Mealie to fetch recipes"""
    
    # Initialize classifier
    classifier = CategoryClassifier()
    
    # Try to use MCP Mealie to get recipes
    try:
        # Import MCP Mealie functions (they should be available)
        from mcp_wrapper import mcp5_get_recipes
        
        print("🔍 Récupération des recettes via MCP Mealie...")
        result = mcp5_get_recipes(per_page=5)
        
        if result and result.get("items"):
            recipes = result["items"]
            print(f"✅ Récupéré {len(recipes)} recettes")
            
            # Test classification on first recipe
            for i, recipe in enumerate(recipes[:3]):
                print(f"\n{'='*60}")
                print(f"📝 Recette {i+1}: {recipe.get('name')}")
                print(f"   Slug: {recipe.get('slug')}")
                print(f"   Catégorie actuelle: {recipe.get('recipeCategory')}")
                
                # Prepare recipe data for classification
                recipe_data = {
                    "name": recipe.get("name", ""),
                    "description": recipe.get("description", ""),
                    "recipeIngredient": recipe.get("recipeIngredient", [])
                }
                
                # Classify
                print("   🤖 Classification IA en cours...")
                classification = classifier.classify_recipe(recipe_data)
                
                print(f"   📊 Résultat:")
                print(f"      Catégorie: {classification.get('category')}")
                print(f"      Saison: {classification.get('seasonality')}")
                print(f"      Confiance: {classification.get('confidence')}")
                print(f"      Reasoning: {classification.get('reasoning')}")
                
        else:
            print("⚠️ Aucune recette trouvée via MCP")
            # Fallback to test data
            test_fallback_recipes(classifier)
            
    except NameError:
        print("⚠️ MCP Mealie non disponible, utilisation des données de test")
        test_fallback_recipes(classifier)
    except Exception as e:
        print(f"❌ Erreur: {e}")
        test_fallback_recipes(classifier)

def test_fallback_recipes(classifier):
    """Test with fallback data when MCP is not available"""
    
    test_recipes = [
        {
            "name": "Raviolis maison viande/chèvre",
            "description": "Raviolis frais faits maison avec farce viande et chèvre",
            "recipeIngredient": [
                {"food": "farine", "quantity": 200, "unit": "g"},
                {"food": "viande hachée", "quantity": 300, "unit": "g"},
                {"food": "chèvre", "quantity": 100, "unit": "g"}
            ]
        },
        {
            "name": "Poulet rôti aux herbes",
            "description": "Poulet rôti avec herbes de provence",
            "recipeIngredient": [
                {"food": "poulet", "quantity": 1, "unit": "pièce"},
                {"food": "herbes de provence", "quantity": 2, "unit": "càs"}
            ]
        }
    ]
    
    for i, recipe in enumerate(test_recipes):
        print(f"\n{'='*60}")
        print(f"📝 Test {i+1}: {recipe['name']}")
        print(f"   Description: {recipe['description']}")
        
        classification = classifier.classify_recipe(recipe)
        
        print(f"   📊 Résultat:")
        print(f"      Catégorie: {classification.get('category')}")
        print(f"      Saison: {classification.get('seasonality')}")
        print(f"      Confiance: {classification.get('confidence')}")
        print(f"      Reasoning: {classification.get('reasoning')}")

if __name__ == "__main__":
    test_with_mcp_recipes()

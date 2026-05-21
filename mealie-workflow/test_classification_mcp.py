#!/usr/bin/env python3
"""
Test script for AI classification using MCP Mealie
Uses MCP Mealie to fetch recipes and test classification
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Set MISTRAL_API_KEY from Coolify service
# This will allow the classifier to use Mistral
os.environ["MISTRAL_API_KEY"] = "awjiGCLXRp6VFeJY70Qv2v0zN7FOuVE4"
os.environ["AI_PROVIDER"] = "mistral"
os.environ["MISTRAL_MODEL"] = "mistral-small-latest"

from ai.category_classifier import CategoryClassifier

def test_classification():
    """Test classification on a sample recipe"""
    classifier = CategoryClassifier()
    
    # Test recipe
    test_recipe = {
        "name": "Raviolis maison viande/chèvre",
        "description": "Raviolis frais faits maison avec farce viande et chèvre",
        "recipeIngredient": [
            {"food": "farine", "quantity": 200, "unit": "g"},
            {"food": "viande hachée", "quantity": 300, "unit": "g"},
            {"food": "chèvre", "quantity": 100, "unit": "g"}
        ]
    }
    
    print("🤖 Test classification avec Mistral...")
    print(f"Recette: {test_recipe['name']}")
    print(f"Description: {test_recipe['description']}")
    
    result = classifier.classify_recipe(test_recipe)
    
    print(f"\n📊 Résultat:")
    print(f"  Catégorie: {result.get('category')}")
    print(f"  Saison: {result.get('seasonality')}")
    print(f"  Confiance: {result.get('confidence')}")
    print(f"  Reasoning: {result.get('reasoning')}")
    
    return result

if __name__ == "__main__":
    test_classification()

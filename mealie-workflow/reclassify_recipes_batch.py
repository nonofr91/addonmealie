#!/usr/bin/env python3
"""
Batch Recipe Reclassification Script

This script reclassifies existing recipes in Mealie using AI category classification.
It supports dry-run mode to preview changes before applying them.

Usage:
    # Dry-run to see proposed changes
    python reclassify_recipes_batch.py --dry-run --output report.json

    # Apply changes after validation
    python reclassify_recipes_batch.py --apply --input report.json

    # Apply all changes without dry-run (use with caution)
    python reclassify_recipes_batch.py --apply-all
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Any

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

try:
    from ai.category_classifier import CategoryClassifier
except ImportError:
    print("❌ Impossible d'importer CategoryClassifier")
    sys.exit(1)


class RecipeReclassifier:
    """Batch recipe reclassifier using AI."""
    
    def __init__(self):
        """Initialize the reclassifier."""
        self.classifier = CategoryClassifier()
        self.categories = self.classifier.VALID_CATEGORIES
        self.seasons = self.classifier.VALID_SEASONS
    
    def get_all_recipes(self) -> List[Dict]:
        """Retrieve all recipes from Mealie via MCP.
        
        Returns:
            List of recipe dictionaries
        """
        try:
            # Use MCP to get all recipes
            all_recipes = []
            page = 1
            per_page = 100
            
            while True:
                result = mcp5_get_recipes(page=page, per_page=per_page)
                items = result.get("items", [])
                
                if not items:
                    break
                
                all_recipes.extend(items)
                
                # Check if there are more pages
                total = result.get("total", 0)
                if len(all_recipes) >= total:
                    break
                
                page += 1
            
            print(f"✅ Récupéré {len(all_recipes)} recettes depuis Mealie")
            return all_recipes
            
        except NameError as e:
            print(f"⚠️ MCP non disponible: {e}")
            print("📝 Utilisation du mode test avec données fictives")
            # Return test data for local testing
            return [
                {
                    "slug": "raviolis-maison",
                    "name": "Raviolis maison viande/chèvre",
                    "description": "Raviolis frais faits maison",
                    "recipeCategory": [{"name": "Entrée"}],
                    "tags": [],
                    "recipeIngredient": []
                },
                {
                    "slug": "poulet-roast",
                    "name": "Poulet rôti aux herbes",
                    "description": "Poulet rôti avec herbes de provence",
                    "recipeCategory": [],
                    "tags": [],
                    "recipeIngredient": []
                }
            ]
        except Exception as e:
            print(f"❌ Erreur récupération recettes: {e}")
            return []
    
    def should_reclassify(self, recipe: Dict) -> bool:
        """Determine if a recipe should be reclassified.
        
        Since we cannot distinguish original vs AI-generated categories for existing recipes,
        we reclassify all recipes to ensure consistency.
        
        Args:
            recipe: Recipe dictionary
            
        Returns:
            True if recipe should be reclassified
        """
        # For existing recipes, we reclassify all since we can't distinguish origin
        return True
    
    def reclassify_recipe(self, recipe: Dict) -> Dict:
        """Reclassify a single recipe using AI.
        
        Args:
            recipe: Recipe dictionary
            
        Returns:
            Dictionary with reclassification result
        """
        slug = recipe.get("slug", "")
        name = recipe.get("name", "")
        current_category = recipe.get("recipeCategory", [])
        current_tags = recipe.get("tags", [])
        
        # Prepare recipe data for classification
        recipe_data = {
            "name": name,
            "description": recipe.get("description", ""),
            "recipeIngredient": recipe.get("recipeIngredient", [])
        }
        
        # Classify with AI
        classification = self.classifier.classify_recipe(recipe_data)
        
        proposed_category = classification.get("category", "")
        proposed_seasonality = classification.get("seasonality", "")
        confidence = classification.get("confidence", 0.0)
        reasoning = classification.get("reasoning", "")
        
        # Check if category would change
        category_changed = False
        if proposed_category and current_category:
            current_cat_name = current_category[0].get("name", "") if isinstance(current_category[0], dict) else current_category[0]
            category_changed = current_cat_name != proposed_category
        elif proposed_category and not current_category:
            category_changed = True
        
        # Check if seasonality would be added
        seasonality_added = proposed_seasonality and proposed_seasonality not in current_tags
        
        return {
            "slug": slug,
            "name": name,
            "current_category": current_category,
            "proposed_category": proposed_category,
            "current_tags": current_tags,
            "proposed_seasonality": proposed_seasonality,
            "category_changed": category_changed,
            "seasonality_added": seasonality_added,
            "confidence": confidence,
            "reasoning": reasoning,
            "should_apply": category_changed or seasonality_added
        }
    
    def generate_report(self, recipes: List[Dict]) -> Dict:
        """Generate a reclassification report.
        
        Args:
            recipes: List of recipe dictionaries
            
        Returns:
            Report dictionary
        """
        results = []
        changes_count = 0
        
        for recipe in recipes:
            if self.should_reclassify(recipe):
                result = self.reclassify_recipe(recipe)
                if result["should_apply"]:
                    results.append(result)
                    changes_count += 1
        
        report = {
            "total_recipes": len(recipes),
            "changes_proposed": changes_count,
            "changes": results
        }
        
        return report
    
    def apply_changes(self, report: Dict) -> Dict:
        """Apply reclassification changes from a report.
        
        Args:
            report: Report dictionary with proposed changes
            
        Returns:
            Dictionary with application results
        """
        try:
            results = {
                "total": len(report["changes"]),
                "successful": 0,
                "failed": 0,
                "errors": []
            }
            
            for change in report["changes"]:
                slug = change["slug"]
                
                try:
                    # Get current recipe details
                    recipe = mcp5_get_recipe_detailed(slug)
                    
                    # Update category if changed
                    if change["category_changed"]:
                        # Get category ID from name
                        categories = mcp5_get_categories()
                        category_id = None
                        for cat in categories["items"]:
                            if cat["name"] == change["proposed_category"]:
                                category_id = cat["id"]
                                break
                        
                        if category_id:
                            # Update recipe with new category using patch
                            mcp5_patch_recipe(
                                slug=slug,
                                recipeCategory=[{"id": category_id, "name": change["proposed_category"]}]
                            )
                            print(f"   ✅ {slug}: catégorie mise à jour → {change['proposed_category']}")
                            results["successful"] += 1
                        else:
                            print(f"   ⚠️ {slug}: catégorie '{change['proposed_category']}' non trouvée")
                            results["failed"] += 1
                            results["errors"].append(f"{slug}: catégorie non trouvée")
                    
                    # Add seasonality tag if proposed
                    if change["seasonality_added"] and change["proposed_seasonality"]:
                        tags = mcp5_get_tags()
                        tag_id = None
                        for tag in tags["items"]:
                            if tag["name"] == change["proposed_seasonality"]:
                                tag_id = tag["id"]
                                break
                        
                        if tag_id:
                            # Add tag to recipe
                            current_tags = recipe.get("tags", [])
                            current_tag_ids = [t.get("id") for t in current_tags if isinstance(t, dict)]
                            
                            if tag_id not in current_tag_ids:
                                new_tags = current_tags + [{"id": tag_id, "name": change["proposed_seasonality"]}]
                                mcp5_patch_recipe(slug=slug, tags=new_tags)
                                print(f"   ✅ {slug}: tag ajouté → {change['proposed_seasonality']}")
                
                except Exception as e:
                    print(f"   ❌ {slug}: {e}")
                    results["failed"] += 1
                    results["errors"].append(f"{slug}: {str(e)}")
            
            return results
            
        except Exception as e:
            print(f"❌ Erreur application des changements: {e}")
            return {"error": str(e)}


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Batch recipe reclassification with AI")
    parser.add_argument("--dry-run", action="store_true", help="Generate report without applying changes")
    parser.add_argument("--apply", action="store_true", help="Apply changes from report file")
    parser.add_argument("--apply-all", action="store_true", help="Apply all changes without dry-run")
    parser.add_argument("--input", type=str, help="Input report file for --apply")
    parser.add_argument("--output", type=str, help="Output report file for --dry-run")
    
    args = parser.parse_args()
    
    reclassifier = RecipeReclassifier()
    
    if args.dry_run:
        print("🔍 Mode DRY-RUN: génération du rapport...")
        
        # Get all recipes
        recipes = reclassifier.get_all_recipes()
        
        if not recipes:
            print("❌ Aucune recette trouvée")
            sys.exit(1)
        
        # Generate report
        print("🤖 Classification IA en cours...")
        report = reclassifier.generate_report(recipes)
        
        # Save report
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            print(f"📄 Rapport sauvegardé: {args.output}")
        
        # Print summary
        print(f"\n📊 Résumé:")
        print(f"   Total recettes: {report['total_recipes']}")
        print(f"   Changements proposés: {report['changes_proposed']}")
        
        if report['changes_proposed'] > 0:
            print(f"\n📋 Exemples de changements:")
            for change in report['changes'][:5]:
                print(f"   - {change['name']}")
                if change['category_changed']:
                    print(f"     Catégorie: {change['current_category']} → {change['proposed_category']}")
                if change['seasonality_added']:
                    print(f"     Tag: +{change['proposed_seasonality']}")
    
    elif args.apply:
        if not args.input:
            print("❌ --input requis pour --apply")
            sys.exit(1)
        
        print(f"📝 Application des changements depuis: {args.input}")
        
        # Load report
        with open(args.input, 'r', encoding='utf-8') as f:
            report = json.load(f)
        
        # Apply changes
        results = reclassifier.apply_changes(report)
        
        print(f"\n📊 Résultats:")
        print(f"   Total: {results.get('total', 0)}")
        print(f"   Réussis: {results.get('successful', 0)}")
        print(f"   Échoués: {results.get('failed', 0)}")
        
        if results.get('errors'):
            print(f"\n❌ Erreurs:")
            for error in results['errors'][:10]:
                print(f"   - {error}")
    
    elif args.apply_all:
        print("⚠️ Mode APPLY-ALL: application sans dry-run")
        print("⚠️ Cette action modifiera toutes les recettes")
        
        # Get all recipes
        recipes = reclassifier.get_all_recipes()
        
        if not recipes:
            print("❌ Aucune recette trouvée")
            sys.exit(1)
        
        # Generate and apply in one go
        print("🤖 Classification IA en cours...")
        report = reclassifier.generate_report(recipes)
        
        print(f"📊 {report['changes_proposed']} changements proposés")
        
        # Apply immediately
        results = reclassifier.apply_changes(report)
        
        print(f"\n📊 Résultats:")
        print(f"   Total: {results.get('total', 0)}")
        print(f"   Réussis: {results.get('successful', 0)}")
        print(f"   Échoués: {results.get('failed', 0)}")
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()

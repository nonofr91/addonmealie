# Menu Portion Optimization Feature

## Objectif

Intégrer la gestion des portions des recettes dans la génération de menu pour éviter le gaspillage alimentaire en planifiant la répartition des recettes sur plusieurs jours lorsque les portions excèdent la taille du foyer.

## Problème actuel

Le système mealie-menu-orchestrator ne prend pas en compte le nombre de portions (`recipeYield`) des recettes lors de la génération de menu :

- La quantité est calculée uniquement en fonction de la taille du foyer (`household_size`)
- Une recette de 9 portions pour un foyer de 3 personnes génère 6 portions gaspillées
- Aucune logique de répartition sur plusieurs jours pour consommer toutes les portions

## Solution proposée

### 1. Récupération des portions

**Modifications dans `orchestrator.py` :**

- Récupérer `recipeYield` depuis les métadonnées des recettes Mealie
- Stocker `recipeYield` dans `recipe_metadata` pour chaque recette
- Fallback à 1 si `recipeYield` n'est pas disponible

```python
recipe_metadata[slug] = {
    "tags": [...],
    "categories": [...],
    "rating": r.get("rating", 0),
    "totalTime": r.get("totalTime"),
    "prepTime": r.get("prepTime"),
    "cookTime": r.get("cookTime"),
    "recipeYield": r.get("recipeYield", 1),  # Nouveau champ
}
```

### 2. Calcul du ratio portions/foyer

Ajouter une fonction utilitaire pour calculer combien de repas cette recette peut fournir :

```python
def calculate_meal_count(recipe_yield: int, household_size: int) -> int:
    """Calcule combien de repas cette recette peut fournir."""
    if household_size <= 0:
        return 1
    return max(1, recipe_yield // household_size)
```

Exemples :
- recipeYield=9, household_size=3 → 3 repas
- recipeYield=4, household_size=3 → 1 repas (1 portion en plus)
- recipeYield=2, household_size=3 → 1 repas (insuffisant, warning)

### 3. Scoring "Waste Avoidance"

**Modifications dans `combined_scorer.py` :**

Ajouter un nouveau critère de scoring pour pénaliser le gaspillage :

```python
# Waste score (avoid portion waste)
waste_score = self._calculate_waste_score(
    recipe_yield, household_size
)
scores["waste"] = waste_score
available_criteria.append("waste")
```

Logique du scoring :
- recipeYield == household_size → score 1.0 (parfait)
- recipeYield % household_size == 0 → score 0.9 (multiple exact)
- recipeYield % household_size != 0 → score 0.7 (reste à gérer)
- recipeYield < household_size → score 0.5 (insuffisant, nécessite ajustement quantité)

### 4. Planification multi-jours

**Modifications dans `orchestrator.py` :**

Ajouter une logique de "recipe spreading" dans `_generate_meal` :

```python
# Calculate meal count for this recipe
meal_count = calculate_meal_count(
    recipe_yield=recipe_meta.get("recipeYield", 1),
    household_size=household_size
)

# If meal_count > 1, schedule same recipe on consecutive days
if meal_count > 1:
    for i in range(meal_count):
        future_date = self._add_days(current_date, i)
        # Create entry for future_date
        # Update session_history to avoid redundancy
```

**Contraintes :**
- Ne pas étendre sur plus de 3 jours consécutifs (pour éviter la monotonie)
- Respecter les filtres de saisonnalité et allergènes pour chaque jour
- Permettre à l'utilisateur de désactiver cette feature via configuration

### 5. Configuration

Ajouter des variables d'environnement/config :

```python
# Dans config.py
ENABLE_PORTION_OPTIMIZATION: bool = True
MAX_PORTION_SPREAD_DAYS: int = 3  # Max jours consécutifs pour même recette
PORTION_WASTE_WEIGHT: float = 0.2  # Poids du critère waste dans scoring
```

### 6. UI et feedback

**Modifications dans `ui.py` :**

- Afficher le ratio portions/foyer pour chaque recette dans le menu
- Indiquer visuellement les recettes étalées sur plusieurs jours
- Permettre à l'utilisateur d'ajuster manuellement la répartition

## Implémentation

### Phase 1 : Collecte de données (Low risk)
- Récupérer `recipeYield` dans `recipe_metadata`
- Ajouter logging pour analyser la distribution des portions actuelles
- Aucun changement de comportement

### Phase 2 : Scoring (Medium risk)
- Ajouter le critère "waste" dans `CombinedScorer`
- Ajuster les poids des critères existants
- Tester l'impact sur la sélection des recettes

### Phase 3 : Planification (High risk)
- Implémenter la logique de spreading multi-jours
- Ajouter les contraintes de max jours consécutifs
- Tests exhaustifs sur différents scénarios

### Phase 4 : UI et configuration
- Ajouter les options de configuration
- Mettre à jour l'UI pour afficher les informations de portions
- Permettre la désactivation de la feature

## Tests

### Scénarios de test

1. **Recette parfaite** : recipeYield=4, household_size=4 → 1 repas, score waste=1.0
2. **Recette multiple** : recipeYield=9, household_size=3 → 3 repas consécutifs
3. **Recette avec reste** : recipeYield=5, household_size=3 → 1 repas (2 portions restantes)
4. **Recette insuffisante** : recipeYield=2, household_size=3 → 1 repas (warning)
5. **Recette sans recipeYield** : Fallback à household_size

### Tests d'intégration

- Générer un menu sur 7 jours avec différentes tailles de foyer
- Vérifier que le gaspillage total est minimisé
- Vérifier que la variété est respectée malgré le spreading
- Tester avec la feature désactivée pour régression

## Risques et mitigations

### Risque : Monotonie des repas
- **Mitigation** : Limiter à 3 jours consécutifs max
- **Mitigation** : Pénalité de variété renforcée pour recettes répétées

### Risque : Complexité de l'UI
- **Mitigation** : Affichage simple avec indication visuelle
- **Mitigation** : Permettre la désactivation de la feature

### Risque : Données manquantes
- **Mitigation** : Fallback à household_size si recipeYield absent
- **Mitigation** : Logging des recettes sans recipeYield

## Priorité

Cette feature est priorité moyenne :
- Améliore l'efficacité (réduit le gaspillage)
- Ne corrige pas un bug critique
- Requiert des tests approfondis
- Peut être implémentée en parallèle d'autres features

## Dépendances

Aucune dépendance externe requise. Utilise uniquement les données Mealie existantes (`recipeYield`).

## Livrables

- Code modifié dans `orchestrator.py`, `combined_scorer.py`, `config.py`, `ui.py`
- Documentation mise à jour
- Tests unitaires et d'intégration
- Notes de release

"""Local JSON cache for recipe nutrition results — avoids recalculating complete recipes."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..models.nutrition import RecipeNutritionResult

logger = logging.getLogger(__name__)

DEFAULT_RECIPE_CACHE_PATH = Path(__file__).parent.parent.parent.parent / "data" / "recipe_nutrition_cache.json"
TTL_DAYS = int(os.environ.get("RECIPE_NUTRITION_CACHE_TTL_DAYS", "30"))


def _hash_ingredients(ingredient_texts: list[str]) -> str:
    """Generate a hash from ingredient texts to detect changes."""
    normalized = sorted([text.strip().lower() for text in ingredient_texts if text.strip()])
    if not normalized:
        return ""
    combined = "|".join(normalized)
    return hashlib.md5(combined.encode()).hexdigest()


class RecipeNutritionCache:
    """Cache JSON persistant pour les résultats nutritionnels complets de recettes."""

    def __init__(self, cache_path: Path | None = None, ttl_days: int = TTL_DAYS) -> None:
        self.cache_path = Path(cache_path) if cache_path else DEFAULT_RECIPE_CACHE_PATH
        self.ttl_days = ttl_days
        self._data: dict[str, dict] = {}
        self._dirty = False
        self._load()

    def _load(self) -> None:
        if self.cache_path.exists():
            try:
                raw = json.loads(self.cache_path.read_text(encoding="utf-8"))
                self._data = raw.get("entries", {})
                logger.debug("Cache de recettes chargé: %d entrées", len(self._data))
            except Exception as exc:
                logger.warning("Erreur lecture cache recettes: %s — cache réinitialisé", exc)
                self._data = {}

    def save(self) -> None:
        if not self._dirty:
            return
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"entries": self._data, "updated_at": datetime.now(timezone.utc).isoformat()}
        self.cache_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        self._dirty = False
        logger.debug("Cache de recettes sauvegardé: %d entrées", len(self._data))

    def get(
        self,
        recipe_slug: str,
        ingredient_texts: list[str],
        servings: int,
    ) -> Optional[RecipeNutritionResult]:
        """Retourne les données cachées si elles existent, ne sont pas expirées et correspondent aux ingrédients."""
        key = recipe_slug
        entry = self._data.get(key)
        if entry is None:
            return None

        cached_at_str = entry.get("cached_at", "")
        try:
            cached_at = datetime.fromisoformat(cached_at_str)
            age_days = (datetime.now(timezone.utc) - cached_at).days
            if age_days > self.ttl_days:
                logger.debug("Cache expiré pour la recette '%s' (%d jours)", recipe_slug, age_days)
                del self._data[key]
                self._dirty = True
                return None
        except (ValueError, TypeError):
            pass

        # Vérifier que le nombre de portions correspond
        if entry.get("servings") != servings:
            logger.debug("Cache invalide pour '%s': portions différentes (%d vs %d)", recipe_slug, entry.get("servings"), servings)
            return None

        # Vérifier que les ingrédients n'ont pas changé
        current_hash = _hash_ingredients(ingredient_texts)
        cached_hash = entry.get("ingredient_hash")
        if cached_hash and current_hash != cached_hash:
            logger.debug("Cache invalide pour '%s': ingrédients modifiés", recipe_slug)
            del self._data[key]
            self._dirty = True
            return None

        try:
            result = RecipeNutritionResult.model_validate(entry["nutrition"])
            logger.debug("Cache HIT pour la recette '%s'", recipe_slug)
            return result
        except Exception as exc:
            logger.warning("Cache corrompu pour '%s': %s", recipe_slug, exc)
            return None

    def set(
        self,
        recipe_slug: str,
        result: RecipeNutritionResult,
        ingredient_texts: list[str],
    ) -> None:
        """Sauvegarde le résultat nutritionnel de la recette dans le cache."""
        key = recipe_slug
        ingredient_hash = _hash_ingredients(ingredient_texts)
        entry = {
            "nutrition": result.model_dump(),
            "cached_at": datetime.now(timezone.utc).isoformat(),
            "servings": result.servings,
            "ingredient_hash": ingredient_hash,
        }
        self._data[key] = entry
        self._dirty = True
        logger.debug("Cache SET pour la recette '%s' (portions: %d)", recipe_slug, result.servings)

    def invalidate(self, recipe_slug: str) -> None:
        """Invalide le cache pour une recette spécifique."""
        if recipe_slug in self._data:
            del self._data[recipe_slug]
            self._dirty = True
            logger.debug("Cache invalidé pour la recette '%s'", recipe_slug)

    def __len__(self) -> int:
        return len(self._data)

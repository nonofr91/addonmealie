#!/usr/bin/env python3
"""
Supprime les recettes doublons importées (même orgURL).

Garde la recette la plus récente (updatedAt) pour chaque orgURL.
"""

import os
import sys
from collections import defaultdict

import requests
from dotenv import load_dotenv

load_dotenv()

MEALIE_BASE_URL = os.environ.get("MEALIE_BASE_URL", "").rstrip("/")
MEALIE_API_KEY = os.environ.get("MEALIE_API_KEY", "")

HEADERS = {"Authorization": f"Bearer {MEALIE_API_KEY}"}


def fetch_all_recipes():
    """Récupère toutes les recettes Mealie."""
    recipes = []
    page = 1
    per_page = 100

    while True:
        resp = requests.get(
            f"{MEALIE_BASE_URL}/api/recipes",
            params={"page": page, "perPage": per_page},
            headers=HEADERS,
            timeout=15,
        )
        if resp.status_code != 200:
            print(f"Erreur fetch page {page}: {resp.status_code}")
            break

        data = resp.json()
        items = data.get("items", [])
        if not items:
            break

        recipes.extend(items)
        print(f"Page {page}: {len(items)} recettes (total: {len(recipes)})")

        if len(items) < per_page:
            break
        page += 1

    return recipes


def identify_duplicates(recipes):
    """Identifie les doublons par orgURL."""
    # Grouper par orgURL
    by_url = defaultdict(list)
    for r in recipes:
        org_url = r.get("orgURL")
        if org_url:
            by_url[org_url].append(r)

    # Pour chaque orgURL avec >1 recette, garder la plus récente
    to_delete = []
    kept = []

    for url, dupes in by_url.items():
        if len(dupes) > 1:
            # Trier par updatedAt desc
            dupes.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
            kept.append(dupes[0])  # Garder la plus récente
            to_delete.extend(dupes[1:])  # Supprimer les autres
            print(f"URL: {url}")
            print(f"  Garder: {dupes[0]['name']} ({dupes[0]['slug']}) - {dupes[0]['updatedAt']}")
            for d in dupes[1:]:
                print(f"  Supprimer: {d['name']} ({d['slug']}) - {d['updatedAt']}")
        else:
            kept.append(dupes[0])

    return to_delete, kept


def delete_recipe(slug: str) -> bool:
    """Supprime une recette par son slug."""
    resp = requests.delete(
        f"{MEALIE_BASE_URL}/api/recipes/{slug}",
        headers=HEADERS,
        timeout=15,
    )
    return resp.status_code in (200, 204)


def main():
    if not MEALIE_BASE_URL or not MEALIE_API_KEY:
        print("Erreur: MEALIE_BASE_URL et MEALIE_API_KEY requis")
        sys.exit(1)

    print("=== Récupération des recettes ===")
    recipes = fetch_all_recipes()
    print(f"\nTotal recettes: {len(recipes)}")

    print("\n=== Identification des doublons ===")
    to_delete, kept = identify_duplicates(recipes)

    print(f"\n=== Résumé ===")
    print(f"Recettes uniques à garder: {len(kept)}")
    print(f"Doublons à supprimer: {len(to_delete)}")

    if not to_delete:
        print("Aucun doublon trouvé.")
        return

    confirm = input("\nSupprimer ces doublons ? [y/N] ").strip().lower()
    if confirm != "y":
        print("Annulé.")
        return

    print("\n=== Suppression ===")
    deleted = 0
    for r in to_delete:
        slug = r["slug"]
        name = r["name"]
        if delete_recipe(slug):
            print(f"✓ Supprimé: {name} ({slug})")
            deleted += 1
        else:
            print(f"✗ Erreur: {name} ({slug})")

    print(f"\n{deleted}/{len(to_delete)} doublons supprimés.")


if __name__ == "__main__":
    main()

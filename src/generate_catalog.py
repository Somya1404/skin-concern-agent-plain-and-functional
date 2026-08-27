"""
Generates a realistic skincare product catalog (data/catalog.csv).

Ingredient -> benefit mappings below are based on well-established,
publicly documented cosmetic science (INCI functions), not scraped
from any single retailer. Brand names are fictional (demo merchant).
"""

import csv
import random
import os

random.seed(42)

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SRC_DIR)
OUTPUT_PATH = os.path.join(PROJECT_ROOT, "data", "catalog.csv")

# ---- Established ingredient science (INCI-level, public domain knowledge) ----
INGREDIENT_PROFILES = {
    "Salicylic Acid":       {"concerns": ["acne", "oily", "congested pores", "blackheads"], "note": "BHA, exfoliates inside pores, oil-soluble"},
    "Niacinamide":           {"concerns": ["oily", "acne", "pores", "uneven tone", "sensitive"], "note": "regulates sebum, strengthens barrier"},
    "Benzoyl Peroxide":      {"concerns": ["acne", "oily"], "note": "antibacterial, targets acne-causing bacteria"},
    "Tea Tree Oil":          {"concerns": ["acne", "oily"], "note": "natural antibacterial"},
    "Zinc PCA":              {"concerns": ["oily", "acne"], "note": "oil control, soothing"},
    "Hyaluronic Acid":       {"concerns": ["dry", "dehydrated", "fine lines"], "note": "humectant, draws in moisture"},
    "Glycerin":              {"concerns": ["dry", "dehydrated"], "note": "humectant, basic hydration"},
    "Ceramides":             {"concerns": ["dry", "sensitive", "barrier damage"], "note": "restores skin barrier lipids"},
    "Squalane":              {"concerns": ["dry", "dehydrated", "dull"], "note": "lightweight emollient"},
    "Shea Butter":           {"concerns": ["dry", "rough texture"], "note": "rich emollient, occlusive"},
    "Centella Asiatica":     {"concerns": ["sensitive", "redness", "irritation", "acne"], "note": "calming, wound-healing (cica)"},
    "Allantoin":             {"concerns": ["sensitive", "irritation"], "note": "soothing, skin-protectant"},
    "Oat Extract":           {"concerns": ["sensitive", "dry", "irritation"], "note": "anti-inflammatory, barrier-supportive"},
    "Panthenol":             {"concerns": ["sensitive", "dry", "barrier damage"], "note": "pro-vitamin B5, soothing + hydrating"},
    "Vitamin C (Ascorbic Acid)": {"concerns": ["dull", "uneven tone", "dark spots", "aging"], "note": "antioxidant, brightening"},
    "Alpha Arbutin":         {"concerns": ["dark spots", "uneven tone", "pigmentation"], "note": "tyrosinase inhibitor, brightening"},
    "Kojic Acid":            {"concerns": ["dark spots", "pigmentation"], "note": "brightening"},
    "Azelaic Acid":          {"concerns": ["acne", "redness", "dark spots", "sensitive"], "note": "anti-inflammatory + brightening, gentle"},
    "Retinol":               {"concerns": ["aging", "fine lines", "texture", "acne"], "note": "cell turnover, anti-aging (can irritate sensitive skin)"},
    "Bakuchiol":             {"concerns": ["aging", "fine lines", "sensitive"], "note": "gentle retinol-alternative"},
    "Peptides":              {"concerns": ["aging", "fine lines", "firmness"], "note": "supports collagen signaling"},
    "Glycolic Acid":         {"concerns": ["dull", "texture", "uneven tone"], "note": "AHA, surface exfoliation (avoid if sensitive)"},
    "Lactic Acid":           {"concerns": ["dull", "texture", "dry"], "note": "gentle AHA, exfoliates + hydrates"},
    "SPF (Zinc Oxide)":      {"concerns": ["sun protection", "aging", "dark spots"], "note": "broad-spectrum mineral sunscreen"},
    "Green Tea Extract":     {"concerns": ["oily", "sensitive", "aging"], "note": "antioxidant, mild oil control"},
    "Rosehip Oil":           {"concerns": ["dry", "dark spots", "aging"], "note": "vitamin A source, nourishing"},
}

CATEGORIES = {
    "Cleanser":    {"base_actives": 1, "price_range": (199, 699)},
    "Toner":       {"base_actives": 1, "price_range": (249, 799)},
    "Serum":       {"base_actives": 2, "price_range": (399, 1499)},
    "Moisturizer": {"base_actives": 2, "price_range": (299, 1299)},
    "Sunscreen":   {"base_actives": 1, "price_range": (349, 999)},
    "Face Mask":   {"base_actives": 2, "price_range": (299, 899)},
}

SKIN_TYPES = ["Oily", "Dry", "Combination", "Normal", "Sensitive"]

BRANDS = ["Nyra Naturals", "DermaCove", "GlowLab", "Skinstory", "Barefacts",
          "CalmSkin Co.", "Rooted", "Lumin Derm", "PureBase", "Second Skin"]

concern_to_ingredients = {}
for ing, prof in INGREDIENT_PROFILES.items():
    for c in prof["concerns"]:
        concern_to_ingredients.setdefault(c, []).append(ing)

ALL_CONCERNS = list(concern_to_ingredients.keys())

PRODUCT_NAME_TEMPLATES = {
    "Cleanser": ["{ing} Gentle Cleanser", "Daily Clarifying Face Wash - {ing}", "{ing} Foaming Cleanser"],
    "Toner":    ["{ing} Balancing Toner", "Hydra Toner with {ing}"],
    "Serum":    ["{ing} Concentrate Serum", "{ing} Booster Serum", "Advanced {ing} Serum"],
    "Moisturizer": ["{ing} Daily Moisturizer", "{ing} Repair Cream", "Barrier Cream with {ing}"],
    "Sunscreen": ["{ing} Daily Sunscreen SPF 50", "Matte Sunscreen with {ing}"],
    "Face Mask": ["{ing} Detox Mask", "Overnight {ing} Mask"],
}

def pick_ingredients(category_info):
    n = category_info["base_actives"]
    chosen = random.sample(list(INGREDIENT_PROFILES.keys()), k=n)
    # always add a couple of common base ingredients for realism
    base = ["Water/Aqua", "Glycerin"] if "Glycerin" not in chosen else ["Water/Aqua"]
    return chosen, base

def derive_concerns(chosen_ingredients):
    concerns = set()
    for ing in chosen_ingredients:
        concerns.update(INGREDIENT_PROFILES[ing]["concerns"])
    return sorted(concerns)

def derive_skin_types(concerns):
    types = set()
    if "oily" in concerns or "acne" in concerns or "congested pores" in concerns:
        types.update(["Oily", "Combination"])
    if "dry" in concerns or "dehydrated" in concerns:
        types.update(["Dry", "Combination"])
    if "sensitive" in concerns or "irritation" in concerns or "redness" in concerns:
        types.add("Sensitive")
    if not types:
        types.add("Normal")
    types.add("Normal")
    return sorted(types)

rows = []
pid = 1
for category, cat_info in CATEGORIES.items():
    templates = PRODUCT_NAME_TEMPLATES[category]
    # generate ~25 products per category => ~150 total
    for _ in range(25):
        chosen, base_ings = pick_ingredients(cat_info)
        concerns = derive_concerns(chosen)
        skin_types = derive_skin_types(concerns)
        brand = random.choice(BRANDS)
        hero_ing = chosen[0]
        name = random.choice(templates).format(ing=hero_ing)
        price = random.randint(*cat_info["price_range"])
        price = round(price / 10) * 10 - 1  # e.g. 449 -> ends in 9, common Indian pricing pattern
        full_ingredient_list = base_ings + chosen
        notes = "; ".join(f"{ing}: {INGREDIENT_PROFILES[ing]['note']}" for ing in chosen)

        rows.append({
            "product_id": f"P{pid:04d}",
            "name": name,
            "brand": brand,
            "category": category,
            "price_inr": price,
            "ingredients": ", ".join(full_ingredient_list),
            "key_actives": ", ".join(chosen),
            "targets_concerns": ", ".join(concerns),
            "suitable_skin_types": ", ".join(skin_types),
            "ingredient_notes": notes,
            "stock_qty": random.randint(0, 60),
        })
        pid += 1

with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

print(f"Generated {len(rows)} products across {len(CATEGORIES)} categories.")
print(f"Covered concerns: {sorted(concern_to_ingredients.keys())}")

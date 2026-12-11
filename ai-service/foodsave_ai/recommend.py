"""Explainable content-based recommendations. Each result carries human-readable reasons."""
from __future__ import annotations


def rank(user: dict, items: list[dict], limit: int = 10) -> list[dict]:
    """user: {dietary:[], favorite_categories:[], favorite_merchants:[], purchased_categories:{slug:count},
              budget_fils:int|None}
    items: [{id, category, merchant_id, price_fils, discount_pct, distance_km, dietary:[], rating, minutes_left}]
    """
    fav_cats = set(user.get("favorite_categories") or [])
    fav_merch = set(user.get("favorite_merchants") or [])
    bought = user.get("purchased_categories") or {}
    diet = set(user.get("dietary") or [])
    budget = user.get("budget_fils")
    scored = []
    for it in items:
        if diet and not diet.issubset(set(it.get("dietary") or [])):
            continue  # hard filter: never recommend food that conflicts with dietary settings
        s, why = 0.0, []
        if it["merchant_id"] in fav_merch:
            s += 30
            why.append("From a merchant you follow")
        if it["category"] in fav_cats:
            s += 20
            why.append("Matches your favourite categories")
        if bought.get(it["category"]):
            s += min(15, 5 * bought[it["category"]])
            why.append("Similar to what you've rescued before")
        if budget and it["price_fils"] <= budget:
            s += 10
            why.append("Within your budget")
        d = it.get("distance_km", 5)
        s += max(0, 12 - 2 * d)
        if d <= 2:
            why.append(f"Only {d:.1f} km away")
        s += it.get("discount_pct", 0) * 0.2
        if it.get("discount_pct", 0) >= 60:
            why.append(f"{it['discount_pct']}% off")
        s += (it.get("rating") or 0) * 1.5
        if it.get("minutes_left", 999) < 90:
            s += 4
            why.append("Ending soon — rescue it before it's wasted")
        scored.append((s, it["id"], why[:3] or ["Popular rescue near you"]))
    scored.sort(key=lambda t: -t[0])
    return [{"id": i, "score": round(s, 1), "why": w} for s, i, w in scored[:limit]]

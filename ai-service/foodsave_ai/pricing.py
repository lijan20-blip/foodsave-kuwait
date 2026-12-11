"""Explainable markdown recommendations. Merchants always approve; never below their minimum price."""
from __future__ import annotations

CATEGORY_BASE_DISCOUNT = {"bakery": 0.55, "desserts": 0.5, "meals": 0.5, "fast_food": 0.5, "produce": 0.45,
                          "dairy": 0.35, "grocery": 0.3, "rice_machboos": 0.5, "shawarma_grills": 0.5}


def recommend_price(*, original_fils: int, current_fils: int, min_fils: int, hours_left: float,
                    quantity_total: int, quantity_available: int, category: str = "meals",
                    hours_listed: float = 1.0) -> dict:
    sold = max(0, quantity_total - quantity_available)
    sell_through = sold / quantity_total if quantity_total else 0.0
    base = CATEGORY_BASE_DISCOUNT.get(category, 0.45)
    reasons = [f"Typical starting rescue discount for {category.replace('_', ' ')} is about {base:.0%}."]
    target = base
    if hours_left <= 1:
        target += 0.15
        reasons.append("Less than 1 hour left in the pickup window.")
    elif hours_left <= 2:
        target += 0.08
        reasons.append("Under 2 hours left in the pickup window.")
    expected = min(1.0, hours_listed / max(hours_listed + hours_left, 0.1))
    if sell_through < expected * 0.6:
        target += 0.07
        reasons.append(f"Selling slower than expected ({sell_through:.0%} sold).")
    elif sell_through > expected * 1.3 and hours_left > 1:
        target -= 0.05
        reasons.append(f"Selling faster than expected ({sell_through:.0%} sold) — a smaller discount is enough.")
    target = min(max(target, 0.2), 0.8)
    rec = int(round(original_fils * (1 - target) / 50.0) * 50)  # round to 50 fils
    floor_hit = False
    if rec < min_fils:
        rec, floor_hit = min_fils, True
        reasons.append("Capped at your minimum acceptable price.")
    rec = min(rec, original_fils)
    schedule = []
    for h, extra in ((2.0, 0.08), (1.0, 0.15)):
        if hours_left > h:
            p = max(min_fils, int(round(original_fils * (1 - min(0.8, base + extra)) / 50.0) * 50))
            schedule.append({"when_hours_left": h, "price_fils": p})
    return {
        "type": "recommendation", "method": "rules_markdown_v1", "current_price_fils": current_fils,
        "recommended_price_fils": rec, "recommended_discount_pct": round((original_fils - rec) * 100 / original_fils),
        "min_price_respected": True, "floor_applied": floor_hit, "markdown_schedule": schedule, "reasons": reasons,
        "note": "Suggestion only — the merchant decides. Discounts never make unsafe food eligible.",
    }

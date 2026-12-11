"""Surplus / demand forecasting.

With >= 28 days of history: a Ridge regression on calendar features (day of week, Kuwait weekend, Ramadan,
public holidays, trend) predicting daily *unsold* units, with a residual-based prediction interval.
With less history: a transparent rule-based fallback (day-of-week average, else overall mean, else 0).

Outputs are always labelled as predictions, separate from measured results.
"""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from .calendar_kw import holiday_name, is_ramadan, is_weekend

MIN_DAYS_FOR_MODEL = 28


def _features(d: date, t0: date) -> list[float]:
    dow = [1.0 if d.weekday() == i else 0.0 for i in range(7)]
    return dow + [1.0 if is_weekend(d) else 0.0, 1.0 if is_ramadan(d) else 0.0,
                  1.0 if holiday_name(d) else 0.0, (d - t0).days / 365.0]


def forecast_surplus(history: list[dict], horizon_days: int = 7, start: date | None = None) -> dict:
    """history: [{"day": "YYYY-MM-DD", "units_prepared": int, "units_sold": int}]"""
    rows = sorted(({"day": date.fromisoformat(h["day"]), "prepared": int(h["units_prepared"]),
                    "sold": int(h["units_sold"])} for h in history), key=lambda r: r["day"])
    start = start or (rows[-1]["day"] + timedelta(days=1) if rows else date.today())
    days = [start + timedelta(days=i) for i in range(horizon_days)]
    unsold = np.array([max(0, r["prepared"] - r["sold"]) for r in rows], dtype=float)
    prepared = np.array([r["prepared"] for r in rows], dtype=float)

    explain: list[str] = []
    if len(rows) >= MIN_DAYS_FOR_MODEL:
        from sklearn.linear_model import Ridge

        t0 = rows[0]["day"]
        X = np.array([_features(r["day"], t0) for r in rows])
        model = Ridge(alpha=1.0).fit(X, unsold)
        resid = unsold - model.predict(X)
        sigma = float(np.std(resid)) if len(resid) > 1 else 0.0
        preds = model.predict(np.array([_features(d, t0) for d in days]))
        method = "ridge_regression_calendar_v1"
        coefs = dict(zip(["mon", "tue", "wed", "thu", "fri", "sat", "sun", "weekend", "ramadan", "holiday", "trend"],
                         model.coef_.round(2).tolist()))
        if coefs["ramadan"] > 0.5:
            explain.append("Surplus tends to rise during Ramadan for this merchant.")
        if coefs["weekend"] > 0.5:
            explain.append("Fridays/Saturdays usually leave more surplus.")
        elif coefs["weekend"] < -0.5:
            explain.append("Weekends sell through better than weekdays.")
        explain.append(f"Trained on {len(rows)} days of history.")
    else:
        sigma = float(np.std(unsold)) if len(unsold) > 1 else 0.0
        by_dow: dict[int, list[float]] = {}
        for r, u in zip(rows, unsold):
            by_dow.setdefault(r["day"].weekday(), []).append(u)
        overall = float(unsold.mean()) if len(unsold) else 0.0
        preds = np.array([float(np.mean(by_dow[d.weekday()])) if d.weekday() in by_dow else overall for d in days])
        method = "rule_based_dow_average" if rows else "rule_based_no_history"
        coefs = {}
        explain.append(f"Only {len(rows)} days of history — using a simple day-of-week average. "
                       f"Accuracy improves after {MIN_DAYS_FOR_MODEL} days.")

    avg_prepared = float(prepared.mean()) if len(prepared) else 0.0
    out = []
    for d, p in zip(days, preds):
        p = max(0.0, float(p))
        out.append({
            "day": d.isoformat(), "predicted_surplus_units": round(p, 1),
            "lower": round(max(0.0, p - 1.28 * sigma), 1), "upper": round(p + 1.28 * sigma, 1),
            "recommended_listing_quantity": int(round(max(0.0, p - 0.5 * sigma))),  # conservative: avoid over-listing
            "context": {"ramadan": is_ramadan(d), "holiday": holiday_name(d), "weekend": is_weekend(d)},
        })
    waste_rate = float(unsold.sum() / prepared.sum()) if prepared.sum() else 0.0
    return {
        "type": "prediction", "method": method, "horizon_days": horizon_days, "days": out,
        "history_summary": {"days": len(rows), "avg_prepared": round(avg_prepared, 1),
                            "avg_unsold": round(float(unsold.mean()) if len(unsold) else 0, 1),
                            "measured_unsold_rate": round(waste_rate, 3)},
        "explanation": explain, "coefficients": coefs,
        "disclaimer": "Predictions are estimates, not measured results. Always apply food-safety judgement.",
    }


def unsold_insights(history: list[dict]) -> list[str]:
    """Plain-language insights from measured history."""
    if not history:
        return ["Not enough history yet. Import past sales (CSV) to unlock insights."]
    rows = [(date.fromisoformat(h["day"]), max(0, h["units_prepared"] - h["units_sold"]), h["units_prepared"])
            for h in history]
    names = ["Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays"]
    by = {}
    for d, u, p in rows:
        a = by.setdefault(d.weekday(), [0, 0])
        a[0] += u
        a[1] += p
    rates = {k: (v[0] / v[1] if v[1] else 0) for k, v in by.items()}
    worst = max(rates, key=rates.get)
    best = min(rates, key=rates.get)
    tips = [f"{names[worst]} leave the most surplus ({rates[worst]:.0%} unsold) — list rescue bags earlier that day.",
            f"{names[best]} sell through best ({rates[best]:.0%} unsold)."]
    ram = [u / p for d, u, p in rows if is_ramadan(d) and p]
    non = [u / p for d, u, p in rows if not is_ramadan(d) and p]
    if ram and non:
        diff = np.mean(ram) - np.mean(non)
        if abs(diff) > 0.03:
            tips.append(f"During Ramadan your unsold rate is {abs(diff):.0%} {'higher' if diff > 0 else 'lower'} — "
                        f"{'plan iftar-time rescue offers' if diff > 0 else 'reduce rescue listings'}.")
    return tips

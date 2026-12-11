"""Kuwait calendar features for forecasting.

Ramadan and Eid dates follow the lunar calendar and are announced locally; the dates below are
APPROXIMATE (astronomical estimates) and should be updated from official announcements each year.
"""
from __future__ import annotations

from datetime import date, timedelta

RAMADAN_APPROX = {
    2024: (date(2024, 3, 11), date(2024, 4, 9)),
    2025: (date(2025, 3, 1), date(2025, 3, 30)),
    2026: (date(2026, 2, 18), date(2026, 3, 19)),
    2027: (date(2027, 2, 8), date(2027, 3, 9)),
    2028: (date(2028, 1, 28), date(2028, 2, 26)),
}
EID_ADHA_APPROX = {2024: date(2024, 6, 16), 2025: date(2025, 6, 6), 2026: date(2026, 5, 27), 2027: date(2027, 5, 16),
                   2028: date(2028, 5, 5)}
FIXED_HOLIDAYS = {(1, 1): "New Year", (2, 25): "National Day", (2, 26): "Liberation Day"}


def is_ramadan(d: date) -> bool:
    r = RAMADAN_APPROX.get(d.year)
    return bool(r and r[0] <= d <= r[1])


def holiday_name(d: date) -> str | None:
    if (d.month, d.day) in FIXED_HOLIDAYS:
        return FIXED_HOLIDAYS[(d.month, d.day)]
    r = RAMADAN_APPROX.get(d.year)
    if r and r[1] < d <= r[1] + timedelta(days=3):
        return "Eid al-Fitr (approx.)"
    e = EID_ADHA_APPROX.get(d.year)
    if e and e <= d <= e + timedelta(days=3):
        return "Eid al-Adha (approx.)"
    return None


def is_weekend(d: date) -> bool:
    """Kuwait weekend is Friday & Saturday."""
    return d.weekday() in (4, 5)

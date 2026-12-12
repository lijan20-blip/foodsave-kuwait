import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from foodsave_ai.assistant import compose_answer, openai_chat, parse_query  # noqa: E402
from foodsave_ai.calendar_kw import holiday_name, is_ramadan, is_weekend  # noqa: E402
from foodsave_ai.forecasting import forecast_surplus  # noqa: E402
from foodsave_ai.listing_writer import write_rules  # noqa: E402
from foodsave_ai.pricing import recommend_price  # noqa: E402
from foodsave_ai.recommend import rank  # noqa: E402


def history(n, fri_extra=20):
    start = date(2026, 1, 1)
    return [{"day": (start + timedelta(days=i)).isoformat(), "units_prepared": 100,
             "units_sold": 100 - (10 + (fri_extra if (start + timedelta(days=i)).weekday() == 4 else 0))}
            for i in range(n)]


def test_calendar():
    assert is_weekend(date(2026, 12, 11))  # Friday
    assert holiday_name(date(2026, 2, 25)) == "National Day"
    assert is_ramadan(date(2026, 3, 1)) and not is_ramadan(date(2026, 6, 1))


def test_forecast_model_learns_weekday_pattern():
    out = forecast_surplus(history(70), 7, start=date(2026, 3, 30))
    assert out["method"] == "ridge_regression_calendar_v1" and out["type"] == "prediction"
    by_day = {date.fromisoformat(d["day"]).weekday(): d["predicted_surplus_units"] for d in out["days"]}
    assert by_day[4] > by_day[1] + 10  # Friday surplus higher
    assert all(d["lower"] <= d["predicted_surplus_units"] <= d["upper"] for d in out["days"])


def test_forecast_fallbacks():
    assert forecast_surplus(history(10), 3)["method"] == "rule_based_dow_average"
    empty = forecast_surplus([], 3)
    assert empty["method"] == "rule_based_no_history" and all(d["predicted_surplus_units"] == 0 for d in empty["days"])


def test_pricing_respects_floor_and_urgency():
    calm = recommend_price(original_fils=5000, current_fils=2500, min_fils=0, hours_left=4, quantity_total=10,
                           quantity_available=5, category="bakery", hours_listed=1)
    urgent = recommend_price(original_fils=5000, current_fils=2500, min_fils=0, hours_left=0.5, quantity_total=10,
                             quantity_available=9, category="bakery", hours_listed=4)
    assert urgent["recommended_price_fils"] < calm["recommended_price_fils"]
    floored = recommend_price(original_fils=5000, current_fils=2500, min_fils=2400, hours_left=0.5, quantity_total=10,
                              quantity_available=9, category="bakery")
    assert floored["recommended_price_fils"] == 2400 and floored["floor_applied"]


def test_recommendations_respect_dietary_and_explain():
    items = [{"id": 1, "category": "bakery", "merchant_id": 1, "price_fils": 1000, "discount_pct": 60,
              "distance_km": 1, "dietary": ["vegetarian"], "rating": 4.5, "minutes_left": 60},
             {"id": 2, "category": "meals", "merchant_id": 2, "price_fils": 2000, "discount_pct": 70,
              "distance_km": 1, "dietary": [], "rating": 5, "minutes_left": 300}]
    r = rank({"dietary": ["vegetarian"], "favorite_categories": ["bakery"]}, items)
    assert [x["id"] for x in r] == [1] and r[0]["why"]


def test_parse_query_en_ar():
    areas = [{"name_en": "Hawalli", "name_ar": "حولي", "lat": 29.33, "lng": 48.0}]
    f = parse_query("Find meals near Hawalli under KWD 2", areas)
    assert f["max_price_fils"] == 2000 and f["lat"] == 29.33 and "category" not in f
    f = parse_query("Show vegetarian food within 3 kilometers")
    assert f["dietary"] == "vegetarian" and f["radius_km"] == 3
    f = parse_query("مخبوزات في حولي بأقل من ١٫٥ د.ك".replace("٫", "."), areas)
    assert f["category"] == "bakery" and f["max_price_fils"] == 1500 and f["lat"] == 29.33
    assert parse_query("كم وجبة متوفرة بالقرب مني؟")["count_only"]


def test_compose_answer_empty_and_bilingual():
    assert "couldn't" in compose_answer("en", {}, [], 0)
    assert "لم أجد" in compose_answer("ar", {}, [], 0)


def test_openai_path_is_grounded_by_tool_calls():
    calls = []

    class R:
        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    def fake_post(url, headers=None, json=None):
        calls.append(json)
        if len(calls) == 1:
            return R({"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "search_listings",
                                                              "arguments": '{"category":"bakery","area":"Hawalli"}'}}]}}]})
        return R({"choices": [{"message": {"role": "assistant", "content": "Here are bakery deals."}}]})

    seen = {}

    def search(params):
        seen.update(params)
        return {"data": [], "meta": {"total": 0}}

    out = openai_chat("bakery in hawalli", api_key="k", model="m", search_fn=search,
                      areas=[{"name_en": "Hawalli", "lat": 29.3, "lng": 48.0}], http_post=fake_post)
    assert out["engine"] == "openai" and seen["category"] == "bakery" and seen["lat"] == 29.3
    assert calls[1]["messages"][-1]["role"] == "tool"


def test_listing_writer_rules():
    w = write_rules("Chicken Shawarma Wrap", merchant="Demo")
    assert w["suggested_category"] == "shawarma_grills" and "allergens" in w["safety_fields_require_merchant_input"]


def test_service_requires_internal_token():
    from main import app
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert c.post("/v1/pricing", json={}).status_code == 401
    r = c.post("/v1/forecast", json={"history": history(40), "horizon_days": 3},
               headers={"Authorization": "Bearer dev-internal-token"})
    assert r.status_code == 200 and len(r.json()["days"]) == 3 and r.json()["insights"]


def test_gemini_path_is_grounded_by_function_calls():
    from foodsave_ai.assistant import gemini_chat
    from foodsave_ai.listing_writer import write_gemini
    calls = []

    class R:
        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    def fake_post(url, headers=None, json=None):
        calls.append((url, headers, json))
        if len(calls) == 1:
            return R({"candidates": [{"content": {"role": "model", "parts": [
                {"functionCall": {"name": "search_listings", "args": {"category": "bakery", "area": "Hawalli"}}}]}}]})
        return R({"candidates": [{"content": {"role": "model", "parts": [{"text": "Here are bakery deals."}]}}]})

    seen = {}

    def search(params):
        seen.update(params)
        return {"data": [], "meta": {"total": 0}}

    out = gemini_chat("bakery in hawalli", api_key="k", model="gemini-test", search_fn=search,
                      areas=[{"name_en": "Hawalli", "lat": 29.3, "lng": 48.0}], http_post=fake_post)
    assert out == {"reply": "Here are bakery deals.", "results": [], "engine": "gemini"}
    assert seen["category"] == "bakery" and seen["lat"] == 29.3
    url, headers, body = calls[1]
    assert "gemini-test:generateContent" in url and headers["x-goog-api-key"] == "k"
    assert body["contents"][-1]["parts"][0]["functionResponse"]["name"] == "search_listings"
    assert body["tools"][0]["functionDeclarations"][0]["name"] == "search_listings"

    def fake_writer(url, headers=None, json=None):
        return R({"candidates": [{"content": {"parts": [{"text": '{"title_en": "Zaatar Rescue", "suggested_category": "nope"}'}]}}]})

    w = write_gemini("Zaatar manakeesh", None, "", "Demo", api_key="k", model="m", http_post=fake_writer)
    assert w["engine"] == "gemini" and w["title_en"] == "Zaatar Rescue" and w["suggested_category"] == "meals"
    assert "allergens" in w["safety_fields_require_merchant_input"]

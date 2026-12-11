"""Browser walkthrough of the merchant portal and admin dashboard (API must be running on :8000)."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1366, "height": 860})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("dialog", lambda d: d.accept("Documents incomplete" if d.type == "prompt" else None))
    pg.goto("http://localhost:8000/merchant/"); pg.click("button:has-text('Sign in')")
    pg.wait_for_selector(".kpi"); pg.wait_for_timeout(500); pg.screenshot(path=str(OUT / "20-merchant-dashboard.png"))
    pg.click("aside >> text=New listing"); pg.wait_for_selector("#aiName")
    pg.fill("#aiName", "Zaatar manakeesh 6 pcs"); pg.click("text=Write"); pg.wait_for_timeout(600)
    pg.check("[name=alg][value=gluten]"); pg.check("#allergens_declared"); pg.check("#safety_confirmed")
    pg.screenshot(path=str(OUT / "21-merchant-new-listing.png"), full_page=True)
    pg.click("text=Publish rescue offer"); pg.wait_for_selector("table"); pg.wait_for_timeout(500)
    assert "Zaatar" in pg.inner_text("main"), pg.inner_text("main")[:400]
    pg.screenshot(path=str(OUT / "22-merchant-listings.png"))
    pg.click("aside >> text=AI insights"); pg.wait_for_selector(".bar"); pg.wait_for_timeout(400)
    pg.screenshot(path=str(OUT / "23-merchant-ai-forecast.png"))
    pg.click("aside >> text=Redeem pickup"); pg.wait_for_selector("#oc")
    pg.goto("http://localhost:8000/admin/"); pg.click("button:has-text('Sign in')"); pg.wait_for_selector(".kpi"); pg.wait_for_timeout(500)
    pg.screenshot(path=str(OUT / "30-admin-overview.png"))
    pg.click("aside >> text=Merchants"); pg.wait_for_selector("table"); pg.click("text=pending >> nth=0")
    pg.wait_for_timeout(500); pg.screenshot(path=str(OUT / "31-admin-merchant-verification.png"))
    pg.click("aside >> text=Food safety"); pg.wait_for_selector("h1"); pg.click("aside >> text=Audit log"); pg.wait_for_selector("table")
    pg.click("aside >> text=Settings"); pg.wait_for_selector("pre")
    b.close()
print("JS errors:", errors or "none"); sys.exit(1 if errors else 0)

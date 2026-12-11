"""End-to-end UI walkthrough of the customer web app against a running API (http://localhost:8000).
Saves screenshots to docs/screenshots and fails on JS errors."""
import re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000/app/"
OUT = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
errors = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 412, "height": 900}, device_scale_factor=2, locale="en-US",
                        timezone_id="Asia/Kuwait")
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and "favicon" not in m.text and errors.append(m.text))
    shot = lambda n: (pg.wait_for_timeout(700), pg.screenshot(path=str(OUT / f"{n}.png")))
    pg.goto(BASE); pg.wait_for_selector(".onb"); shot("01-onboarding")
    pg.click("[data-action=onbskip]"); pg.wait_for_selector(".fcard"); shot("02-home")
    pg.goto(BASE + "#/explore"); pg.wait_for_selector("#kmap"); pg.wait_for_timeout(400)
    pg.locator("[data-pin]").first.dispatch_event("click"); shot("03-explore-map")
    pg.click(".fcard"); pg.wait_for_selector(".hero"); shot("04-listing-detail")
    pg.click("[data-action=add]"); pg.wait_for_selector("#ph")
    import random; pg.fill("#ph", "5" + str(random.randint(1000000, 9999999))); pg.fill("#nm", "Fatma"); pg.click("[data-action=sendotp]")
    pg.wait_for_selector(".devnote"); code = re.search(r"(\d{6})", pg.inner_text(".devnote")).group(1)
    shot("05-otp")
    for i, d in enumerate(code): pg.fill(f"[data-otp='{i}']", d)
    pg.wait_for_selector(".fcard")
    pg.goto(BASE + "#/explore?view=list"); pg.wait_for_selector(".fcard"); pg.click(".fcard")
    pg.wait_for_selector("[data-action=add]"); pg.click("[data-action=qty][data-d='1']"); pg.click("[data-action=add]")
    pg.wait_for_selector("[data-action=checkout]"); pg.fill("#coupon", "RESCUE10"); shot("06-cart-checkout")
    pg.click("[data-action=checkout]"); pg.wait_for_selector("[data-action=paynow]"); shot("07-knet-demo")
    pg.click("[data-action=paynow][data-s=CAPTURED]"); pg.wait_for_selector("#qr svg"); pg.wait_for_timeout(2500); shot("08-order-qr")
    pg.goto(BASE + "#/orders"); pg.wait_for_selector(".status"); shot("09-orders")
    pg.goto(BASE + "#/assistant"); pg.wait_for_selector("#aiq"); pg.fill("#aiq", "Show me discounted bakery products")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(1500); shot("10-assistant")
    pg.goto(BASE + "#/profile"); pg.wait_for_selector(".impact"); shot("11-profile-impact")
    pg.goto(BASE + "#/notifications"); pg.wait_for_timeout(800); shot("12-notifications")
    pg.goto(BASE + "#/profile"); pg.wait_for_selector("[data-action=lang]"); pg.click("[data-action=lang]")
    pg.goto(BASE + "#/home"); pg.wait_for_selector(".fcard"); shot("13-home-arabic-rtl")
    assert pg.evaluate("document.documentElement.dir") == "rtl"
    pg.click("[data-action=lang]") if pg.query_selector("[data-action=lang]") else None
    pg.goto(BASE + "#/profile"); pg.wait_for_selector("[data-action=theme]"); pg.click("[data-action=theme]")
    pg.goto(BASE + "#/home"); pg.wait_for_selector(".fcard"); shot("14-home-dark")
    b.close()
print("JS errors:", errors or "none")
sys.exit(1 if errors else 0)

"""Generates the original FoodSave Kuwait food illustrations (assets/food/*.jpg) and merchant logos.

All artwork is original and drawn in code (no stock or third-party assets), so it is free to ship.
Run:  python assets/generate_food_art.py
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import cairocffi as cairo
from PIL import Image

OUT = Path(__file__).parent / "food"
LOGOS = Path(__file__).parent / "logos"
W, H = 800, 600
TAU = math.tau


def hexc(h, a=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def new(bg1, bg2):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s)
    g = cairo.RadialGradient(W * 0.5, H * 0.42, 40, W * 0.5, H * 0.5, W * 0.75)
    g.add_color_stop_rgba(0, *hexc(bg1))
    g.add_color_stop_rgba(1, *hexc(bg2))
    c.set_source(g)
    c.paint()
    # subtle decorative leaves in corners (brand motif)
    for (x, y, rot, a) in ((60, 70, -0.6, .18), (740, 540, 2.4, .16), (735, 80, 0.9, .12), (70, 530, 3.6, .1)):
        leaf(c, x, y, 46, rot, "#059669", a)
    return s, c


def save(s, name):
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / f"_{name}.png"
    s.write_to_png(str(tmp))
    Image.open(tmp).convert("RGB").save(OUT / f"{name}.jpg", quality=86)
    tmp.unlink()


def leaf(c, x, y, size, rot, color, alpha=1.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.move_to(0, -size)
    c.curve_to(size * .7, -size * .5, size * .7, size * .5, 0, size)
    c.curve_to(-size * .7, size * .5, -size * .7, -size * .5, 0, -size)
    c.set_source_rgba(*hexc(color, alpha))
    c.fill()
    c.move_to(0, -size * .85)
    c.line_to(0, size * .85)
    c.set_source_rgba(1, 1, 1, alpha * .5)
    c.set_line_width(2)
    c.stroke()
    c.restore()


def shadow(c, cx, cy, rx, ry, strength=.22):
    for i in range(14):
        k = 1 + i * 0.025
        c.save()
        c.translate(cx, cy)
        c.scale(rx * k, ry * k)
        c.arc(0, 0, 1, 0, TAU)
        c.restore()
        c.set_source_rgba(0.1, 0.12, 0.1, strength / 14)
        c.fill()


def disc(c, cx, cy, r, c1, c2=None, sx=1.0, sy=1.0):
    c.save()
    c.translate(cx, cy)
    c.scale(sx, sy)
    if c2:
        g = cairo.RadialGradient(-r * .3, -r * .35, r * .05, 0, 0, r)
        g.add_color_stop_rgba(0, *hexc(c1))
        g.add_color_stop_rgba(1, *hexc(c2))
        c.set_source(g)
    else:
        c.set_source_rgba(*hexc(c1))
    c.arc(0, 0, r, 0, TAU)
    c.fill()
    c.restore()


def plate(c, cx, cy, r, rim="#FFFFFF", inner="#F4F6F5"):
    shadow(c, cx + 8, cy + 14, r * 1.02, r * .98)
    disc(c, cx, cy, r, "#FFFFFF", "#E8ECEA")
    disc(c, cx, cy, r * .78, inner, "#E9EEEC")


def blob(c, cx, cy, r, c1, c2, rnd, wob=.18, n=9, sx=1.0, sy=1.0):
    pts = []
    for i in range(n):
        a = i / n * TAU
        rr = r * (1 + rnd.uniform(-wob, wob))
        pts.append((cx + math.cos(a) * rr * sx, cy + math.sin(a) * rr * sy))
    c.move_to(*_mid(pts[-1], pts[0]))
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        c.curve_to(p[0], p[1], p[0], p[1], *_mid(p, q))
    g = cairo.RadialGradient(cx - r * .35, cy - r * .4, r * .1, cx, cy, r * 1.15)
    g.add_color_stop_rgba(0, *hexc(c1))
    g.add_color_stop_rgba(1, *hexc(c2))
    c.set_source(g)
    c.fill()


def _mid(p, q):
    return ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)


def grains(c, cx, cy, rx, ry, n, colors, rnd, size=(5, 2.2)):
    for _ in range(n):
        a, d = rnd.uniform(0, TAU), math.sqrt(rnd.random())
        x, y = cx + math.cos(a) * rx * d, cy + math.sin(a) * ry * d
        c.save()
        c.translate(x, y)
        c.rotate(rnd.uniform(0, TAU))
        c.scale(size[0], size[1])
        c.arc(0, 0, 1, 0, TAU)
        c.restore()
        c.set_source_rgba(*hexc(rnd.choice(colors)))
        c.fill()


def highlight(c, cx, cy, rx, ry, a=.35):
    c.save()
    c.translate(cx, cy)
    c.scale(rx, ry)
    c.arc(0, 0, 1, 0, TAU)
    c.restore()
    c.set_source_rgba(1, 1, 1, a)
    c.fill()


def rrect(c, x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -TAU / 4, 0)
    c.arc(x + w - r, y + h - r, r, 0, TAU / 4)
    c.arc(x + r, y + h - r, r, TAU / 4, TAU / 2)
    c.arc(x + r, y + r, r, TAU / 2, TAU * .75)
    c.close_path()


def vgrad(c, x, y, h, c1, c2):
    g = cairo.LinearGradient(x, y, x, y + h)
    g.add_color_stop_rgba(0, *hexc(c1))
    g.add_color_stop_rgba(1, *hexc(c2))
    c.set_source(g)


def kraft_bag(c, x, y, w, h, rnd):
    shadow(c, x + w / 2 + 10, y + h + 4, w * .62, 22, .3)
    rrect(c, x, y, w, h, 14)
    vgrad(c, x, y, h, "#D9B07A", "#B98A52")
    c.fill()
    # folded top
    c.move_to(x, y + 30)
    for i in range(9):
        c.line_to(x + w * (i + .5) / 8.5, y + (10 if i % 2 else 30))
    c.line_to(x + w, y + 30)
    c.set_source_rgba(0, 0, 0, .08)
    c.set_line_width(3)
    c.stroke()
    # sticker
    disc(c, x + w / 2, y + h * .58, w * .2, "#059669", "#047857")
    leaf(c, x + w / 2, y + h * .58, w * .1, .5, "#D1FAE5")


# ---------------------------------------------------------------- dishes
def machboos():
    s, c = new("#FFF7E6", "#F3D9A6")
    r = random.Random(1)
    plate(c, 400, 300, 230)
    blob(c, 400, 305, 165, "#F7C25B", "#D98E1F", r, .08, 14)
    grains(c, 400, 305, 150, 150, 900, ["#FFE1A1", "#F5B941", "#FFF1CC", "#E9A230"], r)
    for (x, y, rr) in ((350, 270, 62), (455, 295, 58), (395, 350, 54)):
        blob(c, x, y, rr, "#C8763A", "#7A3E14", r, .22, 8)
        highlight(c, x - rr * .25, y - rr * .3, rr * .35, rr * .18, .28)
        grains(c, x, y, rr * .7, rr * .7, 25, ["#5A2A0C", "#9A5422"], r, (3, 1.6))
    grains(c, 400, 305, 140, 140, 45, ["#FFF6E5", "#F0D9B5"], r, (7, 3.2))  # almonds
    grains(c, 400, 305, 140, 140, 40, ["#4A1F2E", "#6B2A3C"], r, (3.6, 3))  # raisins
    for _ in range(6):
        leaf(c, 400 + r.uniform(-120, 120), 305 + r.uniform(-120, 120), 12, r.uniform(0, 6), "#2F9E44")
    disc(c, 640, 460, 40, "#FDE68A", "#F59E0B")  # lemon
    disc(c, 640, 460, 32, "#FEF3C7")
    save(s, "machboos")


def bread():
    s, c = new("#FBF3E6", "#E8D2AE")
    r = random.Random(2)
    for i in range(6):
        y = 340 - i * 14
        shadow(c, 400, y + 16, 220, 60, .08)
        disc(c, 400, y, 210, "#F1D6A3", "#D4A866", sy=.42)
        grains(c, 400, y, 190, 75, 60, ["#B9803D", "#C99251", "#8E5A25"], r, (6, 3))
    leaf(c, 640, 180, 36, .4, "#16A34A")
    save(s, "bread")


def croissant_shape(c, x, y, sc, rot):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(sc, sc)
    for i, (dx, rr) in enumerate([(-70, 24), (-38, 34), (0, 42), (38, 34), (70, 24)]):
        dy = abs(dx) * .35
        g = cairo.RadialGradient(dx - 8, dy - 14, 4, dx, dy, rr)
        g.add_color_stop_rgba(0, *hexc("#F8C46A"))
        g.add_color_stop_rgba(1, *hexc("#B4651D"))
        c.set_source(g)
        c.save()
        c.translate(dx, dy)
        c.scale(1, .82)
        c.arc(0, 0, rr, 0, TAU)
        c.restore()
        c.fill()
        c.set_source_rgba(1, 1, 1, .25)
        c.save()
        c.translate(dx - 6, dy - 10)
        c.scale(rr * .45, rr * .18)
        c.arc(0, 0, 1, 0, TAU)
        c.restore()
        c.fill()
    c.restore()


def croissant():
    s, c = new("#FFF6EA", "#F1D7B4")
    rrect(c, 120, 150, 560, 330, 40)
    shadow(c, 410, 330, 300, 180, .15)
    rrect(c, 120, 150, 560, 330, 40)
    vgrad(c, 120, 150, 330, "#C8935E", "#9B6A3C")
    c.fill()
    for i in range(6):
        c.move_to(140, 190 + i * 50)
        c.line_to(660, 185 + i * 50)
        c.set_source_rgba(0, 0, 0, .05)
        c.set_line_width(2)
        c.stroke()
    for (x, y, sc, rot) in ((280, 260, 1.0, -.2), (520, 250, .95, .3), (300, 390, .9, .15), (520, 390, 1.0, -.1)):
        shadow(c, x + 6, y + 14, 80 * sc, 30 * sc, .25)
        croissant_shape(c, x, y, sc, rot)
    save(s, "croissant")


def bakery():
    s, c = new("#FFF7EC", "#F2D9B8")
    r = random.Random(3)
    croissant_shape(c, 310, 200, .8, -.5)
    disc(c, 470, 190, 62, "#E7B26A", "#A8652A", sy=.8)
    for k in range(4):
        c.move_to(430 + k * 22, 165)
        c.line_to(445 + k * 22, 215)
        c.set_source_rgba(1, 1, 1, .4)
        c.set_line_width(4)
        c.stroke()
    kraft_bag(c, 240, 220, 320, 300, r)
    croissant_shape(c, 640, 470, .7, .4)
    save(s, "bakery")


def rescue_bag():
    s, c = new("#ECFDF5", "#BDE8D2")
    r = random.Random(4)
    disc(c, 330, 205, 55, "#F87171", "#B91C1C")
    leaf(c, 335, 152, 14, .3, "#15803D")
    disc(c, 440, 195, 62, "#FCD34D", "#D97706", sy=.8)
    blob(c, 520, 220, 45, "#86EFAC", "#15803D", r, .25)
    kraft_bag(c, 240, 220, 320, 300, r)
    save(s, "rescue-bag")


def produce():
    s, c = new("#F0FDF4", "#C7EBD3")
    r = random.Random(5)
    shadow(c, 410, 470, 300, 50, .3)
    rrect(c, 110, 200, 580, 270, 24)
    vgrad(c, 110, 200, 270, "#C9925B", "#8F5B2E")
    c.fill()
    items = []
    for _ in range(26):
        items.append((r.uniform(150, 650), r.uniform(150, 260), r.choice(["tom", "ora", "grn", "egg", "lem"])))
    items.sort(key=lambda t: t[1])
    for x, y, kind in items:
        if kind == "tom":
            disc(c, x, y, 38, "#FF6B6B", "#B91C1C")
            leaf(c, x, y - 34, 10, r.uniform(0, 6), "#15803D")
        elif kind == "ora":
            disc(c, x, y, 40, "#FDBA74", "#EA580C")
        elif kind == "lem":
            disc(c, x, y, 32, "#FEF08A", "#CA8A04", sx=1.25)
        elif kind == "egg":
            disc(c, x, y, 30, "#A78BFA", "#4C1D95", sx=1.7)
            leaf(c, x - 46, y, 10, 1.6, "#166534")
        else:
            for k in range(4):
                leaf(c, x + k * 12 - 18, y, 34, -0.5 + k * .35, "#22C55E")
    for k in range(4):
        rrect(c, 110, 300 + k * 42, 580, 10, 4)
        c.set_source_rgba(0, 0, 0, .12)
        c.fill()
    save(s, "produce")


def dairy():
    s, c = new("#F0F9FF", "#CFE6F5")
    for i, x in enumerate((230, 360)):
        shadow(c, x + 6, 480, 60, 14, .3)
        rrect(c, x - 55, 170, 110, 300, 26)
        vgrad(c, x - 55, 170, 300, "#FFFFFF", "#E2E8F0")
        c.fill()
        rrect(c, x - 30, 120, 60, 70, 12)
        c.set_source_rgba(*hexc("#059669" if i else "#2563EB"))
        c.fill()
        rrect(c, x - 55, 270, 110, 110, 6)
        c.set_source_rgba(*hexc("#D1FAE5" if i else "#DBEAFE"))
        c.fill()
        leaf(c, x, 325, 24, .5, "#059669" if i else "#2563EB")
    for k, x in enumerate((500, 610, 555)):
        y = 400 if k < 2 else 290
        shadow(c, x + 4, y + 70, 50, 12, .25)
        c.move_to(x - 50, y)
        c.line_to(x + 50, y)
        c.line_to(x + 40, y + 70)
        c.line_to(x - 40, y + 70)
        c.close_path()
        vgrad(c, x, y, 70, "#FFFFFF", "#E5E7EB")
        c.fill()
        disc(c, x, y, 52, "#F59E0B" if k == 1 else "#EC4899", sy=.25)
    save(s, "dairy")


def grocery():
    s, c = new("#FFFBEB", "#F6E3B4")
    r = random.Random(6)
    colors = ["#DC2626", "#2563EB", "#059669", "#F59E0B", "#7C3AED", "#0EA5E9"]
    for i in range(7):
        x, w, h = 150 + i * 75, 64, r.randint(140, 230)
        rrect(c, x, 430 - h, w, h, 8)
        vgrad(c, x, 430 - h, h, colors[i % 6], "#1F2937")
        c.fill()
        rrect(c, x + 8, 430 - h + 30, w - 16, 40, 6)
        c.set_source_rgba(1, 1, 1, .85)
        c.fill()
    # basket
    shadow(c, 400, 530, 300, 30, .3)
    c.move_to(110, 360)
    c.line_to(690, 360)
    c.line_to(640, 520)
    c.line_to(160, 520)
    c.close_path()
    vgrad(c, 110, 360, 160, "#10B981", "#065F46")
    c.fill()
    for k in range(7):
        c.move_to(170 + k * 77, 375)
        c.line_to(185 + k * 70, 505)
        c.set_source_rgba(1, 1, 1, .25)
        c.set_line_width(8)
        c.stroke()
    save(s, "grocery")


def wrap(c, x, y, rot, sc=1.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    c.scale(sc, sc)
    rrect(c, -130, -42, 260, 84, 40)
    vgrad(c, 0, -42, 84, "#F4D8A4", "#C8955A")
    c.fill()
    for k in range(5):
        c.move_to(-90 + k * 45, -40)
        c.line_to(-110 + k * 45, 40)
        c.set_source_rgba(.55, .3, .1, .35)
        c.set_line_width(5)
        c.stroke()
    disc(c, 125, 0, 36, "#B45309", "#78350F", sx=.45)
    grains(c, 128, 0, 10, 26, 18, ["#16A34A", "#DC2626", "#FEF3C7"], random.Random(int(x)), (4, 2))
    c.restore()


def shawarma():
    s, c = new("#FFF7ED", "#F5D4AE")
    r = random.Random(7)
    plate(c, 400, 310, 240)
    wrap(c, 380, 250, -.15)
    wrap(c, 410, 345, .1)
    for _ in range(22):
        x, y = 560 + r.uniform(-40, 40), 300 + r.uniform(-90, 90)
        c.save()
        c.translate(x, y)
        c.rotate(r.uniform(0, 3))
        rrect(c, -36, -7, 72, 14, 5)
        vgrad(c, 0, -7, 14, "#FDE68A", "#D97706")
        c.fill()
        c.restore()
    disc(c, 230, 420, 36, "#FFFFFF", "#E5E7EB")
    disc(c, 230, 420, 28, "#F1F5F9", "#E2E8F0")  # garlic dip
    save(s, "shawarma")


def grill():
    s, c = new("#FEF2F2", "#F5CDBE")
    r = random.Random(8)
    plate(c, 400, 310, 240)
    for k, y in enumerate((230, 300, 370)):
        c.move_to(190, y + 20)
        c.line_to(620, y - 20)
        c.set_source_rgba(*hexc("#9CA3AF"))
        c.set_line_width(5)
        c.stroke()
        for j in range(5):
            x = 240 + j * 80
            yy = y + 20 - (x - 190) * 40 / 430
            if k == 1 and j % 2:
                disc(c, x, yy, 26, "#F87171", "#B91C1C")
            else:
                blob(c, x, yy, 30, "#B45309", "#5B2A0A", r, .2, 8, 1.2, .9)
                highlight(c, x - 8, yy - 10, 10, 5, .3)
    for _ in range(14):
        leaf(c, 400 + r.uniform(-170, 170), 310 + r.uniform(-170, 170), 9, r.uniform(0, 6), "#16A34A")
    save(s, "grill")


def pizza():
    s, c = new("#FFF7ED", "#F2D2A9")
    r = random.Random(9)
    shadow(c, 410, 325, 250, 245)
    disc(c, 400, 300, 245, "#7C4A1E", "#5B3412")  # board
    disc(c, 400, 300, 215, "#E9B061", "#B76E2A")
    disc(c, 400, 300, 185, "#D9412F", "#A3261A")
    for _ in range(14):
        blob(c, 400 + r.uniform(-130, 130), 300 + r.uniform(-130, 130), r.uniform(28, 44), "#FFF6DD", "#F2D59B", r, .25)
    for _ in range(9):
        leaf(c, 400 + r.uniform(-140, 140), 300 + r.uniform(-140, 140), 16, r.uniform(0, 6), "#15803D")
    for a in range(4):
        c.move_to(400, 300)
        c.line_to(400 + math.cos(a * TAU / 8) * 215, 300 + math.sin(a * TAU / 8) * 215)
        c.move_to(400, 300)
        c.line_to(400 - math.cos(a * TAU / 8) * 215, 300 - math.sin(a * TAU / 8) * 215)
    c.set_source_rgba(.4, .15, .05, .25)
    c.set_line_width(3)
    c.stroke()
    save(s, "pizza")


def cake_slice(c, x, y, sc, top="#FBCFE8", body="#FFF7ED", layer="#F472B6"):
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    shadow(c, 10, 70, 110, 22, .25)
    c.move_to(-100, 0)
    c.line_to(100, -30)
    c.line_to(100, 60)
    c.line_to(-100, 90)
    c.close_path()
    vgrad(c, 0, -30, 120, body, "#F3D9B1")
    c.fill()
    for k in (25, 50):
        c.move_to(-100, k)
        c.line_to(100, k - 30)
        c.set_source_rgba(*hexc(layer))
        c.set_line_width(8)
        c.stroke()
    c.move_to(-100, 0)
    c.line_to(100, -30)
    c.line_to(60, -60)
    c.line_to(-130, -25)
    c.close_path()
    c.set_source_rgba(*hexc(top))
    c.fill()
    disc(c, -20, -38, 14, "#EF4444", "#991B1B")
    leaf(c, -4, -50, 7, .5, "#15803D")
    c.restore()


def desserts():
    s, c = new("#FDF2F8", "#F6D5E6")
    plate(c, 400, 320, 230)
    cake_slice(c, 330, 280, 1.0)
    cake_slice(c, 480, 360, .85, top="#78350F", body="#FDE68A", layer="#92400E")
    for (x, y, col) in ((560, 220, "#A7F3D0"), (250, 410, "#FDE68A"), (600, 300, "#FBCFE8")):
        disc(c, x, y, 26, col, "#F9A8D4")  # macarons
        disc(c, x, y + 4, 22, "#FFFFFF", sy=.25)
    save(s, "desserts")


def kunafa():
    s, c = new("#FFF7ED", "#F7D6A6")
    r = random.Random(10)
    shadow(c, 410, 320, 250, 240)
    disc(c, 400, 300, 240, "#D4D4D8", "#71717A")  # metal tray
    disc(c, 400, 300, 220, "#FB923C", "#C2410C")
    grains(c, 400, 300, 200, 200, 1400, ["#FDBA74", "#F97316", "#EA580C", "#FED7AA"], r, (7, 1.6))
    grains(c, 400, 300, 120, 120, 220, ["#4ADE80", "#16A34A", "#86EFAC"], r, (4, 3))
    c.move_to(400, 300)
    c.line_to(620, 300)
    c.arc(400, 300, 220, 0, TAU / 8)
    c.close_path()
    c.set_source_rgba(1, 1, 1, .12)
    c.fill()
    save(s, "kunafa")


def drumstick(c, x, y, rot, rnd):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    rrect(c, 40, -9, 50, 18, 9)
    c.set_source_rgba(*hexc("#FEF3C7"))
    c.fill()
    disc(c, 92, -8, 11, "#FFFBEB")
    disc(c, 92, 8, 11, "#FFFBEB")
    blob(c, 0, 0, 52, "#F59E0B", "#9A3412", rnd, .22, 10, 1.15, .85)
    grains(c, 0, 0, 40, 32, 40, ["#FCD34D", "#B45309", "#FDE68A"], rnd, (4, 2.4))
    c.restore()


def chicken():
    s, c = new("#FEF2F2", "#F8D0C2")
    r = random.Random(11)
    shadow(c, 400, 520, 200, 26, .35)
    c.move_to(230, 250)
    c.line_to(570, 250)
    c.line_to(530, 520)
    c.line_to(270, 520)
    c.close_path()
    vgrad(c, 230, 250, 270, "#FFFFFF", "#E5E7EB")
    c.fill()
    for k in range(4):
        c.move_to(262 + k * 92, 252)
        c.line_to(292 + k * 72, 518)
        c.line_to(330 + k * 72, 518)
        c.line_to(306 + k * 92, 252)
        c.close_path()
        c.set_source_rgba(*hexc("#DC2626"))
        c.fill()
    disc(c, 400, 410, 58, "#FFFFFF")
    leaf(c, 400, 410, 30, .4, "#059669")
    for (x, y, rot) in ((300, 230, -2.2), (400, 205, -1.6), (500, 230, -1.0), (350, 250, -1.9), (455, 250, -1.2)):
        drumstick(c, x, y, rot, r)
    save(s, "chicken")


def burger():
    s, c = new("#FFF7ED", "#F7D9B0")
    r = random.Random(12)
    shadow(c, 400, 500, 220, 30, .35)
    disc(c, 400, 450, 190, "#E0A458", "#A0601F", sy=.28)  # bottom bun
    blob(c, 400, 410, 200, "#7C2D12", "#3F1A08", r, .05, 14, 1, .2)  # patty
    c.move_to(200, 380)
    for k in range(9):
        c.curve_to(220 + k * 45, 420, 235 + k * 45, 360, 245 + k * 45, 395)
    c.line_to(605, 370)
    c.line_to(200, 370)
    c.set_source_rgba(*hexc("#22C55E"))
    c.fill()  # lettuce
    rrect(c, 230, 350, 340, 26, 10)
    c.set_source_rgba(*hexc("#FACC15"))
    c.fill()  # cheese
    disc(c, 400, 335, 160, "#EF4444", "#B91C1C", sy=.12)
    c.save()
    c.translate(400, 300)
    c.scale(1, .62)
    c.arc(0, 0, 200, math.pi, TAU)
    c.restore()
    g = cairo.RadialGradient(340, 180, 10, 400, 280, 230)
    g.add_color_stop_rgba(0, *hexc("#F8C471"))
    g.add_color_stop_rgba(1, *hexc("#B5651D"))
    c.set_source(g)
    c.fill()
    grains(c, 400, 230, 150, 50, 40, ["#FFFBEB", "#FEF3C7"], r, (5, 2.4))
    save(s, "burger")


def bowl():
    s, c = new("#F0FDF4", "#CDEBD6")
    r = random.Random(13)
    shadow(c, 410, 320, 240, 235)
    disc(c, 400, 300, 235, "#FFFFFF", "#D1D5DB")
    disc(c, 400, 300, 205, "#F8FAFC")
    secs = [("#22C55E", "#15803D", "leaf"), ("#FB923C", "#C2410C", "dot"), ("#F87171", "#B91C1C", "dot"),
            ("#FDE68A", "#CA8A04", "grain"), ("#A78BFA", "#6D28D9", "dot")]
    for i, (a, b, kind) in enumerate(secs):
        ang = i / 5 * TAU
        cx, cy = 400 + math.cos(ang) * 105, 300 + math.sin(ang) * 105
        if kind == "leaf":
            for k in range(8):
                leaf(c, cx + r.uniform(-30, 30), cy + r.uniform(-30, 30), 28, r.uniform(0, 6), a)
        elif kind == "grain":
            grains(c, cx, cy, 55, 55, 300, [a, b, "#FFF7D6"], r, (4, 2))
        else:
            for k in range(9):
                disc(c, cx + r.uniform(-40, 40), cy + r.uniform(-40, 40), 16, a, b)
    disc(c, 400, 300, 60, "#FEF9C3", "#FDE047")
    disc(c, 400, 300, 28, "#F59E0B", "#B45309")  # egg yolk / dressing
    grains(c, 400, 300, 180, 180, 60, ["#F5F5F4", "#1C1917"], r, (2.4, 2))  # sesame
    save(s, "bowl")


def hotel():
    s, c = new("#EFF6FF", "#D6E4F5")
    r = random.Random(14)
    shadow(c, 410, 330, 320, 210, .25)
    rrect(c, 100, 120, 600, 380, 28)
    vgrad(c, 100, 120, 380, "#FFFFFF", "#EEF2F7")
    c.fill()
    for x in (300, 500):
        c.move_to(x, 140)
        c.line_to(x, 480)
        c.set_source_rgba(0, 0, 0, .07)
        c.set_line_width(4)
        c.stroke()
    croissant_shape(c, 200, 230, .7, -.2)
    disc(c, 200, 390, 70, "#FFFFFF", "#E5E7EB")
    disc(c, 200, 392, 32, "#FCD34D", "#F59E0B")  # egg
    for _ in range(12):
        disc(c, 400 + r.uniform(-60, 60), 230 + r.uniform(-60, 60), 18, r.choice(["#EF4444", "#22C55E", "#F59E0B"]), "#7F1D1D")
    disc(c, 400, 390, 70, "#FEF3C7", "#FDE68A")  # hummus / labneh
    grains(c, 400, 390, 30, 30, 20, ["#15803D", "#B91C1C"], r, (3, 2))
    rrect(c, 540, 170, 120, 120, 16)
    c.set_source_rgba(*hexc("#FB923C"))
    c.fill()
    for _ in range(7):
        disc(c, 600 + r.uniform(-50, 50), 400 + r.uniform(-60, 60), 22, "#7C3AED", "#3B0764")
    save(s, "hotel")


def logos():
    LOGOS.mkdir(parents=True, exist_ok=True)
    palette = ["#059669", "#B45309", "#16A34A", "#DC2626", "#EA580C", "#0F766E", "#DB2777", "#2563EB", "#B91C1C", "#7C3AED"]
    names = ["AB", "MH", "GB", "SS", "GC", "GP", "DS", "FC", "CW", "QC"]
    for i, (col, n) in enumerate(zip(palette, names)):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><defs><linearGradient id="g" x1="0" y1="0" '
               f'x2="1" y2="1"><stop offset="0" stop-color="{col}"/><stop offset="1" stop-color="#064E3B"/></linearGradient>'
               f'</defs><rect width="96" height="96" rx="28" fill="url(#g)"/><path d="M70 18c-22 0-38 12-38 32 0 6 2 11 5 15'
               f' 3-14 12-24 24-30-10 8-17 17-20 30 4 2 8 3 13 3 18 0 22-24 16-50z" fill="#fff" opacity=".18"/>'
               f'<text x="48" y="60" font-family="Inter,Arial" font-size="34" font-weight="800" fill="#fff" '
               f'text-anchor="middle">{n}</text></svg>')
        (LOGOS / f"m{i}.svg").write_text(svg)


if __name__ == "__main__":
    for fn in (machboos, bread, croissant, bakery, rescue_bag, produce, dairy, grocery, shawarma, grill, pizza,
               desserts, kunafa, chicken, burger, bowl, hotel):
        fn()
    logos()
    print("generated", len(list(OUT.glob("*.jpg"))), "images")

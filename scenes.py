"""Siluet sahne çizici: ağ yok, ücretsiz, her seferinde çalışır.
render_scene(spec, path, seed) -> 1080x1920 JPG.
spec = {"setting","palette","time","figures":[{"kind","x","scale","face","pose"}],"extras":[...]}"""
import math, random
from PIL import Image, ImageDraw, ImageFilter

W, H, S = 1080, 1920, 2           # S = süpersampling (kenar yumuşatma)
PALETTES = {                      # (gök üst, gök alt/ufuk)
    "crimson": ((45, 8, 14), (215, 80, 45)),
    "orange":  ((95, 32, 22), (245, 155, 70)),
    "teal":    ((5, 25, 52), (45, 155, 165)),
    "dusk":    ((30, 10, 52), (205, 72, 105)),
    "cold":    ((20, 24, 36), (150, 160, 182)),
    "night":   ((3, 6, 22), (34, 58, 110)),
    "sand":    ((112, 62, 42), (238, 178, 112)),
}
SETTINGS = ("city", "desert", "mountains", "forest", "sea", "room")
KINDS = ("standing", "kneeling", "arms_up", "walking", "reaching", "sitting",
         "hooded", "giant", "horned", "child", "spider")

def mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))
def lighten(c, t=0.55): return mix(c, (255, 255, 255), t)

# ---------------- ortam ----------------
def sky(size, top, bot):
    img = Image.new("RGBA", size); d = ImageDraw.Draw(img)
    for y in range(size[1]):
        d.line([(0, y), (size[0], y)], fill=mix(top, bot, (y / size[1]) ** 1.3) + (255,))
    return img

def glow(img, cx, cy, r, color, strength=0.7):
    k = 8; sm = Image.new("L", (img.width // k, img.height // k), 0)
    ImageDraw.Draw(sm).ellipse([(cx - r) / k, (cy - r) / k, (cx + r) / k, (cy + r) / k], fill=255)
    m = sm.filter(ImageFilter.GaussianBlur(r / k * 0.9)).resize(img.size, Image.BICUBIC)
    layer = Image.new("RGBA", img.size, color + (0,)); layer.putalpha(m.point(lambda v: int(v * strength)))
    return Image.alpha_composite(img, layer)

def disc(d, cx, cy, r, col): d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)

def ridge(rnd, base, amp, step, jag):
    pts, x, y = [], -step, base
    while x <= W * S + step:
        y = max(base - amp, min(base + amp * 0.3, y + rnd.uniform(-jag, jag))); pts.append((x, y)); x += step
    return pts

def draw_setting(img, rnd, setting, pal, tm):
    d = ImageDraw.Draw(img); top, bot = PALETTES[pal]
    cols = [mix(bot, (0, 0, 0), t) for t in (0.50, 0.68, 0.82)]
    gy_top = int(H * 0.80 * S); hz = int(H * 0.60 * S)
    night = tm in ("night", "dusk")
    if setting == "city":
        for li, (base, hmin, hmax, wmin, wmax) in enumerate([(hz + 120*S, 160, 520, 70, 150), (hz + 260*S, 120, 460, 90, 190), (gy_top, 100, 380, 110, 230)]):
            x = -40 * S
            while x < W * S:
                w = rnd.randint(wmin, wmax) * S; h = rnd.randint(hmin, hmax) * S; y0 = base - h
                d.rectangle([x, y0, x + w, base + 400 * S], fill=cols[li])
                r = rnd.random()
                if r < 0.18: d.polygon([(x + w*0.3, y0), (x + w*0.5, y0 - rnd.randint(90, 220)*S), (x + w*0.7, y0)], fill=cols[li])
                elif r < 0.30: d.ellipse([x + w*0.1, y0 - w*0.4, x + w*0.9, y0 + w*0.4], fill=cols[li])
                elif r < 0.42: d.rectangle([x + w*0.35, y0 - 70*S, x + w*0.65, y0], fill=cols[li])
                if night and li >= 1:
                    for _ in range(int(w / S / 14)):
                        wx = x + rnd.randint(8, max(9, int(w / S) - 14)) * S; wy = y0 + rnd.randint(10, max(11, int(h / S) - 20)) * S
                        if rnd.random() < 0.5: d.rectangle([wx, wy, wx + 7*S, wy + 11*S], fill=lighten(bot, 0.25))
                x += w + rnd.randint(-10, 18) * S
        d.rectangle([0, gy_top, W * S, H * S], fill=cols[2])
    elif setting == "desert":
        if rnd.random() < 0.7:
            for _ in range(rnd.randint(1, 3)):
                px = rnd.randint(100, 980) * S; s = rnd.randint(160, 300) * S
                d.polygon([(px - s, hz + 60*S), (px, hz + 60*S - s*0.8), (px + s, hz + 60*S)], fill=cols[0])
        for li, (base, amp) in enumerate([(hz + 90*S, 60), (hz + 230*S, 90), (gy_top, 70)]):
            ph = rnd.uniform(0, 6); f = rnd.uniform(0.002, 0.004) / S
            pts = [(x, base - amp*S*(0.5 + 0.5*math.sin(x*f + ph)) ) for x in range(-20, W*S + 40, 20)]
            d.polygon(pts + [(W*S, H*S), (0, H*S)], fill=cols[li])
    elif setting == "mountains":
        for li, (base, amp, st, jg) in enumerate([(hz + 60*S, 420, 90, 90), (hz + 220*S, 380, 70, 80), (gy_top, 220, 60, 50)]):
            pts = ridge(rnd, base - amp*S//2, amp*S, st*S, jg*S)
            d.polygon(pts + [(W*S + st*S, H*S), (-st*S, H*S)], fill=cols[li])
    elif setting == "forest":
        for li, (base, hmin, hmax) in enumerate([(hz + 120*S, 160, 360), (hz + 260*S, 200, 460), (gy_top + 20*S, 260, 560)]):
            x = -30 * S
            while x < W * S:
                h = rnd.randint(hmin, hmax) * S; w = int(h * rnd.uniform(0.28, 0.4))
                d.polygon([(x, base), (x + w/2, base - h), (x + w, base)], fill=cols[li]); d.rectangle([x + w*0.46, base, x + w*0.54, base + 30*S], fill=cols[li])
                x += int(w * rnd.uniform(0.45, 0.8))
        d.rectangle([0, gy_top, W * S, H * S], fill=cols[2])
    elif setting == "sea":
        d.rectangle([0, hz, W * S, H * S], fill=mix(bot, top, 0.35))
        for i in range(0, 14):
            y = hz + (i * i * 4 + 10) * S; d.line([(0, y), (W * S, y)], fill=mix(bot, top, 0.35 + 0.03 * i), width=2 * S)
        pts = ridge(rnd, int(H * 0.86 * S), 260 * S, 80 * S, 70 * S)
        d.polygon(pts + [(W * S + 80 * S, H * S), (-80 * S, H * S)], fill=cols[2])
    else:  # room: duvar + pencere + ışık huzmesi
        d.rectangle([0, 0, W * S, H * S], fill=mix(top, (0, 0, 0), 0.6))
        d.rectangle([0, gy_top, W * S, H * S], fill=mix(bot, (0, 0, 0), 0.85))
        wx0, wx1, wy0, wy1 = 640 * S, 960 * S, 420 * S, 1000 * S
        d.rectangle([wx0, wy0, wx1, wy1], fill=lighten(bot, 0.35))
        for i in range(1, 3): d.line([(wx0 + (wx1 - wx0) * i / 3, wy0), (wx0 + (wx1 - wx0) * i / 3, wy1)], fill=cols[2], width=10 * S)
        d.line([(wx0, (wy0 + wy1) // 2), (wx1, (wy0 + wy1) // 2)], fill=cols[2], width=10 * S)
        beam = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(beam).polygon([(wx0, wy1), (wx1, wy1), (200 * S, H * S), (-200 * S, H * S)], fill=lighten(bot, 0.3) + (55,))
        img.alpha_composite(beam)
    return img

def extras(img, rnd, ex, pal, tm):
    top, bot = PALETTES[pal]; d = ImageDraw.Draw(img); hz = int(H * 0.60 * S)
    if tm == "day" or "sun" in ex:
        cx, cy, r = rnd.randint(250, 830) * S, rnd.randint(420, 760) * S, rnd.randint(150, 240) * S
        img = glow(img, cx, cy, r * 2, lighten(bot, 0.4), 0.55); d = ImageDraw.Draw(img); disc(d, cx, cy, r, lighten(bot, 0.7))
    if tm == "night" or "moon" in ex:
        cx, cy, r = rnd.randint(250, 830) * S, rnd.randint(300, 640) * S, rnd.randint(110, 170) * S
        img = glow(img, cx, cy, r * 2.2, (200, 215, 255), 0.4); d = ImageDraw.Draw(img); disc(d, cx, cy, r, (232, 238, 255))
        disc(d, cx + r * 0.3, cy - r * 0.2, r * 0.9, mix(top, bot, 0.2)) if "crescent" in ex else None
    if "stars" in ex or tm == "night":
        for _ in range(110):
            x, y, s = rnd.randint(0, W * S), rnd.randint(0, int(H * 0.45 * S)), rnd.randint(1, 3) * S
            d.ellipse([x, y, x + s, y + s], fill=(255, 255, 255, rnd.randint(120, 255)))
    if "birds" in ex:
        for _ in range(rnd.randint(4, 8)):
            x, y, s = rnd.randint(100, 980) * S, rnd.randint(250, 700) * S, rnd.randint(18, 36) * S
            d.line([(x - s, y - s//2), (x, y), (x + s, y - s//2)], fill=(8, 4, 6), width=5 * S)
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    if "fog" in ex:
        for i in range(5):
            y = hz + rnd.randint(-60, 300) * S; od.ellipse([-200 * S, y, (W + 200) * S, y + 160 * S], fill=lighten(bot, 0.5) + (45,))
        ov = ov.filter(ImageFilter.GaussianBlur(40 * S)); img.alpha_composite(ov)
    if "rain" in ex:
        for _ in range(260):
            x, y = rnd.randint(0, W * S), rnd.randint(0, H * S); od.line([(x, y), (x - 26 * S, y + 90 * S)], fill=(220, 230, 255, 70), width=2 * S)
        img.alpha_composite(ov)
    if "embers" in ex:
        for _ in range(90):
            x, y, s = rnd.randint(0, W * S), rnd.randint(int(H * 0.3 * S), int(H * 0.9 * S)), rnd.randint(2, 6) * S
            od.ellipse([x, y, x + s, y + s], fill=(255, rnd.randint(120, 190), 60, 220))
        img.alpha_composite(ov.filter(ImageFilter.GaussianBlur(S)))
    return img

# ---------------- figürler ----------------
def limb(d, a, b, w, col):
    d.line([a, b], fill=col, width=int(w)); r = w / 2
    for p in (a, b): d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)

def person(d, x, gy, h, kind, face, col, ox=0, oy=0, eye=(255, 255, 255), draw_eyes=False):
    x += ox; gy += oy; f = face
    big = kind in ("giant", "horned")
    sw, hw = (0.19 if big else 0.105) * h, (0.14 if big else 0.07) * h
    lw = (0.105 if big else 0.062) * h; hr = (0.052 if big else 0.062) * h
    sy, hy = gy - (0.80 if not big else 0.84) * h, gy - 0.47 * h
    if kind in ("kneeling", "sitting"): hy = gy - 0.28 * h; sy = hy - 0.34 * h
    hx, hy_c = x + (0.01 * h * f), sy - hr * 1.5
    if kind == "hooded":
        d.polygon([(x - 0.09 * h, sy), (x + 0.09 * h, sy), (x + 0.23 * h, gy), (x - 0.23 * h, gy)], fill=col)
        disc(d, hx, sy - 0.04 * h, 0.075 * h, col); hy_c = sy - 0.04 * h
    elif kind == "spider":
        by = gy - 0.55 * h; d.ellipse([x - 0.2 * h, by - 0.13 * h, x + 0.2 * h, by + 0.13 * h], fill=col)
        for s in (-1, 1):
            for i in range(4):
                k = (x + s * (0.16 + 0.1 * i) * h, by - (0.34 - 0.04 * i) * h); foot = (x + s * (0.42 + 0.17 * i) * h, gy)
                limb(d, (x + s * 0.1 * h, by), k, 0.022 * h, col); limb(d, k, foot, 0.016 * h, col)
        if draw_eyes: disc(d, x - 0.05 * h, by - 0.03 * h, 0.014 * h, eye); disc(d, x + 0.05 * h, by - 0.03 * h, 0.014 * h, eye)
        return
    else:
        d.polygon([(x - sw, sy), (x + sw, sy), (x + hw, hy), (x - hw, hy)], fill=col)
        for s in (-1, 1): disc(d, x + s * sw, sy + lw * 0.1, lw * 0.55, col)
        legs = {"walking": [((x + f * 0.15 * h, gy)), ((x - f * 0.15 * h, gy))]}.get(kind, [(x - 0.095 * h, gy), (x + 0.095 * h, gy)])
        if kind == "kneeling":
            limb(d, (x, hy), (x + f * 0.24 * h, gy - 0.27 * h), lw, col); limb(d, (x + f * 0.24 * h, gy - 0.27 * h), (x + f * 0.24 * h, gy), lw * 0.9, col)
            limb(d, (x, hy), (x - f * 0.13 * h, gy - 0.03 * h), lw, col); limb(d, (x - f * 0.13 * h, gy - 0.03 * h), (x - f * 0.34 * h, gy - 0.03 * h), lw * 0.9, col)
        elif kind == "sitting":
            d.rectangle([x - 0.2 * h, gy - 0.28 * h, x + 0.2 * h, gy - 0.25 * h], fill=col); d.rectangle([x - 0.03 * h, gy - 0.25 * h, x + 0.03 * h, gy], fill=col)
            limb(d, (x, hy), (x + f * 0.26 * h, hy), lw, col); limb(d, (x + f * 0.26 * h, hy), (x + f * 0.26 * h, gy), lw * 0.9, col)
        else:
            for s, foot in zip((-1, 1), legs): limb(d, (x + s * hw * 0.55, hy), foot, lw * 1.05, col)
        L = 0.40 * h if not big else 0.46 * h
        if kind == "arms_up":
            for s in (-1, 1): limb(d, (x + s * sw, sy), (x + s * 0.24 * h, sy - 0.30 * h), lw, col)
        elif kind == "reaching":
            limb(d, (x + f * sw, sy), (x + f * (0.42 * h), sy + 0.03 * h), lw, col); limb(d, (x - f * sw, sy), (x - f * (sw + 0.03 * h), sy + L), lw, col)
        elif kind == "kneeling":
            limb(d, (x + f * sw, sy), (x + f * 0.30 * h, sy - 0.10 * h), lw, col); limb(d, (x - f * sw, sy), (x + f * 0.22 * h, sy - 0.04 * h), lw, col)
        elif kind == "walking":
            limb(d, (x + sw, sy), (x + sw + f * 0.10 * h, sy + L * 0.95), lw, col); limb(d, (x - sw, sy), (x - sw - f * 0.10 * h, sy + L * 0.95), lw, col)
        else:
            for s in (-1, 1): limb(d, (x + s * sw, sy), (x + s * (sw + 0.03 * h), sy + L), lw, col)
        d.rectangle([x - 0.02 * h, sy - 0.05 * h, x + 0.02 * h, sy], fill=col)
        disc(d, hx, hy_c, hr, col)
        if kind == "horned":
            for s in (-1, 1): d.polygon([(hx + s * hr * 0.5, hy_c - hr * 0.6), (hx + s * hr * 1.7, hy_c - hr * 3.0), (hx + s * hr * 1.0, hy_c - hr * 0.2)], fill=col)
    if draw_eyes:
        er = max(2, int(hr * 0.17))
        for s in (-1, 1): d.ellipse([hx + f * hr * 0.25 + s * hr * 0.36 - er, hy_c - er, hx + f * hr * 0.25 + s * hr * 0.36 + er, hy_c + er * 1.2], fill=eye)

def draw_figures(img, rnd, figs, pal):
    top, bot = PALETTES[pal]; rim = lighten(bot, 0.55); gy = int(H * 0.90 * S)
    for fg in figs:
        kind = fg["kind"]; h = int(H * 0.27 * S * fg["scale"]); x = int(fg["x"] * W * S)
        if kind == "child": h = int(h * 0.6)
        gyy = gy if h < H * S * 0.6 else int(H * 0.97 * S)
        eye = (255, 70, 60) if kind in ("horned", "spider") else (255, 255, 255)
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        person(d, x, gyy, h, kind, fg["face"], rim + (255,), -5 * S, -4 * S)
        person(d, x, gyy, h, kind, fg["face"], (4, 3, 5, 255), 0, 0, eye + (255,), True)
        img.alpha_composite(layer)
    return img

# ---------------- ana fonksiyon ----------------
def clean(spec, rnd):
    setting = spec.get("setting") if spec.get("setting") in SETTINGS else rnd.choice(SETTINGS[:5])
    pal = spec.get("palette") if spec.get("palette") in PALETTES else rnd.choice(list(PALETTES))
    tm = spec.get("time") if spec.get("time") in ("day", "dusk", "night") else "dusk"
    figs = []
    for f in (spec.get("figures") or [])[:3]:
        try: sc = max(0.4, min(3.2, float(f.get("scale", 1.0)))); xx = max(0.08, min(0.92, float(f.get("x", 0.5))))
        except (TypeError, ValueError): sc, xx = 1.0, 0.5
        figs.append({"kind": f.get("kind") if f.get("kind") in KINDS else "standing", "scale": sc, "x": xx, "face": -1 if f.get("face") in ("left", -1) else 1})
    if not figs: figs = [{"kind": "standing", "scale": 1.2, "x": 0.5, "face": 1}]
    return setting, pal, tm, figs, [e for e in (spec.get("extras") or []) if isinstance(e, str)]

def render_scene(spec, path, seed=0):
    rnd = random.Random(seed); setting, pal, tm, figs, ex = clean(spec or {}, rnd)
    top, bot = PALETTES[pal]; size = (W * S, H * S)
    img = sky(size, top, bot)
    img = extras(img, rnd, [e for e in ex if e in ("sun", "moon", "crescent", "stars")], pal, tm) if False else img
    img = extras(img, rnd, [e for e in ex if e in ("sun", "moon", "crescent", "stars", "birds")] + ([] if ex else []), pal, tm)
    img = draw_setting(img, rnd, setting, pal, tm)
    img = extras(img, rnd, [e for e in ex if e in ("fog", "rain", "embers")], pal, "x") if any(e in ex for e in ("fog", "rain", "embers")) else img
    img = draw_figures(img, rnd, figs, pal).convert("RGB").resize((W, H), Image.LANCZOS)
    vm = Image.new("L", (48, 86)); px = vm.load()
    for y in range(86):
        for x in range(48):
            dd = math.hypot((x - 24) / 24, (y - 43) / 43); px[x, y] = int(max(0, dd - 0.55) * 210)
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, vm.resize((W, H), Image.BICUBIC))
    img.save(path, quality=92)

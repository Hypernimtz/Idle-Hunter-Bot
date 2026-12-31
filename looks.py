"""Pictures of Idle Hunter: the hunt picture, the profile card and everything the look shop sells.

Pure drawing and data. Nothing in here knows about Discord, players or the database, so it can run in a worker thread
and be tried alone. app.py collects the facts (names, numbers, the animal's art) and calls hunt_png() or card_png().

HOW TO ADD A BANNER FROM YOUR OWN PICTURE
  1. Save the picture as  assets/banners/<name>.png  (next to app.py). Best size: 800 x 200, at most 1 MB. Only pictures
     you made or may use. Small letters, digits and _ in the name.
  2. Add ONE line to LOOKS below, for example
         "my_banner": dict(kind="banner", name="My Banner", price=5_000_000, file="my_banner.png"),
  3. Run  python tools/make_art.py  and commit everything. That packs all pictures into art.b64, the one file the panel gets.
  A file that is missing or broken is no problem: the banner is then drawn as the plain meadow.
"""
import base64
import functools
import io
import math
import os
import random
import threading
import unicodedata
import zipfile

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
    OK = True
except Exception:                      # no Pillow: the bot shows text instead of pictures
    OK = False

_HERE = os.path.dirname(os.path.abspath(__file__))


@functools.lru_cache(maxsize=1)
def _art_pack() -> dict:
    """{"emojis/x.png": bytes, ...} from art.b64: all of assets/ in one text file (tools/make_art.py), because the hosting panel
    gets single files and no folders. {} when it is missing or broken."""
    try:
        with open(os.path.join(_HERE, "art.b64"), "rb") as f:
            with zipfile.ZipFile(io.BytesIO(base64.b64decode(f.read()))) as z:
                return {n: z.read(n) for n in z.namelist()}
    except Exception as e:
        print("art.b64 can't be read:", e)
        return {}


def own_art(folder: str) -> dict:
    """{name without .png: bytes} of the owner's pictures in this folder of assets/."""
    return {n[len(folder) + 1:-4]: b for n, b in _art_pack().items() if n.startswith(folder + "/") and n.endswith(".png")}

# ─────────────────────────────────────────────
# THE D100: the owner's picture (assets/pictures/d100.png) with the rolled number on its front face (d100_face.png: the empty face)
# ─────────────────────────────────────────────
_DIGITS = {"0": "01110 10001 10001 10001 10001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
           "2": "01110 10001 00001 00110 01000 10000 11111", "3": "01110 10001 00001 00110 00001 10001 01110",
           "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
           "6": "00110 01000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
           "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100"}
_D100_MID, _D100_FACE = (224, 224), (140, 140)         # the middle of the front face, and where the empty face goes
_D100_HEX = ((-41, -65), (43, -65), (76, 0), (43, 65), (-43, 65), (-76, 0))
_D100_TONES = {"good": ((255, 246, 170), (232, 150, 36), (255, 190, 60)),        # the number from top to bottom, its glow
               "bad": ((255, 200, 170), (214, 70, 60), (235, 70, 70)), "gold": ((255, 255, 225), (255, 196, 40), (255, 214, 90)),
               "break": ((255, 190, 200), (200, 34, 60), (255, 40, 70))}


@functools.lru_cache(maxsize=1)
def _d100_base():
    art = own_art("pictures")
    im = Image.open(io.BytesIO(art["d100"])).convert("RGB")
    im.paste(Image.open(io.BytesIO(art["d100_face"])).convert("RGB"), _D100_FACE)
    return im


def _d100_draw(text: str, tone: str, glow: float = 1.0):
    im = _d100_base().copy()
    top, low, shine = _D100_TONES[tone]
    cell = 9 if len(text) < 3 else 7
    w, (mx, my) = cell * (6 * len(text) - 1), _D100_MID
    x0, y0 = mx - w // 2, my - cell * 7 // 2
    mask = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(mask)
    for i, ch in enumerate(text):
        for r, row in enumerate(_DIGITS[ch].split()):
            for c, bit in enumerate(row):
                if bit == "1":
                    x, y = x0 + (6 * i + c) * cell, y0 + r * cell
                    d.rectangle((x, y, x + cell - 1, y + cell - 1), fill=255)
    if tone != "good":                                 # the front face lights up
        face = Image.new("L", im.size, 0)
        ImageDraw.Draw(face).polygon([(mx + x, my + y) for x, y in _D100_HEX], fill=120 if tone == "gold" else 80)
        im.paste(shine, mask=face.filter(ImageFilter.GaussianBlur(9)))
    if tone == "break":
        rnd, d = random.Random(text), ImageDraw.Draw(im)
        for k in range(9):                             # cracks from the front face to the edge of the die
            a, path = k * math.tau / 9 + rnd.uniform(-.25, .25), []
            for step in range(8):
                b, r = a + rnd.uniform(-.16, .16), 52 + step * 142 / 7
                path.append((int(mx + math.cos(b) * r) // 3 * 3, int(my + math.sin(b) * r) // 3 * 3))
            d.line(path, fill=(16, 8, 30), width=8)
            d.line(path, fill=(255, 120, 140), width=2)
    im.paste(shine, mask=mask.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(255, int(v * .9 * glow))))
    im.paste((58, 16, 40), mask=mask.filter(ImageFilter.MaxFilter(7)))
    ink = Image.new("RGB", (1, im.height), low)
    for y in range(cell * 7):
        ink.putpixel((0, y0 + y), _mix(top, low, y // 3 * 3 / (cell * 7)))
    im.paste(ink.resize(im.size), mask=mask)
    return im


@functools.lru_cache(maxsize=32)
def d100_png(number: int | None, tone: str = "good") -> bytes:
    """The D100 with this number on its front (None or 100 = as the owner drew it). tone: good, bad, gold, break (with cracks)."""
    if number in (None, 100):
        return own_art("pictures")["d100"]
    out = io.BytesIO()
    _d100_draw(str(number), tone).quantize(224, dither=Image.Dither.NONE).save(out, "PNG")
    return out.getvalue()


@functools.lru_cache(maxsize=1)
def d100_spin() -> bytes:
    """Numbers racing over the front face, as a GIF that goes round. It is the same for every roll."""
    frames = [_d100_draw(str(n), "good", .6 + .5 * (i % 2)).resize((336, 336), Image.Resampling.LANCZOS)
              for i, n in enumerate((37, 82, 9, 64, 100, 23, 71, 48, 5, 96))]
    pal = frames[0].quantize(200, dither=Image.Dither.NONE)
    frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    out = io.BytesIO()
    frames[0].save(out, "GIF", save_all=True, append_images=frames[1:], duration=90, loop=0, optimize=False)
    return out.getvalue()


# ─────────────────────────────────────────────
# THE LOOK SHOP: one table
# ─────────────────────────────────────────────
# kind: "banner", "style" (the colors of the card) or "frame".
# price = coins, gems = gems (real money, 100 gems are about 1 US dollar: keep these small), earn = not for sale:
#   "region" finish a region, "myth" beat a Mythical, "myth5" beat 5 different ones, "crown" win a crown,
#   "off" not sold any more (only its buyers see it; do that instead of deleting a line).
#   None of the three: everybody has it.
# A banner is drawn from scene= (a region of SCENES), art= (a pattern of _PATTERNS) or file= (a picture, see the top).
# The key is saved with the player, so never change or reuse one. The order here is the order in the shop.
# A price should stay a goal: about 100 hunts of a beginner for the first, some 10,000 hunts of a top player for the last.
LOOKS = {
    "meadow":       dict(kind="banner", name="Green Meadow", scene="village"),
    "forest_path":  dict(kind="banner", name="Forest Path", scene="forest", price=40_000),
    "paper_hills":  dict(kind="banner", name="Evening Hills", art="hills", price=200_000),
    "snowy_woods":  dict(kind="banner", name="Snowy Woods", scene="woods", price=750_000),
    "desert_sun":   dict(kind="banner", name="Desert Sun", scene="small_desert", price=2_500_000),
    "quiet_coast":  dict(kind="banner", name="Quiet Coast", scene="sunken_coast", price=8_000_000),
    "north_lights": dict(kind="banner", name="Northern Lights", scene="tundra", price=25_000_000),
    "own_banner":   dict(kind="banner", name="Your own picture", art="own", price=50_000_000),       # the player uploads it
    "deep_jungle":  dict(kind="banner", name="Deep Jungle", scene="jungle", price=80_000_000),
    "red_volcano":  dict(kind="banner", name="Red Volcano", scene="volcanic_highlands", price=350_000_000),
    "rainbow_land": dict(kind="banner", name="Rainbow Land", scene="rainbow", price=2_000_000_000),
    "sky_peaks":    dict(kind="banner", name="Sky Peaks", scene="celestial_peaks", price=10_000_000_000),
    "paw_prints":   dict(kind="banner", name="Paw Prints", art="paws", gems=50),
    "falling_star": dict(kind="banner", name="Falling Stars", art="stars", gems=100),
    "old_map":      dict(kind="banner", name="Old Map", art="map", earn="region"),
    "red_eyes":     dict(kind="banner", name="Eyes in the Dark", art="eyes", earn="myth"),
    "royal":        dict(kind="banner", name="Royal Red", art="royal", earn="crown"),
    "champion":     dict(kind="banner", name="Mythical Champion", file="mythic_champion.png", earn="mythall"),
    "xmas_night":   dict(kind="banner", name="Christmas Night", art="xmas", earn="xmas"),
    "new_year":     dict(kind="banner", name="New Year's Sky", art="fireworks", earn="newyear"),

    "night":        dict(kind="style", name="Night", colors=("20242F", "2B3140", "F4F6FB", "A9B3C6", "5FD38D")),
    "paper":        dict(kind="style", name="Old Paper", price=150_000, colors=("EFE2C4", "E0CFA6", "3B2A18", "7A6243", "A4552A")),
    "pine":         dict(kind="style", name="Pine Green", price=1_500_000, colors=("14302A", "1E443A", "EFFAF2", "9CC7B0", "F2C14E")),
    "ocean":        dict(kind="style", name="Deep Ocean", price=15_000_000, colors=("0E2A47", "163C63", "EEF7FF", "93BCE0", "4FD8EB")),
    "ember":        dict(kind="style", name="Ember", price=150_000_000, colors=("2E1414", "471E1A", "FFF1E6", "DDA28C", "FF8A3C")),
    "gold":         dict(kind="style", name="Black and Gold", price=5_000_000_000, colors=("15130E", "2A2415", "FFF3CC", "CDB67A", "FFC93C")),
    "candy":        dict(kind="style", name="Candy", gems=80, colors=("FFE3EF", "FFC9DF", "57203F", "9A5479", "E5488E")),

    "none":         dict(kind="frame", name="No frame"),
    "wood":         dict(kind="frame", name="Wood", price=75_000, colors=("6B4423", "9C6B3C", "3E2612")),
    "rope":         dict(kind="frame", name="Rope", price=1_000_000, colors=("8A6A3A", "D9B77A", "5A4322")),
    "silver":       dict(kind="frame", name="Silver", price=30_000_000, colors=("8D99A8", "E6EDF5", "4D5866")),
    "gold_frame":   dict(kind="frame", name="Gold", price=1_000_000_000, colors=("B8860B", "FFE38A", "6E4F05")),
    "leaves":       dict(kind="frame", name="Leaves", gems=60, colors=("2F6B3A", "7CC46B", "1B3F23")),
    "claws":        dict(kind="frame", name="Claw Marks", earn="myth5", colors=("3A1220", "D23B4F", "160609")),
}
KINDS = ("banner", "style", "frame")
DEFAULT = {"banner": "meadow", "style": "night", "frame": "none"}


def is_free(key: str) -> bool:
    it = LOOKS[key]
    return not (it.get("price") or it.get("gems") or it.get("earn"))


# ─────────────────────────────────────────────
# SMALL TOOLS
# ─────────────────────────────────────────────

def _rgb(h) -> tuple:
    h = int(h, 16) if isinstance(h, str) else int(h)
    return h >> 16 & 255, h >> 8 & 255, h & 255


def _mix(a, b, t: float) -> tuple:
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


@functools.lru_cache(maxsize=64)
def _font(size: int, wide: bool = False):
    """The font inside Pillow. wide=True: a font of the system with more letters (Cyrillic, Greek ...), or None."""
    if not wide:
        return ImageFont.load_default(size=size)
    for name in ("DejaVuSans.ttf", "NotoSans-Regular.ttf", "FreeSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return None


@functools.lru_cache(maxsize=4096)
def _has(ch: str, wide: bool = False) -> bool:
    f = _font(24, wide)
    if f is None:
        return False
    if ch == " ":
        return True
    got = f.getmask(ch)
    return got.getbbox() is not None and bytes(got) != bytes(f.getmask("\U000F0000"))


def clean(text: str, spare: str = "") -> tuple:
    """(text, wide): the text with only what the font can draw. Fancy letters become plain ones, emoji go away. When most
    of a name can't be drawn (Chinese letters on a Pi without such a font), `spare` is used: a Discord user name is always plain."""
    s = unicodedata.normalize("NFKC", str(text or ""))
    s = " ".join("".join(c if c.isprintable() else " " for c in s).split())
    want = sum(c.isalnum() for c in s)
    for wide in (False, True):
        out = " ".join("".join(c for c in s if _has(c, wide)).split())
        if out and sum(c.isalnum() for c in out) >= max(1, want * .7):
            return out, wide
    return (clean(spare)[0] if spare else "", False)


def _fit(d, text: str, width: float, size: int, least: int, wide: bool = False, bold: int = 0):
    """(font, text): the biggest size up to `size` that fits; at the smallest one the end is cut off with dots."""
    while size > least and d.textlength(text, font=_font(size, wide)) + 2 * bold > width:
        size -= 2
    f = _font(size, wide)
    if d.textlength(text, font=f) + 2 * bold > width:
        while text and d.textlength(text + "...", font=f) + 2 * bold > width:
            text = text[:-1]
        text = text.rstrip() + "..."
    return f, text


def _write(d, xy, text: str, font, fill, bold: int = 1, anchor: str = "ls", shadow=None) -> None:
    if shadow:
        d.text((xy[0] + 2, xy[1] + 2), text, font=font, fill=shadow, anchor=anchor, stroke_width=bold, stroke_fill=shadow)
    d.text(xy, text, font=font, fill=fill, anchor=anchor, stroke_width=bold, stroke_fill=fill)


def _wrap(d, text: str, width: float, font, bold: int) -> list:
    lines = [""]
    for word in text.split():
        t = (lines[-1] + " " + word).strip()
        if lines[-1] and d.textlength(t, font=font) + 2 * bold > width:
            lines.append(word)
        else:
            lines[-1] = t
    return lines


def _coin(d, x: float, y: float, r: float, fill) -> None:
    """The money sign of the game: a diamond in a diamond."""
    d.polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], outline=fill, width=max(2, int(r * .22)))
    k = r * .45
    d.polygon([(x, y - k), (x + k, y), (x, y + k), (x - k, y)], fill=fill)


def _star(d, x: float, y: float, r: float, fill, points: int = 5, inner: float = .45, turn: float = -90) -> None:
    d.polygon([(x + (r if i % 2 == 0 else r * inner) * math.cos(math.radians(turn + i * 180 / points)),
                y + (r if i % 2 == 0 else r * inner) * math.sin(math.radians(turn + i * 180 / points))) for i in range(points * 2)], fill=fill)


def _paw(d, x: float, y: float, r: float, fill) -> None:
    for dx, dy, k in ((0, .3, .55), (-.75, -.25, .26), (-.28, -.7, .28), (.28, -.7, .28), (.75, -.25, .26)):
        d.ellipse([x + (dx - k) * r, y + (dy - k) * r, x + (dx + k) * r, y + (dy + k) * r], fill=fill)


def _crown(d, x: float, y: float, r: float, fill) -> None:
    d.polygon([(x - r, y + r * .6), (x - r, y - r * .5), (x - r * .5, y), (x, y - r * .8), (x + r * .5, y), (x + r, y - r * .5), (x + r, y + r * .6)], fill=fill)


def _png(im, limit: int = 150_000) -> bytes:
    """As a PNG of at most about `limit` bytes: a big one goes down to 256 colors."""
    buf = io.BytesIO()
    im.save(buf, "PNG", compress_level=4)
    if buf.tell() > limit:
        buf = io.BytesIO()
        im.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(buf, "PNG", compress_level=6)
    return buf.getvalue()


# ─────────────────────────────────────────────
# REGION SCENES
# ─────────────────────────────────────────────
# sky (top, bottom), far hills, near hills, ground, plants; what stands there, what hangs in the sky, what is in the air
SCENES = {
    "village":            dict(sky=("6EC1F2", "DDF3FA"), far="8FC79A", mid="5FA85C", ground="4B8F45", plant="2F6B3A", prop="round", light="sun", air="clouds"),
    "forest":             dict(sky=("7FC3D8", "E3F2D8"), far="6FA582", mid="3F7F55", ground="35683F", plant="1F4A32", prop="pine", light="sun", air="clouds"),
    "woods":              dict(sky=("8FB4D6", "EAF3FA"), far="B9CFDF", mid="93B2C8", ground="E9F2F8", plant="2D5A5A", prop="pine", light="", air="snow"),
    "small_desert":       dict(sky=("F59E58", "FCE7B2"), far="D98E5A", mid="E0AE68", ground="D3994F", plant="5B7A3C", prop="cactus", light="sun", air=""),
    "sunken_coast":       dict(sky=("4FA3D9", "FBE3C0"), far="3F88B5", mid="2F739F", ground="E2CD98", plant="3C7A58", prop="palm", light="sun", air="clouds", sea=True),
    "tundra":             dict(sky=("0F1E45", "3E6C93"), far="7FA3C4", mid="A9C6DE", ground="E4EEF7", plant="23405A", prop="pine", light="moon", air="aurora"),
    "jungle":             dict(sky=("5FB08A", "D8EDB4"), far="4B9468", mid="2A7348", ground="245C38", plant="123D26", prop="palm", light="sun", air=""),
    "swamp":              dict(sky=("5A6B57", "B9BE8C"), far="6D7C59", mid="4E6143", ground="3E4E33", plant="232F22", prop="bare", light="moon", air="fireflies"),
    "volcanic_highlands": dict(sky=("3A1220", "E8622C"), far="4A2430", mid="33191F", ground="271518", plant="160B0E", prop="bare", light="", air="embers", peak=True),
    "cursed_ruins":       dict(sky=("2B2450", "8D6FA8"), far="5A4B7A", mid="463A60", ground="3A3A44", plant="1F1B2C", prop="ruin", light="moon", air="fireflies"),
    "halloween_land":     dict(sky=("23123F", "E8792E"), far="4A2A63", mid="331C49", ground="2A1838", plant="140A1E", prop="bare", light="moon", air="stars"),
    "rainbow":            dict(sky=("76B8F5", "FBE4F2"), far="9FD6C8", mid="6FC4A0", ground="54AE88", plant="3A7F92", prop="round", light="", air="rainbow"),
    "abyssal_depths":     dict(sky=("04142E", "14587E"), far="0F3E5E", mid="0B2F4A", ground="0A2438", plant="061726", prop="coral", light="", air="bubbles"),
    "celestial_peaks":    dict(sky=("3A3C8C", "F4C6DD"), far="A7A3DC", mid="C9C6EE", ground="ECEAFB", plant="5D5FA6", prop="crystal", light="moon", air="stars", peak=True),
}


def _ridge(rnd, w: int, base: float, high: float, wild: float) -> list:
    a, b, c = (rnd.random() * 6.28 for _ in range(3))
    return [(x, base - high * (.55 * math.sin(x / w * 5 * wild + a) + .3 * math.sin(x / w * 11 * wild + b) + .15 * math.sin(x / w * 23 * wild + c)))
            for x in range(-20, w + 40, 20)]


def _plant(d, kind: str, x: float, y: float, h: float, c, c2, rnd) -> None:
    """One tree (or what a region has instead), standing on (x, y), h high."""
    if kind == "pine":
        d.rectangle([x - h * .04, y - h * .2, x + h * .04, y], fill=c)
        for i in range(4):
            t, half = y - h + i * h * .2, h * (.13 + .075 * i)
            d.polygon([(x, t), (x + half, t + h * .32), (x - half, t + h * .32)], fill=c if i % 2 else _mix(c, c2, .25))
    elif kind == "round":
        d.rectangle([x - h * .05, y - h * .45, x + h * .05, y], fill=c)
        for dx, dy, r, k in ((-.2, -.55, .23, 0), (.2, -.55, .23, 0), (0, -.74, .28, .18), (0, -.5, .25, .1)):
            d.ellipse([x + (dx - r) * h, y + (dy - r) * h, x + (dx + r) * h, y + (dy + r) * h], fill=_mix(c, c2, k))
    elif kind == "palm":
        lean = h * .16 * rnd.choice((-1, 1))
        d.line([(x, y), (x + lean * .4, y - h * .45), (x + lean, y - h * .82)], fill=c, width=max(3, int(h * .07)), joint="curve")
        tx, ty = x + lean, y - h * .82
        for a in (-200, -165, -125, -60, -15, 20):
            ex, ey = tx + math.cos(math.radians(a)) * h * .42, ty + math.sin(math.radians(a)) * h * .2 + h * .12
            mx, my = (tx + ex) / 2, (ty + ey) / 2 - h * .15
            d.polygon([(tx, ty), (mx, my - h * .05), (ex, ey), (mx, my + h * .06)], fill=c)
    elif kind == "cactus":
        r = h * .09
        d.rounded_rectangle([x - r, y - h * .8, x + r, y + 4], radius=r, fill=c)
        for s, up in ((-1, .5), (1, .62)):
            d.line([(x, y - h * (up - .16)), (x + s * h * .24, y - h * (up - .16)), (x + s * h * .24, y - h * up)], fill=c, width=int(r * 1.5), joint="curve")
    elif kind == "bare":
        d.line([(x, y), (x + h * .03, y - h * .5), (x - h * .04, y - h * .9)], fill=c, width=max(3, int(h * .07)), joint="curve")
        for dy, ex, ey in ((.45, .3, .75), (.5, -.32, .78), (.68, .22, .98), (.7, -.2, 1.0)):
            d.line([(x, y - h * dy), (x + h * ex, y - h * ey)], fill=c, width=max(2, int(h * .035)))
    elif kind == "ruin":
        for i in range(rnd.choice((1, 2))):
            px, ph = x + i * h * .3, h * rnd.uniform(.4, .85)
            d.rectangle([px - h * .08, y - ph, px + h * .08, y], fill=c)
            d.rectangle([px - h * .12, y - ph - h * .06, px + h * .12, y - ph], fill=_mix(c, c2, .3))
            d.rectangle([px - h * .12, y - h * .05, px + h * .12, y], fill=_mix(c, c2, .2))
    elif kind == "coral":
        for a in (-135, -112, -90, -68, -45):
            ex, ey = x + math.cos(math.radians(a)) * h * .5, y + math.sin(math.radians(a)) * h * .8
            d.line([(x, y), (x + (ex - x) * .3, y - h * .3), (ex, ey)], fill=c, width=max(3, int(h * .08)), joint="curve")
            d.ellipse([ex - h * .07, ey - h * .07, ex + h * .07, ey + h * .07], fill=c)
    elif kind == "crystal":
        for dx, k, t in ((-.16, .55, 0), (.16, .65, .3), (0, 1, .15)):
            px, ph, half = x + dx * h, h * k, h * .11
            d.polygon([(px - half, y), (px - half, y - ph * .75), (px, y - ph), (px + half, y - ph * .75), (px + half, y)], fill=_mix(c, c2, t))
            d.polygon([(px, y), (px, y - ph), (px + half, y - ph * .75), (px + half, y)], fill=_mix(c, c2, t + .25))


def _sky(w: int, h: int, top, bottom):
    strip = Image.new("RGB", (1, h))
    strip.putdata([_mix(top, bottom, y / max(1, h - 1)) for y in range(h)])
    return strip.resize((w, h), Image.Resampling.NEAREST)


@functools.lru_cache(maxsize=6)
def _scene(region: str, w: int, h: int, clear: bool = True):
    """A region as a picture. Drawn at double size and shrunk, so the edges are smooth. The last few are kept. Shared: copy first.
    clear=True leaves the middle free of trees (an animal stands there)."""
    s = SCENES.get(region) or SCENES["village"]
    W, H = w * 2, h * 2
    rnd = random.Random(f"{region}:{w}:{h}")
    top, low = _rgb(s["sky"][0]), _rgb(s["sky"][1])
    horizon = int(H * (.70 if clear else .82))
    im = Image.new("RGB", (W, H), low)
    im.paste(_sky(W, horizon, top, low), (0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    air, light = s["air"], s["light"]
    if light:
        lx, ly, r = W * (.445 if clear else .82), H * (.14 if clear else .2), H * (.06 if clear else .085)
        glow = (255, 240, 190) if light == "sun" else (225, 235, 255)
        for k in (3.2, 2.4, 1.7):
            d.ellipse([lx - r * k, ly - r * k, lx + r * k, ly + r * k], fill=glow + (26,))
        d.ellipse([lx - r, ly - r, lx + r, ly + r], fill=glow + (255,))
    if air == "stars" or region in ("tundra", "cursed_ruins"):
        for _ in range(60):
            x, y, r = rnd.random() * W, rnd.random() * horizon * .8, rnd.choice((1.5, 2, 3))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(110, 230)))
    if air == "aurora":
        for i, c in enumerate(((90, 240, 170), (80, 200, 230), (170, 120, 240))):
            pts = _ridge(rnd, W, H * (.2 + .07 * i), H * .07, .8)
            for k in range(6):
                d.line([(x, y + k * H * .02) for x, y in pts], fill=c + (62 - k * 9,), width=int(H * .03), joint="curve")
    if air == "rainbow":
        for i, c in enumerate(("F25C5C", "F7A541", "F9E04B", "6CCB6A", "4FA3E3", "8B6AD6")):
            r = H * (.80 - i * .035)
            d.arc([W * .5 - r * 1.15, H * .82 - r, W * .5 + r * 1.15, H * .82 + r], 180, 360, fill=_rgb(c) + (200,), width=int(H * .037))
    if air == "clouds":
        for _ in range(4):
            x, y, r = rnd.random() * W * .75, rnd.uniform(.08, .3) * H, H * rnd.uniform(.03, .055)
            for dx, k in ((-1.5, .8), (-.4, 1.2), (.8, 1), (1.8, .7)):
                d.ellipse([x + (dx - k) * r, y - k * r, x + (dx + k) * r, y + k * r * .7], fill=(255, 255, 255, 205))
    far, mid, ground, plant = (_rgb(s[k]) for k in ("far", "mid", "ground", "plant"))
    if s.get("peak"):
        for cx, k in ((.24, .75), (.7, 1.0)):
            px, ph, half = W * cx, horizon - H * .46 * k, W * .22 * k
            d.polygon([(px - half, horizon), (px - half * .12, ph), (px + half * .12, ph), (px + half, horizon)], fill=far)
            tip = (255, 140, 50) if region == "volcanic_highlands" else (250, 250, 255)
            d.polygon([(px - half * .12, ph), (px + half * .12, ph), (px + half * .3, ph + H * .1), (px + half * .1, ph + H * .06),
                       (px - half * .05, ph + H * .12), (px - half * .27, ph + H * .08)], fill=tip)
    if s.get("sea"):
        d.rectangle([0, horizon - H * .16, W, horizon + H * .06], fill=far)
        for _ in range(26):
            x, y = rnd.random() * W, horizon - H * rnd.uniform(0, .14)
            d.line([(x, y), (x + rnd.uniform(20, 70), y)], fill=(255, 255, 255, 95), width=3)
    else:
        d.polygon(_ridge(rnd, W, horizon - H * .12, H * .07, 1) + [(W + 40, H), (-20, H)], fill=far)
        for _ in range(11):                                                       # the trees far away
            _plant(d, s["prop"], rnd.random() * W, horizon + H * .02, H * rnd.uniform(.1, .17), _mix(mid, plant, .35), mid, rnd)
        d.polygon(_ridge(rnd, W, horizon - H * .015, H * .025, 1.3) + [(W + 40, H), (-20, H)], fill=mid)
    d.polygon(_ridge(rnd, W, horizon + H * .055, H * .014, 1.7) + [(W + 40, H), (-20, H)], fill=ground)
    tuft = _mix(ground, plant, .35)
    for _ in range(70):
        x, y = rnd.random() * W, rnd.uniform(horizon + H * .09, H)
        r = 6 + (y - horizon) / H * 22
        d.line([(x - r * .5, y - r), (x, y), (x + r * .5, y - r)], fill=tuft, width=3)
    spots = (-.01, .06, .13, .9, .97) if clear else (.02, .1, .17, .31, .52, .66, .79, .9, .98)
    for x in spots:                                                               # the big ones near you, at the sides
        big = rnd.uniform(.42, .72) if clear else rnd.uniform(.3, .62)
        _plant(d, s["prop"], x * W, horizon + H * rnd.uniform(.05, .13), H * big, plant, mid, rnd)
    if air == "snow":
        for _ in range(90):
            x, y, r = rnd.random() * W, rnd.random() * H, rnd.choice((3, 4, 6))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 215))
    elif air in ("fireflies", "embers", "bubbles"):
        c = {"fireflies": (240, 250, 130), "embers": (255, 165, 60), "bubbles": (190, 235, 255)}[air]
        for _ in range(34):
            x, y, r = rnd.random() * W, rnd.random() * H * .9, rnd.choice((4, 5, 8))
            if air == "bubbles":
                d.ellipse([x - r * 1.6, y - r * 1.6, x + r * 1.6, y + r * 1.6], outline=c + (170,), width=3)
            else:
                d.ellipse([x - r * 2.4, y - r * 2.4, x + r * 2.4, y + r * 2.4], fill=c + (45,))
                d.ellipse([x - r, y - r, x + r, y + r], fill=c + (230,))
    return im.reduce(2)


# ─────────────────────────────────────────────
# BANNERS
# ─────────────────────────────────────────────

def _p_hills(d, W, H, rnd) -> None:
    for i, c in enumerate(("F6B26B", "E8875B", "C45E5E", "8E4468", "5A335F", "352248")):
        d.polygon(_ridge(rnd, W, H * (.36 + .13 * i), H * .08, 1 + i * .2) + [(W + 40, H), (-20, H)], fill=_rgb(c))


def _p_paws(d, W, H, rnd) -> None:
    for i in range(11):
        x, y = (i + .5) * W / 11, H * (.36 if i % 2 else .66)
        _paw(d, x, y, H * .13, (255, 255, 255, 60))
        _paw(d, x, y - 4, H * .11, (255, 226, 170, 235))


def _p_stars(d, W, H, rnd) -> None:
    for _ in range(110):
        x, y, r = rnd.random() * W, rnd.random() * H, rnd.choice((1.5, 2, 3))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(90, 230)))
    for fx, fy, k in ((.18, .5, 1), (.44, .3, .7), (.67, .62, .85), (.88, .34, 1.1)):
        x, y = fx * W, fy * H
        for i in range(12):
            t = i / 12
            r = H * .035 * k * (1 - t)
            px, py = x + t * H * .8 * k, y - t * H * .42 * k
            d.ellipse([px - r, py - r, px + r, py + r], fill=(255, 226, 150, int(150 * (1 - t))))
        _star(d, x, y, H * .085 * k, (255, 236, 170, 255))


def _p_map(d, W, H, rnd) -> None:
    ink = (122, 84, 46)
    for i in range(1, 12):
        d.line([(i * W / 12, 0), (i * W / 12, H)], fill=ink + (45,), width=2)
    for i in range(1, 4):
        d.line([(0, i * H / 4), (W, i * H / 4)], fill=ink + (45,), width=2)
    for cx, cy, r in ((.16, .55, .3), (.52, .42, .36), (.84, .6, .28)):
        pts = [(cx * W + math.cos(a / 14 * 6.283) * r * H * rnd.uniform(1.2, 1.8), cy * H + math.sin(a / 14 * 6.283) * r * H * rnd.uniform(.75, 1.1))
               for a in range(14)]
        d.polygon(pts, fill=(201, 168, 112, 255), outline=ink + (255,), width=5)
    path = [(.17, .56), (.27, .4), (.38, .62), (.5, .42), (.63, .58), (.74, .44), (.84, .6)]
    pts = [(x * W, y * H) for x, y in path]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        for i in range(5):
            a, b = i / 5, i / 5 + .11
            d.line([(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a), (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b)], fill=(178, 52, 40, 255), width=9)
    x, y, r = pts[-1][0], pts[-1][1], H * .08
    for s in (1, -1):
        d.line([(x - r, y - r * s), (x + r, y + r * s)], fill=(178, 40, 32, 255), width=16)
    x, y, r = W * .36, H * .2, H * .14
    _star(d, x, y, r, ink + (255,), 4, .28)
    d.ellipse([x - r * .75, y - r * .75, x + r * .75, y + r * .75], outline=ink + (255,), width=4)


def _p_eyes(d, W, H, rnd) -> None:
    for i in range(16):
        _plant(d, "bare", rnd.random() * W, H * 1.02, H * rnd.uniform(.6, 1), (10, 10, 18), (28, 26, 44), rnd)
    for fx, fy, k in ((.13, .42, .7), (.33, .62, 1), (.57, .36, 1.3), (.76, .64, .8), (.92, .4, .6)):
        for s in (-1, 1):
            x, y, r = fx * W + s * H * .1 * k, fy * H, H * .055 * k
            d.ellipse([x - r * 2.2, y - r * 2.2, x + r * 2.2, y + r * 2.2], fill=(255, 60, 40, 40))
            d.polygon([(x - r * 1.5, y - r * .5 * -s), (x, y - r * .8), (x + r * 1.5, y - r * .5 * s), (x, y + r * .8)], fill=(255, 84, 56, 255))
            d.ellipse([x - r * .22, y - r * .7, x + r * .22, y + r * .7], fill=(30, 4, 4, 255))


def _p_royal(d, W, H, rnd) -> None:
    for i in range(14):
        for j in range(4):
            x, y = (i + (j % 2) * .5) * W / 13, (j + .5) * H / 4
            _crown(d, x, y, H * .055, (244, 196, 72, 70))
    for y in (H * .06, H * .94):
        d.line([(0, y), (W, y)], fill=(244, 196, 72, 255), width=8)
    _crown(d, W * .5, H * .5, H * .24, (110, 14, 32, 255))
    _crown(d, W * .5, H * .49, H * .21, (250, 206, 84, 255))
    for dx in (-.5, 0, .5):
        d.ellipse([W * .5 + dx * H * .21 - 8, H * .56 - 8, W * .5 + dx * H * .21 + 8, H * .56 + 8], fill=(196, 40, 60, 255))


# art name: (color at the top, at the bottom, what is drawn on it)
def _p_xmas(d, W, H, rnd) -> None:
    d.polygon(_ridge(rnd, W, H * .8, H * .1, 1) + [(W + 40, H), (-20, H)], fill=(196, 212, 236))
    for i in range(15):
        x, y, s = (i + .5) * W / 15 + rnd.uniform(-20, 20), H * rnd.uniform(.86, .96), H * rnd.uniform(.3, .55)
        for k in range(3):
            top, wide = y - s + k * s * .24, s * (.16 + k * .09)
            d.polygon([(x, top), (x - wide, top + s * .42), (x + wide, top + s * .42)], fill=(24 + k * 6, 84 + k * 12, 66 + k * 6))
            d.polygon([(x, top), (x - wide * .4, top + s * .17), (x + wide * .4, top + s * .17)], fill=(240, 246, 254))
        for k in range(6):
            q = rnd.uniform(.35, .9)
            bx, by = x + rnd.uniform(-.2, .2) * s * q, y - s + s * q
            d.ellipse([bx - 9, by - 9, bx + 9, by + 9],
                      fill=rnd.choice(((229, 72, 77), (255, 201, 60), (74, 168, 255))))
    d.polygon(_ridge(rnd, W, H * .95, H * .04, 1.6) + [(W + 40, H), (-20, H)], fill=(240, 246, 254))
    for _ in range(130):
        x, y, r = rnd.random() * W, rnd.random() * H, rnd.choice((3, 4, 5))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 220))


def _p_fireworks(d, W, H, rnd) -> None:
    for fx, fy, k, c in ((.1, .4, .8, (229, 72, 77)), (.28, .62, .55, (95, 211, 141)), (.46, .36, 1, (255, 201, 60)),
                         (.67, .6, .65, (74, 168, 255)), (.86, .38, .9, (214, 130, 255))):
        for i in range(16):
            a = i * math.tau / 16
            for j in range(3, 13):
                r, t = H * .02 * k * (j / 12 + .4), j / 12
                x, y = fx * W + math.cos(a) * H * .42 * k * t, fy * H + math.sin(a) * H * .42 * k * t + H * .05 * t * t
                d.ellipse([x - r, y - r, x + r, y + r], fill=(_mix(c, (255, 255, 255), .6) if j > 10 else c) + (int(90 + 165 * t),))
    d.polygon(_ridge(rnd, W, H * .95, H * .07, 2) + [(W + 40, H), (-20, H)], fill=(10, 12, 28))


def _p_own(d, W, H, rnd) -> None:
    """The sample in the shop, as long as the player has no picture of their own there."""
    for x in range(0, W, 96):
        d.rectangle([x, H - 376, x + 55, H - 369], fill=(255, 255, 255, 150))
        d.rectangle([x, H - 24, x + 55, H - 17], fill=(255, 255, 255, 150))
    for i, word in enumerate(("YOUR", "PICTURE")):
        _pix(d, 480, H - 280 + i * 128, word, 16, (255, 255, 255, 255), (12, 14, 20, 255))


_PATTERNS = {"own": ("3E5C8A", "6FA8A0", _p_own), "xmas": ("0E1640", "4A5E9C", _p_xmas), "fireworks": ("080A22", "30296A", _p_fireworks), "hills": ("FCE1A8", "F2A65E", _p_hills), "paws": ("7A4A2E", "C07B45", _p_paws), "stars": ("0B1038", "46307E", _p_stars),
             "map": ("EAD5A6", "DCC08A", _p_map), "eyes": ("0A0C1C", "2C2348", _p_eyes), "royal": ("8E1530", "5E0C22", _p_royal)}


@functools.lru_cache(maxsize=6)
def banner(key: str, w: int, h: int):
    """A banner of the look shop, w x h. Shared: copy before drawing on it."""
    it = LOOKS.get(key) or LOOKS["meadow"]
    if it.get("file"):
        try:
            with Image.open(io.BytesIO(own_art("banners")[it["file"][:-4]])) as src:
                if src.width * src.height > 4_000_000:
                    raise ValueError("too big")
                src = src.convert("RGB")
            f = max(w / src.width, h / src.height)
            src = src.resize((max(w, round(src.width * f)), max(h, round(src.height * f))), Image.Resampling.LANCZOS)
            x, y = (src.width - w) // 2, (src.height - h) // 2
            return src.crop((x, y, x + w, y + h))
        except Exception:
            return _scene("village", w, h, False)
    if it.get("art") in _PATTERNS:
        top, low, draw = _PATTERNS[it["art"]]
        im = _sky(w * 2, h * 2, _rgb(top), _rgb(low))
        draw(ImageDraw.Draw(im, "RGBA"), w * 2, h * 2, random.Random(key))
        return im.reduce(2)
    return _scene(it.get("scene", "village"), w, h, False)


# ─────────────────────────────────────────────
# FRAMES
# ─────────────────────────────────────────────

FRAME_W = 16


@functools.lru_cache(maxsize=3)
def _frame(key: str, w: int, h: int):
    """A frame as a see-through picture, or None."""
    it = LOOKS.get(key) or {}
    if not it.get("colors"):
        return None
    a, b, c = (_rgb(x) for x in it["colors"])
    k = 2
    W, H, F = w * k, h * k, FRAME_W * k
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rnd = random.Random(key)

    def bars(fill, x0, x1):                                       # a band all the way round, from x0 to x1 pixels inside
        for box in ([x0, x0, W - x0, x1], [x0, H - x1, W - x0, H - x0], [x0, x0, x1, H - x0], [W - x1, x0, W - x0, H - x0]):
            d.rectangle(box, fill=fill + (255,))
    bars(a, 0, F)
    if key == "wood":
        for _ in range(130):
            long, off, t = rnd.randint(60, 260), rnd.randint(5, F - 5), _mix(a, rnd.choice((b, c)), rnd.uniform(.2, .7)) + (255,)
            x, y = rnd.randint(0, W), rnd.randint(0, H)
            d.line([(x, off), (x + long, off)] if rnd.random() < .5 else [(x, H - off), (x + long, H - off)], fill=t, width=3)
            d.line([(off, y), (off, y + long)] if rnd.random() < .5 else [(W - off, y), (W - off, y + long)], fill=t, width=3)
        for x in (F / 2, W - F / 2):
            for y in (F / 2, H - F / 2):
                d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=c + (255,))
    elif key == "rope":
        n = F * .9
        for i in range(int(W / n) + 1):
            for y in (0, H - F):
                d.polygon([(i * n, y + F), (i * n + n * .45, y + F), (i * n + n, y), (i * n + n * .55, y)], fill=b + (255,))
        for i in range(int(H / n) + 1):
            for x in (0, W - F):
                d.polygon([(x, i * n + n), (x, i * n + n * .55), (x + F, i * n), (x + F, i * n + n * .45)], fill=b + (255,))
    elif key == "leaves":
        for i in range(0, 2 * (W + H), 30):
            x, y = ((i, F * .5) if i < W else (W - F * .5, i - W) if i < W + H else (i - W - H, H - F * .5) if i < 2 * W + H else (F * .5, i - 2 * W - H))
            r, turn = F * rnd.uniform(.5, .75), rnd.random() * 6.28
            tip = (x + math.cos(turn) * r, y + math.sin(turn) * r)
            tail = (x - math.cos(turn) * r, y - math.sin(turn) * r)
            side = (math.sin(turn) * r * .45, -math.cos(turn) * r * .45)
            d.polygon([tip, (x + side[0], y + side[1]), tail, (x - side[0], y - side[1])], fill=_mix(a, b, rnd.random()) + (255,))
            d.line([tip, tail], fill=c + (255,), width=2)
    elif key == "claws":
        for x0, y0, sx, sy in ((0, 0, 1, 1), (W, 0, -1, 1)):
            for i in range(3):
                off = i * F * 1.15
                d.polygon([(x0 + sx * (F * .3 + off), y0 + sy * F * .2), (x0 + sx * (F * 1.1 + off), y0 + sy * F * .2),
                           (x0 + sx * (F * 3.4 + off), y0 + sy * F * 4.6)], fill=b + (255,))
    else:                                                          # metal: light on one half, dark on the other
        bars(b, 4, F // 2 - 2)
        for x in (F * .9, W - F * .9):
            for y in (F * .9, H - F * .9):
                _star(d, x, y, F * .8, b + (255,), 4, .4)
                _star(d, x, y, F * .42, c + (255,), 4, .4)
    bars(c, F - 4, F)
    bars(c, 0, 3)
    return im.reduce(2)


# ─────────────────────────────────────────────
# THE HUNT PICTURE
# ─────────────────────────────────────────────

HUNT_W, HUNT_H = 720, 400
RARITY = ("common", "uncommon", "rare", "epic", "legendary", "mythic")


def _art(im, size: int):
    """The animal's art, as big as fits in size x size, empty edges cut off."""
    box = im.getbbox()
    im = im.crop(box) if box else im
    f = size / max(im.size)
    return im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.Resampling.BICUBIC)


PIX = 4                                            # one square of the hunt picture, in real pixels: it looks like the pixel art of the animals

# A letter is 7 rows of 5 squares, each row a number (16 = the left square, 1 = the right one).
_LETTERS = {k: tuple(int(c, 32) for c in v) for k, v in {
    "A": "ehhvhhh", "B": "uhhuhhu", "C": "ehggghe", "D": "uhhhhhu", "E": "vgguggv", "F": "vgguggg", "G": "ehgnhhf", "H": "hhhvhhh",
    "I": "e44444e", "J": "72222ic", "K": "hikokih", "L": "ggggggv", "M": "hrllhhh", "N": "hhpljhh", "O": "ehhhhhe", "P": "uhhuggg",
    "Q": "ehhhlid", "R": "uhhukih", "S": "fgge11u", "T": "v444444", "U": "hhhhhhe", "V": "hhhhha4", "W": "hhhllla", "X": "hha4ahh",
    "Y": "hhha444", "Z": "v1248gv", "0": "ehjlphe", "1": "4c4444e", "2": "eh1248v", "3": "v2421he", "4": "26aiv22", "5": "vgu11he",
    "6": "68guhhe", "7": "v124888", "8": "ehhehhe", "9": "ehhf12c", "-": "000v000", "'": "4480000", ".": "00000cc", ",": "0000c48",
    "&": "cikaild", "!": "4444404", "?": "eh12404", ":": "0cc0cc0", "_": "000000v", "+": "044v440", "/": "01248g0", "(": "2488842",
    ")": "8422248", "#": "aavavaa", "*": "0l4e4l0", " ": "0000000"}.items()}
_SIGNS = {      # X = the color, o = the light part, # = dark
    "coin": ("....#....", "...#X#...", "..#XoX#..", ".#Xo#oX#.", "#Xo###oX#", ".#Xo#oX#.", "..#XoX#..", "...#X#...", "....#...."),
    "crown": ("X...X...X", "XX.XXX.XX", "XXXXXXXXX", "XXXXXXXXX", ".XXXXXXX."),
    "star": ("....X....", "...XXX...", "XXXXXXXXX", ".XXXXXXX.", "..XXXXX..", ".XXX.XXX.", ".X.....X."),
    "paw": ("..XX.XX..", "..XX.XX..", "XX.....XX", "XX.XXX.XX", "..XXXXX..", ".XXXXXXX.", "..XX.XX..")}


def _plain(text: str) -> str:
    """The text in the capital letters of the pixel font ("Röe" -> "ROE"), or "" when it has letters that font lacks."""
    s = unicodedata.normalize("NFKD", str(text or "").replace("\u2019", "'")).upper()
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s if all(c in _LETTERS for c in s) else ""


def _pix_w(text: str, k: int) -> int:
    return max(0, len(text) * 6 - 1) * k


def _pix(d, x: float, y: float, text: str, k: int, fill, shadow=(12, 14, 20)) -> None:
    """Text of the pixel font, its top left corner at (x, y), one square = k real pixels."""
    for dx, c in ((k, shadow), (0, fill)) if shadow else ((0, fill),):
        for i, ch in enumerate(text):
            for row, bits in enumerate(_LETTERS.get(ch, _LETTERS["?"])):
                for col in range(5):
                    if bits >> (4 - col) & 1:
                        px, py = int(x) + (i * 6 + col) * k + dx, int(y) + row * k + dx
                        d.rectangle([px, py, px + k - 1, py + k - 1], fill=c)


def _sign(d, x: float, y: float, name: str, k: int, fill, light=(255, 246, 200), dark=(90, 58, 16)) -> None:
    for r, line in enumerate(_SIGNS[name]):
        for i, ch in enumerate(line):
            if ch != ".":
                px, py = int(x) + i * k, int(y) + r * k
                d.rectangle([px, py, px + k - 1, py + k - 1], fill={"X": fill, "o": light, "#": dark}[ch])


def _block(d, x0: int, y0: int, x1: int, y1: int, fill, edge=None, k: int = PIX) -> None:
    """A box with stepped corners, like the windows of an old game."""
    for grow, c in ((0, edge), (k, fill)) if edge else ((0, fill),):
        a, b, e, f = x0 + grow, y0 + grow, x1 - grow, y1 - grow
        d.rectangle([a + k, b, e - k - 1, f - 1], fill=c)
        d.rectangle([a, b + k, e - 1, f - k - 1], fill=c)


def _tag(d, x: int, y: int, text: str, fill, ink, sign: str = "") -> int:
    """A small label. Returns where it ends."""
    k = 3
    w = _pix_w(text, k) + 8 * k + (12 * k if sign else 0)
    _block(d, x, y, x + w, y + 13 * k, fill, (12, 14, 20), k)
    if sign:
        _sign(d, x + 4 * k, y + (13 - len(_SIGNS[sign])) // 2 * k, sign, k, ink)
    _pix(d, x + w - 4 * k - _pix_w(text, k), y + 3 * k, text, k, ink, None)
    return x + w


@functools.lru_cache(maxsize=16)
def _pix_scene(region: str):
    """The region as pixel art, in real size. Shared: copy first."""
    small = _scene(region, HUNT_W, HUNT_H).resize((HUNT_W // PIX, HUNT_H // PIX), Image.Resampling.BOX)
    small = small.quantize(28, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    return small.resize((HUNT_W, HUNT_H), Image.Resampling.NEAREST)


def _pix_art(im, size: int):
    """The animal's art as big as fits, made bigger only in whole steps, so its own pixels stay square and sharp."""
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: 255 if v > 110 else 0))       # no half see-through edge
    box = im.getbbox()
    im = im.crop(box) if box else im
    f = size // max(im.size)
    if f < 1:
        f = size / max(im.size)
    return im.resize((max(1, int(im.width * f)), max(1, int(im.height * f))), Image.Resampling.NEAREST)


def hunt_png(p: dict, art=None) -> bytes:
    """The picture of one catch, in pixel art. p: animal, rarity, region, region_name, color (the rarity's, an int), hunter, spare
    (a plain user name), money, perfect, new (first of its kind), won (a Mythical was beaten). art: the animal's RGBA picture or None."""
    w, h = HUNT_W, HUNT_H
    rank = RARITY.index(p["rarity"]) if p.get("rarity") in RARITY else 0
    col, night = _rgb(p.get("color", 0xB4BCC4)), (12, 14, 20)
    im = _pix_scene(p.get("region", "village") if p.get("region") in SCENES else "village").copy()
    if p.get("snow"):
        snow_on(im)
    d = ImageDraw.Draw(im, "RGBA")
    # the animal, on its circle (drawn small and made bigger, so it has steps like the rest)
    cx, foot = 192, 304
    small = Image.new("RGBA", (w // PIX, h // PIX), (0, 0, 0, 0))
    q, mx, my = ImageDraw.Draw(small), cx // PIX, foot // PIX
    for rx, ry, c in ((37, 9, night), (36, 8, col), (32, 6, night), (31, 5, _mix(col, night, .55))):
        q.ellipse([mx - rx, my - ry, mx + rx, my + ry], fill=c + (255,))
    for i in range(rank):                                         # the dots of the maps: more white dots, more rare
        x = round(mx + (i - (rank - 1) / 2) * 7)
        y = my + 7 - (abs(i * 2 - rank + 1) > 2)
        q.rectangle([x - 2, y - 2, x + 2, y + 2], fill=night + (255,))
        q.rectangle([x - 1, y - 1, x + 1, y + 1], fill=(255, 255, 255, 255))
    small = small.resize((w, h), Image.Resampling.NEAREST)
    im.paste(small, (0, 0), small)
    if art is not None:
        pic = _pix_art(art, 256)
        im.paste(pic, (int(cx - pic.width / 2), int(foot + 8 - pic.height)), pic)
    else:
        _block(d, cx - 88, foot - 184, cx + 88, foot - 8, _mix(col, (20, 24, 32), .45), (255, 255, 255))
        _sign(d, cx - 63, foot - 146, "paw", 14, (255, 255, 255))
    # the words
    x0, x1 = 356, w - 28
    _block(d, x0, 36, x1, 324, (22, 26, 38), night)
    d.rectangle([x0 + 8, 44, x1 - 9, 47], fill=col)
    d.rectangle([x0 + 8, 312, x1 - 9, 315], fill=col)
    white, soft, dark, gold = (255, 255, 255), (196, 204, 218), (16, 18, 24), (255, 209, 92)
    left, wide = x0 + 20, x1 - x0 - 40
    end = _tag(d, left, 60, p.get("rarity", "common").upper(), col, dark if sum(col) > 380 else white)
    if p.get("new"):
        _tag(d, end + 8, 60, "NEW", (120, 226, 150), dark)
    name = _plain(p.get("animal", "")) or "ANIMAL"

    def lines(k):                                                  # the name in lines of what fits
        out = [""]
        for word in name.split():
            t = (out[-1] + " " + word).strip()
            if out[-1] and _pix_w(t, k) > wide:
                out.append(word)
            else:
                out[-1] = t
        return out
    k = next((k for k in (6, 5, 4, 3) if len(lines(k)) <= (1 if k == 6 else 2) and all(_pix_w(t, k) <= wide for t in lines(k))), 3)
    y = 116
    for ln in lines(k)[:3]:
        _pix(d, left, y, ln[:wide // (6 * k)], k, white)
        y += 9 * k
    y = max(y + 2, 160)
    if p.get("money"):
        t = f"{int(p['money']):,}"
        k = next((k for k in (4, 3) if _pix_w(t, k) <= wide - 40), 2)
        _sign(d, left, y + 5, "coin", 3, gold)
        _pix(d, left + 38, y + 18 - 7 * k // 2, t, k, gold)
    if p.get("won") or p.get("perfect"):
        _tag(d, left, 264, "I BEAT IT" if p.get("won") else "PERFECT CATCH", (255, 214, 64), dark, "crown" if p.get("won") else "star")
    # who and where
    d.rectangle([0, h - 56, w, h], fill=night)
    d.rectangle([0, h - 56, w, h - 53], fill=_mix(col, night, .4))
    who, w2 = clean(p.get("hunter", ""), p.get("spare", ""))
    place = _plain(p.get("region_name", ""))
    room = w - 48 - _pix_w(place, 2) - 24
    _pix(d, w - 24 - _pix_w(place, 2), h - 36, place, 2, soft, None)
    raw = unicodedata.normalize("NFKD", str(p.get("hunter", ""))).upper()             # "Müller" stays "MULLER", emoji go away
    some = " ".join("".join(c for c in raw if c in _LETTERS).split())
    big = some if sum(c.isalnum() for c in some) >= max(1, .7 * sum(c.isalnum() for c in raw)) else _plain(who or "A hunter")
    if big:
        k = 3 if _pix_w(big, 3) <= room else 2
        if _pix_w(big, k) > room:
            big = big[:room // (6 * k) - 3].rstrip() + "..."
        _pix(d, 24, h - 29 - 7 * k // 2, big, k, white, None)
    else:                                                          # other letters than ours (Greek, Cyrillic): the normal font
        f, who = _fit(d, who, room, 26, 18, w2, 1)
        _write(d, (24, h - 27), who, f, white, 1, "lm")
    d.rectangle([0, 0, w - 1, h - 1], outline=night, width=12)
    d.rectangle([4, 4, w - 5, h - 5], outline=col, width=4)
    for x in (0, w - 12):                                          # the corners of the frame
        for y in (0, h - 12):
            d.rectangle([x, y, x + 11, y + 11], fill=night)
            d.rectangle([x + 4, y + 4, x + 7, y + 7], fill=white)
    return _png(im)


# ─────────────────────────────────────────────
# THE PROFILE CARD
# ─────────────────────────────────────────────

CARD_W, CARD_H, BANNER_H = 800, 460, 190


def fit_background(raw: bytes, high: int = CARD_H) -> bytes | None:
    """A picture a player sent -> a JPEG as wide as the card and `high` pixels high (BANNER_H for a banner), without anything else in it (place, camera, comments), or None
    when it is not a picture we take. Slow for big ones: run it in a worker thread."""
    try:
        with Image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "WEBP")) as im:
            if im.width * im.height > 40_000_000 or min(im.size) < 100:
                return None
            im.draft("RGB", (CARD_W * 2, CARD_H * 2))                # a big photo is read smaller
            im = ImageOps.exif_transpose(im)                          # phones save photos lying on their side
            if im.mode != "RGB":
                im = im.convert("RGBA")
                im = Image.alpha_composite(Image.new("RGBA", im.size, (24, 28, 38, 255)), im).convert("RGB")
            im = ImageOps.fit(im, (CARD_W, high), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        im.save(out, "JPEG", quality=86)
        return out.getvalue()
    except Exception:
        return None


def _in_squares(im, colors: int = 32):
    """The picture as pixel art: the same size, made of squares of PIX pixels."""
    small = im.convert("RGB").resize((im.width // PIX, im.height // PIX), Image.Resampling.BOX)
    return small.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB").resize(im.size, Image.Resampling.NEAREST)


@functools.lru_cache(maxsize=6)
def _pix_banner(key: str):
    im = banner(key, CARD_W, CARD_H // 2 // PIX * PIX)
    return im if (LOOKS.get(key) or {}).get("file") else _in_squares(im)            # the owner's own pictures stay as they are


@functools.lru_cache(maxsize=4)
def _pix_frame(key: str, high: int = CARD_H):
    fr = _frame(key, CARD_W, high)
    if fr is None:
        return None
    fr = fr.resize((CARD_W // PIX, high // PIX), Image.Resampling.BOX)
    fr.putalpha(fr.getchannel("A").point(lambda v: 255 if v > 110 else 0))
    return fr.resize((CARD_W, high), Image.Resampling.NEAREST)


def _line(d, x: float, y: float, text: str, width: float, sizes, fill, shadow=None, side: str = "l", spare: str = "") -> int:
    """One line of pixel text in the biggest of `sizes` that fits; (x, y) is its left (or right, or middle) and its middle height.
    A name in letters the pixel font lacks is written in the normal font. Returns the width."""
    raw = unicodedata.normalize("NFKD", str(text or "")).upper()
    some = " ".join("".join(c for c in raw if c in _LETTERS).split())
    if not some or sum(c.isalnum() for c in some) < .7 * sum(c.isalnum() for c in raw):
        plain, wide = clean(text, spare)
        if plain and not _plain(plain):
            f, plain = _fit(d, plain, width, sizes[0] * 9, 14, wide, 1)
            w = int(d.textlength(plain, font=f))
            _write(d, (x - (w if side == "r" else w // 2 if side == "m" else 0), y), plain, f, fill, 1, "lm")
            return w
        some = _plain(plain)
    k = next((k for k in sizes if _pix_w(some, k) <= width), sizes[-1])
    if _pix_w(some, k) > width:
        some = some[:max(1, int(width) // (6 * k) - 3)].rstrip() + "..."
    w = _pix_w(some, k)
    _pix(d, x - (w if side == "r" else w // 2 if side == "m" else 0), y - 7 * k // 2, some, k, fill, shadow)
    return w


def card_png(p: dict, art=None, badges=(), bg: bytes | None = None, star=None, emblem=None, bn: bytes | None = None) -> bytes:
    """The picture on /profile, in pixel art. p: banner, style, frame (keys of LOOKS), name, spare, title, level, animal (the
    favorite, or ""), stats [(number, word), ...] at most 4. badges: RGBA pictures. bg: the player's own background (what
    fit_background made), which then fills the whole card. p["prestige"] and star (its picture): the sign under the picture.
    bn: the player's own banner, the same way; it lies over the top of the background.
    p["face"]: art is the player's own Discord picture. p["tribe"], p["tribe_color"] and emblem (its picture): the flag."""
    w, h = CARD_W, CARD_H
    st = LOOKS.get(p.get("style")) or {}
    back, box, ink, soft, hot = (_rgb(c) for c in (st.get("colors") or LOOKS["night"]["colors"]))
    night = (12, 14, 20)
    top = _pix_banner(p.get("banner", "meadow") if p.get("banner") in LOOKS else "meadow")
    im = None
    if bg:
        try:
            im = Image.open(io.BytesIO(bg)).convert("RGB")
            im = im if im.size == (w, h) else im.resize((w, h))
        except Exception:
            im = None
    own = im is not None
    if not own:
        im = Image.new("RGB", (w, h), back)
        im.paste(top.crop((0, top.height - BANNER_H, w, top.height)), (0, 0))
    if bn:
        try:
            im.paste(Image.open(io.BytesIO(bn)).convert("RGB").resize((w, BANNER_H)), (0, 0))
        except Exception:
            bn = None
    d = ImageDraw.Draw(im, "RGBA")
    if own:                                                        # the words stay easy to read on any picture
        d.rectangle([0, BANNER_H, w, h], fill=back + (196,))
    d.rectangle([0, BANNER_H - 4, w, BANNER_H + 7], fill=night)
    d.rectangle([0, BANNER_H, w, BANNER_H + 3], fill=hot)
    # the player's own picture in its window (without one: the favorite animal)
    x0, y0, side = 32, BANNER_H - 84, 176
    _block(d, x0, y0, x0 + side, y0 + side, hot, night)
    _block(d, x0 + 8, y0 + 8, x0 + side - 8, y0 + side - 8, box, night)
    if art is not None and p.get("face"):
        q = min(art.size)
        pic = art.convert("RGBA").crop(((art.width - q) // 2, (art.height - q) // 2, (art.width + q) // 2, (art.height + q) // 2))
        pic = Image.alpha_composite(Image.new("RGBA", pic.size, box + (255,)), pic).convert("RGB").resize((40, 40), Image.Resampling.BOX)
        pic = pic.quantize(40, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB").resize((160, 160), Image.Resampling.NEAREST)
        im.paste(pic, (x0 + 8, y0 + 8))
    elif art is not None:
        pic = _pix_art(art, 144)
        im.paste(pic, (x0 + (side - pic.width) // 2, y0 + (side - pic.height) // 2), pic)
    else:
        _sign(d, x0 + side // 2 - 45, y0 + side // 2 - 35, "paw", 10, soft)
    if p.get("prestige"):
        many = f"X{int(p['prestige']):,}"
        tw = 62 + _pix_w(many, 3) + 14
        x1, y1 = x0 + (side - tw) // 2, y0 + side - 34
        _block(d, x1, y1, x1 + tw, y1 + 44, hot, night)
        _block(d, x1 + 8, y1 + 8, x1 + tw - 8, y1 + 36, night)
        if star is not None:
            s = star.crop(star.getbbox() or (0, 0, *star.size))
            s = s if max(s.size) <= 48 else _art(s, 48)              # the emoji is 47 pixels: as it is, it stays sharp
            im.paste(s, (x1 + 32 - s.width // 2, y1 + 21 - s.height // 2), s)
        else:
            _sign(d, x1 + 18, y1 + 11, "star", 3, hot, hot, hot)
        _pix(d, x1 + 62, y1 + 12, many, 3, (255, 255, 255), None)
    if p.get("tribe"):                                             # the tribe's flag, up on the banner
        t = _plain(p["tribe"])[:18] or "TRIBE"
        tw, x1 = _pix_w(t, 3) + (72 if emblem is not None else 32), w - 32
        _block(d, x1 - tw, 28, x1, 80, _rgb(p.get("tribe_color", 0x5FD38D)), night)
        _block(d, x1 - tw + 8, 36, x1 - 8, 72, night)
        if emblem is not None:
            s = _art(emblem, 42)
            im.paste(s, (x1 - tw + 32 - s.width // 2, 54 - s.height // 2), s)
        _pix(d, x1 - 16 - _pix_w(t, 3), 44, t, 3, (255, 255, 255), None)
    # level, name, title
    lv = f"LEVEL {int(p.get('level', 1)):,}"
    lw = _pix_w(lv, 3) + 24
    _tag(d, w - 32 - lw, BANNER_H + 20, lv, hot, night if sum(hot) > 330 else (255, 255, 255))
    left = x0 + side + 24
    _line(d, left, BANNER_H + 38, p.get("name") or "A hunter", w - 32 - lw - 20 - left, (5, 4, 3), ink, night if sum(back) < 380 else None, spare=p.get("spare", ""))
    if p.get("title"):
        _line(d, left, BANNER_H + 78, p["title"], w - 34 - left, (3, 2), soft)
    # the proud numbers
    stats = p.get("stats", ())[:4]
    y0, y1, n = BANNER_H + 108, BANNER_H + 192, max(1, len(stats))
    gap, x = 12, 32
    bw = (w - 64 - gap * (n - 1)) // n
    for num, word in stats:
        _block(d, x, y0, x + bw, y1, box, night)
        _line(d, x + bw // 2, y0 + 32, num, bw - 24, (5, 4, 3, 2), ink, side="m")
        _line(d, x + bw // 2, y0 + 64, word, bw - 16, (2,), soft, side="m")
        x += bw + gap
    # favorite and badges on the last line
    y, x = (y1 + h - FRAME_W) // 2 + 2, w - 32
    for b in list(badges)[:8][::-1]:
        b = _art(b, 42)
        x -= 47
        im.paste(b, (int(x + 23 - b.width / 2), int(y - b.height / 2)), b)
    if p.get("animal"):
        at = 34 + _line(d, 34, y, "Favorite:", 200, (2,), soft) + 12
        _line(d, at, y, p["animal"], x - at - 14, (3, 2), ink)
    fr = _pix_frame(p.get("frame", "none"))
    if fr is not None:
        im.paste(fr, (0, 0), fr)
    return _png(im, 260_000 if own or bn else 150_000)


# ── the pictures of the holiday events: one tree, one night sky, and everybody adds to them ──

HOL_W, HOL_H, HOL_K = 160, 90, 5                       # drawn very small, then made bigger: every square is HOL_K pixels
HOL_COLORS = {"red": "E5484D", "gold": "FFC93C", "blue": "4AA8FF", "green": "5FD38D", "white": "F4F6FB"}


def _dots(d, spots, c) -> None:
    for x, y in spots:
        d.point((int(x), int(y)), fill=c)


def _night(top: str, low: str, rnd, stars: int = 46):
    im = _sky(HOL_W, HOL_H, _rgb(top), _rgb(low)).quantize(9, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(stars):
        d.point((rnd.randrange(HOL_W), rnd.randrange(52)), fill=(255, 255, 255, rnd.choice((90, 150, 230))))
    return im, d


def _small_pine(d, x: int, y: int, n: int, green, snow) -> None:
    """A tree of n steps whose foot is at (x, y)."""
    d.rectangle([x, y - 1, x, y], fill=(74, 50, 36))
    for i in range(n):
        half = 1 + (n - 1 - i) * 2 // 3
        yy = y - 2 - i * 2
        d.rectangle([x - half, yy - 1, x + half, yy], fill=green)
        d.rectangle([x - half, yy - 1, x - max(0, half - 1), yy - 1], fill=snow)
    d.point((x, y - 2 * n - 2), fill=snow)


def _cabin(d, x: int, y: int, lit) -> None:
    d.rectangle([x, y - 9, x + 19, y], fill=(98, 62, 40))
    for i in range(0, 10, 3):
        d.line([(x, y - i), (x + 19, y - i)], fill=(74, 45, 30))
    for i in range(6):
        d.rectangle([x - 2 + i * 2, y - 10 - i, x + 21 - i * 2, y - 10 - i], fill=(238, 244, 252))
    d.rectangle([x - 2, y - 9, x + 21, y - 9], fill=(190, 206, 226))
    d.rectangle([x + 14, y - 19, x + 16, y - 13], fill=(92, 80, 84))
    d.rectangle([x + 3, y - 7, x + 7, y - 4], fill=lit)
    d.line([(x + 5, y - 7), (x + 5, y - 4)], fill=(98, 62, 40))
    d.rectangle([x + 11, y - 7, x + 15, y], fill=(62, 38, 28))
    d.point((x + 14, y - 3), fill=lit)


_TIERS = ((14, 27, 9), (24, 41, 15), (36, 55, 21), (48, 69, 27))              # each part of the big tree: top, foot, half its width


def _on_tree() -> list:
    """Where ornaments hang: spread over the big tree, always in the same order."""
    spots = []
    for y in range(20, 69, 5):
        top, foot, half = next((t, f, h) for t, f, h in _TIERS if y <= f)
        wide = int(half * (y - top) / (foot - top)) - 2
        spots += [(80 + x + (y // 5 % 2) * 2, y) for x in range(-wide, wide + 1, 6) if abs(x + (y // 5 % 2) * 2) <= wide]
    random.Random(12).shuffle(spots)
    return spots


def tree_png(p: dict, art=None) -> bytes:
    """The Christmas tree of the whole game. p: marks (colors of the newest ornaments, oldest first), n (how many there are in all),
    stage 0 to 4."""
    rnd, stage = random.Random(25), p.get("stage", 0)
    im, d = _night("0B1236", "3A4C86", rnd)
    if stage >= 4:                                                            # northern lights
        for i, c in enumerate(((94, 240, 170), (90, 200, 250), (176, 130, 250))):
            for x in range(0, HOL_W):
                y = 13 + i * 6 + int(4 * math.sin(x / 13 + i * 1.4) + 2 * math.sin(x / 5 + i))
                d.line([(x, y - 5), (x, y)], fill=c + (62,))
    _dots(d, [(x, y) for x in range(132, 147) for y in range(6, 21) if (x - 139) ** 2 + (y - 13) ** 2 < 40 <= (x - 135) ** 2 + (y - 11) ** 2],
          (246, 240, 214))
    for base, high, c in ((60, 9, (70, 88, 140)), (66, 7, (120, 142, 190))):
        d.polygon(_ridge(rnd, HOL_W, base, high, 1.3) + [(HOL_W + 40, HOL_H), (-20, HOL_H)], fill=c)
    for x, y, n in ((8, 68, 5), (44, 67, 4), (52, 69, 5), (112, 68, 5), (120, 67, 4), (153, 69, 6)):
        _small_pine(d, x, y, n, (38, 84, 78), (226, 236, 248))
    d.polygon(_ridge(rnd, HOL_W, 71, 3, .8) + [(HOL_W + 40, HOL_H), (-20, HOL_H)], fill=(222, 232, 246))
    d.rectangle([0, 80, HOL_W, HOL_H], fill=(240, 245, 253))
    lit = (255, 214, 112) if stage >= 1 else (120, 100, 84)
    _cabin(d, 16, 74, lit)
    _cabin(d, 124, 75, lit)
    if stage >= 1:                                                            # smoke
        _dots(d, ((31, 52), (32, 50), (31, 48), (139, 53), (140, 51), (139, 49)), (214, 222, 236, 190))
    d.ellipse([50, 73, 110, 82], fill=(196, 210, 232))                        # its shadow
    d.rectangle([77, 69, 83, 77], fill=(92, 58, 38))
    d.rectangle([77, 69, 78, 77], fill=(122, 80, 52))
    dark, green, light = (18, 70, 52), (30, 104, 68), (52, 140, 84)
    for top, foot, half in reversed(_TIERS):
        for y in range(top, foot + 1):
            w = int(half * (y - top) / (foot - top))
            d.line([(80 - w, y), (80 + w, y)], fill=green)
            d.line([(80 + w // 3, y), (80 + w, y)], fill=dark)
            if y % 4 == 0 and w > 3:
                d.line([(80 - w + 2, y), (80 - w // 2, y)], fill=light)
        for x in range(-half, half + 1, 3):                                   # snow on the ends of its branches
            d.rectangle([80 + x, foot - (abs(x) // 9 % 2), 80 + x + 1, foot], fill=(240, 246, 254))
    if stage >= 1:                                                            # lights
        for i, (top, foot, half) in enumerate(_TIERS):
            for j, x in enumerate(range(-half + 3, half - 2, 3)):
                y = foot - 4 + int(2 * math.cos(x / max(1, half) * 1.5))
                if abs(x) < half * (y - top) / (foot - top):
                    d.point((80 + x, y), fill=((255, 236, 150), (255, 150, 130), (150, 220, 255))[(i + j) % 3])
    spots, marks = _on_tree(), [m for m in p.get("marks", []) if m in HOL_COLORS]
    first = max(0, int(p.get("n", len(marks))) - len(marks))
    for i, m in enumerate(marks):                                             # a new one takes the place of the oldest
        x, y = spots[(first + i) % len(spots)]
        c = _rgb(HOL_COLORS[m])
        d.rectangle([x - 1, y - 1, x + 1, y + 1], fill=c)
        d.point((x, y - 2), fill=(250, 230, 160))
        d.point((x - 1, y - 1), fill=_mix(c, (255, 255, 255), .75))
        d.line([(x, y + 1), (x + 1, y + 1)], fill=_mix(c, (0, 0, 0), .35))
    if stage >= 2:                                                            # presents
        for x, w, h, c, r in ((60, 9, 7, "E5484D", "FFE9A8"), (90, 8, 6, "4AA8FF", "FFFFFF"), (70, 7, 5, "FFC93C", "C0392B"), (100, 6, 5, "5FD38D", "FFFFFF"),
                              (52, 6, 5, "B07CFF", "FFE9A8")):
            d.rectangle([x, 80 - h, x + w, 80], fill=_rgb(c))
            d.rectangle([x, 80 - h, x + w, 80 - h + 1], fill=_mix(_rgb(c), (255, 255, 255), .35))
            d.line([(x + w // 2, 80 - h), (x + w // 2, 80)], fill=_rgb(r))
            _dots(d, ((x + w // 2 - 1, 79 - h), (x + w // 2 + 1, 79 - h)), _rgb(r))
    if stage >= 3:                                                            # the star
        for r, a in ((9, 40), (6, 70)):
            d.ellipse([80 - r, 12 - r, 80 + r, 12 + r], fill=(255, 226, 130, a))
        for x0, y0, x1, y1 in ((80, 6, 80, 17), (75, 11, 85, 11), (78, 9, 82, 13), (77, 14, 78, 15), (82, 14, 83, 15)):
            d.rectangle([x0, y0, x1, y1], fill=(255, 226, 110))
        d.rectangle([79, 10, 81, 12], fill=(255, 250, 220))
    if stage >= 4:                                                            # a snowman
        for x0, y0, x1, y1 in ((36, 74, 46, 83), (38, 67, 44, 74)):
            d.ellipse([x0, y0, x1, y1], fill=(255, 255, 255), outline=(176, 192, 218))
        d.rectangle([38, 65, 44, 66], fill=(36, 40, 54))
        d.rectangle([39, 61, 43, 65], fill=(36, 40, 54))
        d.rectangle([37, 73, 45, 74], fill=(229, 72, 77))
        _dots(d, ((40, 69), (42, 69)), (20, 22, 30))
        d.line([(41, 71), (43, 71)], fill=(255, 150, 60))
    for _ in range(95):
        d.point((rnd.randrange(HOL_W), rnd.randrange(HOL_H)), fill=(255, 255, 255, rnd.choice((150, 210, 255))))
    return _png(im.resize((HOL_W * HOL_K, HOL_H * HOL_K), Image.Resampling.NEAREST))


def _burst(d, x: int, y: int, r: int, c, kind: int) -> None:
    pale = _mix(c, (255, 255, 255), .65)
    for i in range(12 if kind != 2 else 16):
        a = i * math.tau / (12 if kind != 2 else 16)
        for j in range(2, r + 1):
            if kind == 1 and j % 3 == 1:
                continue
            fall = (j * j) // (26 if kind != 2 else 14) if kind else 0        # some hang down like a willow
            s = max(0, 255 - int(150 * (1 - j / r)) - (0 if j > r - 3 else 40))
            d.point((int(x + math.cos(a) * j), int(y + math.sin(a) * j * .9 + fall)), fill=(pale if j >= r - 1 else c) + (s,))
    d.rectangle([x, y, x + 1, y + 1], fill=(255, 255, 255))


def fireworks_png(p: dict, art=None) -> bytes:
    """The New Year's sky of the whole game. p: marks (colors of the newest rockets, oldest first), n, stage 0 to 4 (as many digits
    of the year are lit), year."""
    rnd, stage, year = random.Random(31), p.get("stage", 0), str(p.get("year", 2027))[:4]
    im, d = _night("070A22", "2C2A66", rnd, 60)
    back, lake = 58, 70
    d.polygon(_ridge(rnd, HOL_W, back, 12, 1.5) + [(HOL_W + 40, HOL_H), (-20, HOL_H)], fill=(26, 28, 66))
    d.polygon(_ridge(rnd, HOL_W, back + 7, 6, 2.1) + [(HOL_W + 40, HOL_H), (-20, HOL_H)], fill=(18, 20, 48))
    for x in range(3, HOL_W, 7):
        _small_pine(d, x + rnd.randrange(3), lake - 1, rnd.choice((2, 3, 3, 4)), (12, 22, 38), (38, 48, 84))
    marks = [m for m in p.get("marks", []) if m in HOL_COLORS][-9:]
    for i, m in enumerate(marks):                                             # the newest is the biggest
        n = int(p.get("n", 0)) - len(marks) + i
        q = random.Random(n * 7 + 3)
        x = 14 + (n * 82) % 133
        y = 11 + q.randrange(9) if 36 < x < 124 else 14 + q.randrange(26)
        _burst(d, x, y, 5 + round(7 * (i + 1) / len(marks)) + q.randrange(2), _rgb(HOL_COLORS[m]), q.randrange(3))
    k, x0 = 3, 80 - _pix_w(year, 3) // 2
    for i, ch in enumerate(year):                                             # the year, lit digit by digit
        on = i < stage
        x = x0 + i * 6 * k
        if on:
            d.ellipse([x - 4, 25, x + 18, 53], fill=(255, 200, 90, 34))
        _pix(d, x, 29, ch, k, (255, 214, 96) if on else (58, 60, 108), (92, 44, 20) if on else (20, 22, 50))
        if on:
            _pix(d, x, 29, ch, k, (255, 236, 160), None)
            for row in range(4, 7):
                for col in range(5):
                    if _LETTERS.get(ch, _LETTERS["?"])[row] >> (4 - col) & 1:
                        d.rectangle([x + col * k, 29 + row * k, x + col * k + k - 1, 29 + row * k + k - 1], fill=(255, 196, 70))
    sky = im.crop((0, lake - 20, HOL_W, lake)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)       # the lake, a dark mirror
    im.paste(Image.blend(sky, Image.new("RGB", sky.size, (16, 24, 64)), .45), (0, lake))
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(40):
        x, y = rnd.randrange(HOL_W), rnd.randrange(lake + 1, HOL_H)
        d.line([(x, y), (x + rnd.randrange(2, 7), y)], fill=(150, 170, 230, 60))
    for m in marks[-5:]:                                                      # their light on the water
        x = rnd.randrange(10, 150)
        for y in range(lake + 2, HOL_H - 6, 3):
            d.line([(x - 2, y), (x + 3, y)], fill=_rgb(HOL_COLORS[m]) + (90,))
    d.polygon([(0, 84), (40, 80), (74, 83), (110, 81), (160, 85), (160, 90), (0, 90)], fill=(14, 16, 30))
    for x, c in ((18, (186, 84, 60)), (124, (74, 120, 170))):                 # the camp: two tents, a fire and friends
        for i in range(11):
            d.line([(x + 11 - i, 72 + i), (x + 11 + i, 72 + i)], fill=c)
            d.line([(x + 11, 72 + i), (x + 11 + i, 72 + i)], fill=_mix(c, (0, 0, 0), .3))
        d.polygon([(x + 11, 76), (x + 8, 82), (x + 14, 82)], fill=(255, 206, 110))
    for r, a in ((13, 30), (8, 46)):
        d.ellipse([80 - r, 80 - r, 80 + r, 80 + r], fill=(255, 160, 60, a))
    d.rectangle([77, 83, 84, 84], fill=(92, 58, 38))
    d.rectangle([78, 79, 82, 82], fill=(240, 104, 40))
    d.rectangle([79, 77, 81, 82], fill=(255, 190, 70))
    for x, c in ((66, (120, 170, 110)), (71, (200, 110, 110)), (89, (110, 140, 210)), (95, (210, 180, 100))):
        d.rectangle([x, 80, x + 2, 84], fill=c)
        d.rectangle([x, 77, x + 2, 79], fill=(236, 200, 168))
        d.rectangle([x, 76, x + 2, 76], fill=_mix(c, (0, 0, 0), .4))
    return _png(im.resize((HOL_W * HOL_K, HOL_H * HOL_K), Image.Resampling.NEAREST))


RECAP_H = 620


def recap_png(p: dict, art=None, catch=None, fav=None, badge=None) -> bytes:
    """A player's year in the style of the profile card. p: year, name, spare, style, frame, tag ("LEVEL 50"), stats [(number, word), ...] at
    most 4, catch (name, worth), fav (name, words), more [(number, word), ...] at most 3. art: the player's own Discord picture,
    catch / fav: the art of the two animals, badge: a small picture for the top."""
    w, h, top, night = CARD_W, RECAP_H - (0 if p.get("more") else 92), 176, (12, 14, 20)
    back, box, ink, soft, hot = (_rgb(c) for c in ((LOOKS.get(p.get("style")) or {}).get("colors") or LOOKS["night"]["colors"]))
    im = Image.new("RGB", (w, h), back)
    rnd = random.Random(26)
    sky, d = _night("070A22", "3A2F78", rnd, 70)                              # the last night of the year
    d.polygon(_ridge(rnd, HOL_W, 33, 7, 1.7) + [(HOL_W + 40, HOL_H), (-20, HOL_H)], fill=(22, 24, 58))
    for x, y, r, c in ((59, 9, 6, "red"), (50, 25, 4, "blue"), (13, 7, 5, "gold"), *(() if badge is not None else ((147, 9, 6, "green"), (141, 25, 4, "gold")))):
        _burst(d, x, y, r, _rgb(HOL_COLORS[c]), 0)
    im.paste(sky.resize((w, HOL_H * HOL_K), Image.Resampling.NEAREST).crop((0, 0, w, top)), (0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([0, top - 4, w, top + 7], fill=night)
    d.rectangle([0, top, w, top + 3], fill=hot)
    left = 232
    mid = (left + w - 32) // 2
    for text, k, y, c in ((str(p.get("year", "")), 12, 26, (255, 214, 96)), ("YEAR RECAP", 4, 124, (244, 246, 251))):
        _pix(d, mid - _pix_w(text, k) // 2, y, text, k, c, (92, 44, 20) if k > 4 else night)
    if badge is not None:
        s = badge.convert("RGBA").resize((96, 96), Image.Resampling.LANCZOS)
        im.paste(s, (w - 32 - 96, 40), s)
    x0, y0, side = 32, top - 92, 176
    _block(d, x0, y0, x0 + side, y0 + side, hot, night)
    _block(d, x0 + 8, y0 + 8, x0 + side - 8, y0 + side - 8, box, night)
    if art is not None:
        q = min(art.size)
        pic = art.convert("RGBA").crop(((art.width - q) // 2, (art.height - q) // 2, (art.width + q) // 2, (art.height + q) // 2))
        pic = Image.alpha_composite(Image.new("RGBA", pic.size, box + (255,)), pic).convert("RGB").resize((40, 40), Image.Resampling.BOX)
        im.paste(pic.quantize(40, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB").resize((160, 160), Image.Resampling.NEAREST), (x0 + 8, y0 + 8))
    else:
        _sign(d, x0 + side // 2 - 45, y0 + side // 2 - 35, "paw", 10, soft)
    tag = _plain(p.get("tag", "")) or "HUNTER"
    tw = _pix_w(tag, 3) + 24
    _tag(d, w - 32 - tw, top + 24, tag, hot, night if sum(hot) > 330 else (255, 255, 255))
    _line(d, left, top + 44, p.get("name") or "A hunter", w - 32 - tw - 20 - left, (5, 4, 3), ink, night if sum(back) < 380 else None, spare=p.get("spare", ""))

    def tiles(stats, y0, y1):
        n, x = max(1, len(stats)), 32
        bw = (w - 64 - 12 * (n - 1)) // n
        for num, word in stats:
            _block(d, x, y0, x + bw, y1, box, night)
            _line(d, x + bw // 2, y0 + 32, num, bw - 24, (5, 4, 3, 2), ink, side="m")
            _line(d, x + bw // 2, y0 + 62, word, bw - 16, (2,), soft, side="m")
            x += bw + 12
    tiles(p.get("stats", ())[:4], top + 100, top + 180)
    pair = [(t, p[k], a) for t, k, a in (("BEST CATCH", "catch", catch), ("FAVORITE ANIMAL", "fav", fav)) if p.get(k)]
    x, y0, y1 = 32, top + 194, top + 314
    for t, (name, words), a in pair:
        bw = (w - 64 - 12 * (len(pair) - 1)) // len(pair)
        _block(d, x, y0, x + bw, y1, box, night)
        tx = x + 20
        if a is not None:
            pic = _pix_art(a, 96)
            im.paste(pic, (x + 62 - pic.width // 2, (y0 + y1 - pic.height) // 2), pic)
            tx = x + 124
        _pix(d, tx, y0 + 22, t, 2, hot, None)
        _line(d, tx, y0 + 60, name, x + bw - 16 - tx, (3, 2), ink)
        _line(d, tx, y0 + 94, words, x + bw - 16 - tx, (2,), soft)
        x += bw + 12
    if p.get("more"):
        tiles(p["more"][:3], top + 328, top + 408)
    fr = _pix_frame(p.get("frame", "none"), h)
    if fr is not None:
        im.paste(fr, (0, 0), fr)
    return _png(im)


def snow_on(im) -> None:
    """Snow flakes on a pixel art picture (Christmas)."""
    d, rnd = ImageDraw.Draw(im), random.Random(24)
    for _ in range(im.width * im.height // 1500):
        x, y = rnd.randrange(im.width // PIX) * PIX, rnd.randrange(im.height // PIX) * PIX
        d.rectangle([x, y, x + PIX - 1, y + PIX - 1], fill=(255, 255, 255))

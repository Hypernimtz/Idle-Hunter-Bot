"""Packs every picture in assets/ into art.b64 (a zip file as text). The bot reads its own pictures from there, because the
hosting panel gets single files and no folders. Run it after you add or change a picture:  python tools/make_art.py

assets/emojis/<name>.png   128 x 128, under 256 KB. The bot uploads it to Discord by itself; <name> is the name of the emoji.
assets/pictures/<name>.png   parts of a drawn picture, such as the D100 (looks.py)
assets/banners/<name>.png  a banner of the look shop, see looks.py."""
import base64
import io
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pack() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:                    # PNG files don't get smaller
        for p in sorted((ROOT / "assets").glob("*/*.png")):
            z.writestr(zipfile.ZipInfo(f"{p.parent.name}/{p.name}"), p.read_bytes())
    return base64.encodebytes(out.getvalue())


if __name__ == "__main__":
    text = pack()
    (ROOT / "art.b64").write_bytes(text)
    print(f"art.b64: {len(text) // 1024} KB")

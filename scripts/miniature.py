"""Miniature YouTube 1280x720 percutante : une image réelle en grand, 2 à 5 mots énormes, un mot surligné.

python scripts/miniature.py --image F.jpg --lignes "LA RÈGLE" "A" "*CHANGÉ ?*" --tampon "24 ANS DE DÉCISIONS" --sortie F.jpg [--cadre x,y,l,h]
--cadre : partie de l'image à garder (pixels), pour écarter un bandeau de chaîne. *mot* = surligné en orange.
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

RACINE = Path(__file__).resolve().parent.parent
O, N, W, H = (255, 106, 0), (13, 12, 11), 1280, 720


def police(taille: int) -> ImageFont.FreeTypeFont:
    f = next(p for p in RACINE.glob("**/Anton-Regular.ttf") if "node_modules" not in p.parts)
    return ImageFont.truetype(str(f), taille)


def miniature(image: str, lignes: list[str], tampon: str, sortie: str, cadre: str = "") -> None:
    assert 1 <= len(lignes) <= 3 and sum(len(x.strip("*").split()) for x in lignes) <= 5, "2 à 5 mots, 3 lignes au plus"
    src = Image.open(image).convert("RGB")
    if cadre:
        x, y, l, h = map(int, cadre.split(","))
        src = src.crop((x, y, x + l, y + h))
    droite = ImageOps.fit(src, (740, H), Image.LANCZOS)
    droite = ImageEnhance.Contrast(ImageEnhance.Color(droite).enhance(1.15)).enhance(1.18).filter(ImageFilter.UnsharpMask(3, 90, 2))
    im = Image.new("RGB", (W, H), N)
    masque = Image.new("L", (W, H), 0)
    ImageDraw.Draw(masque).polygon([(690, 0), (W, 0), (W, H), (560, H)], fill=255)
    fond = Image.new("RGB", (W, H), N)
    fond.paste(droite, (W - 740, 0))
    im.paste(fond, (0, 0), masque)
    d = ImageDraw.Draw(im)
    d.polygon([(690, 0), (706, 0), (576, H), (560, H)], fill=O)
    zone = (H - 60 - (130 if tampon else 0)) // len(lignes)
    for i, brut in enumerate(lignes):
        fort, mot = brut.startswith("*"), brut.strip("*")
        taille = int(zone / 1.12)
        while d.textlength(mot, font=police(taille)) > 660 or taille > 250:
            taille -= 4
        f, y = police(taille), 30 + i * zone
        g, h, dr, b = d.textbbox((50, y), mot, font=f)
        if fort:
            d.polygon([(g - 22, h - 4), (dr + 22, h - 14), (dr + 16, b + 16), (g - 16, b + 22)], fill=O)
        d.text((50, y), mot, font=f, fill="white", stroke_width=0 if fort else 7, stroke_fill=N)
    if tampon:
        f = police(62)
        g, h, dr, b = d.textbbox((60, 606), tampon, font=f)
        d.rectangle((0, h - 18, dr + 30, b + 18), fill=(255, 214, 0))
        d.text((60, 606), tampon, font=f, fill=N)
    im.save(sortie, quality=93)
    assert Path(sortie).stat().st_size < 2_000_000


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for a in ("image", "sortie"):
        p.add_argument("--" + a, required=True)
    p.add_argument("--lignes", nargs="+", required=True)
    p.add_argument("--tampon", default="")
    p.add_argument("--cadre", default="")
    a = p.parse_args()
    miniature(a.image, a.lignes, a.tampon, a.sortie, a.cadre)

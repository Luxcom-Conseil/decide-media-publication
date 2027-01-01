"""Fonds de carte du gabarit « récit » (agent/recit.py) : le sol vu du ciel, sur lequel la vidéo raconte l'actualité.

- Pays et continent : NASA GIBS, « Blue Marble » en relief (images publiques de la NASA, usage libre avec mention).
- Villes : Copernicus Sentinel-2, image en vraies couleurs à 10 m par pixel (accès libre, usage commercial compris ;
  mention « Contient des données Copernicus Sentinel modifiées », affichée au générique).
- Contours des pays : Natural Earth 1:10m, domaine public (motion/public/recit/pays.json, noms français).

Chaque fond est gardé dans cache/cartes : une ville ne se télécharge qu'une fois. Rien n'est inventé : un lieu absent de
lieux.json ou une image indisponible renvoient au fond du pays, puis à celui de l'Afrique.
"""
from __future__ import annotations

import io
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import requests

RACINE = Path(__file__).resolve().parent.parent
CACHE = RACINE / "cache" / "cartes"
PUBLIC = RACINE / "motion" / "public"
W, H = 2200, 2900
RAYON = 6378137.0
GIBS = "https://gibs.earthdata.nasa.gov/wms/epsg3857/best/wms.cgi"
STAC = "https://earth-search.aws.element84.com/v1/search"
LARGEUR_VILLE = 21000.0  # mètres au sol (à l'équateur) sur la largeur de l'image
MENTION_VILLE = "Contient des données Copernicus Sentinel modifiées"
AUTRES_NOMS = {"rdc": "République démocratique du Congo", "congo": "République du Congo", "congo-brazzaville": "République du Congo",
               "centrafrique": "République centrafricaine", "cote d'ivoire": "Côte d'Ivoire", "etats-unis": "États-Unis",
               "guinee bissau": "Guinée-Bissau", "burkina": "Burkina Faso", "sao tome-et-principe": "Sao Tomé-et-Principe",
               "chine": "République populaire de Chine", "swaziland": "Eswatini", "grande-bretagne": "Royaume-Uni"}


def cle(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


@lru_cache(maxsize=1)
def _pays() -> dict:
    return json.loads((PUBLIC / "recit" / "pays.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _index_pays() -> dict:
    index = {cle(n): n for n in _pays()}
    index.update({k: v for k, v in AUTRES_NOMS.items() if v in _pays()})
    return index


VILLES_FRANCE = {  # Histoires vraies d'argent (longitude, latitude)
    "paris": [2.35, 48.86], "marseille": [5.37, 43.30], "lyon": [4.84, 45.76], "toulouse": [1.44, 43.60], "nice": [7.26, 43.70],
    "nantes": [-1.55, 47.22], "strasbourg": [7.75, 48.57], "montpellier": [3.88, 43.61], "bordeaux": [-0.58, 44.84], "lille": [3.06, 50.63],
    "rennes": [-1.68, 48.11], "grenoble": [5.72, 45.19], "angouleme": [0.16, 45.65], "limoges": [1.26, 45.83], "dijon": [5.04, 47.32],
    "rouen": [1.10, 49.44], "le havre": [0.11, 49.49], "reims": [4.03, 49.26], "nancy": [6.18, 48.69], "metz": [6.18, 49.12],
    "clermont-ferrand": [3.09, 45.78], "brest": [-4.49, 48.39], "tours": [0.69, 47.39], "orleans": [1.91, 47.90], "caen": [-0.36, 49.18],
    "toulon": [5.93, 43.12], "perpignan": [2.90, 42.70], "poitiers": [0.34, 46.58], "la rochelle": [-1.15, 46.16], "saint-etienne": [4.39, 45.44]}


@lru_cache(maxsize=1)
def lieux() -> dict:
    j = json.loads((RACINE / "motion" / "src" / "lieux.json").read_text(encoding="utf-8"))
    return VILLES_FRANCE | {k: v for k, v in j.items() if isinstance(v, list)}


def pays_connu(nom: str | None) -> str | None:
    return _index_pays().get(cle(nom or ""))


def ville_connue(nom: str | None) -> list[float] | None:
    """Coordonnées d'une ville de lieux.json ; None pour un pays (lieux.json place un pays sur sa capitale)."""
    k = cle(nom or "")
    return None if k in _index_pays() else lieux().get(k)


def _x(lo: float) -> float:
    return math.radians(lo) * RAYON


def _y(la: float) -> float:
    return math.asinh(math.tan(math.radians(la))) * RAYON


def _lo(x: float) -> float:
    return math.degrees(x / RAYON)


def _la(y: float) -> float:
    return math.degrees(math.atan(math.sinh(y / RAYON)))


def _cadre(x0: float, y0: float, x1: float, y1: float) -> tuple[float, float, float, float]:
    """Emprise au format W x H, centrée, qui contient la zone demandée."""
    cx, cy, l, h = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    l = max(l, h * W / H)
    h = l * H / W
    cy = min(max(cy, _y(-72) + h / 2), _y(80) - h / 2) if h < _y(80) - _y(-72) else 0.0
    return cx - l / 2, cy - h / 2, cx + l / 2, cy + h / 2


def _nuancer(im, force: float, gamma: float, saturation: float):
    import numpy as np
    from PIL import Image, ImageEnhance
    a = np.asarray(im.convert("RGB")).astype("float32") / 255
    a = np.clip(a ** gamma * force, 0, 1)
    return ImageEnhance.Color(Image.fromarray((a * 255).astype("uint8"))).enhance(saturation)


def _gibs(cadre, couche: str, sortie: Path) -> None:
    from PIL import Image
    r = requests.get(GIBS, timeout=90, params={
        "SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": "1.1.1", "LAYERS": couche, "STYLES": "", "SRS": "EPSG:3857",
        "BBOX": ",".join(f"{v:.1f}" for v in cadre), "WIDTH": W, "HEIGHT": H, "FORMAT": "image/jpeg"})
    r.raise_for_status()
    if not r.headers.get("content-type", "").startswith("image/"):
        raise RuntimeError(f"NASA GIBS : {r.text[:200]}")
    _nuancer(Image.open(io.BytesIO(r.content)), 1.0, 0.8, 1.0).save(sortie, quality=86)


def _fiche(nom: str, sortie: Path, cadre, **suite) -> dict:
    return {"nom": nom, "fichier": sortie, "W": W, "H": H,
            "b": [round(_lo(cadre[0]), 6), round(_la(cadre[1]), 6), round(_lo(cadre[2]), 6), round(_la(cadre[3]), 6)], **suite}


def fond_pays(nom: str) -> dict:
    """Le pays au centre de l'image, son contour (`poly`) et ses voisins autour. LookupError si le nom est inconnu."""
    vrai = pays_connu(nom)
    if not vrai:
        raise LookupError(f"pays inconnu : {nom}")
    anneaux = _pays()[vrai]["p"]
    grand = anneaux[0]  # le plus étendu : sans l'outre-mer, qui dézoomerait la carte
    xs, ys = [_x(p[0]) for p in grand], [_y(max(-80, min(80, p[1]))) for p in grand]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    mx, my = (x1 - x0) * 0.62, (y1 - y0) * 0.75
    cadre = _cadre(x0 - mx, y0 - my, x1 + mx, y1 + my)
    sortie = CACHE / f"pays-{re.sub(r'[^a-z0-9]+', '-', cle(vrai))}.jpg"
    if not sortie.exists():
        sortie.parent.mkdir(parents=True, exist_ok=True)
        _gibs(cadre, "BlueMarble_ShadedRelief_Bathymetry", sortie)
    b = [_lo(cadre[0]), _la(cadre[1]), _lo(cadre[2]), _la(cadre[3])]
    dedans = [a for a in anneaux if any(b[0] < p[0] < b[2] and b[1] < p[1] < b[3] for p in a)]
    return _fiche(vrai, sortie, cadre, genre="pays", poly=dedans, centre=[_lo((x0 + x1) / 2), _la((y0 + y1) / 2)])


def fond_monde(nuit: bool = False) -> dict:
    """L'Afrique et l'Europe : pour un sujet du continent ou un trajet long."""
    cadre = _cadre(_x(-30), _y(-38), _x(62), _y(60))
    sortie = CACHE / f"monde{'-nuit' if nuit else ''}.jpg"
    if not sortie.exists():
        sortie.parent.mkdir(parents=True, exist_ok=True)
        _gibs(cadre, "VIIRS_Black_Marble" if nuit else "BlueMarble_ShadedRelief_Bathymetry", sortie)
    return _fiche("Afrique", sortie, cadre, genre="monde", poly=[], centre=[17.0, 4.0])


def fond_ville(nom: str) -> dict:
    """La ville vue par Sentinel-2 : les images les moins nuageuses des deux dernières années, assemblées."""
    pt = ville_connue(nom)
    if not pt:
        raise LookupError(f"ville inconnue : {nom}")
    lo, la = pt
    demi = LARGEUR_VILLE / 2 / max(0.3, math.cos(math.radians(la)))
    cadre = _cadre(_x(lo) - demi, _y(la) - 1, _x(lo) + demi, _y(la) + 1)
    sortie = CACHE / f"ville-{re.sub(r'[^a-z0-9]+', '-', cle(nom))}.jpg"
    if not sortie.exists():
        sortie.parent.mkdir(parents=True, exist_ok=True)
        _sentinel(cadre, sortie)
    return _fiche(nom, sortie, cadre, genre="ville", poly=[], centre=[lo, la], mention=MENTION_VILLE)


def _sentinel(cadre, sortie: Path) -> None:
    import os
    from datetime import date, timedelta
    import numpy as np
    import rasterio
    from PIL import Image
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT
    b = [_lo(cadre[0]), _la(cadre[1]), _lo(cadre[2]), _la(cadre[3])]
    fin = date.today()
    r = requests.post(STAC, timeout=60, json={
        "collections": ["sentinel-2-l2a"], "bbox": b, "limit": 60, "query": {"eo:cloud_cover": {"lt": 25}},
        "datetime": f"{fin - timedelta(days=730)}T00:00:00Z/{fin}T00:00:00Z",
        "sortby": [{"field": "properties.eo:cloud_cover", "direction": "asc"}]})
    r.raise_for_status()
    images = [i for i in r.json().get("features", []) if "visual" in i.get("assets", {})]
    if not images:
        raise RuntimeError("aucune image Sentinel-2 dégagée")
    pile = np.zeros((3, H, W), "uint8")
    os.environ.setdefault("AWS_NO_SIGN_REQUEST", "YES")
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="40", GDAL_HTTP_MAX_RETRY="2"):
        for im in images[:14]:
            vide = (pile.max(axis=0) == 0)
            if vide.mean() < 0.004:
                break
            try:
                with rasterio.open(im["assets"]["visual"]["href"]) as src, \
                        WarpedVRT(src, crs="EPSG:3857", transform=from_bounds(*cadre, W, H), width=W, height=H,
                                  resampling=Resampling.bilinear, nodata=0) as vrt:
                    a = vrt.read([1, 2, 3])
            except rasterio.errors.RasterioError:
                continue
            pile[:, vide] = a[:, vide]
    if (pile.max(axis=0) == 0).mean() > 0.03:
        raise RuntimeError("image Sentinel-2 incomplète")
    im = Image.fromarray(np.moveaxis(pile, 0, 2))
    # éclaircie d'après sa propre lumière : forêt sombre et ville claire donnent des fonds comparables
    moyenne = max(8.0, float(np.asarray(im.convert("L")).mean()))
    _nuancer(im, min(1.7, max(0.62, 88 / moyenne)), 1.12, 0.9).save(sortie, quality=86)


def fond(nom: str | None, journal=print) -> dict | None:
    """Le fond du lieu nommé (ville, pays, « Afrique »), ou None : l'appelant garde le fond précédent."""
    k = cle(nom or "")
    if not k:
        return None
    try:
        if k in ("afrique", "monde", "continent"):
            return fond_monde()
        return fond_ville(nom) if ville_connue(nom) else fond_pays(nom)
    except LookupError:
        return None
    except Exception as e:  # une carte ne bloque jamais la vidéo
        journal(f"      ↺ carte « {nom} » indisponible : {type(e).__name__} {str(e)[:140]}")
        return None

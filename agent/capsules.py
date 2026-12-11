"""Inserts vidéo des Shorts (« capsules » type reportage TV) : banque de courts extraits libres, vérifiés, avec crédit.

Même principe que banque_photos (medias_commons.dans_banque) : une recherche libre donne des images hors sujet, donc
rien n'entre dans un Short sans être passé par la banque. La banque se remplit sur le PC, pas sur GitHub Actions
(YouTube y bloque les serveurs) :

    python -m agent.capsules chercher "port de Douala"                  # Commons + YouTube CC, licence lue
    python -m agent.capsules chercher "Global Gateway Africa" --source commission_europeenne --url <page du clip>
    python -m agent.capsules extraire <url> --debut 12 --duree 8 --theme port_aeroport \\
        --montre "porte-conteneurs à quai" --lieu "Douala, Littoral" --date 2023-05-04 --personnes aucune
    python -m agent.capsules planche banque_videos/port_aeroport/xxx.mp4  # 10 images pour vérifier ce qu'il montre
    python -m agent.capsules reperer carburant sante                    # planches des vidéos jamais vues, par thème
    python -m agent.capsules reperer commons                            # tout Commons filmé au Cameroun (Wiki Loves Africa)
    python -m agent.capsules reperer pixabay                            # tout Pixabay marqué Cameroun (clé PIXABAY_API_KEY)

Pour enrichir la banque : « reperer » un thème, regarder ses planches (etat/reperage/<thème>/), puis « extraire »
les passages sans visage reconnaissable, sans marque ni texte incrusté, au lieu certain.

Les sources permises et leurs conditions sont dans sources/videos_sources.yaml : une source inactive, une licence non
libre lue dans les métadonnées, un média (télévision) sont refusés. L'extrait est coupé court (MAX_DUREE), recadré en
vertical 720 x 1280 (agrandi au rendu, sous le voile sombre : 4 fois plus léger dans le dépôt) et muet : le crédit le dit (« recadrée, sans son »), comme le demande CC BY 4.0.
yt-dlp n'est utile qu'ici, sur le PC : il n'est pas dans requirements.txt (pip install yt-dlp).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import requests
import yaml

from .medias_commons import API, ENTETES, LICENCES, _mots, _texte

RACINE = Path(__file__).parent.parent
BANQUE = RACINE / "banque_videos"
SOURCES = RACINE / "sources" / "videos_sources.yaml"
MAX_DUREE = 10.0  # un extrait court : il illustre, il ne remplace pas le reportage d'origine
MIN_DUREE = 3.0
THEMES = ("agriculture", "bois_foret", "carburant", "eau", "education", "electricite", "elevage", "institutions",
          "marche", "peche", "port_aeroport", "sante", "solaire", "transport", "travail", "ville_habitat")
PERSONNES = ("aucune", "loin", "foule", "identifiable")
YOUTUBE_CC = "EgIwAQ%3D%3D"  # filtre « Creative Commons » de la recherche YouTube


class Refus(Exception):
    """Source ou licence non permise : l'extrait n'entre pas dans la banque."""


def sources() -> dict:
    return yaml.safe_load(SOURCES.read_text(encoding="utf-8"))["sources"]


def source_active(cle: str) -> dict:
    s = sources().get(cle)
    if not s:
        raise Refus(f"source inconnue : {cle}")
    if s.get("niveau") == 3:
        raise Refus(f"{s['nom']} : médias, jamais repris")
    if s.get("niveau") == 2 and not s.get("autorisation"):
        raise Refus(f"{s['nom']} : aucune autorisation écrite notée, droits inconnus")
    if not s.get("actif"):
        raise Refus(f"{s['nom']} : source inactive ({SOURCES.name})")
    return s


def _ffmpeg() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _ytdlp():
    try:
        import yt_dlp
    except ImportError as e:  # seulement sur le PC qui remplit la banque
        raise SystemExit("yt-dlp manque : pip install yt-dlp") from e
    return yt_dlp


# YouTube exige un moteur JavaScript : Node, déjà là pour Remotion
YTDLP = {"quiet": True, "no_warnings": True, "noprogress": True, "js_runtimes": {"node": {}}}


# ---------------------------------------------------------------- recherche

def _commons(params: dict, voulus: set[str] | None = None) -> list[dict]:
    """Fichiers vidéo libres d'une requête à l'API de Commons, avec leur description (ce que montre la vidéo, où)."""
    r = requests.get(API, headers=ENTETES, timeout=30, params={
        "action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|extmetadata|mime|size", **params})
    r.raise_for_status()
    sortie = []
    for p in sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        licence = _texte(meta, "LicenseShortName")
        if not LICENCES.match(licence) or not info.get("url") or not (info.get("mime") or "").startswith(("video/", "application/ogg")):
            continue
        titre = p.get("title", "").removeprefix("File:")
        if voulus and len(voulus & _mots(titre)) < max(1, len(voulus) // 2):
            continue
        sortie.append({"source": "commons", "url": info["url"].split("?")[0], "page": info.get("descriptionurl"), "titre": titre,
                       "auteur": _texte(meta, "Artist") or "auteur inconnu", "licence": licence,
                       "duree": info.get("duration"), "taille": [info.get("width"), info.get("height")],
                       "date": _texte(meta, "DateTimeOriginal")[:10] or None,
                       "description": _texte(meta, "ImageDescription")[:300]})
    return sortie


def chercher_commons(requete: str, n: int = 15) -> list[dict]:
    """Vidéos de Wikimedia Commons sous licence libre dont le titre contient l'essentiel des mots de la requête."""
    return _commons({"generator": "search", "gsrsearch": f"{requete} filetype:video", "gsrnamespace": 6, "gsrlimit": n},
                    _mots(requete))


def categorie_commons(categorie: str, n: int = 500) -> list[dict]:
    """Toutes les vidéos libres d'une catégorie de Commons : le concours Wiki Loves Africa range ses vidéos par pays
    et par année (« Images from Wiki Loves Africa 2023 in Cameroon »), une mine d'images filmées par les habitants."""
    sortie, suite = [], {}
    while len(sortie) < n:
        params = {"generator": "categorymembers", "gcmtitle": f"Category:{categorie}", "gcmtype": "file",
                  "gcmlimit": 50, **suite}
        r = requests.get(API, headers=ENTETES, timeout=30, params={"action": "query", "format": "json", "prop": "info", **params})
        r.raise_for_status()
        j = r.json()
        titres = [p["title"] for p in (j.get("query") or {}).get("pages", {}).values()
                  if p["title"].lower().endswith((".webm", ".ogv", ".ogg", ".mpg", ".mpeg"))]
        if titres:
            sortie += _commons({"titles": "|".join(titres)})
        if "continue" not in j:
            break
        suite = {"gcmcontinue": j["continue"]["gcmcontinue"]}
    return sortie[:n]


PIXABAY_API = "https://pixabay.com/api/videos/"


def _cle_pixabay() -> str:
    import os
    if not os.environ.get("PIXABAY_API_KEY"):
        from .__main__ import _charger_env
        _charger_env(str(RACINE / ".env"))
    cle = os.environ.get("PIXABAY_API_KEY")
    if not cle:
        raise Refus("Pixabay : clé PIXABAY_API_KEY absente (.env)")
    return cle


def _pixabay(params: dict) -> list[dict]:
    """Vidéos Pixabay d'une requête. Les mots clés (posés par l'auteur) tiennent lieu de description : ils disent où."""
    r = requests.get(PIXABAY_API, timeout=30, params={"key": _cle_pixabay(), "per_page": 200, **params})
    r.raise_for_status()
    sortie = []
    for h in r.json().get("hits", []):
        v = next((h["videos"][k] for k in ("large", "medium", "small") if (h["videos"].get(k) or {}).get("url")), None)
        if not v:
            continue
        sortie.append({"source": "pixabay", "url": v["url"], "page": h["pageURL"], "titre": h["tags"],
                       "auteur": h.get("user") or "auteur inconnu", "licence": "Pixabay Content License",
                       "duree": h.get("duration"), "taille": [v.get("width"), v.get("height")], "date": None,
                       "description": h["tags"]})
    return sortie


def chercher_pixabay(requete: str, n: int = 50) -> list[dict]:
    return _pixabay({"q": requete[:100]})[:n]


def chercher_youtube_cc(requete: str, n: int = 10, garder=None) -> list[dict]:
    """Vidéos YouTube filtrées « Creative Commons », licence confirmée vidéo par vidéo dans ses métadonnées.
    garder(titre) écarte d'avance les titres hors sujet : chaque vidéo lue est une requête, et YouTube bloque vite."""
    yt_dlp = _ytdlp()
    url = f"https://www.youtube.com/results?search_query={requests.utils.quote(requete)}&sp={YOUTUBE_CC}"
    with yt_dlp.YoutubeDL({**YTDLP, "extract_flat": True, "playlistend": n}) as y:
        liste = y.extract_info(url, download=False).get("entries") or []
    sortie = []
    for e in liste[:n]:
        if garder and not garder(e.get("title") or ""):
            continue
        try:
            sortie.append(infos(e.get("url") or f"https://www.youtube.com/watch?v={e['id']}", "youtube_cc"))
        except Refus:
            continue
    return sortie


def infos(url: str, source: str) -> dict:
    """Métadonnées d'une vidéo (titre, auteur, licence, durée), après contrôle de la source et de la licence."""
    s = source_active(source)
    if source == "commons":
        nom = requests.utils.unquote(urlparse(url).path.rsplit("/", 1)[-1]).removeprefix("File:")
        trouve = _commons({"titles": f"File:{nom}"})
        if not trouve:
            raise Refus("fichier Commons introuvable ou licence non libre")
        return trouve[0]
    if source == "pixabay":
        m = re.search(r"(\d+)/?$", urlparse(url).path)
        if not (urlparse(url).hostname or "").endswith("pixabay.com") or not m:
            raise Refus("donne la page de la vidéo Pixabay (https://pixabay.com/videos/...-123456/)")
        trouve = _pixabay({"id": m.group(1)})
        if not trouve:
            raise Refus("vidéo Pixabay introuvable")
        return trouve[0]
    hote = urlparse(url).hostname or ""
    if source == "commission_europeenne" and not hote.endswith("europa.eu"):
        raise Refus(f"{hote} n'est pas un site de la Commission européenne")
    if source == "youtube_cc" and not re.search(r"(^|\.)(youtube\.com|youtu\.be)$", hote):
        raise Refus(f"{hote} n'est pas YouTube")
    yt_dlp = _ytdlp()
    with yt_dlp.YoutubeDL(YTDLP) as y:
        i = y.extract_info(url, download=False)
    licence = i.get("license") or ""
    if source == "youtube_cc":
        if "creative commons" not in licence.lower():
            raise Refus(f"licence YouTube « {licence or 'standard'} » : non libre")
        licence = "CC BY 3.0"
    else:
        licence = s["licences"][0]
    date = i.get("upload_date") or ""
    return {"source": source, "url": url, "page": i.get("webpage_url") or url, "titre": i.get("title"),
            "auteur": i.get("uploader") or i.get("channel") or "auteur inconnu", "licence": licence,
            "duree": i.get("duration"), "taille": [i.get("width"), i.get("height")],
            "date": f"{date[:4]}-{date[4:6]}-{date[6:]}" if len(date) == 8 else None}


# ---------------------------------------------------------------- extrait

def _slug(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:50] or "extrait"


def credit(info: dict, lieu: str, annee: str) -> str:
    """« Images : Douala, Littoral, 2023 · Kondah / Wikimedia Commons · CC BY-SA 4.0 · recadrées, sans son »."""
    s = sources()[info["source"]]
    auteur = re.sub(r"\s*\(.*?\)", "", info.get("auteur") or "").strip()[:40] or "auteur inconnu"
    droits = s.get("credit", "{auteur} · {licence}").format(auteur=auteur, licence=info["licence"], annee=annee or "")
    return " · ".join(x for x in [f"Images : {lieu}, {annee}" if annee else f"Images : {lieu}", droits, "recadrées, sans son"] if x)


def _telecharger(info: dict, dossier: Path) -> Path:
    if info["source"] in ("commons", "pixabay"):  # fichier direct
        sortie = dossier / ("source" + Path(urlparse(info["url"]).path).suffix)
        with requests.get(info["url"], headers=ENTETES if info["source"] == "commons" else {}, timeout=120, stream=True) as r:
            r.raise_for_status()
            with open(sortie, "wb") as f:
                for bloc in r.iter_content(1 << 20):
                    f.write(bloc)
        return sortie
    yt_dlp = _ytdlp()
    with yt_dlp.YoutubeDL({**YTDLP, "outtmpl": str(dossier / "source.%(ext)s"),
                           "format": "bv*[height<=1080]/b[height<=1080]/bv*/b"}) as y:
        y.download([info["url"]])
    return next(dossier.glob("source.*"))


def extraire(url: str, source: str, debut: float, duree: float, theme: str, montre: str, lieu: str,
             date: str | None, personnes: str, marque: str | None = None, producteur: bool = False, generique: bool = False) -> dict:
    """Coupe [debut, debut + duree] de la vidéo, la recadre en 720 x 1280 sans son et l'ajoute à banque_videos."""
    if theme not in THEMES:
        raise Refus(f"thème inconnu : {theme} ({', '.join(THEMES)})")
    if personnes not in PERSONNES:
        raise Refus(f"personnes : {' / '.join(PERSONNES)}")
    if personnes == "identifiable" or marque:  # même règle que les photos ; CC BY 4.0 de la Commission les exclut aussi
        raise Refus("visage reconnaissable ou marque : extrait refusé")
    if not MIN_DUREE <= duree <= MAX_DUREE:
        raise Refus(f"durée entre {MIN_DUREE:.0f} et {MAX_DUREE:.0f} s")
    if source == "youtube_cc" and not producteur:
        # une chaîne peut poser CC BY sur un reportage télé qu'elle reprend : la licence ne vaut que si elle a filmé
        raise Refus("YouTube : confirme que la chaîne a filmé elle-même ces images (--producteur)")
    info = infos(url, source)
    if info.get("duree") and debut + duree > float(info["duree"]) + 0.5:
        raise Refus(f"la vidéo ne dure que {info['duree']} s")
    index = json.loads((BANQUE / "index.json").read_text(encoding="utf-8")) if (BANQUE / "index.json").exists() else []
    if any(e["page"] == info["page"] and abs(e["debut"] - debut) < duree for e in index):
        raise Refus("cet extrait est déjà dans la banque")
    annee = (date or info.get("date") or "")[:4]
    cible = BANQUE / theme / f"{_slug(montre)}-{_slug(info['titre'] or '')[:20]}-{int(debut)}.mp4"
    cible.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        brut = _telecharger(info, Path(tmp))
        subprocess.run([_ffmpeg(), "-v", "error", "-y", "-ss", str(debut), "-i", str(brut), "-t", str(duree), "-an",
                        "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30,format=yuv420p",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "30", "-movflags", "+faststart", str(cible)], check=True)
    entree = {"theme": theme, "fichier": cible.relative_to(BANQUE).as_posix(), "montre": montre, "lieu": lieu,
              "date": date or info.get("date"), "annee": annee, "personnes": personnes, "marque": marque,
              "generique": generique, "source": source, "auteur": info["auteur"], "licence": info["licence"], "page": info["page"],
              "debut": debut, "duree": duree, "credit": credit(info, lieu, annee)}
    index.append(entree)
    (BANQUE / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return entree


def planche(fichier: Path) -> Path:
    """10 images de l'extrait sur une planche, pour vérifier ce qu'il montre avant de le garder."""
    sortie = fichier.with_suffix(".planche.png")
    subprocess.run([_ffmpeg(), "-v", "error", "-y", "-i", str(fichier), "-vf", "fps=1,scale=216:-1,tile=5x2",
                    "-frames:v", "1", str(sortie)], check=True)
    return sortie


# ---------------------------------------------------------------- repérage

REPERAGE = RACINE / "etat" / "reperage"  # hors dépôt (etat/*) : planches de travail, pas des extraits
# Requêtes par thème : lieux et objets que l'on voit, en français et en anglais (le Nord-Ouest et le Sud-Ouest
# filment en anglais). Un mot de marque (Eneo, Tradex) trouve les bonnes images, mais l'extrait n'en garde aucune.
REQUETES = {
    "agriculture": ["cacao Cameroun", "cocoa farm Cameroon", "plantation café Cameroun", "banane plantain Cameroun",
                    "maïs champ Cameroun", "agriculture Cameroun drone"],
    "bois_foret": ["forêt Cameroun drone", "Cameroon rainforest", "scierie Cameroun", "grumes Cameroun"],
    "carburant": ["station service Cameroun", "station essence Douala", "fuel station Cameroon", "Sonara Limbe",
                  "carburant Cameroun", "zoua zoua"],
    "eau": ["Sanaga fleuve", "chutes Ekom Nkam", "Wouri fleuve", "forage eau Cameroun", "borehole Cameroon",
            "inondation Douala", "Lobé chutes Kribi"],
    "education": ["école Cameroun", "school Cameroon", "université Yaoundé", "University of Buea",
                  "salle de classe Cameroun", "lycée Cameroun"],
    "electricite": ["barrage Nachtigal", "Lom Pangar", "Song Loulou", "barrage Memve'ele", "Cameroon dam",
                    "ligne haute tension Cameroun", "électricité Cameroun"],
    "elevage": ["élevage bovins Cameroun", "cattle Cameroon", "Ngaoundéré bétail", "zébus Adamaoua",
                "poulailler Cameroun", "poultry farm Cameroon", "élevage porc Cameroun"],
    "institutions": ["Assemblée nationale Yaoundé", "Palais des congrès Yaoundé", "Yaoundé centre administratif",
                     "Palais de l'Unité", "Yaoundé drone"],
    "marche": ["marché Mokolo Yaoundé", "marché Mfoundi", "marché central Douala", "marché Sandaga Douala",
               "market Cameroon", "marché Bafoussam"],
    "peche": ["pêche Kribi", "fishing Cameroon", "pêcheurs Limbé", "pirogues Cameroun", "poisson fumé Cameroun",
              "port de pêche Youpwé"],
    "port_aeroport": ["port de Kribi", "Kribi deep sea port", "port autonome de Douala", "aéroport Douala",
                      "aéroport Nsimalen", "Douala port containers"],
    "sante": ["hôpital Cameroun", "hospital Cameroon", "centre de santé Cameroun", "hôpital Laquintinie",
              "pharmacie Cameroun", "hôpital général Yaoundé"],
    "solaire": ["panneaux solaires Cameroun", "solar Cameroon", "centrale solaire Guider", "centrale solaire Maroua",
                "solar panels Cameroon village"],
    "transport": ["route Cameroun drone", "autoroute Yaoundé Nsimalen", "Camrail train", "gare Douala",
                  "moto taxi Douala", "bus Cameroun agence voyage", "embouteillage Douala"],
    "travail": ["chantier Cameroun", "construction Douala", "artisan Cameroun", "atelier couture Douala",
                "menuiserie Cameroun", "garage mécanique Douala"],
    "ville_habitat": ["Kribi drone", "Bafoussam drone", "Garoua drone", "Limbé drone", "Buea drone",
                      "Bamenda drone", "Ngaoundéré drone", "Bertoua drone", "Maroua drone", "Ebolowa drone"],
}
# Un titre qui ne nomme ni le pays ni un de ses lieux renvoie presque toujours ailleurs (Gabon, Côte d'Ivoire, musique)
LIEUX_CM = {"cameroun", "cameroon", "camerun", "camerún", "kamerun", "douala", "yaounde", "yaoundé", "kribi", "limbe",
            "limbé", "buea", "bafoussam", "garoua", "maroua", "ngaoundere", "ngaoundéré", "bertoua", "ebolowa", "bamenda",
            "dschang", "kumba", "edea", "édéa", "nkongsamba", "adamaoua", "sanaga", "wouri", "nachtigal", "mbalmayo",
            "foumban", "guider", "tiko", "mamfe", "batouri", "sangmelima", "sangmélima", "mokolo", "camrail"}
DUREE_REPERAGE = (8, 1800)


def au_cameroun(titre: str) -> bool:
    return bool(_mots(titre) & {m for l in LIEUX_CM for m in _mots(l)})  # au-delà de 30 min : conférences, émissions, rarement des images à couper


def _vus() -> set[str]:
    f = REPERAGE / "vus.json"
    return set(json.loads(f.read_text(encoding="utf-8"))) if f.exists() else set()


def _flux(info: dict) -> tuple[str, dict]:
    """Adresse directe d'une version légère de la vidéo, pour en tirer des images sans la télécharger."""
    if info["source"] == "commons":
        return info["url"], ENTETES
    if info["source"] == "pixabay":  # mp4 direct : ffmpeg y saute à distance
        return info["url"], {}
    yt_dlp = _ytdlp()
    with yt_dlp.YoutubeDL({**YTDLP, "format": "wv*[height>=240]/wv*/w"}) as y:
        i = y.extract_info(info["url"], download=False)
    return i["url"], i.get("http_headers") or {}


def planche_source(info: dict, sortie: Path, n: int = 12) -> list[float]:
    """n images réparties sur toute la vidéo source, l'instant écrit sous chacune : de quoi choisir --debut."""
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image, ImageDraw
    duree = float(info.get("duree") or 0)
    instants = [round(duree * (0.03 + 0.92 * k / (n - 1))) for k in range(n)]
    with tempfile.TemporaryDirectory() as tmp:
        if info["source"] == "commons":  # webm de Commons : la lecture à distance ne sait pas y sauter, on le prend
            url, h = str(_telecharger(info, Path(tmp))), ""
        else:
            url, entetes = _flux(info)
            h = "".join(f"{k}: {v}\r\n" for k, v in entetes.items())
        def image(k: int) -> Path | None:
            p = Path(tmp) / f"i{k:02d}.png"
            r = subprocess.run([_ffmpeg(), "-v", "error", "-y", *(["-headers", h] if h else []), "-ss", str(instants[k]),
                                "-i", url, "-frames:v", "1", "-vf", "scale=-2:200", str(p)], capture_output=True, timeout=90)
            return p if r.returncode == 0 and p.exists() else None
        with ThreadPoolExecutor(6) as ex:
            images = list(ex.map(image, range(n)))
        ims = [Image.open(p) if p else Image.new("RGB", (356, 200)) for p in images]
        w = max(i.width for i in ims)
        cols = 4
        planche_ = Image.new("RGB", (w * cols, 222 * ((n + cols - 1) // cols)), "black")
        d = ImageDraw.Draw(planche_)
        for k, im in enumerate(ims):
            x, y = (k % cols) * w, (k // cols) * 222
            planche_.paste(im, (x, y))
            d.text((x + 4, y + 204), f"{instants[k]} s", fill="white")
        sortie.parent.mkdir(parents=True, exist_ok=True)
        planche_.save(sortie)
    return instants


def reperer(theme: str, n: int = 8, requetes: list[str] | None = None) -> list[dict]:
    """Cherche des vidéos libres pour un thème (Commons, Pixabay et YouTube CC, licence lue) et fait une planche de chaque
    vidéo jamais vue, dans etat/reperage/<thème>/. Rien n'entre dans la banque : on regarde les planches, puis on
    lance « extraire » sur les passages retenus. Les vidéos vues ne reviennent plus (etat/reperage/vus.json)."""
    if theme not in THEMES:
        raise Refus(f"thème inconnu : {theme}")
    vus = _vus()
    index = json.loads((BANQUE / "index.json").read_text(encoding="utf-8")) if (BANQUE / "index.json").exists() else []
    vus |= {e["page"] for e in index}
    trouves: dict[str, dict] = {}
    bloque = False  # YouTube demande de se connecter : on ne lui envoie plus rien (pas de cookies de compte)
    for q in requetes or REQUETES[theme]:
        for chercher in (chercher_commons, chercher_pixabay, chercher_youtube_cc):
            if chercher is chercher_youtube_cc and bloque:
                continue
            try:
                res = chercher(q, n, au_cameroun) if chercher is chercher_youtube_cc else chercher(q, n)
            except Exception as e:  # une recherche qui échoue (429 de Commons) ne bloque pas les autres
                print(f"  {chercher.__name__} « {q} » : {str(e)[:80]}", file=sys.stderr)
                bloque = bloque or "not a bot" in str(e)
                continue
            for c in res:
                if not au_cameroun(c["titre"] or ""):
                    continue
                d = float(c.get("duree") or 0)
                if c["page"] not in vus and c["page"] not in trouves and DUREE_REPERAGE[0] <= d <= DUREE_REPERAGE[1]:
                    trouves[c["page"]] = {**c, "requete": q}
    return _planches(theme, trouves)


CATEGORIES_CM = ["Videos from Cameroon", *[f"Images from Wiki Loves Africa {a} in Cameroon" for a in range(2014, 2031)]]


def reperer_commons(n: int = 500) -> list[dict]:
    """Toutes les vidéos libres de Commons filmées au Cameroun, sans thème fixé d'avance : catégories du pays et du
    concours Wiki Loves Africa, plus la recherche dans les descriptions (le titre d'un fichier ne dit souvent rien).
    Planches dans etat/reperage/commons/ ; le thème se choisit en les regardant."""
    vus = _vus() | {e["page"] for e in (json.loads((BANQUE / "index.json").read_text(encoding="utf-8"))
                                        if (BANQUE / "index.json").exists() else [])}
    trouves: dict[str, dict] = {}
    lots = [lambda k=k: categorie_commons(k, n) for k in CATEGORIES_CM]
    lots += [lambda q=q: _commons({"generator": "search", "gsrsearch": f"{q} filetype:video", "gsrnamespace": 6,
                                   "gsrlimit": 50}) for q in ("Cameroon", "Cameroun", "Douala", "Yaoundé", "Bafoussam",
                                                              "Garoua", "Kribi", "Bamenda", "Buea", "Maroua", "Ngaoundéré")]
    for lot in lots:
        try:
            res = lot()
        except Exception as e:
            print(f"  commons : {str(e)[:80]}", file=sys.stderr)
            continue
        for c in res:
            d = float(c.get("duree") or 0)
            if (c["page"] not in vus and c["page"] not in trouves and DUREE_REPERAGE[0] <= d <= DUREE_REPERAGE[1]
                    and au_cameroun(f"{c['titre']} {c.get('description', '')}")):
                trouves[c["page"]] = c
    return _planches("commons", trouves)


def reperer_pixabay() -> list[dict]:
    """Toutes les vidéos Pixabay dont les mots clés nomment le Cameroun ou une de ses villes (une trentaine fin 2026,
    dont des races de moutons « Cameroon sheep » filmées ailleurs : le lieu se vérifie sur la planche)."""
    vus = _vus() | {e["page"] for e in (json.loads((BANQUE / "index.json").read_text(encoding="utf-8"))
                                        if (BANQUE / "index.json").exists() else [])}
    trouves: dict[str, dict] = {}
    for q in ("Cameroon", "Cameroun", "Douala", "Yaoundé", "Kribi", "Limbe", "Buea", "Bamenda", "Bafoussam", "Garoua",
              "Maroua", "Ngaoundéré", "Edea", "Sanaga"):
        try:
            res = chercher_pixabay(q, 200)
        except Refus:
            raise
        except Exception as e:
            print(f"  pixabay « {q} » : {str(e)[:80]}", file=sys.stderr)
            continue
        for c in res:
            d = float(c.get("duree") or 0)
            if c["page"] not in vus and c["page"] not in trouves and DUREE_REPERAGE[0] <= d and au_cameroun(c["titre"]):
                trouves[c["page"]] = c
    return _planches("pixabay", trouves)


def _planches(nom: str, trouves: dict[str, dict]) -> list[dict]:
    dossier = REPERAGE / nom
    f = REPERAGE / f"{nom}.json"
    deja = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    nouveaux = []
    for c in trouves.values():
        num = len(deja) + len(nouveaux) + 1
        try:
            c["instants"] = planche_source(c, dossier / f"{num:03d}.png")
        except Exception as e:
            print(f"  planche impossible ({c['titre'][:50]}) : {str(e)[:80]}", file=sys.stderr)
            continue
        c["planche"] = f"{num:03d}.png"
        nouveaux.append(c)
        print(f"{num:03d}  {c['source']:10} {int(float(c.get('duree') or 0)):5d} s  {c['auteur'][:25]:25}  {c['titre'][:70]}", flush=True)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(deja + nouveaux, ensure_ascii=False, indent=1), encoding="utf-8")
    (REPERAGE / "vus.json").write_text(json.dumps(sorted(_vus() | {c["page"] for c in nouveaux}), ensure_ascii=False, indent=0),
                                        encoding="utf-8")
    return nouveaux


# ---------------------------------------------------------------- choix pour un Short

def dans_banque(theme: str | None, lieu: str | None, pris: set[str], n: int = 2) -> list[dict]:
    """Jusqu'à n extraits vérifiés du thème de l'article (ou du lieu nommé), pas déjà pris dans ce Short. Seuls les
    extraits « génériques » : une inondation filmée à Bepanda n'illustre pas un article sur le prix de l'eau."""
    f = BANQUE / "index.json"
    if not f.exists():
        return []
    voulus = _mots(lieu or "")
    pays = (lieu or "Cameroun").strip()
    choisis = []
    for e in json.loads(f.read_text(encoding="utf-8")):
        # 11/12/2026 : des plans de Douala dans le Short burkinabè du 11-Décembre. Un extrait sans champ « pays » est
        # camerounais (toute la banque l'était) ; il n'illustre qu'un article du même pays.
        if (e.get("pays") or "Cameroun") != pays:
            continue
        if not e.get("generique") or e["fichier"] in pris or e["personnes"] not in ("aucune", "loin", "foule") or e.get("marque"):
            continue
        if e["theme"] == theme or (voulus and voulus <= _mots(e["lieu"]) and e["theme"] == "ville_habitat"):
            choisis.append(e)
        if len(choisis) >= n:
            break
    return choisis


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m agent.capsules")
    sp = p.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("chercher")
    c.add_argument("requete")
    c.add_argument("--source", default="commons,youtube_cc")
    c.add_argument("--url", help="page d'un clip précis (Commission européenne)")
    x = sp.add_parser("extraire")
    x.add_argument("url")
    x.add_argument("--source", default=None)
    x.add_argument("--debut", type=float, required=True)
    x.add_argument("--duree", type=float, default=8)
    x.add_argument("--theme", required=True, choices=THEMES)
    x.add_argument("--montre", required=True)
    x.add_argument("--lieu", required=True)
    x.add_argument("--date")
    x.add_argument("--personnes", required=True, choices=PERSONNES)
    x.add_argument("--marque")
    x.add_argument("--generique", action="store_true", help="illustre le thème sans montrer un événement précis "
                   "(un port, un marché) : seul ce type d'extrait passe tout seul dans un Short")
    x.add_argument("--producteur", action="store_true", help="YouTube : la chaîne a filmé elle-même ces images")
    v = sp.add_parser("planche")
    v.add_argument("fichier", type=Path)
    r = sp.add_parser("reperer", help="planches de vidéos libres jamais vues, par thème, dans etat/reperage/ ; "
                      "« commons » : toutes les vidéos de Commons filmées au Cameroun")
    r.add_argument("themes", nargs="+", choices=(*THEMES, "commons", "pixabay"))
    r.add_argument("--n", type=int, default=8, help="résultats lus par requête et par source")
    r.add_argument("--requete", action="append", help="remplace les requêtes prévues pour ce thème")
    a = p.parse_args(argv)
    try:
        if a.cmd == "chercher":
            res = []
            for s in a.source.split(","):
                source_active(s)
                if a.url:
                    res.append(infos(a.url, s))
                elif s == "commons":
                    res += chercher_commons(a.requete)
                elif s == "youtube_cc":
                    res += chercher_youtube_cc(a.requete)
                elif s == "pixabay":
                    res += chercher_pixabay(a.requete)
            print(json.dumps(res, ensure_ascii=False, indent=1))
        elif a.cmd == "extraire":
            source = a.source or ("commons" if "wikimedia.org" in a.url else "youtube_cc" if "youtu" in a.url
                                 else "pixabay" if "pixabay.com" in a.url else None)
            if not source:
                raise Refus("précise --source")
            print(json.dumps(extraire(a.url, source, a.debut, a.duree, a.theme, a.montre, a.lieu, a.date, a.personnes, a.marque, a.producteur, a.generique),
                             ensure_ascii=False, indent=1))
        elif a.cmd == "reperer":
            for t in a.themes:
                print(f"== {t}")
                nouveaux = (reperer_commons() if t == "commons" else reperer_pixabay() if t == "pixabay"
                            else reperer(t, a.n, a.requete))
                print(f"   {len(nouveaux)} vidéo(s) à regarder dans {REPERAGE / t}")
        else:
            print(planche(a.fichier))
    except Refus as e:
        raise SystemExit(f"refusé : {e}")


if __name__ == "__main__":
    main()

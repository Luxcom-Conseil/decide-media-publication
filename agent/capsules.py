"""Inserts vidéo des Shorts (« capsules » type reportage TV) : banque de courts extraits libres, vérifiés, avec crédit.

Même principe que banque_photos (medias_commons.dans_banque) : une recherche libre donne des images hors sujet, donc
rien n'entre dans un Short sans être passé par la banque. La banque se remplit sur le PC, pas sur GitHub Actions
(YouTube y bloque les serveurs) :

    python -m agent.capsules chercher "port de Douala"                  # Commons + YouTube CC, licence lue
    python -m agent.capsules chercher "Global Gateway Africa" --source commission_europeenne --url <page du clip>
    python -m agent.capsules extraire <url> --debut 12 --duree 8 --theme port_aeroport \\
        --montre "porte-conteneurs à quai" --lieu "Douala, Littoral" --date 2023-05-04 --personnes aucune
    python -m agent.capsules planche banque_videos/port_aeroport/xxx.mp4  # 10 images pour vérifier ce qu'il montre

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

def chercher_commons(requete: str, n: int = 15) -> list[dict]:
    """Vidéos de Wikimedia Commons sous licence libre dont le titre contient l'essentiel des mots de la requête."""
    r = requests.get(API, headers=ENTETES, timeout=30, params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{requete} filetype:video",
        "gsrnamespace": 6, "gsrlimit": n, "prop": "imageinfo", "iiprop": "url|extmetadata|mime|size"})
    r.raise_for_status()
    voulus = _mots(requete)
    sortie = []
    for p in sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        licence = _texte(meta, "LicenseShortName")
        if not LICENCES.match(licence) or not info.get("url"):
            continue
        titre = p.get("title", "").removeprefix("File:")
        if voulus and len(voulus & _mots(titre)) < max(1, len(voulus) // 2):
            continue
        sortie.append({"source": "commons", "url": info["url"], "page": info.get("descriptionurl"), "titre": titre,
                       "auteur": _texte(meta, "Artist") or "auteur inconnu", "licence": licence,
                       "duree": info.get("duration"), "taille": [info.get("width"), info.get("height")],
                       "date": _texte(meta, "DateTimeOriginal")[:10] or None})
    return sortie


def chercher_youtube_cc(requete: str, n: int = 10) -> list[dict]:
    """Vidéos YouTube filtrées « Creative Commons », licence confirmée vidéo par vidéo dans ses métadonnées."""
    yt_dlp = _ytdlp()
    url = f"https://www.youtube.com/results?search_query={requests.utils.quote(requete)}&sp={YOUTUBE_CC}"
    with yt_dlp.YoutubeDL({**YTDLP, "extract_flat": True, "playlistend": n}) as y:
        liste = y.extract_info(url, download=False).get("entries") or []
    sortie = []
    for e in liste[:n]:
        try:
            sortie.append(infos(e.get("url") or f"https://www.youtube.com/watch?v={e['id']}", "youtube_cc"))
        except Refus:
            continue
    return sortie


def infos(url: str, source: str) -> dict:
    """Métadonnées d'une vidéo (titre, auteur, licence, durée), après contrôle de la source et de la licence."""
    s = source_active(source)
    if source == "commons":
        nom = urlparse(url).path.rsplit("/", 1)[-1]
        trouve = [c for c in chercher_commons(requests.utils.unquote(nom).rsplit(".", 1)[0], 5) if c["url"] == url or c["page"] == url]
        if not trouve:
            raise Refus("fichier Commons introuvable ou licence non libre")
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
    if info["source"] == "commons":  # fichier direct
        sortie = dossier / ("source" + Path(urlparse(info["url"]).path).suffix)
        with requests.get(info["url"], headers=ENTETES, timeout=120, stream=True) as r:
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


# ---------------------------------------------------------------- choix pour un Short

def dans_banque(theme: str | None, lieu: str | None, pris: set[str], n: int = 2) -> list[dict]:
    """Jusqu'à n extraits vérifiés du thème de l'article (ou du lieu nommé), pas déjà pris dans ce Short. Seuls les
    extraits « génériques » : une inondation filmée à Bepanda n'illustre pas un article sur le prix de l'eau."""
    f = BANQUE / "index.json"
    if not f.exists():
        return []
    voulus = _mots(lieu or "")
    choisis = []
    for e in json.loads(f.read_text(encoding="utf-8")):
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
            print(json.dumps(res, ensure_ascii=False, indent=1))
        elif a.cmd == "extraire":
            source = a.source or ("commons" if "wikimedia.org" in a.url else "youtube_cc" if "youtu" in a.url else None)
            if not source:
                raise Refus("précise --source")
            print(json.dumps(extraire(a.url, source, a.debut, a.duree, a.theme, a.montre, a.lieu, a.date, a.personnes, a.marque, a.producteur, a.generique),
                             ensure_ascii=False, indent=1))
        else:
            print(planche(a.fichier))
    except Refus as e:
        raise SystemExit(f"refusé : {e}")


if __name__ == "__main__":
    main()

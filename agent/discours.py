"""La vraie voix des chefs d'État dans les reportages : courts extraits de leurs discours publics (demande de Stéphane, 01/01/2027 :
« un reportage s'appuie sur des extraits vidéo du discours »).

Cadre : discours officiel, pris sur la chaîne officielle de l'institution ou de la télévision publique ; 14 secondes au plus par extrait,
45 secondes et un tiers de la vidéo au plus ; la phrase est donnée telle qu'elle est dite, l'auteur, la date et la source restent à
l'écran ; chaque extrait est commenté. Tourne sur le PC (yt-dlp et la transcription locale ; YouTube refuse les serveurs), sans cookies
ni contournement : un refus de la plateforme, et le reportage se fait sans extrait.

La réserve : production/discours.json (catalogue lu par les tâches qui écrivent les lots) et la version « discours » du dépôt (les
fichiers, que les serveurs téléchargent). Un article demande un extrait par son numéro : `extraits_discours`.

    python -m agent.discours <url> <mots.json> <citations.json> <dossier>      coupe les extraits
    python -m agent.discours --reserve <cle> <pays> <date> <dossier>           les ajoute à la réserve
"""
from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

MAX_EXTRAIT, MAX_TOTAL, MAX_PART = 14.0, 45.0, 1 / 3
MARGE = 0.18


def _mots(t: str) -> list[str]:
    return re.findall(r"\w+", t.lower().replace("’", "'"))


def situer(citation: str, mots: list, seuil: float = 0.8) -> dict | None:
    """Où la phrase est dite : début, fin et mots horodatés. Rien si la transcription ne la retrouve pas nettement."""
    plats = [(w, i) for i, m in enumerate(mots) for w in _mots(m[2])]
    c, meilleur = _mots(citation), (0.0, 0, 0)
    if len(c) < 3:
        return None
    for d in range(len(plats)):
        if len({w for w, _ in plats[d:d + len(c)]} & set(c)) < len(set(c)) * 0.5:
            continue
        for n in range(max(2, len(c) - 2), len(c) + 4):  # la transcription coupe parfois un mot en deux
            if d + n > len(plats):
                break
            r = difflib.SequenceMatcher(None, " ".join(w for w, _ in plats[d:d + n]), " ".join(c), autojunk=False).ratio()
            if r > meilleur[0]:
                meilleur = (r, plats[d][1], plats[d + n - 1][1])
    r, a, b = meilleur
    if r < seuil or mots[b][1] - mots[a][0] > MAX_EXTRAIT:
        return None
    return {"debut": mots[a][0], "fin": mots[b][1], "accord": round(r, 2), "entendu": "".join(m[2] for m in mots[a:b + 1]).strip()}


def minuter(citation: str, mots: list, debut: float, fin: float) -> list[list]:
    """Les mots de la citation exacte, calés sur les temps de la transcription."""
    dits = [m for m in mots if m[0] >= debut - 0.01 and m[1] <= fin + 0.01]
    affiches = citation.split()
    return [[w, round(MARGE + dits[min(len(dits) - 1, round(i * (len(dits) - 1) / max(1, len(affiches) - 1)))][0] - debut, 2)]
            for i, w in enumerate(affiches)] if dits else []


def telecharger(url: str, dossier: Path) -> Path:
    """La vidéo entière, une seule fois : bien plus rapide que de redemander chaque passage."""
    import imageio_ffmpeg
    import yt_dlp

    from .capsules import YTDLP
    brut = dossier / "discours.mp4"
    if not brut.exists():
        with yt_dlp.YoutubeDL({**YTDLP, "outtmpl": str(brut), "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]", "merge_output_format": "mp4",
                               "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(), "concurrent_fragment_downloads": 4}) as y:
            y.download([url])
    return brut


def couper(brut: Path, debut: float, fin: float, sortie: Path, centre: float = 0.5) -> Path:
    """L'extrait : image recadrée en vertical (sortie.mp4, muet) et son d'origine mis au niveau de la voix (sortie.wav)."""
    import imageio_ffmpeg
    ff, duree = imageio_ffmpeg.get_ffmpeg_exe(), fin - debut + 2 * MARGE
    coupe = ["-ss", f"{max(0.0, debut - MARGE):.3f}", "-t", f"{duree:.3f}", "-i", str(brut)]
    subprocess.run([ff, "-v", "error", "-y", *coupe, "-an", "-vf",
                    f"crop=w='min(iw,ih*9/16)':h='min(ih,iw*16/9)':x='(iw-ow)*{centre:.2f}',scale=1080:1920:flags=lanczos,fps=30,format=yuv420p",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-g", "15", "-movflags", "+faststart", str(sortie.with_suffix(".mp4"))], check=True)
    subprocess.run([ff, "-v", "error", "-y", *coupe, "-vn", "-ac", "1", "-af",
                    f"loudnorm=I=-13:TP=-1.5:LRA=6,aresample=48000,afade=t=in:d=0.08,afade=t=out:st={duree - 0.12:.3f}:d=0.12", str(sortie.with_suffix(".wav"))], check=True)
    return sortie.with_suffix(".mp4")


def preparer(url: str, mots: list, citations: list[dict], dossier: Path, journal=print, centre: float = 0.5, max_total: float = 90.0) -> list[dict]:
    """citations : [{"apres": n° de la phrase qui précède (-1 : ouverture), "texte", "auteur", "detail", "source"}]."""
    dossier.mkdir(parents=True, exist_ok=True)
    out, total = [], 0.0
    for n, c in enumerate(citations):
        ou = situer(c["texte"], mots)
        if not ou or total + ou["fin"] - ou["debut"] > max_total:
            journal(f"      · extrait écarté ({'trop long au total' if ou else 'phrase non retrouvée dans le discours'}) : {c['texte'][:70]}")
            continue
        try:
            f = couper(telecharger(url, dossier), ou["debut"], ou["fin"], dossier / f"extrait-{n}", centre)
        except Exception as e:
            journal(f"      · extrait refusé par la plateforme : {str(e)[:100]}")
            continue
        duree = ou["fin"] - ou["debut"] + 2 * MARGE
        total += duree
        out.append({**c, "video": str(f), "audio": str(f.with_suffix(".wav")), "duree": round(duree, 2), "url": url, "a": round(ou["debut"], 1),
                    "mots": minuter(c["texte"], mots, ou["debut"], ou["fin"]), "accord": ou["accord"], "entendu": ou["entendu"]})
        journal(f"      🎙️ extrait de {duree:.1f} s à {ou['debut'] // 60:.0f} min {ou['debut'] % 60:02.0f} : {ou['entendu'][:90]}")
    (dossier / "extraits.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


RACINE = Path(__file__).resolve().parent.parent
CATALOGUE = RACINE / "production" / "discours.json"
VERSION = "discours"  # version « brouillon » : le dépôt est public, les extraits ne le sont pas ; lue avec GH_TOKEN


def catalogue() -> dict:
    return json.loads(CATALOGUE.read_text(encoding="utf-8")) if CATALOGUE.exists() else {"extraits": []}


def demandes(article: dict, phrases: list[dict], dossier: Path, journal=print) -> list[dict]:
    """`extraits_discours` : [{"id", "apres"}], `apres` = « ouverture » ou le début de la phrase qui précède l'extrait."""
    connus, out = {x["id"]: x for x in catalogue()["extraits"]}, []
    for d in article.get("extraits_discours") or []:
        x, apres = connus.get(str(d.get("id"))), _mots(str(d.get("apres") or ""))
        k = -1 if apres == ["ouverture"] else next((i for i, p in enumerate(phrases) if apres and _mots(p["dit"])[:len(apres)] == apres), None)
        if not x or k is None:
            journal(f"      · extrait de discours introuvable : {d}")
            continue
        try:
            subprocess.run(["gh", "release", "download", VERSION, "-p", f"{x['id']}.*", "-D", str(dossier), "--clobber"],
                           check=True, cwd=RACINE, timeout=120, capture_output=True)
        except Exception as e:
            journal(f"      · extrait de discours indisponible : {str(e)[:90]}")
            continue
        out.append({**x, "apres": k, "video": str(dossier / f"{x['id']}.mp4"), "audio": str(dossier / f"{x['id']}.wav")})
    return out


def mettre_en_reserve(cle: str, pays: str, jour: str, dossier: Path) -> list[dict]:
    """Dépose les extraits d'un dossier dans la version « discours » du dépôt et les inscrit au catalogue."""
    import shutil
    cat, fiches = catalogue(), []
    for n, x in enumerate(json.loads((dossier / "extraits.json").read_text(encoding="utf-8")), 1):
        i = f"{cle}-{jour}-{n:02d}"
        for c, suffixe in (("video", "mp4"), ("audio", "wav")):
            shutil.copy(x[c], dossier / f"{i}.{suffixe}")
        subprocess.run(["gh", "release", "upload", VERSION, str(dossier / f"{i}.mp4"), str(dossier / f"{i}.wav"), "--clobber"], check=True, cwd=RACINE)
        fiches.append({"id": i, "pays": pays, "date": jour, **{c: x.get(c) for c in ("texte", "contexte", "auteur", "detail", "source", "url", "a", "duree", "mots")}})
    cat["extraits"] = [x for x in cat["extraits"] if not x["id"].startswith(f"{cle}-{jour}-")] + fiches
    CATALOGUE.write_text(json.dumps(cat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return fiches


if __name__ == "__main__" and sys.argv[1] == "--reserve":
    print(len(mettre_en_reserve(*sys.argv[2:5], Path(sys.argv[5]))), "extraits en réserve")
elif __name__ == "__main__":
    u, m, c, d = sys.argv[1:5]
    preparer(u, json.loads(Path(m).read_text(encoding="utf-8")), json.loads(Path(c).read_text(encoding="utf-8")), Path(d))

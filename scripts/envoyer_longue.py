"""Envoie une vidéo longue (16:9) sur une chaîne YouTube DECIDE, en privé avec publication programmée.

python scripts/envoyer_longue.py --video F.mp4 --titre "…" --description F.txt --miniature F.jpg --quand 2026-12-22T20:30
Heure de Paris. Même contrôle de chaîne que les Shorts ; refuse un titre déjà présent parmi les 50 dernières vidéos.
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from agent.config import charger_config  # noqa: E402
from agent.publieurs import youtube as yt  # noqa: E402

CHAINES = {"cameroun": yt.YouTube, "burkina": yt.YouTubeBurkina}


def _env() -> None:
    f = RACINE / ".env"
    for l in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []):
        if l.startswith("YOUTUBE_") and "=" in l:
            k, v = l.split("=", 1)
            os.environ.setdefault(k, v.strip().strip("\"'"))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--chaine", choices=CHAINES, default="cameroun")
    for a in ("video", "titre", "description", "miniature", "quand"):
        p.add_argument("--" + a, required=True)
    p.add_argument("--tags", default="")
    a = p.parse_args()
    from googleapiclient.http import MediaFileUpload
    _env()
    quand = datetime.fromisoformat(a.quand).replace(tzinfo=ZoneInfo("Europe/Paris")).astimezone(timezone.utc)
    if quand <= datetime.now(timezone.utc):
        sys.exit("heure déjà passée")
    y = CHAINES[a.chaine](charger_config(str(RACINE / "config.yaml")))
    y._controler_chaine()
    if y.trouver_programme(a.titre):
        sys.exit("cette vidéo est déjà sur la chaîne : rien envoyé")
    desc = Path(a.description).read_text(encoding="utf-8")[:4700] + y._lien_abonnement()
    corps = {"snippet": {"title": a.titre[:100], "description": desc.replace("<", "").replace(">", ""),
                         "tags": [t.strip() for t in a.tags.split(",") if t.strip()] + ["DECIDE MEDIA"],
                         "categoryId": "25", "defaultLanguage": "fr", "defaultAudioLanguage": "fr"},
             "status": {"privacyStatus": "private", "publishAt": quand.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                        "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    svc = y._service()
    req = svc.videos().insert(part="snippet,status", body=corps, media_body=MediaFileUpload(
        a.video, mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True))
    rep = None
    while rep is None:
        _, rep = req.next_chunk(num_retries=3)
    vid = rep["id"]
    print("https://youtu.be/" + vid)
    try:
        svc.thumbnails().set(videoId=vid, media_body=MediaFileUpload(a.miniature, mimetype="image/jpeg")).execute()
        print("miniature posée")
    except Exception as e:  # la vidéo reste programmée
        print("miniature refusée :", str(e)[:200])
    v = svc.videos().list(part="status,snippet,processingDetails", id=vid).execute()["items"][0]
    print(v["snippet"]["channelTitle"], "|", v["snippet"]["title"], "|", v["status"], v.get("processingDetails", {}).get("processingStatus"))


if __name__ == "__main__":
    main()

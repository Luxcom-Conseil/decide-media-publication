"""Commentaires des chaînes YouTube DECIDE MEDIA (demande de Stéphane du 22/12/2026) : un passage par jour.

Pour chaque chaîne (Cameroun, Burkina, Afrique, Bénin), on lit les commentaires des 3 derniers jours :
- une vraie question à laquelle la description de la vidéo répond → une réponse courte, sourcée, au nom de la chaîne ;
- une insulte, une arnaque, un numéro de téléphone, un lien ou du spam → masqué (« en attente d'examen » : réversible
  dans YouTube Studio, rien n'est supprimé) ;
- le reste (avis, encouragements, désaccords polis, débat) → on n'y touche pas : DECIDE ne débat pas avec le public.

Le tri et la réponse sont demandés à Gemini (offre gratuite, clé GEMINI_API_KEY), puis contrôlés ici : un chiffre absent
de la description, un lien, un numéro ou une réponse sans source font tomber la réponse (rien n'est publié).
Au plus 10 actions par chaîne et par passage (quota YouTube : 50 unités par réponse ou masquage).

Droits : il faut le droit « youtube.force-ssl » (gérer les commentaires). Les jetons d'envoi d'avant le 22/12/2026 ne
l'ont pas : la chaîne est alors sautée avec un message, sans rien casser. Réautorisation : scripts/jeton_youtube.py.

    python -m agent.commentaires_youtube [--simulation] [--chaine cameroun|burkina|afrique|benin]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
JOURNAL = RACINE / "etat" / "commentaires_youtube.json"
CHAINES = {"cameroun": "", "burkina": "_BURKINA", "afrique": "_AFRIQUE", "benin": "_BENIN"}
ACTIONS_MAX = 10
FENETRE_JOURS = 3

SYSTEME = """Tu gères les commentaires d'une chaîne YouTube d'information, DECIDE MEDIA, en français.
On te donne un commentaire d'internaute et la description de la vidéo commentée (le texte de l'article, ses sources).
Classe le commentaire dans une seule catégorie :
- "question" : une vraie question sur le sujet de la vidéo (montant, date, démarche, lieu, qui est concerné…) ;
- "insulte" : injure, haine, menace, propos raciste ou sexuel, attaque contre une personne ;
- "spam" : arnaque, promesse d'argent, numéro de téléphone, lien, publicité, message hors sujet répété ;
- "autre" : tout le reste (avis, accord, désaccord poli, encouragement, débat politique, question hors sujet).
Pour une "question" seulement, et seulement si la description contient la réponse, écris "reponse" :
- 1 à 2 phrases, 300 caractères au plus, vouvoiement, ton neutre et poli ;
- uniquement des faits présents dans la description, avec les mêmes chiffres, sans en ajouter ni arrondir ;
- nomme la source comme la description la nomme (« selon le ministère… », « d'après la BEAC… ») ;
- ni lien, ni numéro de téléphone, ni avis, ni conseil, ni promesse, ni emoji ; ne parle jamais de toi.
Si la description ne permet pas de répondre avec certitude, "reponse" vaut null.
Ne réponds jamais à un débat, une provocation ou une question politique sur une personne : catégorie "autre"."""

SCHEMA = {"type": "object", "properties": {
    "categorie": {"type": "string", "enum": ["question", "insulte", "spam", "autre"]},
    "reponse": {"type": ["string", "null"]}}, "required": ["categorie", "reponse"]}

TELEPHONE = re.compile(r"(?:\+?\d[\s.-]?){8,}")
LIEN = re.compile(r"https?://|www\.|\.com\b|\.net\b|wa\.me|t\.me", re.I)


def _nombres(texte: str) -> set[str]:
    return {re.sub(r"[\s\u202f\u00a0.]", "", n).replace(",", ".") for n in re.findall(r"\d[\d\s\u202f\u00a0.,]*\d|\d", texte)}


def controler_reponse(reponse: str, description: str) -> list[str]:
    """Raisons de refuser une réponse générée (liste vide = publiable)."""
    raisons = []
    if not reponse or len(reponse) > 320:
        raisons.append("vide ou trop longue")
    if LIEN.search(reponse or ""):
        raisons.append("contient un lien")
    if TELEPHONE.search(reponse or ""):
        raisons.append("contient un numéro")
    absents = _nombres(reponse or "") - _nombres(description)
    if absents:
        raisons.append(f"chiffres absents de la description : {', '.join(sorted(absents))}")
    if not re.search(r"\b(selon|d'après|d’après|indique|annonce|précise)\b", reponse or "", re.I):
        raisons.append("aucune source nommée")
    return raisons


def _gemini(commentaire: str, titre: str, description: str) -> dict:
    import requests

    from .config import charger_config

    modeles = (charger_config(str(RACINE / "config.yaml")).get("video") or {}).get("modeles_gemini") or ["gemini-3.5-flash"]
    message = f"Titre de la vidéo : {titre}\n\nDescription :\n{description[:4000]}\n\nCommentaire :\n{commentaire[:1500]}"
    erreur = "?"
    for modele in modeles:
        for pause in (0, 15):
            time.sleep(pause)
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent",
                                  timeout=60, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                                  json={"systemInstruction": {"parts": [{"text": SYSTEME}]},
                                        "contents": [{"role": "user", "parts": [{"text": message}]}],
                                        "generationConfig": {"responseMimeType": "application/json",
                                                             "responseJsonSchema": SCHEMA,
                                                             "thinkingConfig": {"thinkingLevel": "low"}}})
            except requests.RequestException as e:
                erreur = f"{modele} : {type(e).__name__}"
                continue
            if r.status_code == 200:
                cand = (r.json().get("candidates") or [{}])[0]
                return json.loads("".join(p.get("text", "") for p in cand["content"]["parts"]))
            erreur = f"{modele} : HTTP {r.status_code}"
            if r.status_code not in (429, 500, 503):
                break
    raise RuntimeError(f"Gemini indisponible ({erreur})")


def _service(suffixe: str):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    # scopes=None : le jeton garde les droits qu'il a reçus (demander force-ssl à un jeton d'envoi ferait échouer
    # le rafraîchissement, et donc aussi les envois de vidéos s'ils partageaient ce code).
    creds = Credentials(None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN" + suffixe],
                        token_uri="https://oauth2.googleapis.com/token",
                        client_id=os.environ["YOUTUBE_CLIENT_ID" + suffixe],
                        client_secret=os.environ["YOUTUBE_CLIENT_SECRET" + suffixe])
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _charger_journal() -> dict:
    try:
        return json.loads(JOURNAL.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def traiter_chaine(nom: str, suffixe: str, journal: dict, simulation: bool, log=print) -> dict:
    from googleapiclient.errors import HttpError

    bilan = {"lus": 0, "reponses": 0, "masques": 0, "refus": 0}
    if not os.environ.get("YOUTUBE_REFRESH_TOKEN" + suffixe):
        log(f"  {nom} : pas d'accès YouTube dans l'environnement, chaîne sautée")
        return bilan
    vus = journal.setdefault(nom, {})
    yt = _service(suffixe)
    try:
        items = yt.channels().list(part="id,snippet", mine=True).execute().get("items") or []
        if not items:
            log(f"  {nom} : ce compte Google n'a pas de chaîne YouTube : réautoriser en choisissant la bonne chaîne")
            return bilan
        chaine = items[0]["id"]
        log(f"  {nom} : chaîne « {items[0]['snippet']['title']} »")
        fils = yt.commentThreads().list(part="snippet", allThreadsRelatedToChannelId=chaine, maxResults=100,
                                        order="time", textFormat="plainText").execute().get("items", [])
    except HttpError as e:
        log(f"  {nom} : lecture impossible (HTTP {e.status_code} {e.reason})")
        return bilan
    limite = datetime.now(timezone.utc) - timedelta(days=FENETRE_JOURS)
    descriptions: dict[str, tuple[str, str]] = {}
    actions = 0
    for fil in fils:
        haut = fil["snippet"]["topLevelComment"]
        s = haut["snippet"]
        cid = haut["id"]
        if cid in vus or s.get("authorChannelId", {}).get("value") == chaine:
            continue
        if datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00")) < limite:
            break  # du plus récent au plus ancien
        if actions >= ACTIONS_MAX:
            break
        bilan["lus"] += 1
        vid = s.get("videoId") or fil["snippet"].get("videoId")
        if vid not in descriptions:
            items = yt.videos().list(part="snippet", id=vid).execute().get("items", [])
            descriptions[vid] = (items[0]["snippet"]["title"], items[0]["snippet"]["description"]) if items else ("", "")
        titre, description = descriptions[vid]
        texte = s.get("textOriginal") or s.get("textDisplay") or ""
        try:
            avis = _gemini(texte, titre, description)
        except RuntimeError as e:
            log(f"  {nom} : {e} ; passage arrêté pour cette chaîne")
            break
        cat, rep = avis.get("categorie"), (avis.get("reponse") or "").strip()
        trace = {"date": s["publishedAt"][:10], "video": vid, "categorie": cat, "action": "aucune"}
        try:
            if cat in ("insulte", "spam"):
                if not simulation:
                    yt.comments().setModerationStatus(id=cid, moderationStatus="heldForReview").execute()
                trace["action"] = "masqué"
                bilan["masques"] += 1
                actions += 1
            elif cat == "question" and rep:
                raisons = controler_reponse(rep, description)
                if raisons:
                    trace["action"] = "réponse refusée : " + " ; ".join(raisons)
                    bilan["refus"] += 1
                else:
                    if not simulation:
                        yt.comments().insert(part="snippet", body={"snippet": {"parentId": cid, "textOriginal": rep}}).execute()
                    trace["action"] = "répondu"
                    trace["reponse"] = rep
                    bilan["reponses"] += 1
                    actions += 1
        except HttpError as e:
            if e.status_code == 403 and "insufficient" in str(e).lower():
                option = "" if nom == "cameroun" else f" --antenne {nom}"
                log(f"  {nom} : le jeton n'a pas le droit de gérer les commentaires : réautorisation nécessaire "
                    f"(python scripts/jeton_youtube.py{option})")
                break
            if "quota" in str(e).lower():
                log(f"  {nom} : quota YouTube du jour atteint, suite au prochain passage")
                break
            trace["action"] = f"erreur HTTP {e.status_code}"
        log(f"  {nom} : [{cat}] {texte[:70]!r} → {trace['action']}" + (f" : {rep}" if trace.get("reponse") else ""))
        if not simulation:
            vus[cid] = trace
    # le journal ne garde que 30 jours
    garde = (datetime.now(timezone.utc) - timedelta(days=30)).date().isoformat()
    journal[nom] = {k: v for k, v in vus.items() if v.get("date", "") >= garde}
    return bilan


def main(argv: list[str] | None = None) -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8")
    from .__main__ import _charger_env

    _charger_env()
    p = argparse.ArgumentParser(prog="agent.commentaires_youtube")
    p.add_argument("--simulation", action="store_true", help="classe et rédige sans rien publier ni masquer")
    p.add_argument("--chaine", choices=list(CHAINES))
    a = p.parse_args(argv)
    simulation = a.simulation or os.environ.get("SIMULATION", "").lower() in ("1", "true", "oui")
    journal = _charger_journal()
    print(f"💬 Commentaires YouTube{' (simulation : rien n’est publié)' if simulation else ''}")
    for nom, suffixe in CHAINES.items():
        if a.chaine and nom != a.chaine:
            continue
        b = traiter_chaine(nom, suffixe, journal, simulation)
        print(f"  {nom} : {b['lus']} lus, {b['reponses']} réponses, {b['masques']} masqués, {b['refus']} réponses refusées")
    if not simulation:
        JOURNAL.write_text(json.dumps(journal, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

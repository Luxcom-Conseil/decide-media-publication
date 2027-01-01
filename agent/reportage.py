"""Vidéos « reportage » (01/01/2027, demande de Stéphane : « un style plus accompli, type reportage du journal de TF1 »).

Le texte vient de la rédaction (`voix_recit`, 2 à 5 minutes, consignes.md section 9 ; sinon `voix_short`, une minute).
Ce module cherche la matière à montrer, la fait vérifier, écrit les plans et lance le rendu (motion/src/Reportage.tsx) :

- les pages des sources, filmées, avec la phrase du chiffre surlignée (agent/captures.py) ;
- de vraies vidéos : la banque vérifiée du pays, Wikimedia Commons, Pixabay, et YouTube sous licence Creative Commons
  quand yt-dlp est là (le PC ; YouTube refuse les serveurs de GitHub) ;
- de vraies photos : celle de l'article, la banque vérifiée, Wikimedia Commons ;
- la carte satellite, pour situer seulement (agent/cartes.py) ;
- des infographies tirées du texte : chiffre, date, comparaison, citation.

Rien n'est montré sans contrôle : chaque image trouvée est regardée par Gemini avec la phrase qu'elle illustre, et une image
douteuse est écartée. Une image tournée ailleurs porte « Image d'illustration ». Un journal télévisé ou un site qui n'a pas
donné sa licence n'est jamais recopié : on montre sa page, pas ses images. Tout échec rend la main au gabarit précédent.
"""
from __future__ import annotations

import base64
import concurrent.futures as cf
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import requests

RACINE = Path(__file__).parent.parent
MOTION = RACINE / "motion"
PUBLIC = MOTION / "public"
FPS = 30
PHRASE_MAX = 165
RECIT_MIN, RECIT_MAX = 1700, 6000
PLAN_LONG = 5.4  # au-delà, la phrase reçoit deux images : un reportage coupe toutes les 3 à 5 secondes
MARQUE = {"nom": "DECIDE MEDIA", "logo": "hyperframes/logo-decide-media.jpg", "accent": "#FF6A00", "rubrique": "Grand format",
          "appel": "Abonne-toi"}
# instant du pic dans chaque son, pour le caler sur l'image
SONS = {"swish": (0.11, 0.11), "impact": (0.084, 0.13), "papier": (0.13, 0.17), "photo": (0.10, 0.10), "compteur": (0.32, 0.10)}
ENTETES = {"User-Agent": "reportage-images/1.0"}
DRAME = re.compile(r"\b(morts?|blessés?|tuée?s?|drame|victimes?|décès|perdu la vie|noyée?s?|incendie|effondr\w+|bousculade|deuil)\b", re.I)
LIEU_PRECIS = re.compile(r"\b(stade|stadium|hôpital|hospital|clinique|école|lycée|collège|université|marché|market|église|mosquée|immeuble|gare|pont|usine|prison)\b", re.I)
COUPE = ("ville_habitat", "villes", "transport", "marche", "marches", "institutions", "pouvoirs", "travail")  # images d'ambiance du pays, entre deux plans précis
# un nom qui trompe : l'avenue Matignon n'est pas l'hôtel de Matignon, les Champs-Élysées ne sont pas l'Élysée
HOMONYMES = ("avenue matignon", "champs élysées", "champs elysees", "gabriel matignon", "christie")
# étiquettes Pixabay d'un décor qui ne peut illustrer ni l'Afrique ni la France sans tromper
AILLEURS = re.compile(r"dollar|snow|winter|christmas|seoul|korea|china|chinese|hong kong|shanghai|chongqing|japan|tokyo|taipei|taiwan|thailand|bangkok|vietnam|india\b|"
                      r"new york|manhattan|usa|united states|american|trump|canada|montreal|russia|austria|alpine|germany|hungar|budapest|portugal|italy|"
                      r"liverpool|london|dubai|turkey|istanbul|military|army|soldier|weapon|police|"
                      r"obama|biden|air force|ethiopia|addis|nigeria|lagos|kenya|nairobi|liberia|monrovia|morocco|marrakech|egypt|cairo|cape town|zanzibar", re.I)
# une vue de lieu sans pays connu ferait passer une autoroute d'Europe pour le Burkina : seuls les gestes et les objets restent
DECOR = re.compile(r"\b(road|roads|highway|motorway|freeway|street|traffic|car|cars|truck|city|cityscape|skyline|town|village|urban|building|buildings|apartments?|"
                   r"house|houses|architecture|construction|crane|landscape|countryside|bridge|railway|train|station|airport|harbor|harbour|port|aerial|drone|"
                   r"school|classroom|hospital|supermarket|mall|park|forest|mountains?|beach|stadium|crowd|people)\b", re.I)
LOURDES = ("chiffre", "date", "comparaison", "versus", "liste", "citation", "question")


# ------------------------------------------------------------------------------------------------ le texte

def phrases_du_recit(article: dict) -> list[dict]:
    """[{"dit", "chapitre"}] : `chapitre` sur la première phrase de chaque chapitre. Liste vide si rien n'est écrit."""
    out = []
    brut = article.get("voix_recit") or []
    if isinstance(brut, dict):
        brut = brut.get("chapitres") or []
    for c in brut:
        if isinstance(c, str):
            c = {"phrases": [c]}
        for k, p in enumerate(x for x in (c.get("phrases") or []) if str(x).strip()):
            out.append({"dit": re.sub(r"\s+", " ", str(p)).strip(), "chapitre": (str(c.get("chapitre") or "").strip() or None) if not k else None})
    if sum(len(p["dit"]) for p in out) >= RECIT_MIN:
        return out
    return [{"dit": re.sub(r"\s+", " ", str(p)).strip(), "chapitre": None} for p in article.get("voix_short") or [] if str(p).strip()]


def controler(phrases: list[dict], article: dict) -> list[str]:
    """Problèmes qui interdisent de lire ce texte (mêmes règles que les Shorts : chiffres, accusations, prudence)."""
    from . import gabarit_v3 as g
    from .script_video import _nombres, nombres_permis
    source = " ".join(str(article.get(k) or "") for k in ("title", "body", "post_text"))
    tout = " | ".join([p["dit"] for p in phrases] + [p["chapitre"] or "" for p in phrases])
    pb = []
    n = sum(len(p["dit"]) for p in phrases)
    if len(phrases) < 8 or n < 900:
        pb.append(f"texte trop court ({n} caractères)")
    if n > RECIT_MAX:
        pb.append(f"texte trop long ({n} caractères)")
    pb += [f"phrase trop longue ({len(p['dit'])}) : « {p['dit'][:50]}… »" for p in phrases if len(p["dit"]) > PHRASE_MAX + 25][:3]
    if os.environ.get("DECIDE_ANTENNE") == "burkina":
        pb += [f"sujet sensible absent de l'article : « {m.group(0)} »" for m in g.SENSIBLE_BF.finditer(tout)
               if m.group(0).lower() not in source.lower()][:1]
    pb += [f"accusation absente de l'article : « {m.group(0)} »" for m in g.ACCUSATION.finditer(tout)
           if not re.search(rf"\b{re.escape(m.group(0))}\b", source, re.I)][:1]
    for motif, message in ((g.CREUX, "formule creuse"), (g.VOUS, "vouvoiement"), (g.MOTS_BANNIS, "mot interdit")):
        m = motif.search(re.sub(r"«[^»]*»|rendez-vous", "", tout, flags=re.I))  # une citation garde ses mots
        if m:
            pb.append(f"{message} : « {m.group(0)} »")
    inventes = sorted(_nombres(tout) - nombres_permis(source))
    if inventes:
        pb.append("chiffres absents de l'article : " + ", ".join(inventes))
    return pb


# ------------------------------------------------------------------------------------------------ les plans (Gemini)

SYSTEME = """Tu es rédacteur en chef adjoint et monteur d'un journal télévisé. On te donne le texte déjà écrit d'un reportage,
phrase par phrase. Tu ne changes pas un mot : tu choisis ce que le spectateur VOIT pendant chaque phrase, comme dans un
reportage du 20 heures : des images concrètes du sujet, tournées au bon endroit, puis une infographie quand un chiffre compte.

Pour chaque phrase k :
- `banque` : 0 à 3 numéros du catalogue fourni (vraies images du pays, à préférer toujours), la meilleure d'abord, qui montrent ce dont parle
  la phrase. Un reportage bouge : quand une vidéo du catalogue convient, mets-la en premier ; vise une vidéo pour une phrase sur deux.
  Varie : une même image au plus deux fois dans tout le reportage. N'utilise jamais l'image d'un lieu précis pour un autre lieu précis.
- `video` : 2 à 4 mots ANGLAIS, une scène concrète et filmable, sans nom propre (« market stall vegetables », « banknotes counting hands »,
  « road construction workers », « fuel pump », « cargo port crane »). Jamais une idée abstraite. Pense à l'Afrique quand le sujet y est (« african market », « african street traffic »). Vide si rien
  de concret ne correspond : une image décorative est pire que rien.
- `photo` : une recherche Wikimedia Commons, 2 à 4 mots, avec le nom exact du lieu, du bâtiment ou de la personne publique cités
  (« Paul Biya », « Palais Unité Yaoundé », « Port Douala »). Remplis-le au moins une fois pour chaque personnalité et chaque institution
  du reportage. Vide si la phrase ne cite rien de précis.
- `lieux` : villes ou pays (noms français) à situer sur une carte, seulement si la phrase parle d'un lieu pour la première fois. Sinon [].
- `synthe` : le bandeau du bas : `titre` (6 mots au plus : qui, quoi ou où) et `detail` (8 mots au plus). Seulement quand il apprend
  quelque chose. Sinon null.
- `info` : l'infographie, ou null. Au plus une phrase sur trois. Types :
  chiffre {titre: 1 à 4 mots, valeur: le nombre tel quel (« 9 732,2 »), unite: « milliards de FCFA », detail: 8 mots au plus}
  date {valeur: « 24 décembre 2026 », detail}
  comparaison {titre, items: [{nom, texte: « 8 816,4 milliards »}] : 2 à 4 valeurs de MÊME unité, detail}
  versus {titre, items: 2 × {nom: « Promis », texte: « 309,9 milliards »}}
  liste {titre, items: [{nom: 7 mots au plus}]} : 2 à 5 points que la phrase énumère vraiment
  citation {texte: la citation mot pour mot, auteur: nom et fonction}
  mots {texte: l'idée forte de la phrase, 3 à 7 mots, le mot clé entre *étoiles*} : pour les phrases d'analyse et de position
N'utilise que des nombres présents dans le texte ou dans l'article. Aucune infographie sur la première phrase."""

_T = {"type": "string"}
_ITEM = {"type": "object", "properties": {"nom": _T, "texte": _T}, "required": ["nom"]}
SCHEMA = {"type": "object", "properties": {"theme": _T, "plans": {"type": "array", "items": {"type": "object", "properties": {
    "k": {"type": "integer"}, "banque": {"type": "array", "items": {"type": "integer"}}, "video": _T, "photo": _T, "lieux": {"type": "array", "items": _T},
    "synthe": {"type": ["object", "null"], "properties": {"titre": _T, "detail": _T}},
    "info": {"type": ["object", "null"], "properties": {"type": {"type": "string", "enum": ["chiffre", "date", "comparaison", "versus", "liste", "citation", "mots"]},
             "titre": _T, "texte": _T, "valeur": _T, "unite": _T, "detail": _T, "auteur": _T, "items": {"type": "array", "items": _ITEM}}}},
    "required": ["k", "banque", "video", "photo", "lieux"]}}}, "required": ["plans"]}


def _plat(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub("[\u00a0\u202f\u2009]", " ", (t or "").replace("’", "'"))).strip().lower()


def _valeur(texte: str) -> tuple[float, str] | None:
    """(« 8 816,4 milliards ») → (8816.4, « milliards »)."""
    m = re.search(r"\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:,\d+)?|\d+(?:,\d+)?", texte or "")
    if not m:
        return None
    n = float(re.sub(r"\s", "", m.group(0)).replace(",", "."))
    return n, _plat((texte[:m.start()] + texte[m.end():]))


def valider_info(i: dict | None, dit: str, article: dict) -> dict | None:
    """Une infographie n'affiche que ce que la phrase ou l'article dit. Au moindre doute, elle est retirée."""
    from .script_video import _nombres, nombres_permis
    if not i or not i.get("type"):
        return None
    i = {c: v for c, v in i.items() if v not in (None, "", [])}
    t, corps = i["type"], _plat(f"{article.get('title')} {article.get('body')} {dit}")
    ecrit = " | ".join([str(i.get(c) or "") for c in ("titre", "texte", "valeur", "unite", "detail", "auteur")]
                       + [f"{x.get('nom')} | {x.get('texte') or ''}" for x in i.get("items") or []])
    if _nombres(ecrit) - nombres_permis(corps):
        return None
    if t == "chiffre":
        v = re.escape(_plat(i.get("valeur")))
        if v and not re.search(r" (?:à|et) ", _plat(i["valeur"])) and re.search(rf"\d (?:à|ou) {v}(?!\d)|(?<!\d){v} (?:à|ou) \d|entre {v} et \d|entre [\d ,]+ et {v}(?!\d)", _plat(dit)):
            return None  # une fourchette reste une fourchette : « 3 000 à 5 000 » ne devient pas « 5 000 »
        return i if i.get("valeur") and _nombres(i["valeur"]) and _nombres(i["valeur"]) <= nombres_permis(dit) and len(i["valeur"]) <= 14 else None
    if t == "date":
        v, d = re.findall(r"\w+", _plat(i.get("valeur"))), set(re.findall(r"\w+", _plat(dit)))
        if not v or not any(re.search(r"\d", x) for x in v) or len(i["valeur"]) > 24:
            return None
        annee = [x for x in v if re.fullmatch(r"(19|20)\d\d", x)]
        return i if all(x in d for x in (v if len(annee) == len(v) else [x for x in v if x not in annee])) else None  # jour et mois dits dans la phrase
    if t in ("comparaison", "versus"):
        v = [_valeur(x.get("texte") or "") for x in i.get("items") or []]
        if len(v) < 2 or None in v or len({u for _, u in v}) != 1 or (t == "versus" and len(v) != 2):
            return None
        if not _nombres(" ".join(x["texte"] for x in i["items"])) & _nombres(dit):
            return None
        for x, (n, _) in zip(i["items"], v):
            x["n"] = n
        i["items"] = i["items"][:4]
        return i
    if t == "liste":
        return i if 2 <= len(i.get("items") or []) <= 5 and all(len(x["nom"]) <= 60 for x in i["items"]) else None
    if t == "citation":
        c = _plat((i.get("texte") or "").strip(" «»\"“”."))
        ok = len(c) > 12 and c in _plat(str(article.get("body"))) and i.get("auteur") and re.search(r"[«“\"]", str(article.get("body")))
        i["texte"] = (i.get("texte") or "").strip(" «»\"“”")
        return i if ok else None
    if t == "mots":
        # mot pour mot : « nombreux projets financés et milliers d'emplois » est déjà devenu « projets financés par milliers »
        return i if 3 <= len(_suite(i.get("texte"))) and len(i["texte"]) <= 60 and f" {_suite(i['texte'])} " in f" {_suite(dit)} " else None
    return None


def _suite(t: str | None) -> str:
    """Les mots seuls, sans ponctuation ni mise en valeur, pour comparer mot pour mot."""
    return " ".join(re.findall(r"\w+", _plat(t).replace("*", "")))


def _fidele(detail: str, dit: str) -> bool:
    """Chaque mot plein du bandeau vient de la phrase : « enquête ouverte » n'est pas « il demande une enquête »."""
    source = [m[:5] for m in re.findall(r"\w{4,}", _plat(dit))]
    return all(m[:5] in source for m in re.findall(r"\w{4,}", _plat(detail)))


RELECTURE = """Tu es le secrétaire de rédaction d'un journal télévisé. On te donne un article, puis les textes qui s'afficheront à l'écran,
chacun avec la phrase lue au même moment. Pour chaque texte, `ok` vaut false dès qu'il affirme autre chose que la phrase ou l'article : une
demande ou une promesse présentée comme faite ou garantie, un chiffre rattaché à la mauvaise chose, un nom, une fonction ou un
lieu absents, une accusation, un titre qui ne correspond pas à la phrase, une formule qui ne veut rien dire. Un simple intitulé de sujet exact est `ok`. Au moindre doute, false."""
SCHEMA_RELECTURE = {"type": "object", "properties": {"textes": {"type": "array", "items": {"type": "object", "properties": {
    "n": {"type": "integer"}, "ok": {"type": "boolean"}}, "required": ["n", "ok"]}}}, "required": ["textes"]}


def relire_ecran(cfg: dict, article: dict, phrases: list[dict], plans: list[dict], journal=print) -> None:
    """Un second regard sur tout ce qui s'écrit à l'image. Sans relecture, seuls restent les chiffres, dates et citations déjà vérifiés."""
    lot = [(k, c) for k, p in enumerate(plans) for c in ("synthe", "info") if p[c]]
    if not lot:
        return
    try:
        r = _demander(cfg, [{"text": f"<article>\n{article.get('title')}\n{article.get('body')}\n</article>"},
                            {"text": "\n".join(f"[{n}] affiché : {json.dumps({x: y for x, y in plans[k][c].items() if x not in ('type', 'n', 'a')}, ensure_ascii=False)} · phrase lue : {phrases[k]['dit']}"
                                               for n, (k, c) in enumerate(lot))}], RELECTURE, SCHEMA_RELECTURE, "Relis chaque texte, dans l'ordre.")
        bons = {x["n"] for x in r.get("textes") or [] if x.get("ok")}
    except Exception as e:
        journal(f"      · relecture des textes à l'écran impossible ({str(e)[:80]}) : bandeaux retirés")
        bons = {n for n, (k, c) in enumerate(lot) if c == "info" and plans[k][c]["type"] in ("chiffre", "date", "citation", "mots")}
    for n, (k, c) in enumerate(lot):
        if n not in bons:
            journal(f"      · texte à l'écran retiré : {' / '.join(str(y) for x, y in plans[k][c].items() if x in ('titre', 'texte', 'valeur', 'unite', 'detail'))[:110]}")
            plans[k][c] = None


def ecrire_plans(cfg: dict, article: dict, phrases: list[dict], journal=print) -> list[dict]:
    vide = [{"banque": [], "video": "", "photo": "", "lieux": [], "synthe": None, "info": None} for _ in phrases]
    texte = "\n".join(f"[{k}] {('(chapitre : ' + p['chapitre'] + ') ') if p['chapitre'] else ''}{p['dit']}" for k, p in enumerate(phrases))
    try:
        r = _demander(cfg, [{"text": f"<article pays=\"{article.get('country')}\" titre=\"{article.get('title')}\">\n{article.get('body')}\n</article>"},
                            {"text": "<catalogue>\n" + "\n".join(f"[{n}] {'vidéo' if c['video'] else 'photo'} : {c['legende']}" for n, c in enumerate(catalogue(article))) + "\n</catalogue>"},
                            {"text": f"<reportage>\n{texte}\n</reportage>"}], systeme=SYSTEME, schema=SCHEMA,
                      consigne="Donne le plan de chaque phrase, dans l'ordre, sans en oublier.")
    except Exception as e:
        journal(f"      · plans sans IA ({str(e)[:120]})")
        return vide
    for p in r.get("plans") or []:
        k = p.get("k")
        if isinstance(k, int) and 0 <= k < len(vide):
            s = p.get("synthe") or {}
            net = {c: str(s.get(c) or "").strip()[:60] for c in ("titre", "detail")}
            from .script_video import _nombres, nombres_permis
            titres = {_plat(q["chapitre"]) for q in phrases if q["chapitre"]}
            juste = net["titre"] and _plat(net["titre"]) not in titres and not _nombres(" ".join(net.values())) - nombres_permis(f"{article.get('body')} {phrases[k]['dit']}")
            if net["detail"] and not _fidele(net["detail"], phrases[k]["dit"]):
                net["detail"] = ""
            vide[k] = {"banque": [n for n in p.get("banque") or [] if isinstance(n, int) and n >= 0][:3], "video": str(p.get("video") or "")[:60], "photo": str(p.get("photo") or "")[:60], "lieux": [str(x) for x in p.get("lieux") or [] if _plat(str(x)) in _plat(phrases[k]["dit"])][:4],
                       "synthe": net if juste else None, "info": valider_info(p.get("info"), phrases[k]["dit"], article) if k else None}
    relire_ecran(cfg, article, phrases, vide, journal)
    lourdes = [k for k, p in enumerate(vide) if (p["info"] or {}).get("type") in LOURDES]
    ordre = {"citation": 0, "chiffre": 1, "comparaison": 1, "versus": 2, "date": 3, "liste": 4}  # un reportage montre d'abord : un tiers d'infographies
    for k in sorted(lourdes, key=lambda k: ordre.get(vide[k]["info"]["type"], 5))[max(2, round(len(vide) * 0.32)):]:
        vide[k]["info"] = None
    suite = 0
    for k, p in enumerate(vide):  # jamais trois infographies de suite, jamais plus d'une phrase sur deux
        suite = suite + 1 if (p["info"] or {}).get("type") in LOURDES else 0
        if suite > 2:
            p["info"], suite = None, 0
    return vide


def _demander(cfg: dict, parties: list[dict], systeme: str, schema: dict, consigne: str) -> dict:
    """Gemini, modèle suivant dès qu'un modèle est saturé ou muet : douze appels par vidéo, on n'attend pas 5 minutes un seul."""
    modeles = (cfg.get("video") or {}).get("modeles_gemini") or ["gemini-3.5-flash", "gemini-flash-latest"]
    erreur = ""
    for tour in range(2):
        for modele in modeles[:4]:
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent", timeout=(10, 70),
                                  headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                                  json={"systemInstruction": {"parts": [{"text": systeme}]}, "contents": [{"role": "user", "parts": parties + [{"text": consigne}]}],
                                        "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema, "thinkingConfig": {"thinkingLevel": "low"}}})
            except requests.RequestException as e:
                erreur = f"{modele} : {type(e).__name__}"
                continue
            if r.status_code == 200:
                c = (r.json().get("candidates") or [{}])[0]
                if c.get("finishReason") in (None, "STOP"):
                    return json.loads("".join(p.get("text", "") for p in c["content"]["parts"]))
                erreur = f"{modele} : {c.get('finishReason')}"
            else:
                erreur = f"{modele} : HTTP {r.status_code}"
        time.sleep(12)
    raise RuntimeError(f"Gemini indisponible ({erreur})")


# ------------------------------------------------------------------------------------------------ la matière : vidéos et photos

def _ffmpeg() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _image_de(f: Path, t: float = 1.5):
    """Une image du fichier (photo, ou vidéo à t secondes), en RVB."""
    from PIL import Image, ImageOps
    if f.suffix.lower() in (".mp4", ".webm", ".ogv", ".mov"):
        r = subprocess.run([_ffmpeg(), "-v", "error", "-ss", str(t), "-i", str(f), "-frames:v", "1", "-vf", "scale=-2:720",
                            "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "3", "-"], capture_output=True, timeout=60)
        if not r.stdout:
            raise RuntimeError("vidéo illisible")
        return Image.open(io.BytesIO(r.stdout)).convert("RGB")
    return ImageOps.exif_transpose(Image.open(f)).convert("RGB")


def _pixabay(requete: str, dossier: Path, nom: str, deja: set[str], n: int = 3) -> list[dict]:
    from .medias_libres import _hors_sujet, _telecharger
    cle = os.environ.get("PIXABAY_API_KEY")
    if not cle or not requete:
        return []
    r = requests.get("https://pixabay.com/api/videos/", timeout=30,
                     params={"key": cle, "q": requete[:100], "per_page": 30, "safesearch": "true", "video_type": "film"})
    r.raise_for_status()
    out = []
    for v in r.json().get("hits", []):
        if len(out) >= n:
            break
        if f"x{v['id']}" in deja or not 5 <= v.get("duration", 0) <= 90 or _hors_sujet(requete, v.get("tags", "")) or AILLEURS.search(v.get("tags", "")):
            continue
        tailles = sorted((t for t in (v.get("videos") or {}).values() if t.get("url") and (t.get("height") or 0) >= 720 and (t.get("size") or 0) < 45e6),
                         key=lambda t: -min(t["height"], 1440))
        if tailles:
            deja.add(f"x{v['id']}")
            vue = next((t["thumbnail"] for t in (v.get("videos") or {}).values() if t.get("thumbnail")), None)
            f = dossier / f"{nom}-{len(out)}.mp4"  # on regarde l'aperçu d'abord ; la vidéo n'est téléchargée que si elle est retenue
            if vue:
                c = requests.get(vue, timeout=20)
                c.raise_for_status()
                f.with_suffix(".jpg").write_bytes(c.content)
            else:
                _telecharger(tailles[0]["url"], f)
            out.append({"fichier": f, "apercu": f.with_suffix(".jpg") if vue else None, "url": tailles[0]["url"], "video": True, "duree": v["duration"], "legende": v.get("tags", ""), "source": "Pixabay",
                        "credit": f"Image d'illustration · {v.get('user') or 'Pixabay'} / Pixabay", "lieu_sur": False})
    return out


def _ailleurs(requete: str, texte: str) -> bool:
    """Décor d'un autre pays ; un portrait officiel pris en voyage reste admis (le contrôle d'image le regarde ensuite)."""
    return bool(AILLEURS.search(re.sub(re.escape(requete), "", texte, flags=re.I))) and not _portrait(requete, _plat(requete), texte)


def _nomme(requete: str | None, corps: str, legende: str) -> bool:
    """Deux mots de suite de la recherche (« Paul Biya » dans « Paul Biya vœux ») cités par l'article et par la légende de l'image."""
    m, leg = _plat(requete).split(), _plat(legende)
    return any(len(a) > 2 and len(b) > 2 and f"{a} {b}" in corps and f"{a} {b}" in leg for a, b in zip(m, m[1:]))


def _portrait(requete: str | None, corps: str, legende: str) -> str:
    """Le nom de famille montré, si le titre de la photo commence par la personne et ne cite personne d'autre ; sinon « ».
    « Bayero Fadil & Paul Biya », recadrée, montrerait l'invité pendant que la voix dit « Paul Biya »."""
    m = _plat(requete).split()
    titre = re.split(r"\.(?:jpe?g|png|webp|tiff?)\b", re.sub(r"^(?:file|fichier):", "", _plat(legende)))[0].strip()
    if re.search(r"&| (?:with|and|et|avec|meets?|rencontre) ", titre) or LIEU_PRECIS.search(titre):
        return ""
    for a, b in zip(m, m[1:]):
        if len(a) > 2 and len(b) > 2 and f"{a} {b}" in corps and re.match(rf"(?:president |{re.escape(a)} )?{re.escape(b)}\b", titre):
            return b
    return ""


def _commons_photo(requete: str, dossier: Path, nom: str, deja: set[str], n: int = 5) -> list[dict]:
    """Photos libres de Wikimedia Commons. Sa recherche répond souvent « too busy » (vu le 31/12/2026) : on réessaie."""
    from .medias_commons import API, LICENCES, MIMES, _mots, _texte, credit
    if not requete:
        return []
    pages = []
    chercher = {"generator": "search", "gsrsearch": f"{requete} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 25}
    categorie = {"generator": "categorymembers", "gcmtitle": f"Category:{requete}", "gcmtype": "file", "gcmlimit": 40}  # ne passe pas par le moteur saturé
    for pause, moyen in ((0, chercher), (0, categorie), (3, chercher)):
        time.sleep(pause)
        j = requests.get(API, headers=ENTETES, timeout=30, params={
            "action": "query", "format": "json", **moyen,
            "prop": "imageinfo", "iiprop": "url|extmetadata|mime|size", "iiurlwidth": 1920}).json()
        if "error" not in j and "query" in j:
            pages = sorted((j.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
            break
    voulus, out = _mots(requete), []
    for p in pages:
        i = (p.get("imageinfo") or [{}])[0]
        meta, titre = i.get("extmetadata") or {}, p.get("title", "")
        licence, texte = _texte(meta, "LicenseShortName"), f"{titre} {_texte(meta, 'ImageDescription')}"
        if titre in deja or _ailleurs(requete, texte) or i.get("mime") not in MIMES or not LICENCES.match(licence) or min(i.get("width", 0), i.get("height", 0)) < 600 \
                or len(voulus & _mots(texte)) < max(1, len(voulus) * 0.6):
            continue
        r = requests.get(i.get("thumburl") if i["width"] > 1920 else i["url"], headers=ENTETES, timeout=(15, 90))
        if not r.ok:
            continue
        deja.add(titre)
        f = dossier / f"{nom}-{len(out)}{MIMES[i['mime']]}"
        f.write_bytes(r.content)
        annee = re.search(r"(19|20)\d\d", _texte(meta, "DateTimeOriginal"))
        out.append({"fichier": f, "video": False, "legende": f"{texte[:180]} ({annee[0] if annee else 'date inconnue'})", "source": "Commons", "lieu_sur": True,
                    "credit": credit(_texte(meta, "Artist"), licence) + (f" · {annee[0]}" if annee else "")})
        if len(out) >= n:
            break
    return out


def _openverse(requete: str, dossier: Path, nom: str, deja: set[str], n: int = 2) -> list[dict]:
    """Openverse : les photos libres de Flickr et des musées, sans clé. Licences qui permettent de recadrer."""
    from .medias_commons import _mots
    if not requete:
        return []
    r = requests.get("https://api.openverse.org/v1/images/", timeout=30, headers=ENTETES,
                     params={"q": requete, "license_type": "commercial,modification", "page_size": 12, "mature": "false"})
    if not r.ok:
        return []
    voulus, out = _mots(requete), []
    for i in r.json().get("results") or []:
        texte = f"{i.get('title')} {' '.join(t.get('name', '') for t in i.get('tags') or [])}"
        if i["id"] in deja or _ailleurs(requete, texte) or min(i.get("width") or 0, i.get("height") or 0) < 640 or len(voulus & _mots(texte)) < max(1, len(voulus) * 0.6):
            continue
        q = requests.get(i["url"], timeout=(15, 60), headers=ENTETES)
        if not q.ok or not q.headers.get("Content-Type", "").startswith("image/"):
            continue
        deja.add(i["id"])
        f = dossier / f"{nom}-{len(out)}.jpg"
        f.write_bytes(q.content)
        lic = {"cc0": "CC0", "pdm": "domaine public"}.get(i["license"], f"CC {i['license'].upper()} {i.get('license_version') or ''}".strip())
        out.append({"fichier": f, "video": False, "legende": texte[:200], "source": "Openverse", "lieu_sur": True,
                    "credit": f"Photo : {(i.get('creator') or 'auteur inconnu')[:40]} / {str(i.get('source') or 'Openverse').capitalize()} · {lic}"})
        if len(out) >= n:
            break
    return out


def _commons_video(requete: str, dossier: Path, nom: str, deja: set[str]) -> list[dict]:
    from . import capsules
    for i in capsules.chercher_commons(requete, 8) if requete else []:
        if i["page"] in deja or not (i.get("duree") or 0) >= 4 or min(i["taille"][0] or 0, i["taille"][1] or 0) < 480:
            continue
        r = requests.get(i["url"], headers=ENTETES, timeout=(15, 90), stream=True)
        if not r.ok or int(r.headers.get("Content-Length") or 0) > 70e6:
            continue
        f = dossier / f"{nom}{Path(i['url']).suffix or '.webm'}"
        with f.open("wb") as h:
            for bloc in r.iter_content(1 << 20):
                h.write(bloc)
        deja.add(i["page"])
        auteur = re.sub(r"\s+", " ", i["auteur"])[:40]
        return [{"fichier": f, "video": True, "duree": i["duree"], "legende": f"{i['titre']} {i.get('description') or ''}"[:200], "source": "Commons",
                 "credit": f"Images : {auteur} / Wikimedia Commons · {i['licence']}" + (f" · {i['date'][:4]}" if i.get("date") else ""), "lieu_sur": True}]
    return []


def _youtube_cc(requete: str, dossier: Path, nom: str, deja: set[str]) -> list[dict]:
    """YouTube, licence Creative Commons lue dans les métadonnées. Seulement là où yt-dlp est installé."""
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        return []
    from . import capsules
    if not requete or not os.environ.get("DECIDE_YOUTUBE_CC"):  # lent, et vite bloqué : sur demande, le reste passe par la banque
        return []
    mots = set(_plat(requete).split())
    for i in capsules.chercher_youtube_cc(requete, 6, garder=lambda t: len(mots & set(_plat(t).split())) >= max(1, len(mots) // 2)):
        if i["page"] in deja or not 20 <= (i.get("duree") or 0) <= 1500:
            continue
        deja.add(i["page"])
        f, debut = dossier / f"{nom}.mp4", float(i["duree"]) * 0.4
        with yt_dlp.YoutubeDL({**capsules.YTDLP, "outtmpl": str(f), "format": "bv*[height<=1080][ext=mp4]/b[ext=mp4]",
                               "download_ranges": yt_dlp.utils.download_range_func(None, [(debut, debut + 12)]),
                               "ffmpeg_location": _ffmpeg(), "force_keyframes_at_cuts": False}) as y:
            y.download([i["url"]])
        if f.exists():
            return [{"fichier": f, "video": True, "duree": 11, "legende": i["titre"], "source": "YouTube CC", "lieu_sur": True,
                     "credit": f"Images : {i['auteur'][:40]} / YouTube · {i['licence']}" + (f" · {i['date'][:4]}" if i.get("date") else "")}]
    return []


def catalogue(article: dict) -> list[dict]:
    """Les vraies images du pays, déjà vérifiées une par une : photos et extraits vidéo. C'est la première source d'un reportage."""
    from . import capsules
    from .medias_commons import BANQUE
    pays, out = article.get("country"), []
    defaut = "Cameroun" if BANQUE.name == "banque_photos" else pays
    for racine, video, d in ((BANQUE, False, defaut), (capsules.BANQUE, True, "Cameroun")):
        f = racine / "index.json"
        for e in json.loads(f.read_text(encoding="utf-8")) if f.exists() else []:
            if (e.get("pays") or d) == pays and e["personnes"] in ("aucune", "loin", "foule") and not e.get("marque") and (not video or e.get("generique")):
                out.append({"fichier": racine / e["fichier"], "video": video, "duree": e.get("duree"), "legende": f"{e['montre']}, {e['lieu']}, {e.get('annee')}",
                            "credit": e["credit"], "source": "banque", "lieu_sur": True, "theme": e.get("theme")})
    return out


def chercher_matiere(article: dict, image: Path, plans: list[dict], dossier: Path, journal=print) -> list[dict]:
    """Candidats à montrer, chacun lié aux phrases qui l'ont demandé (`pour`)."""
    brut = dossier / "brut"
    brut.mkdir(parents=True, exist_ok=True)
    deja: set[str] = set()
    ip = article.get("image_provenance") or {}
    out = [{"fichier": image, "video": False, "legende": f"photo de l'article : {article.get('title')}", "credit": ip.get("credit") or "", "source": "article",
            "lieu_sur": True, "pour": []}] if image else []
    fonds, choisies = catalogue(article), {}
    for k, p in enumerate(plans):
        for n in p["banque"]:
            if n < len(fonds):
                choisies.setdefault(n, []).append(k)
    out += [{**fonds[n], "pour": ks} for n, ks in choisies.items()]
    # le monteur oublie souvent les vidéos : celles du pays passent toutes au contrôle, qui dit quelles phrases elles illustrent
    from .gabarit_v3 import theme_du_sujet
    theme = theme_du_sujet(article)
    reste = [n for n, c in enumerate(fonds) if n not in choisies]
    out += [{**fonds[n], "pour": []} for n in [n for n in reste if fonds[n]["video"]][:24] + sorted((n for n in reste if not fonds[n]["video"]), key=lambda n: (fonds[n]["theme"] != theme, fonds[n]["theme"] not in COUPE))[:14]]
    demandes: dict[tuple, list[int]] = {}
    filmee = {k for n, ks in choisies.items() if fonds[n]["video"] for k in ks}
    for k, p in enumerate(plans):
        if p["video"] and k not in filmee:  # une vraie vidéo du pays suffit : pas d'image d'ailleurs
            demandes.setdefault(("video", p["video"].lower()), []).append(k)
        if p["photo"]:
            demandes.setdefault(("photo", p["photo"]), []).append(k)

    def une(n_cle):
        n, ((genre, q), ks) = n_cle
        r = []
        for f in ((_pixabay,) if genre == "video" else (_commons_photo, _openverse, _commons_video, _youtube_cc)):
            plus = {"n": 6} if f is _pixabay and not fonds else {}  # sans banque du pays (France), plus de choix
            for essai in (1, 2):
                try:
                    r += f(q, brut, f"{genre}{n}{f.__name__}", deja, **plus)
                    break
                except Exception as e:  # Commons refuse les demandes trop rapprochées : une seconde chance
                    if essai == 2:
                        journal(f"      · {q} : {type(e).__name__}")
                    time.sleep(5)
        return [{**c, "pour": ks, "requete": q} for c in r]
    with cf.ThreadPoolExecutor(6) as ex:
        for r in ex.map(une, enumerate(list(demandes.items())[:44])):
            out += r
    return out


VERIFIER = """Tu vérifies les images d'un reportage de télévision avant diffusion. Pour chaque image numérotée, on te dit d'où elle
vient et quelles phrases elle doit illustrer. Réponds pour chacune :
- `ok` : false si l'image est hors sujet, trompeuse (elle ferait croire à un autre pays, une autre personne, un autre fait), si on y voit
  le logo d'une chaîne, un texte incrusté, un filigrane, une marque mise en avant, un enfant reconnaissable, une scène violente, une arme
  ou un militaire, si on reconnaît une ville, un pont, une route ou un bâtiment d'un autre continent dans un sujet africain, si une vue ancienne passerait pour une image d'aujourd'hui, si un autre bâtiment ou
  un autre stade remplace le lieu exact d'un drame ou d'un événement raconté, si l'image est décorative, abstraite, trop floue ou sans lien concret
  avec une phrase (animal, instrument, tasse, livre quelconque), ou si le décor est visiblement incompatible avec l'Afrique (neige, enseignes asiatiques, dollars pour des francs CFA,
  foule européenne) alors que la phrase parle d'un pays africain. Un objet neutre (mains, outils, documents, champ, mer) est accepté s'il montre ce que dit la phrase. Une
  photo officielle ou d'archive où figure la personnalité dont parle le reportage est acceptée et `personne` vaut false, même entourée :
  son année est affichée. Refuse-la seulement si elle associe cette personne à un fait, un pays ou un dirigeant étranger au sujet.
- `raison` : 2 à 8 mots.
- `personne` : true si une personne est reconnaissable en gros plan sans être nommée dans la légende.
- `x` : position horizontale du sujet principal, de 0 (gauche) à 100 (droite), pour recadrer en vertical.
- `note` : de 0 à 10, la force de l'image pour ce sujet.
- `phrases` : numéros des phrases qu'elle illustre vraiment, les meilleures d'abord, parmi toutes celles du reportage."""
SCHEMA_VERIF = {"type": "object", "properties": {"images": {"type": "array", "items": {"type": "object", "properties": {
    "n": {"type": "integer"}, "ok": {"type": "boolean"}, "personne": {"type": "boolean"}, "x": {"type": "integer"}, "note": {"type": "integer"}, "raison": _T,
    "phrases": {"type": "array", "items": {"type": "integer"}}}, "required": ["n", "ok", "raison", "personne", "x", "note", "phrases"]}}}, "required": ["images"]}


def verifier_matiere(cfg: dict, article: dict, phrases: list[dict], candidats: list[dict], journal=print) -> list[dict]:
    """Chaque image est regardée avec sa phrase. Sans réponse, seules restent la photo de l'article et la banque, déjà vérifiées."""
    vus = []
    for c in candidats:
        if c["source"] == "Pixabay" and article.get("country") != "France" and DECOR.search(c["legende"]):
            c["raison"] = "décor d'un pays inconnu"
            continue
        try:
            im = _image_de(c.get("apercu") or c["fichier"], min(2.0, (c.get("duree") or 4) / 3))
        except Exception:
            continue
        if min(im.size) < (150 if c.get("apercu") else 380):
            continue
        im.thumbnail((320, 320))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=72)
        vus.append((c, base64.b64encode(b.getvalue()).decode()))
    texte = "\n".join(f"[{k}] {p['dit']}" for k, p in enumerate(phrases))

    def lot(debut: int) -> list[dict]:
        parties = [{"text": f"Pays du reportage : {article.get('country')}. Phrases :\n{texte}"}]
        for n, (c, b) in list(enumerate(vus))[debut:debut + 8]:
            parties += [{"text": f"Image {n} · source {c['source']} · légende : {c['legende'][:160]} · demandée pour {c['pour'] or 'le sujet en général'}"},
                        {"inlineData": {"mimeType": "image/jpeg", "data": b}}]
        return _demander(cfg, parties, systeme=VERIFIER, schema=SCHEMA_VERIF, consigne="Vérifie chaque image.").get("images") or []
    verdicts = {}
    with cf.ThreadPoolExecutor(6) as ex:
        for f in [ex.submit(lot, d) for d in range(0, len(vus), 8)]:
            try:
                verdicts.update({v["n"]: v for v in f.result()})
            except Exception as e:
                journal(f"      · contrôle des images : {str(e)[:120]}")
    bons = []
    corps = _plat(f"{article.get('title')} {article.get('body')}")  # le portrait d'une personnalité nommée par l'article est voulu
    for n, (c, _) in enumerate(vus):
        v = verdicts.get(n)
        sur = c["source"] in ("article", "banque")
        c["raison"] = (v or {}).get("raison") or ("" if v else "sans réponse")
        if c["source"] == "banque" and c["theme"] in COUPE and (not v or not v["ok"] or not v["phrases"]):
            v = {"x": (v or {}).get("x", 50), "note": 3, "phrases": [], "ok": True, "personne": False}  # plan de coupe du pays, sans phrase attitrée
            bons.append({**c, "x": v["x"], "note": 3, "phrases": [], "pour": []})
            continue
        leg = re.sub(r"[-_]", " ", _plat(c["legende"]))
        if any(x in leg and x not in corps.replace("-", " ") for x in HOMONYMES):
            c["raison"] = "un autre lieu au nom proche"
            continue
        if c["source"] in ("Commons", "Openverse") and _nomme(c.get("requete"), corps, c["legende"]) and not _portrait(c.get("requete"), corps, c["legende"]) \
                and not LIEU_PRECIS.search(c["legende"]):
            c["raison"] = "une autre personne pourrait être prise pour celle dont on parle"
            continue
        if v and not v["ok"] and re.search(r"cropped|portrait", c["legende"], re.I) and _portrait(c.get("requete"), corps, c["legende"]):
            v = {**v, "ok": True, "personne": False, "note": max(v["note"], 6)}  # portrait officiel recadré sur la personne : le lieu de la prise ne compte pas
        if v and (not v["ok"] or (v["personne"] and not sur and not _nomme(c.get("requete"), corps, c["legende"]))):
            continue
        if not v and not sur:
            continue
        if v and not c["lieu_sur"] and (v["note"] < 6 or not v["phrases"]):
            continue
        if v and not c["pour"] and c["source"] == "banque" and (v["note"] < 5 or not v["phrases"]):
            continue
        v = v or {"x": 50, "note": 5, "phrases": []}
        bons.append({**c, "x": max(0, min(100, v["x"])), "note": v["note"], "phrases": [k for k in v["phrases"] if 0 <= k < len(phrases)]})
    journal(f"      🎞 {len(candidats)} images trouvées, {len(bons)} gardées après contrôle "
            f"({sum(c['video'] for c in bons)} vidéos, {sum(not c['video'] for c in bons)} photos)")
    return bons


def preparer(c: dict, n: int, dossier: Path) -> dict:
    """Recadre en vertical sur le sujet, et fabrique le fond flou des infographies."""
    from PIL import Image, ImageFilter, ImageOps
    centre = (c["x"] / 100, 0.42)
    if c["video"]:
        cible = dossier / f"m{n}.mp4"
        if not c["fichier"].exists():
            from .medias_libres import _telecharger
            _telecharger(c["url"], c["fichier"])
        debut = 0.0 if c["source"] in ("banque", "YouTube CC") else min(2.0, max(0.0, (c.get("duree") or 8) - 9) / 2)
        crop = f"crop=w='min(iw,ih*9/16)':h='min(ih,iw*16/9)':x='(iw-ow)*{centre[0]:.2f}':y='(ih-oh)/2'"
        subprocess.run([_ffmpeg(), "-v", "error", "-y", "-ss", f"{debut:.2f}", "-i", str(c["fichier"]), "-t", "9", "-an", "-vf",
                        f"{crop},scale=1080:1920:flags=lanczos,fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-g", "15", "-movflags", "+faststart", str(cible)], check=True, capture_output=True, timeout=240)
        im = _image_de(cible, 0.5)
        from .voix import duree_wav  # noqa: F401
        r = subprocess.run([_ffmpeg(), "-i", str(cible)], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
        c["duree"] = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 4.0
    else:
        im = _image_de(c["fichier"])
        cible = dossier / f"m{n}.jpg"
        ImageOps.fit(im, (1240, 2204), Image.LANCZOS, centering=centre).save(cible, quality=88)
    flou = dossier / f"m{n}-flou.jpg"
    ImageOps.fit(im, (540, 960), centering=centre).filter(ImageFilter.GaussianBlur(20)).save(flou, quality=80)
    return {"type": "video" if c["video"] else "photo", "src": f"{dossier.name}/{cible.name}", "flou": f"{dossier.name}/{flou.name}",
            "credit": c["credit"], "_duree": c.get("duree"), "_n": n}


# ------------------------------------------------------------------------------------------------ le montage

def _points(noms: list[str]) -> list[dict]:
    from . import cartes
    out = []
    for nom in noms:
        v = cartes.ville_connue(nom)
        if v:
            out.append({"nom": nom, "lo": v[0], "la": v[1]})
        elif cartes.pays_connu(nom):
            vrai = cartes.pays_connu(nom)
            g = cartes._pays()[vrai]["p"][0]
            xs, ys = [p[0] for p in g], [p[1] for p in g]
            out.append({"nom": vrai, "lo": (min(xs) + max(xs)) / 2, "la": (min(ys) + max(ys)) / 2})
    return out


def _fonds(plans: list[dict], article: dict, dossier: Path, journal) -> dict[int, tuple[str, dict, list[dict]]]:
    """{phrase: (clé, fond, points)} : une carte pour un lieu nouveau, au plus une phrase sur sept."""
    from . import cartes
    out, vus, maxi = {}, set(), max(1, round(len(plans) / 7))
    for k, p in enumerate(plans):
        if len(out) >= maxi:
            break
        noms = [n for n in p["lieux"] if cartes.cle(n) not in vus]
        points = _points(noms)
        if not noms or k == 0 or (k - 1) in out or (p["info"] or {}).get("type") in LOURDES:
            continue
        pays_seul = len(noms) == 1 and cartes.pays_connu(noms[0])
        if len(points) > 1:
            meme = article.get("country") if all(cartes.ville_connue(n) for n in noms) else "Afrique"
            nom = meme if cartes.pays_connu(meme) else "Afrique"
        else:
            nom = noms[0]
        f = cartes.fond(nom, journal)
        if not f:
            continue
        if points and not pays_seul and len(points) > 1:
            points = [q for q in points if f["b"][0] < q["lo"] < f["b"][2] and f["b"][1] < q["la"] < f["b"][3]]
        cle = re.sub(r"[^a-z0-9]+", "-", cartes.cle(nom))
        shutil.copy(f["fichier"], dossier / f"carte-{cle}.jpg")
        vus |= {cartes.cle(n) for n in noms}
        out[k] = (cle, {**{c: v for c, v in f.items() if c not in ("fichier", "mention")}, "src": f"{dossier.name}/carte-{cle}.jpg", "_mention": f.get("mention")},
                  [] if pays_seul else points)
    return out


def monter(article: dict, phrases: list[dict], plans: list[dict], captures: list[dict], medias: list[dict], pistes: dict, dossier: Path,
           journal=print, marque: dict | None = None, extraits: list[dict] | None = None) -> dict:
    """Les plans et leurs horaires, en images. Un plan de voix = une phrase ; une ouverture de chapitre se regarde sans voix."""
    from .gabarit_hf import minuter_mots
    from .gabarit_v3 import _insecables
    from .scenario import _date_fr
    fonds_k = _fonds(plans, article, dossier, journal)
    usages: dict[int, int] = {}
    dernier: dict[int, int] = {}
    seul = len({m["_perso"] for m in medias if m["_perso"]}) == 1  # « le président » ne désigne sûrement quelqu'un que s'il est seul en portrait

    lieux_drame = {x for k, p in enumerate(phrases) if DRAME.search(p["dit"]) for q in phrases[max(0, k - 1):k + 2] for x in LIEU_PRECIS.findall(_plat(q["dit"]))}

    def nomme(p: str, k: int) -> bool:
        dit = _plat(phrases[k]["dit"]) + (" " + _plat(article.get("title")) if k == 0 else "")
        return bool(re.search(rf"\b{re.escape(p)}\b" + (r"|\ble président\b(?! d)" if seul else ""), dit))

    def ailleurs(m: dict, k: int) -> bool:
        """Un drame raconté n'est jamais illustré par un autre bâtiment du même genre (un autre stade, un autre hôpital), et le
        portrait d'une personne ne paraît que sur la phrase qui la nomme (essai du 01/01/2027 : une sénatrice sur « Lecornu »)."""
        if m["_perso"] and not nomme(m["_perso"], k):
            return True
        if m["_source"] != "article" and lieux_drame & set(LIEU_PRECIS.findall(_plat(m["_legende"]))):
            return True
        return bool(m["_source"] != "article" and DRAME.search(" ".join(p["dit"] for p in phrases[max(0, k - 1):k + 2])) and LIEU_PRECIS.search(m["_legende"]))

    def media(k: int, video: bool | None = None) -> dict | None:
        """La meilleure image pour la phrase k : demandée pour elle, forte, peu montrée, jamais deux fois de suite."""
        choix = [m for m in medias if not ailleurs(m, k) and usages.get(m["_n"], 0) < 3 and k - dernier.get(m["_n"], -99) > 5 and (video is None or (m["type"] == "video") == video)]
        choix = choix or [m for m in medias if not ailleurs(m, k) and dernier.get(m["_n"], -99) != k]
        if not choix:
            return None

        def score(m):
            rang = m["_phrases"].index(k) if k in m["_phrases"] else 9
            return (12 - 2 * min(rang, 3) if rang < 9 else 0) + (4 if k in m["_pour"] else 0) + m["_note"] * .7 + (2.0 if m["type"] == "video" else 0) + (3.5 if m["_lieu"] else 0) - 5 * usages.get(m["_n"], 0) \
                - (9 if m["_source"] == "Pixabay" and rang == 9 else 7 if m["_phrases"] and rang == 9 else 0) + (4 if k == 0 and m["_lieu"] else 0) \
                + (20 if m["_perso"] and m["_n"] not in usages and re.search(rf"\b{re.escape(m['_perso'])}\b" + (r"|\ble président\b(?! d)" if seul else ""), _plat(phrases[k]["dit"]))
                   and not any(x["_perso"] for x in medias if dernier.get(x["_n"], -99) > k - 6) else 0)
        m = max(choix, key=score)
        usages[m["_n"]] = usages.get(m["_n"], 0) + 1
        dernier[m["_n"]] = k
        return {c: v for c, v in m.items() if not c.startswith("_")} | {"_max": m.get("_duree") if m["type"] == "video" else None}

    vues: set[tuple] = set()

    def capture(k: int, precedent: str | None) -> dict | None:
        choix = [(len(c["phrases"][k]["lignes"]), n) for n, c in enumerate(captures) if k in c["phrases"] and (n, k) not in vues]
        choix = [x for x in choix if captures[x[1]]["domaine"] != precedent] or ([] if precedent else choix)
        if not choix:
            return None
        n = min(choix)[1]
        return _capture(captures[n], captures[n]["phrases"][k])

    def _capture(c: dict, vue: dict) -> dict:
        date = _date_fr(c.get("date"))
        return {"type": "capture", "src": vue["src"], "W": vue["W"], "H": vue["H"], "lignes": vue["lignes"], "credit": c["domaine"],
                "editeur": c["publisher"], "date": f"Publié le {date}" if date else "Source de l'article"}

    scenes, t, chapitre, precedent, n_capt = [], 0, 0, None, 0
    images = lambda s: max(1, round(s * FPS))  # noqa: E731
    son = lambda nom, f: {"src": f"recit/sons/{nom}.wav", "f": round(f - SONS[nom][0] * FPS), "gain": SONS[nom][1]}  # noqa: E731
    def inserer(k: int) -> int:
        """Après la phrase k, la personne parle elle-même : son image, sa voix, sa phrase mot à mot."""
        x0 = 0
        for x in extraits or []:
            if x["apres"] == k:
                scenes.append({"debut": t + x0, "long": images(x["duree"]), "decors": [{"type": "video", "src": x["src"], "credit": f"Extrait : {x['source']}", "a": 0}],
                               "info": None, "synthe": {"titre": x["auteur"], "detail": x.get("detail") or ""}, "chapitre": None,
                               "mots": [[_insecables(w), d] for w, d in x["mots"]], "sous": True, "parole": True, "voix": {"src": x["son"], "f": t + x0}, "sons": []})
                x0 += images(x["duree"])
        return x0

    t += inserer(-1)
    for k, p in enumerate(phrases):
        plan, piste = plans[k], pistes.get(f"s{k}")
        voix = piste["duree"] if piste else max(2.2, len(p["dit"]) / 15)
        ch = None
        if p["chapitre"]:
            chapitre += 1
            ch = {"n": chapitre, "titre": _insecables(p["chapitre"])}
            if k:  # l'image parle seule : le titre du chapitre sur un plan, sans voix
                d = media(k, True) or media(k)
                if d:
                    d.pop("_max", None)
                    scenes.append({"debut": t, "long": images(1.7), "decors": [{**d, "a": 0}], "info": {"type": "mots", "a": 0.15, "texte": f"*{chapitre}.* {ch['titre']}"},
                                   "chapitre": ch, "mots": [], "sous": False, "sons": [son("swish", t + 6)]})
                    t += images(1.7)
                    ch = None
        avance, fin = (0.05 if k else 0.12), 0.12 + (0.25 if k + 1 < len(phrases) and phrases[k + 1]["chapitre"] else 0)
        dur = avance + voix + fin
        info = plan["info"]
        if k == 0:
            info = {"type": "titre", "a": 0.0, "texte": _insecables(p["dit"] if len(p["dit"]) <= 70 else str(article.get("title")))}
        elif k == len(phrases) - 1 and p["dit"].endswith("?"):
            info = {"type": "question", "a": 0.1, "texte": _insecables(p["dit"])}
        if info and k:
            info = {**info, "a": 0.12 if info["type"] != "mots" else round(min(1.0, dur * 0.2), 2)}
            for c in ("titre", "texte", "valeur", "unite", "detail", "auteur"):
                if info.get(c):
                    info[c] = _insecables(info[c])
        if info and info["type"] in ("chiffre", "date", "comparaison", "citation") and dur < 2.8:
            fin += 2.8 - dur
            dur = 2.8
        page = capture(k, None) if k and precedent != "capture" and n_capt < max(3, len(phrases) * 0.34) and (info or {}).get("type") not in ("question", "chiffre", "comparaison", "versus") else None
        if not page and k in (1, 2) and not n_capt and captures and (info or {}).get("type") not in ("chiffre", "comparaison", "versus"):
            page = _capture(captures[0], captures[0]["titre"])  # le reportage montre d'abord sur quoi il s'appuie
        if page:
            info = None
        lourd = bool(info) and info["type"] in LOURDES
        decors, coupe = [], images(dur)
        if k in fonds_k and not lourd and not page:
            cle, _, pts = fonds_k[k]
            decors.append({"type": "carte", "fond": cle, "points": pts, "credit": "Fond : NASA" if not fonds_k[k][1].get("_mention") else "Contient des données Copernicus Sentinel modifiées", "a": 0})
        elif page:
            decors.append({**page, "a": 0})
            n_capt += 1
        if not decors or (dur > PLAN_LONG and not lourd):
            a = 0
            if decors:
                a = images(min(dur * 0.62, dur - 2.0))
            d = media(k)
            if d:
                maxi = d.pop("_max")
                decors.append({**d, "a": a})
                reste = dur - a / FPS
                if not lourd and (reste > PLAN_LONG or (maxi and reste > maxi)):
                    e = media(k + 0)
                    if e and e["src"] != d["src"]:
                        e.pop("_max")
                        decors.append({**e, "a": a + images(min(reste / 2, maxi or 99))})
        if not decors:
            decors = [{**{c: v for c, v in medias[0].items() if not c.startswith("_")}, "a": 0}]
        precedent = decors[0]["type"]
        sons = []
        if precedent == "capture":
            sons.append(son("papier", t + 5))
        elif info and info["type"] in ("chiffre", "comparaison", "versus"):
            sons.append(son("impact", t + round(info["a"] * FPS) + 4))
        scenes.append({"debut": t, "long": coupe, "decors": decors, "info": info, "chapitre": ch,
                       "synthe": plan["synthe"] if precedent in ("photo", "video") else None,
                       "mots": [[m["t"], round(m["d"], 2)] for m in minuter_mots(p["dit"], avance, voix, set())],
                       "sous": not (info and info["type"] in ("question", "titre", "citation")),
                       "voix": {"src": piste["src"], "f": t + images(avance)} if piste else None, "sons": sons})
        t += coupe
        ajout = inserer(k)
        t, precedent = t + ajout, None if ajout else precedent
    fin = pistes.get("fin")
    scenes.append({"debut": t, "long": images(max(3.4, (fin or {}).get("duree", 0) + 0.9)), "decors": [], "mots": [], "sous": False,
                   "voix": {"src": fin["src"], "f": t + 8} if fin else None, "sons": []})
    une = next(x for x in scenes if (x.get("info") or {}).get("type") == "titre")
    if une["decors"] and une["decors"][0].get("src") in {m["src"] for m in medias if m["_perso"]}:
        une["info"]["bas"] = True  # le titre ne cache pas le visage
    utilises = [d for s in scenes for d in s["decors"]]
    fonds = {v[0]: {c: x for c, x in v[1].items() if not c.startswith("_")} for v in fonds_k.values()}
    genres = {g: sum(d["type"] == g for d in utilises) for g in ("video", "photo", "capture", "carte")}
    journal(f"      🎬 {len(utilises)} plans : {genres['video']} vidéos, {genres['photo']} photos, {genres['capture']} pages de sources, "
            f"{genres['carte']} cartes · {(t + scenes[-1]['long']) / FPS:.0f} s")
    editeurs = list(dict.fromkeys(s.get("publisher") for s in article.get("sources") or [] if s.get("publisher")))
    credits = [x for x, g in (("Images : auteurs cités à l'écran, recadrées et muettes", True), ("Cartes : NASA, Natural Earth", genres["carte"]),
                              ("Contient des données Copernicus Sentinel modifiées", any(v[1].get("_mention") for v in fonds_k.values()))) if g]
    return {"marque": marque or MARQUE, "fonds": fonds, "scenes": scenes, "total": t + scenes[-1]["long"], "genres": genres,
            "sources": "Sources : " + ", ".join(editeurs[:4]) if editeurs else None, "credits": " · ".join(credits + ["Voix de synthèse"])}


# ------------------------------------------------------------------------------------------------ la voix et le rendu

def _extraits(article: dict, phrases: list[dict], dossier: Path, pistes: dict, journal) -> list[dict]:
    """Les extraits de discours préparés par agent/discours.py (`article["extraits"]`), dans la limite d'un tiers de la vidéo."""
    from .discours import MAX_EXTRAIT, MAX_PART, demandes
    place, out = MAX_PART * 1.5 * sum(p["duree"] for p in pistes.values()), []  # un tiers du tout = la moitié de la voix
    for n, x in enumerate((article.get("extraits") or []) + demandes(article, phrases, dossier, journal)):
        if not (Path(x["video"]).exists() and Path(x["audio"]).exists() and x.get("source") and x.get("auteur") and x["duree"] <= MAX_EXTRAIT + 1) or x["duree"] > place:
            journal(f"      · extrait de discours écarté : {str(x.get('texte'))[:60]}")
            continue
        place -= x["duree"]
        for c, suffixe in (("video", "mp4"), ("audio", "wav")):
            shutil.copy(x[c], dossier / f"discours-{n}.{suffixe}")
        out.append({**x, "src": f"{dossier.name}/discours-{n}.mp4", "son": f"{dossier.name}/discours-{n}.wav"})
    if out:
        journal(f"      🎙️ {len(out)} extrait(s) de discours, {sum(x['duree'] for x in out):.0f} s")
    return out


def dire(phrases: list[dict], dossier: Path, essai: bool, journal=print) -> dict:
    from .voix import Voix
    dits = [{"cle": f"s{k}", "texte": p["dit"]} for k, p in enumerate(phrases)] + [{"cle": "fin", "texte": "C'était Décide Média. Abonne-toi."}]
    return {p["cle"]: p for p in Voix(journal).narration(dits, dossier, "voix", forcer=essai, vif=True) or []}


def _couverture(article: dict, image: Path, sortie: Path, props: dict, dossier: Path, travail: Path, npx: str, journal) -> None:
    from .gabarit_v3 import couverture, miniature_titre
    fond = next((s["decors"][0] for s in props["scenes"] if s["decors"] and s["decors"][0]["type"] == "photo"), None)
    une = dossier / f"une{image.suffix.lower()}"
    shutil.copy(image, une)
    mini = travail / "mini.json"
    mini.write_text(json.dumps({"rubrique": "INFO", "titre": article.get("title", ""), "image": f"{dossier.name}/{une.name}", "source": None, "date": None,
                                "lieu": article.get("country"), "scenes": [{"type": "accroche", "ecran": article.get("title", ""), "duree": 3,
                                                                            "media": {"src": (fond or {}).get("src") or f"{dossier.name}/{une.name}", "video": False}}],
                                "titre_miniature": miniature_titre(article, article.get("title", ""))}, ensure_ascii=False), encoding="utf-8")
    c = subprocess.run([npx, "remotion", "still", "src/index.ts", "DecideMiniatureV3", str(couverture(sortie).resolve()), f"--props={mini}",
                        "--frame=0", "--image-format=jpeg", "--jpeg-quality=90", "--log=warn"], cwd=MOTION, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    if c.returncode:
        journal(f"⚠️ couverture non fabriquée : {(c.stderr + c.stdout)[-300:]}")


def rendre(article: dict, image: Path, sortie: Path, journal=print, essai: bool = False, phrases: list[dict] | None = None,
           garder: Path | None = None, marque: dict | None = None, voix=None, une=None, son: str = "video") -> Path:
    """Le reportage, du texte au MP4. Lève une exception si la matière ne suffit pas : l'appelant reprend l'ancien gabarit.
    Autre compte (Histoires vraies, agent/actu.py) : `marque`, `voix(phrases, dossier)` et `une(props, dossier)` pour la couverture."""
    from . import captures as cap, sons
    from .config import charger_config
    cfg = charger_config(RACINE / "config.yaml")
    phrases = phrases or phrases_du_recit(article)
    if not phrases:
        raise RuntimeError("aucun texte de reportage")
    pb = controler(phrases, article)
    if pb:
        raise RuntimeError("texte refusé : " + " ; ".join(pb[:4]))
    dossier = PUBLIC / ("_rep-" + re.sub(r"[^a-z0-9]+", "-", str(article.get("id") or "essai").lower()))
    shutil.rmtree(dossier, ignore_errors=True)
    dossier.mkdir(parents=True)
    try:
        with cf.ThreadPoolExecutor(2) as ex:
            fc = ex.submit(cap.capturer, article.get("sources") or [], [p["dit"] for p in phrases], dossier, journal)
            plans = ecrire_plans(cfg, article, phrases, journal)
            trouves = chercher_matiere(article, image, plans, dossier, journal)
            captures = fc.result()
        bons = verifier_matiere(cfg, article, phrases, trouves, journal)
        medias, corps = [], _plat(f"{article.get('title')} {article.get('body')}")
        with cf.ThreadPoolExecutor(3) as ex:
            futurs = [(c, ex.submit(preparer, c, n, dossier)) for n, c in enumerate(bons)]
            for c, f in futurs:
                try:
                    medias.append({**f.result(), "_phrases": c["phrases"], "_pour": c["pour"], "_note": c["note"], "_lieu": c["lieu_sur"], "_source": c["source"], "_legende": c["legende"],
                                   "_perso": _portrait(c.get("requete"), corps, c["legende"]) if c["source"] in ("Commons", "Openverse") else ""})
                except Exception as e:
                    journal(f"      · image écartée : {str(e)[:90]}")
        if len(medias) + len(captures) < 5:
            raise RuntimeError(f"pas assez de matière ({len(medias)} images, {len(captures)} pages)")
        pistes = voix(phrases, dossier) if voix else dire(phrases, dossier, essai, journal)
        if not pistes:
            raise RuntimeError("voix indisponible")
        props = monter(article, phrases, plans, captures, medias, pistes, dossier, journal, marque, _extraits(article, phrases, dossier, pistes, journal))
        reglages = sons.habiller(cfg, son, [], cle=str(article.get("id")), journal=lambda *_: None)
        props.update({c: reglages.get(c) for c in ("musique", "volume_musique")})
        shutil.rmtree(dossier / "brut", ignore_errors=True)
        if garder:
            garder.write_text(json.dumps(props, ensure_ascii=False, indent=1), encoding="utf-8")
        duree = props["total"] / FPS
        debit = int(min(4200, 78 * 8 * 1024 / duree))  # le fichier reste sous 80 Mo : GitHub refuse au-delà de 100
        npx = "npx.cmd" if shutil.which("npx.cmd") else "npx"
        if not (MOTION / "node_modules").exists():  # machine neuve (GitHub : à chaque passage), comme scenario.rendre_video
            subprocess.run([npx.replace("npx", "npm"), "ci", "--no-audit", "--no-fund"], cwd=MOTION, check=True, capture_output=True)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "props.json"
            f.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([npx, "remotion", "render", "src/index.ts", "Reportage", str(sortie.resolve()), f"--props={f}", "--codec=h264",
                                "--crf=22", f"--max-rate={debit}k", f"--buffer-size={debit * 2}k", "--log=warn"],
                               cwd=MOTION, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
            if r.returncode or not sortie.exists():
                raise RuntimeError(f"rendu impossible : {(r.stderr + r.stdout)[-900:]}")
            if une:
                une(props, dossier)
            else:
                _couverture(article, image, sortie, props, dossier, Path(d), npx, journal)
    finally:
        if not garder:
            shutil.rmtree(dossier, ignore_errors=True)
    sons.niveler(cfg, son, sortie, journal)
    journal(f"      ✅ reportage de {duree:.0f} s, {sortie.stat().st_size / 1e6:.0f} Mo")
    return sortie

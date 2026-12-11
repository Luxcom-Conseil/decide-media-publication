"""Compte Instagram de Stéphane : Reels « conseils et astuces psychologiques » de 60 secondes et plus, sans visage filmé.

Chaque jour de publication (config perso.jours), au premier passage après perso.heure : le sujet suivant du catalogue
(perso_sujets.py, adapté du skill marketing-psychology) devient un Reel. Gemini (gratuit) écrit trois accroches fortes,
garde la meilleure, puis le script rythmé (scènes courtes, émoji, mots clés, listes, comparaisons) et la légende, à
partir de la fiche du sujet seulement : aucune étude, aucun chercheur, aucun chiffre qui n'y figure pas (contrôlé).
Fonds réalistes : vidéos et photos libres Pixabay (medias_libres.py, facultatif). Voix Google (voix.py), rendu Remotion
(composition PersoReel), mise en ligne GitHub Pages, publication par la connexion Instagram directe.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .perso_sujets import CATEGORIES, PAR_ID, prochain, prochain_foi, prochain_travail

RACINE = Path(__file__).resolve().parent.parent
MOTION = RACINE / "motion"
ETAT = RACINE / "etat" / "perso.json"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
CRF = 25  # qualité du MP4 : 25 garde la semaine (21 Reels) sous la limite de 1 Go de GitHub Pages
PAROLE_MIN = 1000  # caractères dits ≈ 60 secondes de vidéo avec la voix Schedar (884 = 53 s, 1036 = 61 s le 27/10)
PAROLE_SECOURS = 850  # en dessous de 1 350 mais au-dessus de ça, après 5 refus : Reel d'environ 50 s plutôt qu'un horaire vide
PAROLE_COURT = (370, 560)  # format court : 30 à 35 secondes de vidéo avec la voix de conseil, plus lente (15 caractères/s)
TYPES = ["accroche", "texte", "liste", "comparaison", "citation"]
_TXT = {"type": "string"}
_TXT_NUL = {"anyOf": [{"type": "string"}, {"type": "null"}]}
_NB_NUL = {"anyOf": [{"type": "number"}, {"type": "null"}]}

SCHEMA = {
    "type": "object",
    "properties": {
        "accroches": {"type": "array", "items": {"type": "object", "properties": {"formule": _TXT, "texte": _TXT},
                                                 "required": ["formule", "texte"], "additionalProperties": False}},
        "titre": _TXT,
        "scenes": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": TYPES},
                "emoji": _TXT,
                "ecran": _TXT,
                "dit": _TXT,
                "recherche": _TXT_NUL,
                "a": _TXT_NUL, "b": _TXT_NUL, "valeur_a": _NB_NUL, "valeur_b": _NB_NUL,
            },
            "required": ["type", "emoji", "ecran", "dit", "recherche", "a", "b", "valeur_a", "valeur_b"],
            "additionalProperties": False,
        }},
        "question": _TXT,
        "legende": _TXT,
        "hashtags": {"type": "array", "items": _TXT},
    },
    "required": ["accroches", "titre", "scenes", "question", "legende", "hashtags"],
    "additionalProperties": False,
}

# Bilan du 3/11 : 14 Reels sur 24 s'ouvraient sur « Ça porte un nom » ou « ce n'est pas ta faute » ; le meilleur (906 vues,
# contre 131 en médiane) annonçait un enjeu. Ces deux formules sont refusées au contrôle et chaque Reel reçoit la sienne.
FORMULES = [
    ("Enjeu", "« Être très bon dans ton travail peut détruire ta carrière. »"),
    ("Liste", "« 3 choses que tu fais sans t'en rendre compte quand… », « 4 signes que ton cerveau te piège… »"),
    ("Ordre", "« Arrête de… tant que tu n'as pas vu ça. »"),
    ("Démasquer", "« Les vendeurs utilisent ça sur toi tous les jours. »"),
    ("Contre-pied", "« Tu crois que… ? C'est l'inverse. »"),
    ("Révélation", "« Ce petit réflexe te coûte plus cher que tu ne crois. »"),
    ("Défi", "« Personne ne m'a jamais expliqué ça, et ça a tout changé. »"),
]
ACCROCHE_USEE = re.compile(r"porte un nom|ça s'appelle|pas (de )?ta faute", re.I)

FORMAT_COURT = """FORMAT COURT, prioritaire sur les longueurs données plus haut : un Reel de 30 à 35 secondes. Entre 7 et 10 scènes, \
de 400 à 480 caractères dits en tout, question comprise. Déroulé : l'accroche ; le nom du mécanisme ; une seule situation \
où le spectateur se reconnaît ; pourquoi, en une phrase ; l'astuce en 2 étapes ; la phrase à retenir. Pas de relance ni de \
comparaison, chaque phrase doit apprendre quelque chose."""

SYSTEME = """Tu écris le script d'un Reel Instagram de 60 à 90 secondes pour le compte de Stéphane Nzesseu : des conseils \
et astuces de psychologie pour la vie de tous les jours et le travail. Public : francophones d'Afrique et d'Europe, \
entrepreneurs, salariés, étudiants, curieux, sans formation en psychologie. Ils regardent en faisant défiler : tu as \
2 secondes pour les arrêter, puis il faut une relance toutes les 10 secondes.

1. L'ACCROCHE décide de tout. Écris trois accroches de formules différentes (champ « accroches »), parmi celles-ci :
""" + "\n".join(f"- {nom} : {exemple}" for nom, exemple in FORMULES) + """
Une accroche : 12 mots au plus, concrète, elle vise le spectateur (« tu »), annonce dès la première phrase ce qu'il risque \
de perdre ou peut gagner (sa carrière, son argent, son couple, son temps), et ne donne pas encore la réponse. N'écris \
jamais « ça porte un nom », « ça s'appelle » ni « ce n'est pas ta faute » dans une accroche ou la première ligne de la \
légende : le compte les a trop utilisées. Garde la plus forte : elle devient la première scène (type « accroche »).

2. Le déroulé, une idée par scène, entre 13 et 18 scènes courtes :
- accroche ; puis une relance qui promet la suite (« Et le pire, c'est la troisième. »)
- le nom du mécanisme, dit simplement (« Ça s'appelle l'aversion à la perte. »)
- des situations où le spectateur se reconnaît, tirées de la vie quotidienne en Europe (supermarché, bureau, transports, famille, téléphone, soldes ; les prix en euros)
- pourquoi le cerveau fait ça, en une phrase, sans jargon
- si l'accroche annonce une liste, chaque point a sa scène, numérotée à l'oral (« Un. », « Deux. »)
- l'astuce, en 2 ou 3 étapes concrètes (une scène « liste »)
- comment s'en protéger quand les autres s'en servent, si c'est pertinent
- la phrase à retenir (une scène « citation »)
Ne pose pas la question finale dans les scènes et ne parle pas de commentaire : la question va seulement dans le \
champ « question », elle sera ajoutée à la fin.

Exactitude (impératif) :
- Ta seule source est la fiche du sujet. N'invente aucune étude, expérience, chercheur, pourcentage ni statistique. \
Les seuls chiffres permis sont ceux de la fiche et de petits nombres d'exemple (« 3 options »).
- Ne dis pas « les études montrent », « les scientifiques ont prouvé ».
- Exemples ordinaires et plausibles de la vie en Europe, sans nom de personne, de marque ou d'entreprise réelle.
- Reste éthique : on explique pour aider, jamais pour manipuler.

Ton : celui de Stéphane, direct, chaleureux, un peu malicieux. Il tutoie. Français oral, simple et correct, phrases \
courtes et rythmées. Pas de ton publicitaire, pas de tiret long (—).

Chaque scène :
- « dit » : la voix, entre 70 et 120 caractères (4 à 7 secondes). En tout, au moins 1 350 caractères dits.
- « emoji » : UN émoji qui illustre la scène (😱 🧠 💸 🛒 📱 ⏳ 🔥 ✅ ❌ 🤔 💡 🎯 …), varié d'une scène à l'autre.
- « ecran » : le texte affiché en grand, 6 mots au plus, avec le ou les mots clés entre astérisques (« Tu *détestes* perdre »).
  - « accroche » : l'accroche choisie, 12 mots au plus.
  - « liste » : « Titre : étape 1 | étape 2 | étape 3 », 90 caractères au plus.
  - « comparaison » : deux barres ; « a » et « b » = leurs noms (2 mots), « valeur_a » et « valeur_b » = leurs tailles \
relatives, tirées de la fiche (perte 2, gain 1) ou évidentes (1 et 3) ; « ecran » = le titre. Seulement si le sujet s'y \
prête, au plus une fois.
  - « citation » : la phrase à retenir, 110 caractères au plus, « dit » = la même phrase.
- « recherche » : pour environ une scène sur deux, et toujours pour l'accroche, 2 à 4 mots EN ANGLAIS pour trouver une \
vidéo réaliste de fond dans une banque d'images (« woman shopping market », « man stressed phone ») ; sinon null.
- « a », « b », « valeur_a », « valeur_b » : null sauf pour « comparaison ».

« titre » : le nom du mécanisme, 45 caractères au plus.
« question » : une question courte qui donne envie de répondre (expérience personnelle, choix entre deux).
« legende » : la légende Instagram. Première ligne : l'accroche, 125 caractères au plus. Puis 2 à 4 courts paragraphes \
séparés par une ligne vide, qui résument l'astuce sans recopier la vidéo. Termine par la question. Pas de lien, pas de \
hashtag dans le texte, 2 ou 3 émojis au plus.
« hashtags » : 3 à 5 hashtags précis en français, sans le #."""


# --------------------------------------------------------------------------- état (public : aucune donnée personnelle)

class EtatPerso:
    """etat/perso.json : « publications » (Reels en ligne) et « planning » (Reels produits, en attente de leur heure)."""

    def __init__(self, chemin: Path = ETAT):
        self.chemin = chemin
        self.d = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
        self.d.setdefault("publications", [])
        self.d.setdefault("planning", [])
        self.d.setdefault("echecs", {})

    def publie_le(self, jour) -> bool:
        return any(p.get("jour") == jour.isoformat() for p in self.d["publications"])

    def sujets_publies(self) -> list[str]:
        """Sujets publiés puis sujets planifiés, dans l'ordre : la rotation tient compte de ce qui est déjà produit."""
        return ([p["sujet"] for p in self.d["publications"] if p.get("sujet")]
                + [p["sujet"] for p in self.d["planning"] if p.get("statut") == "programme"])

    def creneaux_pris(self) -> set[str]:
        return {p["quand"] for p in self.d["planning"]}

    def sauver(self) -> None:
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.chemin.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(self.chemin)


def est_le_moment(cfg: dict, maintenant: datetime, etat: EtatPerso) -> tuple[bool, str]:
    """Ancien rythme (un Reel par jour, commande perso) : gardé pour la commande perso, plus utilisée en production."""
    p = cfg.get("perso") or {}
    local = maintenant.astimezone(ZoneInfo(cfg["fuseau_horaire"]))
    if JOURS[local.weekday()] not in [j.lower() for j in p.get("jours", [])]:
        return False, f"pas de Reel le {JOURS[local.weekday()]}"
    h, m = map(int, str(p.get("heure", "12:00")).split(":"))
    if (local.hour, local.minute) < (h, m):
        return False, f"publication du jour prévue après {h:02d}:{m:02d}"
    if etat.publie_le(local.date()):
        return False, "Reel du jour déjà publié"
    return True, ""


def creneaux_semaine(cfg: dict, maintenant: datetime, pris: set[str]) -> list[datetime]:
    """Les horaires libres (perso.horaires, heure de Paris) entre maintenant + perso.delai_production_heures et
    maintenant + 7 jours : la production du dimanche couvre la semaine, une production en milieu de semaine comble."""
    p = cfg.get("perso") or {}
    tz = ZoneInfo(cfg["fuseau_horaire"])
    debut = maintenant + timedelta(hours=float(p.get("delai_production_heures", 3)))
    fin = maintenant + timedelta(days=7)
    out, jour = [], debut.astimezone(tz).date()
    while True:
        for hm in p.get("horaires", ["12:30", "18:30", "21:00"]):
            h, m = map(int, hm.split(":"))
            quand = datetime(jour.year, jour.month, jour.day, h, m, tzinfo=tz)
            if quand > fin:
                return out
            if quand >= debut and quand.isoformat() not in pris:
                out.append(quand)
        jour += timedelta(days=1)


# --------------------------------------------------------------------------- script

def fiche(sujet: tuple) -> str:
    ident, cat, nom, idee, astuce = sujet
    return f"Catégorie : {CATEGORIES[cat]}\nMécanisme : {nom}\nL'idée : {idee}\nL'astuce : {astuce}"


def _nombres(texte: str) -> set[str]:
    t = re.sub(r"(?<=\d)[   .](?=\d{3}\b)", "", texte)
    return {n.replace(",", ".") for n in re.findall(r"\d+(?:,\d+)?", t)}


def normaliser(script: dict) -> dict:
    """Réparations sans perte de sens, avant le contrôle : Gemini découpe parfois une liste en une scène « liste » par
    étape, sans « | » (production du 27/10 : 13 scripts refusés sur 21) ; une telle scène devient une scène « texte »."""
    for sc in script.get("scenes") or []:
        if sc.get("type") == "liste" and len([x for x in sc.get("ecran", "").split(":")[-1].split("|") if x.strip()]) < 2:
            sc["type"] = "texte"
            mots = (sc.get("ecran") or "").split(":")[-1].split()
            sc["ecran"] = " ".join(mots[:6])
    return script


def controler(script: dict, source: str, court: bool = False) -> list[str]:
    """Problèmes qui interdisent d'utiliser le script (vide = bon). `court` : format de 30 à 35 secondes."""
    problemes = []
    scenes = script.get("scenes") or []
    if court and not 6 <= len(scenes) <= 11:
        problemes.append(f"{len(scenes)} scènes (7 à 10 attendues)")
    elif not court and not 11 <= len(scenes) <= 20:
        problemes.append(f"{len(scenes)} scènes (13 à 18 attendues)")
    if not scenes or scenes[0].get("type") != "accroche":
        problemes.append("la première scène doit être l'accroche (type « accroche »)")
    elif len(re.sub(r"\*", "", scenes[0].get("ecran", "")).split()) > 13:
        problemes.append("accroche trop longue (12 mots au plus)")
    if len(script.get("accroches") or []) < 3:
        problemes.append("il faut trois accroches de formules différentes")
    ouverture = script.get("legende", "").split("\n")[0]
    if scenes:
        ouverture += f" {scenes[0].get('ecran') or ''} {scenes[0].get('dit') or ''}"
    if ACCROCHE_USEE.search(ouverture):
        problemes.append("accroche interdite : pas de « ça porte un nom », « ça s'appelle » ni « ce n'est pas ta faute », "
                         "ni dans la première scène ni dans la première ligne de la légende. Annonce un enjeu concret")
    parole = sum(len(sc.get("dit", "")) for sc in scenes) + len(script.get("question", ""))
    if court:
        if not PAROLE_COURT[0] <= parole <= PAROLE_COURT[1]:
            problemes.append(f"format court : {parole} caractères dits, il en faut de 400 à 480, question comprise")
    elif parole < PAROLE_MIN:
        problemes.append(f"trop court : {parole} caractères dits, il en faut au moins 1 350 pour tenir 60 secondes. "
                         f"Ajoute environ {(1350 - parole) // 90 + 1} scènes (un exemple de plus, une étape de plus) "
                         "et allonge les « dit » trop courts")
    textes = [script.get("titre", ""), script.get("question", ""), script.get("legende", "")]
    for k, sc in enumerate(scenes):
        textes += [sc.get("dit", ""), sc.get("ecran", ""), str(sc.get("a") or ""), str(sc.get("b") or "")]
        if len(sc.get("dit", "")) > 150:
            problemes.append(f"scène {k + 1} : voix trop longue ({len(sc['dit'])} caractères)")
        limite = {"citation": 120, "liste": 100, "accroche": 90}.get(sc.get("type"), 48)
        if len(sc.get("ecran", "")) > limite:
            problemes.append(f"scène {k + 1} : texte écran trop long ({len(sc['ecran'])} caractères)")
        if sc.get("type") == "liste" and len([x for x in sc.get("ecran", "").split(":")[-1].split("|") if x.strip()]) < 2:
            problemes.append(f"scène {k + 1} : liste sans ses étapes (« Titre : étape 1 | étape 2 »)")
        if sc.get("type") == "comparaison" and not (sc.get("valeur_a") and sc.get("valeur_b") and sc.get("a") and sc.get("b")):
            problemes.append(f"scène {k + 1} : comparaison sans ses deux barres (a, b, valeur_a, valeur_b)")
        if re.search(r"\bcommentaires?\b", sc.get("dit", "") + sc.get("ecran", ""), re.I):
            problemes.append(f"scène {k + 1} : ne parle pas de commentaire dans les scènes (la question est ajoutée à la fin)")
    tout = " ".join(textes)
    inventes = sorted(_nombres(tout) - _nombres(source) - {str(n) for n in range(0, 11)})
    if inventes:
        problemes.append("chiffres absents de la fiche : " + ", ".join(inventes))
    if re.search(r"\b(études?|chercheurs?|scientifiques?|université|expérience menée|selon une)\b", tout, re.I):
        problemes.append("référence à une étude ou à des chercheurs : interdit, la fiche est la seule source")
    if len(script.get("legende", "")) > 2000:
        problemes.append("légende trop longue")
    return problemes


def _demander(cfg: dict, parties: list[dict], remarques: list[str]) -> dict:
    """Gemini (offre gratuite), avec bascule sur les modèles suivants si surchargé (comme script_video)."""
    import time

    import requests

    modeles = (cfg.get("video") or {}).get("modeles_gemini") or ["gemini-3.5-flash", "gemini-flash-latest"]
    consigne = "Écris le script du Reel sur ce sujet."
    if remarques:
        consigne += "\n\nTa version précédente a été refusée pour ces raisons, corrige-les :\n- " + "\n- ".join(remarques)
    erreur = ""
    for modele in modeles:
        for pause in (0, 30):
            time.sleep(pause)
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent",
                                  timeout=300, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                                  json={"systemInstruction": {"parts": [{"text": SYSTEME}]},
                                        "contents": [{"role": "user", "parts": parties + [{"text": consigne}]}],
                                        "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": SCHEMA,
                                                             "thinkingConfig": {"thinkingLevel": "low"}}})
            except requests.RequestException as e:
                erreur = f"{modele} : {type(e).__name__}"
                continue
            if r.status_code == 200:
                candidat = (r.json().get("candidates") or [{}])[0]
                if candidat.get("finishReason") not in (None, "STOP"):
                    raise RuntimeError(f"réponse Gemini inutilisable (finishReason={candidat.get('finishReason')})")
                return json.loads("".join(p.get("text", "") for p in candidat["content"]["parts"]))
            erreur = f"{modele} : HTTP {r.status_code} {r.text[:200]}"
            if r.status_code not in (429, 500, 503):
                break
    raise RuntimeError(f"Gemini indisponible ({erreur})")


FORMAT_FOI = """Ce Reel relie le travail à la foi chrétienne, à la demande de Stéphane. Adapte le déroulé :
- au lieu du « nom du mécanisme » et de « pourquoi le cerveau fait ça » : le principe biblique de la fiche, puis le verset, cité mot pour mot tel qu'il est dans la fiche (traduction Louis Segond), avec sa référence dite à l'oral (« Colossiens, chapitre 3, verset 23 ») et affichée à l'écran dans une scène « citation » ;
- ne cite aucun autre verset et n'attribue aucune parole à Jésus, à Paul ou à un personnage biblique hors de la fiche ;
- ton : celui d'un frère dans la foi qui encourage, chaleureux et humble ; ni sermon, ni menace, ni promesse de richesse ;
- les situations restent celles du travail d'aujourd'hui (bureau, chantier, commerce, réunion, patron, collègues) ;
- la phrase à retenir peut être le verset lui-même ou une phrase simple tirée de la fiche ;
- la question finale invite à témoigner (« Et toi, comment vis-tu ta foi au travail ? »)."""


def ecrire_script(cfg: dict, sujet: tuple, journal=print, angle: str = "", court: bool = False, formule: str = "") -> dict:
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("clé GEMINI_API_KEY absente")
    source = fiche(sujet)
    parties = [{"text": f"<fiche>\n{source}\n</fiche>"}]
    if angle:  # même mécanisme, autres situations, autre accroche
        parties.append({"text": f"Prends l'angle « {angle} » : des situations et une accroche centrées sur cet angle."})
    if formule:
        parties.append({"text": f"L'accroche retenue (la première scène) suit la formule « {formule} »."})
    if court:
        parties.append({"text": FORMAT_COURT})
    if sujet[1] == "foi":
        parties.append({"text": FORMAT_FOI})
    remarques: list[str] = []
    secours = None  # le plus long des scripts dont le seul défaut est d'être un peu court (8/11 : 2 Reels perdus à 942 et 912)
    for essai in range(5):
        script = normaliser(_demander(cfg, parties, remarques))
        remarques = controler(script, source, court)
        if not remarques:
            return script
        if not court and len(remarques) == 1 and remarques[0].startswith("trop court"):
            if _parole(script) >= PAROLE_SECOURS and (secours is None or _parole(script) > _parole(secours)):
                secours = script
        journal(f"    ↺ script refusé ({essai + 1}/5) : " + " ; ".join(remarques)[:300])
    if secours:
        journal(f"    ⚠️ script gardé malgré sa longueur ({_parole(secours)} caractères, Reel d'environ 50 s)")
        return secours
    raise RuntimeError("script refusé au contrôle : " + " ; ".join(remarques)[:400])


def _parole(script: dict) -> int:
    return sum(len(sc.get("dit", "")) for sc in script.get("scenes") or []) + len(script.get("question", ""))


def legende_finale(script: dict) -> str:
    texte = script["legende"].replace("—", ",").replace("–", "-").strip()
    tags = " ".join("#" + re.sub(r"\W", "", h.lstrip("#")) for h in script.get("hashtags", [])[:5] if re.sub(r"\W", "", h))
    return (texte + ("\n\n" + tags if tags else ""))[:2200]


# --------------------------------------------------------------------------- vidéo et miniature

def _remotion(composition: str, props: dict, sortie: Path, still: bool = False) -> Path:
    if not (MOTION / "node_modules").exists():  # machine neuve (GitHub : à chaque passage), comme scenario.rendre_video
        subprocess.run(["npm.cmd" if shutil.which("npm.cmd") else "npm", "ci", "--no-audit", "--no-fund"],
                       cwd=MOTION, check=True, capture_output=True, timeout=900)
    with tempfile.TemporaryDirectory() as d:
        fichier = Path(d) / "props.json"
        fichier.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
        options = ["--frame=20", "--image-format=jpeg", "--jpeg-quality=90"] if still else ["--codec=h264", f"--crf={CRF}"]
        r = subprocess.run(["npx.cmd" if shutil.which("npx.cmd") else "npx", "remotion", "still" if still else "render",
                            "src/index.ts", composition, str(sortie.resolve()), f"--props={fichier}", *options, "--log=warn"],
                           cwd=MOTION, capture_output=True, text=True, timeout=2400)
    if r.returncode != 0 or not sortie.exists():
        raise RuntimeError(f"rendu Remotion impossible (code {r.returncode}) : {(r.stderr + r.stdout)[-1500:]}")
    return sortie


def rendre(cfg: dict, script: dict, sujet: tuple, sortie: Path, journal=print, essai: bool = False,
           couverture: Path | None = None, infos: dict | None = None) -> Path:
    """Reel (MP4) dans `sortie` ; avec `couverture`, aussi la miniature JPEG (accroche + fond de la première scène).
    `infos["timbre"]` reçoit la voix utilisée : « conseil » (Gemini), « habituelle » (Chirp, relais) ou « aucune »."""
    infos = {} if infos is None else infos
    from .medias_libres import chercher, disponible
    from .voix import Voix
    from .voix_conseil import narration as narration_conseil

    p = cfg.get("perso") or {}
    dossier = MOTION / "public" / "_perso"
    shutil.rmtree(dossier, ignore_errors=True)
    dossier.mkdir(parents=True)
    scenes, dits, pris = [], [], set()
    if not disponible():
        journal("ℹ️ aucune clé Pixabay (PIXABAY_API_KEY) : fonds animés seulement, sans vidéos réalistes")
    for k, sc in enumerate(script["scenes"]):
        s = {"type": sc["type"], "emoji": sc.get("emoji") or None, "ecran": sc.get("ecran") or None, "soustitre": sc["dit"]}
        if sc["type"] == "comparaison":
            s.update(a=sc.get("a"), b=sc.get("b"), valeur_a=sc.get("valeur_a"), valeur_b=sc.get("valeur_b"))
        if sc.get("recherche") and sc["type"] in ("accroche", "texte"):
            trouve = chercher(sc["recherche"], dossier, f"fond{k}", pris)
            if trouve:
                s["media"] = {"src": f"_perso/{trouve[0].name}", "video": trouve[1]}
        scenes.append(s)
        dits.append(sc["dit"])
    question = script["question"].strip()
    scenes.append({"type": "question", "emoji": "💬", "ecran": question, "soustitre": question})
    dits.append(question)  # dite une seule fois ; l'invitation au commentaire est écrite à l'écran
    scenes.append({"type": "signature", "duree": 3.0})
    dits.append("")
    journal(f"    🎬 {sum('media' in s for s in scenes)} fond(s) réaliste(s)")
    textes = [{"cle": f"s{k}", "texte": t} for k, t in enumerate(dits)]
    pistes = {}
    if p.get("voix_gemini"):
        try:
            pistes = {x["cle"]: x for x in narration_conseil(cfg, textes, dossier, "voix", journal)}
        except Exception as e:  # préversion gratuite : la voix Chirp prend le relais, le Reel sort quand même
            journal(f"⚠️ Voix de conseil indisponible, relais sur la voix habituelle : {e}")
    infos["timbre"] = "conseil" if pistes else "aucune"
    if not pistes:
        try:
            pistes = {x["cle"]: x for x in Voix(journal).narration(textes, dossier, "voix", forcer=essai) or []}
            infos["timbre"] = "habituelle" if pistes else "aucune"
        except Exception as e:  # la voix ne bloque jamais la vidéo
            journal(f"⚠️ Voix off indisponible, Reel sans voix : {e}")
    for k, sc in enumerate(scenes):
        if f"s{k}" in pistes:
            sc["voix"] = {"src": pistes[f"s{k}"]["src"], "duree": pistes[f"s{k}"]["duree"]}
        elif sc["type"] != "signature":
            sc["duree"] = max(2.5, len(sc.get("soustitre") or "") / 15)  # sans voix : le temps de lire
    rubrique = CATEGORIES[sujet[1]]
    props = {"rubrique": rubrique, "titre": script["titre"], "nom": p.get("nom", "Stéphane Nzesseu"),
             "compte": p.get("compte", "@stephane_nzesseu"), "scenes": scenes, "musique": "melodie.wav", "volume_musique": 0.12}
    from . import sons
    try:  # charte sonore « conseil chaleureux » : un son manquant n'empêche jamais le Reel
        props.update(sons.habiller(cfg, "perso", scenes, cle=script["titre"], journal=journal,
                                   duree_scene=lambda sc: (sc["voix"]["duree"] + 8 / 30) if sc.get("voix") else float(sc.get("duree") or 3)))
        props.pop("credit_musique", None)
    except Exception as e:
        journal(f"    ⚠️ charte sonore non appliquée : {e}")
    try:
        _remotion("PersoReel", props, sortie)
        sons.niveler(cfg, "perso", sortie, journal)
        if couverture:
            premiere = scenes[0]
            _remotion("PersoCouverture", {"rubrique": rubrique, "accroche": premiere.get("ecran") or script["titre"],
                                          "emoji": premiere.get("emoji"), "media": premiere.get("media"),
                                          "compte": props["compte"]}, couverture, still=True)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    return sortie


# --------------------------------------------------------------------------- production de la semaine

def planifier(cfg: dict, log, maintenant: datetime | None = None, chemin: Path = RACINE / "sortie" / "perso" / "plan.json") -> list[dict]:
    """Choisit sujet, angle, formule d'accroche et format pour chaque horaire libre des 7 prochains jours ; écrit le plan
    pour les tâches de rendu. Test décidé au bilan du 3/11 : sur 3 Reels, un sur le travail, un court (30 à 35 s), un
    ordinaire ; les rôles tournent d'un jour à l'autre pour que l'heure de publication ne fausse pas la comparaison.
    Bilan du 30/11 (trois périodes concordantes) : le format court plafonne (médiane 128 vues, 4 enregistrements pour
    12 Reels), le travail porte le compte. Depuis : deux Reels sur trois sur le travail, un ordinaire, tous longs.
    Le même jour, à la demande de Stéphane : l'un des deux devient « travail et foi » (perso_sujets.SUJETS_FOI).
    Le rôle et la formule dépendent du jour et de l'horaire (pas du rang dans le plan) : la production est quotidienne
    depuis le 8/11 et ne fabrique souvent que le 7ᵉ jour.
    S'y ajoutent, au plus perso.refaire_par_jour, les Reels programmés qui ont reçu la voix habituelle faute de quota de
    la voix de conseil (gratuite, environ 10 prises par jour) : ils sont refaits avec celle-ci, plus de 12 h avant leur heure."""
    maintenant = maintenant or datetime.now(timezone.utc)
    p = cfg.get("perso") or {}
    tz = ZoneInfo(cfg["fuseau_horaire"])
    horaires = p.get("horaires", ["12:30", "18:30", "21:00"])
    etat = EtatPerso()
    publies = etat.sujets_publies()
    plan = []
    for quand in creneaux_semaine(cfg, maintenant, etat.creneaux_pris()):
        local = quand.astimezone(tz)
        jour, k = local.date().toordinal(), horaires.index(local.strftime("%H:%M"))
        role = (k - jour) % 3  # 0 et 1 = travail, 2 = ordinaire (bilan du 30/11) ; plus de format court
        # travail et foi (30/11) : une fois les sujets « travail » traités, un des deux Reels travail du jour passe aux
        # sujets de SUJETS_FOI, dans leur ordre ; quand ils sont tous traités, il redevient un Reel sous l'angle travail.
        # Deux par jour du 7 au 10/12 : la portée du compte est tombée de 344 à 86 comptes par jour, retour à un (11/12)
        foi = prochain_foi(publies) if role == 0 and prochain_travail(publies)[1] else None
        sujet, angle = foi or (prochain_travail(publies) if role < 2 else prochain(publies))
        publies.append(sujet[0])
        plan.append({"id": quand.strftime("%Y%m%d-%H%M"), "quand": quand.isoformat(), "sujet": sujet[0], "angle": angle,
                     "format": "long", "formule": FORMULES[(3 * jour + k) % len(FORMULES)][0]})
    if p.get("voix_gemini"):
        limite = maintenant + timedelta(hours=12)
        for x in [x for x in etat.d["planning"] if x.get("statut") == "programme" and x.get("timbre") == "habituelle"
                  and datetime.fromisoformat(x["quand"]) >= limite][:int(p.get("refaire_par_jour", 6))]:
            plan.append({k: x.get(k, "") for k in ("id", "quand", "sujet", "angle", "formule")}
                        | {"format": x.get("format", "long"), "refaire": True, "script": x.get("script")})
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Instagram perso : {len(plan)} Reel(s) à produire, du {plan[0]['quand'][:16] if plan else '-'} "
        f"au {plan[-1]['quand'][:16] if plan else '-'}")
    for x in plan:
        log(f"    {x['quand'][5:16].replace('T', ' ')}  {PAR_ID[x['sujet']][2]}  [{x['format']}, {x['formule']}]"
            + (f"  (angle : {x['angle']})" if x["angle"] else "") + ("  ↻ à refaire avec la voix de conseil" if x.get("refaire") else ""))
    return plan


def produire(cfg: dict, plan: list[dict], log, dossier: Path = RACINE / "sortie" / "perso") -> bool:
    """Fabrique les Reels du plan dans `dossier` : <id>.mp4, <id>.jpg (miniature), <id>.json (légende, sujet, horaire)."""
    from .voix import Voix

    dossier.mkdir(parents=True, exist_ok=True)
    ok = True
    for x in plan:
        sujet = PAR_ID[x["sujet"]]
        log(f"• {x['quand'][5:16].replace('T', ' ')} — {sujet[2]}" + (f" ({x['angle']})" if x["angle"] else ""))
        avant = Voix(log).consommes()
        nom = x["id"] + ("-r" if x.get("refaire") else "")  # un Reel refait ne remplace pas le fichier déjà en ligne
        try:
            script = x.get("script") or ecrire_script(cfg, sujet, log, x.get("angle", ""), x.get("format") == "court",
                                                      x.get("formule", ""))
            log(f"    📝 accroche « {script['scenes'][0]['ecran']} », {len(script['scenes'])} scènes"
                + (" (script d'origine)" if x.get("script") else ""))
            infos: dict = {}
            rendre(cfg, script, sujet, dossier / f"{nom}.mp4", log, couverture=dossier / f"{nom}.jpg", infos=infos)
            if x.get("refaire") and infos.get("timbre") != "conseil":
                for f in (dossier / f"{nom}.mp4", dossier / f"{nom}.jpg"):
                    f.unlink(missing_ok=True)
                log("    ➖ toujours sans la voix de conseil : le Reel déjà programmé reste, nouvel essai demain")
                continue
            (dossier / f"{nom}.json").write_text(json.dumps(
                {**x, "fichier": nom, "script": script, "timbre": infos.get("timbre"), "legende": legende_finale(script),
                 "voix": Voix(log).consommes() - avant}, ensure_ascii=False), encoding="utf-8")
            log("    ✅ prêt" + (" (voix habituelle : à refaire)" if infos.get("timbre") == "habituelle" else ""))
        except Exception as e:  # un Reel raté ne bloque pas les autres ; son horaire reste libre pour la prochaine production
            ok = ok and bool(x.get("refaire"))  # un Reel à refaire raté garde sa version programmée
            log(f"    ❌ {type(e).__name__} : {str(e)[:300]}")
    return ok


def heberger(cfg: dict, log, dossier: Path = RACINE / "sortie" / "perso", maintenant: datetime | None = None) -> int:
    """Met en ligne les Reels produits (GitHub Pages) et les inscrit au planning de publication."""
    from .hebergement import mettre_en_ligne
    from .voix import Voix

    maintenant = maintenant or datetime.now(timezone.utc)
    etat = EtatPerso()
    fiches = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(dossier.glob("*/*.json")) + sorted(dossier.glob("*.json"))
              if f.name != "plan.json"]
    prets = [(f, next(dossier.rglob(f"{f.get('fichier', f['id'])}.mp4"), None),
              next(dossier.rglob(f"{f.get('fichier', f['id'])}.jpg"), None)) for f in fiches]
    programmes = {x["quand"]: x for x in etat.d["planning"] if x.get("statut") == "programme"}
    prets = [(f, v, c) for f, v, c in prets if v and (f["quand"] in programmes if f.get("refaire")
                                                       else f["quand"] not in etat.creneaux_pris())]
    if not prets:
        log("Instagram perso : aucun Reel produit à mettre en ligne")
        return 0
    voix = Voix(log)
    voix._ajouter(sum(int(f.get("voix") or 0) for f, _, _ in prets))  # les rendus parallèles n'ont pas pu compter eux-mêmes
    fichiers = [v for _, v, _ in prets] + [c for _, _, c in prets if c]
    jour = maintenant.astimezone(ZoneInfo(cfg["fuseau_horaire"])).date()
    urls = mettre_en_ligne(fichiers, jour, nom_dossier=f"perso-{jour.isoformat()}", attente_max=900)
    for f, v, c in sorted(prets, key=lambda x: x[0]["quand"]):
        entree = {"id": f["id"], "quand": f["quand"], "sujet": f["sujet"], "angle": f.get("angle", ""),
                  "format": f.get("format", "long"), "formule": f.get("formule", ""),
                  "video_url": urls[v.name], "cover_url": urls.get(c.name) if c else None,
                  "legende": f["legende"], "statut": "programme", "timbre": f.get("timbre"), "script": f.get("script")}
        if f.get("refaire"):
            programmes[f["quand"]].update(entree, refait_le=maintenant.isoformat(timespec="seconds"))
        else:
            etat.d["planning"].append(entree)
    etat.d["planning"].sort(key=lambda x: x["quand"])
    etat.sauver()
    log(f"✅ Instagram perso : {len(prets)} Reel(s) programmé(s)")
    return len(prets)


def publier_dus(cfg: dict, log, maintenant: datetime | None = None) -> bool:
    """Publie les Reels du planning dont l'heure est venue (10 minutes d'avance tolérées pour le déclenchement)."""
    from .publieurs.instagram_perso import InstagramPerso

    p = cfg.get("perso") or {}
    if not p.get("publication"):
        log("Instagram perso : publication désactivée (config.yaml perso.publication)")
        return True
    maintenant = maintenant or datetime.now(timezone.utc)
    retard_max = timedelta(hours=float(p.get("retard_max_heures", 3)))
    etat = EtatPerso()
    dus = [x for x in etat.d["planning"] if x.get("statut") == "programme"
           and datetime.fromisoformat(x["quand"]) <= maintenant + timedelta(minutes=10)]
    a_venir = [x for x in etat.d["planning"] if x.get("statut") == "programme" and x not in dus]
    log(f"Instagram perso : {len(dus)} Reel(s) à publier maintenant, {len(a_venir)} programmé(s) ensuite")
    if not dus:
        return True
    pub = InstagramPerso(cfg, log)
    ok = True
    for x in dus:
        nom = PAR_ID[x["sujet"]][2] if x["sujet"] in PAR_ID else x["sujet"]
        if maintenant - datetime.fromisoformat(x["quand"]) > retard_max:
            x.update(statut="abandonne", erreur=f"horaire dépassé de plus de {p.get('retard_max_heures', 3)} h")
            log(f"    ➖ {nom} : horaire trop ancien, non publié")
            etat.sauver()
            continue
        try:
            res = pub.deja_publie(x["legende"])
            if res:
                log(f"    ⚠️ {nom} : déjà en ligne ({res.url}), pas de second envoi")
            else:
                res = pub.publier_reel(x["video_url"], x["legende"], couverture=x.get("cover_url"))
            x.update(statut="publie", url=res.url, media_id=res.id, publie_le=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            x.pop("script", None)  # gardé seulement pour refaire la voix avant publication
            etat.d["publications"].append({"jour": x["quand"][:10], "sujet": x["sujet"], "angle": x.get("angle", ""),
                                           "url": res.url, "media_id": res.id})
            log(f"    ✅ {nom} : {res.url}")
        except Exception as e:
            ok = False
            x["tentatives"] = x.get("tentatives", 0) + 1
            x["erreur"] = str(e)[:300]
            if x["tentatives"] >= int(cfg["tentatives_max"]):
                x["statut"] = "echec"
            log(f"    ❌ {nom} (essai {x['tentatives']}) : {e}")
        etat.sauver()
    try:
        pub.renouveler()
    except Exception as e:
        log(f"⚠️ Renouvellement du jeton Instagram : {e}")
    return ok


# --------------------------------------------------------------------------- essai (un Reel, rien de publié)

def traiter_perso(cfg: dict, log, *, simulation: bool = False, essai: bool = False, sujet_id: str | None = None,
                  court: bool = False, maintenant: datetime | None = None, sortie_essai: Path = RACINE / "sortie") -> bool:
    """Reel d'essai du prochain sujet (ou de `sujet_id`) dans sortie/, avec sa miniature et sa légende, sans publier.
    La publication passe par la production de la semaine (planifier, produire, heberger) et publier_dus."""
    maintenant = maintenant or datetime.now(timezone.utc)
    jour = maintenant.astimezone(ZoneInfo(cfg["fuseau_horaire"])).date()
    if not essai:
        log("Instagram perso : la publication se fait désormais par la production de la semaine (perso-semaine) et "
            "les passages perso-publier ; rien à faire ici")
        return True
    sujet, angle = (PAR_ID[sujet_id], "") if sujet_id else prochain(EtatPerso().sujets_publies())
    log(f"Instagram perso : sujet « {sujet[2]} » ({CATEGORIES[sujet[1]]})" + ("  [SIMULATION]" if simulation else ""))
    if simulation:
        return True
    try:
        script = ecrire_script(cfg, sujet, log, angle, court)
        log(f"    📝 accroche « {script['scenes'][0]['ecran']} », {len(script['scenes'])} scènes, "
            f"{sum(len(s['dit']) for s in script['scenes'])} caractères dits")
        sortie_essai.mkdir(parents=True, exist_ok=True)
        nom = f"reel-perso-{jour.isoformat()}"
        rendre(cfg, script, sujet, sortie_essai / f"{nom}.mp4", log, essai=True, couverture=sortie_essai / f"{nom}.jpg")
        (sortie_essai / "legende.txt").write_text(legende_finale(script), encoding="utf-8")
        (sortie_essai / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"✅ Reel d'essai fabriqué : {nom}.mp4 (+ miniature, légende, script), rien n'est publié")
        return True
    except Exception as ex:
        log(f"❌ Reel d'essai impossible : {ex}")
        return False


__all__ = ["traiter_perso", "planifier", "produire", "heberger", "publier_dus", "controler", "EtatPerso", "fiche",
           "creneaux_semaine"]

"""Gabarit V3 des Shorts (composition Remotion DecideShortV3), en production depuis le 27/10/2026 (config video.gabarit).

Mode information depuis le 02/11/2026 (demande de Stéphane) : un hook qui donne le fait, puis les faits, lus d'un seul
tenant comme un flash, en 65 secondes environ depuis le 21/11/2026 (30 avant). Plus de parties, d'étiquettes, d'exemple, de leçon, de conseil, de
personnages ni de question finale. Images : banque_photos pour ce que l'article nomme (ville, bâtiment, institution), logo
officiel sur Wikimedia Commons, crédit affiché, sinon le visuel du lot. Plus de Pixabay : à l'essai du 02/11, « permis
moto » a donné un moteur de bateau, et la règle est aucune image hors contexte.
Le script est écrit par Gemini (gratuit) et contrôlé par controler_v3. Refusé ou indisponible : script_secours lit les
phrases de l'article, sans IA.
"""
from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from .gabarit_v2 import _insecables
from .scenario import MOTION, _date_fr
from .script_video import ILLUSTRATIONS, SCHEMA as SCHEMA_V2, _demander_gemini, _nombres, nombres_permis
from .voix import Voix

SCRIPTS_V3 = MOTION.parent / "etat" / "scripts_v3"
_TXT_NUL = {"anyOf":[{"type": "string"}, {"type": "null"}]}
DESSINS = ("photo", "carte", "pourcent", "pile", "frais", "calendrier")  # le visuel du lot, ou un fait : lieu, chiffre, somme, date
_ILLUSTRATION = copy.deepcopy(SCHEMA_V2["properties"]["scenes"]["items"]["properties"]["illustration"])
_ILLUSTRATION["anyOf"][1]["properties"]["type"]["enum"] = list(DESSINS)
VOIX_MAX = 1280  # caractères ; la voix vive du 22/12/2026 lit environ 19 caractères par seconde, soit 65 s environ
# Un Short dure 30 s au moins (demande du 12/11/2026 : « une information a besoin de respirer »). Les lots du 11 et du
# 12/11 lisaient 270 à 486 caractères pour des vidéos de 18 à 29 s : le script vise donc 450 caractères au moins, et
# etirer() garde l'image un peu plus longtemps après chaque phrase si la voix reste courte.
VOIX_MIN = 1130
DUREE_MIN = 62.0  # secondes, générique compris : 65 s environ avec la voix
TENUE_MAX = 2.0   # secondes d'image ajoutées au plus après une phrase
GENERIQUE_MAX = 3.0  # secondes ajoutées au générique au plus, en lecture continue (lot test du 21/11/2026)
PHRASE_MAX = 130
INTERDIT = re.compile(r"\b(prenons un exemple|voici|voilà|ce que ça change|la leçon|il faut|en clair|autrement dit|"
                      r"(cela|ça) (signifie|veut dire)|attention|pourquoi|imagine|à retenir|concrètement)\b", re.I)
ADRESSE = re.compile(r"\b(tu|te|ton|ta|tes|toi|vous|vos|votre)\b", re.I)
# phrases de méthode, et phrases qui ne se comprennent pas seules (lecture sans IA)
HORS_FAIT = re.compile(r"cet article|n'a pas été vérifi|^(ils?|elles?|ce|cela|ces|cette|et|mais)\b", re.I)
# Script écrit par l'IA depuis le 22/12/2026 : ton d'éditorial (questions et « tu » permis), ces formules restent creuses
CREUX = re.compile(r"\b(prenons un exemple|(?:l'|cet )article|la leçon|à retenir|ce que ça change|n'oublie pas|sans plus attendre)\b", re.I)
VOUS = re.compile(r"\b(vous|vos|votre)\b", re.I)
QUESTIONS_MAX = 2
# Le parti pris porte sur les faits. Un mot qui accuse n'est permis que si l'article l'emploie déjà (avec sa source).
ACCUSATION = re.compile(r"\b(corrup\w*|corrom\w*|détourn\w*|vole(?:r|nt|urs?|uses?)|volé\w*|escroc\w*|arnaqu\w*|fraud\w*|truqu\w*|"
                        r"menson\w*|mentir|menti|ment|menteu\w*|complot\w*|complic\w*|magouill\w*|mafi\w*|dictat\w*|tyran\w*|"
                        r"crimin\w*|délibérément|volontairement|sciemment|exprès|incompéten\w*|traîtr\w*|bourreau\w*)\b", re.I)
# Burkina : règle de prudence de l'antenne, au-dessus du ton
SENSIBLE_BF = re.compile(r"\b(armée|militaires?|soldats?|sécurit\w*|terroris\w*|djihad\w*|junte|putsch\w*|coup d'État|VDP)\b", re.I)
MOTS_BANNIS = re.compile(r"\b(assur(?!anc)\w*|transform(?!ation|ateur)\w*|parcours)\b", re.I)

SCHEMA = {
    "type": "object",
    "properties": {
        "accroches": {"type": "array", "items": {"type": "string"}},
        "titre": {"type": "string"},
        "scenes": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": ["accroche", "media", "explication"]},
                "illustration": _ILLUSTRATION,
                "fond": {"anyOf": [{"type": "null"}, {
                    "type": "object",
                    "properties": {"source": {"type": "string", "enum": ["commons"]}, "recherche": {"type": "string"},
                                   "logo": {"type": "boolean"}, "secours": _TXT_NUL},
                    "required": ["source", "recherche", "logo", "secours"], "additionalProperties": False}]},
                "ecran": {"type": "string"},
                "dit": {"type": "string"},
            },
            "required": ["type", "illustration", "fond", "ecran", "dit"],
            "additionalProperties": False,
        }},
    },
    "required": ["accroches", "titre", "scenes"],
    "additionalProperties": False,
}

SYSTEME = f"""Tu écris le script d'une vidéo verticale (Short) de DECIDE média, dite par une seule voix, d'un seul tenant. Ce \
n'est pas une dépêche lue : c'est un éditorial qui ne dit pas son nom. DECIDE prend le parti de la logique, de la raison, \
des droits des gens et de la justice. Offensif, jamais vindicatif : on attaque un problème, une contradiction, un manque, \
jamais une personne. Les gens regardent en faisant défiler : la première phrase doit les arrêter.

1. LE HOOK. Écris trois accroches (champ « accroches ») : le chiffre le plus fort de l'article, l'information clé, le fait \
le plus inattendu. Chacune énonce un fait, en 12 mots au plus : « 7 ménages sur 10 n'ont pas de compteur. » Pas de \
question, pas de promesse de la suite. Le plus fort est ce qui touche le porte-monnaie ou la vie du spectateur. Garde la \
plus forte : elle devient la première scène (type « accroche »), écran = dit = l'accroche. L'accroche garde le périmètre du \
chiffre : de qui il parle, sur quelle période, selon qui.

2. LE SQUELETTE. Entre 10 et 12 scènes de plus, deux phrases courtes par scène le plus souvent, dans cet ordre :
- le fait : qui, quoi, combien, où, quand, selon quelle source ;
- le point saillant : le chiffre, le mot ou la promesse sur quoi tout repose, et ce qu'il veut dire pour les gens ;
- le rebond : ce qui coince, ce qui manque ou ce qui contredit, montré avec les faits de l'article mis face à face \
(« Le budget est voté. Le chantier, lui, n'a pas commencé. ») ;
- l'autre côté, si l'article le donne : ce que répond l'institution, dit honnêtement ;
- la position : une ou deux phrases qui tranchent sur la logique des faits (« Un droit qu'on ne peut pas exercer, ce n'est \
pas un droit. »). Quand la nouvelle est bonne, le parti pris le dit aussi, puis demande la suite : le délai, la preuve, qui en profite ;
- la fin : un détail concret de l'article, une date, un lieu, une démarche, un montant par personne.

3. LE RYTHME. Une conversation, vive et dense. Phrases courtes, de longueurs différentes. Chaque phrase rebondit sur la \
précédente (« Sauf que », « Et pourtant », « Résultat », « Regarde bien le chiffre »). Tu peux tutoyer, deux ou trois fois ; \
jamais « vous ». {QUESTIONS_MAX} questions au plus, courtes, qui relancent, et la phrase suivante y répond. Pas d'exclamations. \
N'annonce jamais que c'est un avis, une analyse ou un éditorial.

Le ton exact, sur un sujet imaginaire (n'en reprends ni les faits ni les phrases) :
« Le bus coûte 300 francs. Le salaire, lui, n'a pas bougé. / 300 francs, c'est rien ? Fais le compte. Deux trajets par jour, \
vingt-six jours. / La mairie parle d'un ajustement. Un ajustement, ça se discute. Celui-là est tombé un dimanche soir. / Elle \
répond que le carburant a augmenté. C'est vrai. / Sauf que le carburant a augmenté en mars, et le ticket en juin. / Un prix \
qui monte sans explication, ce n'est pas une décision. C'est un fait accompli. »
Vois comment ça avance : chaque phrase prend un mot de la précédente et le retourne ; un fait, puis ce qu'il veut dire ; \
une concession honnête, puis l'objection. Une suite de constats sans lien, ou une morale molle (« il faut des chiffres \
vérifiables »), est un échec. La position est une phrase qu'on retient, propre à ce sujet.

4. LA LIMITE. Le parti pris vient de la comparaison des faits, jamais d'un fait ajouté. N'accuse personne : aucune intention \
prêtée à quelqu'un, aucun mot comme « corruption », « mensonge », « fraude », « exprès », sauf si l'article l'attribue à une \
source officielle. Pas de moquerie, pas d'insulte, pas de camp politique, pas d'appel à voter ou à manifester. Aucune citation \
que l'article ne donne pas mot pour mot. Aucune conséquence présentée comme certaine si l'article ne le dit pas. Ne parle jamais de « l'article » ni du « texte lu » : \
un manque se dit du point de vue des gens et de celui qui a la réponse (« Le ministère ne dit pas combien. »), et seulement si \
l'article dit lui-même que l'information manque. Un mot \
technique s'explique en une phrase simple tirée de l'article.

5. LES IMAGES. Aucune image hors contexte : une image montre ce que l'article nomme, sinon le visuel de l'article.
- « accroche » : la première scène, avec un « fond », ou fond null si l'article ne nomme aucun lieu ni institution.
- « media » : une vraie photo vérifiée (champ « fond »), illustration null, seulement pour une chose que l'ARTICLE NOMME : une ville, un bâtiment, une université, une institution. « source » = « commons ». « recherche » = son nom exact (« Université de Yaoundé I », « Douala », « port de Douala »), jamais une région ou un secteur administratif. « logo » = true pour le logo officiel d'une institution ou d'une entreprise nommée (« recherche » = son sigle ou son nom). « secours » = null. Une même recherche une seule fois par vidéo. Jamais de personnes nommées, de chaînes de télévision ou de médias.
- « explication » : toutes les autres scènes, fond null, avec le dessin qui montre le fait (champ « illustration ») ; aucun dessin ne convient : « photo », le visuel de l'article. Le chiffre d'un dessin est celui de la phrase lue dans la même scène. « pourcent » seulement pour une évolution dont l'article donne l'avant et l'après, jamais pour une part d'un total.

Langue : français simple et correct, phrases courtes, mots de tous les jours, écrites pour être lues à voix haute. Un fait \
ancien au passé, avec sa date. Pas de ton publicitaire, pas de tiret long (—). N'emploie jamais « assurer », « transformer », \
« parcours ».

Exactitude (impératif) :
- N'ajoute aucun fait et ne durcis aucune phrase de l'article. Ce que l'article attribue à quelqu'un reste attribué \
(« selon Ecomatin »), une fois. Ce que l'article dit inconnu ou incertain n'est pas écrit comme un fait.
- Chaque chiffre écrit doit figurer dans l'article, recopié à l'identique (« 10,99 % », « 90 000 FCFA »).
- Ne nomme aucune personne qui n'est pas nommée dans l'article.

Format de chaque scène :
- « dit » : la voix, deux phrases courtes le plus souvent, 90 à {PHRASE_MAX} caractères par scène, 12 ou 13 scènes ; le total des « dit » fait entre {VOIX_MIN} et {VOIX_MAX} caractères (environ 65 secondes).
- « ecran » : le texte affiché en grand, 6 mots au plus (sauf l'accroche), avec le mot clé entre astérisques \
(« Le crédit *coûte* plus cher »). Les chiffres s'affichent en orange d'eux-mêmes.
- « illustration » (scènes « explication » seulement, sinon null) : remplis seulement les paramètres utiles, les autres à null.
« titre » : le titre affiché en haut pendant toute la vidéo, 45 caractères au plus.

Dessins disponibles :
""" + "\n".join(f"- {k} : {ILLUSTRATIONS[k]}" for k in DESSINS)


_LIEUX = json.loads((MOTION / "src" / "lieux.json").read_text(encoding="utf-8"))


def lieu_connu(nom: str) -> bool:
    """Même clé que Carte.tsx : sans accents, en minuscules, apostrophe droite."""
    import unicodedata
    cle = unicodedata.normalize("NFKD", nom.replace("’", "'")).encode("ascii", "ignore").decode().lower().strip()
    return cle in _LIEUX and cle != "_"


def _sans_etoiles(t: str) -> str:
    return (t or "").replace("*", "")


def _reparer(script: dict) -> dict:
    """Une carte sur des lieux absents du fond de carte (un quartier, par exemple) passe sur le visuel du lot : à l'essai
    du 02/11, ce seul défaut a fait refuser trois scripts de suite. Un dessin dont le chiffre n'est pas dans la phrase lue
    y passe aussi : à l'essai du 03/11, des barres en hausse sur une part de 44 % et une pile de 2,27 milliards sur
    « 492 dossiers » disaient autre chose que la voix."""
    for sc in script.get("scenes") or []:
        il = sc.get("illustration") or {}
        lu = _nombres(f"{_sans_etoiles(sc.get('ecran'))} {sc.get('dit', '')}")
        # essai du 22/12/2026 : deux scripts sur quatre refusés trois fois pour un dessin inconnu ou un écran trop long
        if sc.get("type") == "explication" and il.get("type") not in DESSINS:
            il = sc["illustration"] = {"type": "photo"}
        if sc.get("type") != "accroche" and len(_sans_etoiles(sc.get("ecran")).split()) > 8:
            sc["ecran"] = ecran_secours(sc.get("dit", ""))
        if il.get("type") == "carte" and not all(lieu_connu(n) for n in str(il.get("texte") or "").split("|")):
            sc["illustration"] = {"type": "photo"}
        elif il.get("type") == "pourcent" and not (il.get("sens") and il.get("avant") and il.get("apres")
                                                   and _nombres(f"{il['avant']} {il['apres']}") <= lu):
            sc["illustration"] = {"type": "photo"}
        elif il.get("type") == "pourcent" and (antenne_benin() or antenne_afrique()):
            # graphique à l'échelle (essai HyperFrames du 30/11/2026, retenu par Stéphane le 01/12) : barres partant de
            # zéro, chiffre qui défile ; une étiquette de barre (« 2026 ») n'est gardée que si la phrase lue la dit
            sc["illustration"] = {**il, "echelle": True,
                                  **{k: (il.get(k) if il.get(k) and len(str(il[k])) <= 14 and _nombres(str(il[k])) <= lu else None)
                                     for k in ("a", "b")}}
        elif il.get("type") in ("pile", "frais") and not (il.get("montant") and _nombres(str(il["montant"])) & lu):
            sc["illustration"] = {"type": "photo"}
        elif il.get("type") == "frais" and not FRAIS.search(HORS_TAXES.sub(" ", f"{_sans_etoiles(sc.get('ecran'))} {sc.get('dit', '')}")):
            # lot test du 21/11 : « FRAIS » sur le prix d'un sac d'oignons et sur un marché de 630 millions ; une somme
            # qui n'est pas un coût en plus passe sur la pile de billets, même montant
            sc["illustration"] = {**il, "type": "pile"}
    return script


# ce qui fait d'une somme un coût pour quelqu'un : seul cas où le ticket « FRAIS » a sa place
# des noms seulement : « les bons engrais coûtent 45 000 FCFA » est un prix, pas des frais (rendu du 01/12)
FRAIS = re.compile(r"\b(frais|tax(?:e|es)|co[uû]ts?|surco[uû]ts?|tarifs?|droits?|amendes?|p[ée]nalit[ée]s?|redevances?|"
                   r"p[ée]ages?|pr[ée]l[èe]vements?|cotisations?|imp[ôo]ts?|factures?)\b", re.I)
# « 630 millions d'euros hors taxes » dit comment le montant est compté, pas qu'il s'agit d'une taxe
HORS_TAXES = re.compile(r"\b(hors|toutes) taxes\b|\b(HT|TTC)\b", re.I)

# texte à l'écran du script de secours : le chiffre de la phrase avec son unité (lot test du 21/11 : le Short 02, sans
# IA, n'avait que les sous-titres sur la même photo pendant 8 scènes)
_CHIFFRE_ECRAN = re.compile(r"\d[\d\s  ]*(?:[.,]\d+)?(?:[\s  ]?(?:%|pour ?cent|F ?CFA|francs CFA|MW|km|"
                            r"tonnes?|hectares?|(?:milliards?|millions?)(?: de F ?CFA)?|mois|ans|jours|emplois|places))?")


def ecran_secours(phrase: str) -> str:
    m = _CHIFFRE_ECRAN.search(phrase or "")
    return f"*{m.group(0).strip()}*" if m and len(m.group(0).strip()) <= 28 else ""


def question_du_public(article: dict) -> str | None:
    """La question à laquelle répond l'article (protocole 2.2), sinon None."""
    if article.get("editorial_type") != "reponse":
        return None
    return str((article.get("reponse") or {}).get("question") or "").strip() or None


def consignes_reponse(article: dict) -> str:
    """Une réponse ouvre sur la question du public, telle quelle, puis donne la réponse tout de suite (12/11/2026)."""
    q = question_du_public(article)
    if not q:
        return ""
    appui = (article.get("reponse") or {}).get("reponse") or ""
    return (f"\n\nCETTE VIDÉO RÉPOND À UNE QUESTION DU PUBLIC : « {q} ». Ici seulement, la première scène (type « accroche ») "
            f"est cette question, mot pour mot : « ecran » = « dit » = la question, avec son point d'interrogation. Les "
            f"accroches du champ « accroches » sont trois fois cette question. La deuxième scène donne la réponse tout de "
            f"suite, en reprenant cette phrase de l'article : « {appui} ». Puis les faits qui l'appuient. Les autres règles "
            f"restent : aucune autre question, pas de « vous » hors de la question.")


def prudence_antenne() -> str:
    """Burkina : le ton reste vif, mais la règle de prudence de l'antenne passe avant (ni armée, ni sécurité, ni accusations)."""
    if os.environ.get("DECIDE_ANTENNE") != "burkina":
        return ""
    return ("\n\nAntenne Burkina, règle au-dessus du ton : le parti pris porte sur le quotidien des gens (prix, délais, accès, "
            "services, argent public tel que l'article le chiffre). Aucune critique des dirigeants, de l'armée ou de la "
            "sécurité, aucun mot sur ces sujets si l'article n'en parle pas. Demande la suite et la preuve, sans juger les personnes.")


def controler_v3(script: dict, article: dict) -> list[str]:
    scenes = script.get("scenes") or []
    question = question_du_public(article)
    source = " ".join(str(article.get(k) or "") for k in ("title", "body", "post_text")) + " " + (question or "")
    problemes = []
    if question and scenes and _sans_etoiles(scenes[0].get("dit")).strip() != question:
        problemes.append(f"la première scène doit être la question du public, mot pour mot : « {question} »")
    if not 9 <= len(scenes) <= 14:
        problemes.append(f"{len(scenes)} scènes (9 à 14 attendues : l'accroche, puis le squelette)")
    if not scenes or scenes[0].get("type") != "accroche":
        problemes.append("la première scène doit être le hook (type « accroche »)")
    elif not question and len(_sans_etoiles(scenes[0].get("ecran")).split()) > 13:
        problemes.append("hook trop long (12 mots au plus)")
    if len(script.get("accroches") or []) < 3:
        problemes.append("il faut trois accroches de formes différentes")
    voix = sum(len(sc.get("dit", "")) for sc in scenes)
    if voix > VOIX_MAX + 50:  # tolérance : 50 caractères de plus ne valent pas un refus
        problemes.append(f"voix trop longue ({voix} caractères, {VOIX_MAX} au plus)")
    # trop court : refusé seulement si l'article a de quoi dire plus ; sinon etirer() tient la durée
    if voix < VOIX_MIN - 50 and len(article.get("body") or "") >= 900:  # la démonstration s'ajoute aux faits (22/12/2026)
        problemes.append(f"voix trop courte ({voix} caractères, {VOIX_MIN} au moins) : ajoute un fait de l'article "
                         "(date, lieu, démarche, montant par personne) ou développe le rebond et la position")
    textes = [script.get("titre", "")]
    for k, sc in enumerate(scenes):
        if question and k == 0:  # la question du public : seule phrase permise avec « ? » ou « vous »
            continue
        ecran, dit = _sans_etoiles(sc.get("ecran")), sc.get("dit", "")
        il = (sc.get("illustration") or {}) if sc.get("type") == "explication" else {}
        textes += [ecran, dit] + [str(v) for c, v in il.items() if c != "type" and v]
        if len(dit) > PHRASE_MAX + 20:
            problemes.append(f"scène {k + 1} : voix trop longue ({len(dit)} caractères)")
        if sc.get("type") != "accroche" and len(ecran.split()) > 8:
            problemes.append(f"scène {k + 1} : texte écran trop long (6 mots)")
        if sc.get("type") == "media" and not (sc.get("fond") or {}).get("recherche"):
            problemes.append(f"scène {k + 1} : scène « media » sans fond")
        if sc.get("type") == "explication" and il.get("type") not in DESSINS:
            problemes.append(f"scène {k + 1} : dessin à choisir parmi {', '.join(DESSINS)}")
        if il.get("type") == "carte":
            inconnus = [n.strip() for n in str(il.get("texte") or "").split("|") if n.strip() and not lieu_connu(n)]
            if inconnus or not str(il.get("texte") or "").strip():
                problemes.append(f"scène {k + 1} : carte avec des lieux inconnus ({', '.join(inconnus) or 'aucun lieu'}) : "
                                 "prends une photo")
    tout = " | ".join(textes)  # « 500 » à l'écran puis « 500 francs » dits ne font pas 500500 (essai du 22/12/2026)
    if "?" in _sans_etoiles(scenes[0].get("dit") if scenes and not question else ""):
        problemes.append("le hook n'est pas une question : énonce le fait")
    nb = sum(str(sc.get("dit") or "").count("?") for sc in scenes[1:])
    if nb > (0 if question else QUESTIONS_MAX):
        problemes.append(f"{nb} questions ({0 if question else QUESTIONS_MAX} au plus)")
    if os.environ.get("DECIDE_ANTENNE") == "burkina":
        ajout = next((m.group(0) for m in SENSIBLE_BF.finditer(tout) if m.group(0).lower() not in source.lower()), None)
        if ajout:
            problemes.append(f"sujet sensible absent de l'article : « {ajout} »")
    for m in ACCUSATION.finditer(tout):
        if not re.search(rf"\b{re.escape(m.group(0))}\b", source, re.I):
            problemes.append(f"accusation absente de l'article : « {m.group(0)} » ; critique le fait, pas l'intention")
            break
    for motif, message in ((CREUX, "formule creuse"), (VOUS, "vouvoiement : tutoie"), (MOTS_BANNIS, "mot interdit")):
        trouve = motif.search(tout)
        if trouve:
            problemes.append(f"{message} : « {trouve.group(0)} »")
    inventes = sorted(_nombres(tout) - nombres_permis(source))
    if inventes:
        problemes.append("chiffres absents de l'article : " + ", ".join(inventes))
    return problemes


def voix_fournie(article: dict) -> list[str]:
    """Champ `voix_short` du manifeste (22/12/2026) : les phrases du Short, écrites par la production avec les sources sous
    les yeux. Gemini, qui n'a que l'article, donnait un ton plat et des chutes bancales."""
    return [str(p).strip() for p in article.get("voix_short") or [] if str(p).strip()]


def script_fourni(article: dict, cfg: dict, journal=print) -> dict | None:
    """Script dit mot pour mot, images choisies par Gemini (visuel et photos du thème s'il ne répond pas). None si une
    phrase ne passe pas les contrôles : le script est alors écrit comme avant."""
    phrases = voix_fournie(article)
    if not phrases:
        return None
    base = {"accroches": [phrases[0]] * 3, "titre": article.get("title", ""), "scenes": [
        {"type": "explication" if k else "accroche", "illustration": {"type": "photo"} if k else None, "fond": None,
         "ecran": ecran_secours(p) if k else p, "dit": p} for k, p in enumerate(phrases)]}
    problemes = [x for x in controler_v3(base, article) if not x.startswith("voix trop courte")]
    if problemes:
        journal("    ↺ voix_short écartée : " + " ; ".join(problemes)[:300])
        return None
    consigne = ("la voix est déjà écrite. Rends exactement une scène par phrase, dans cet ordre, « dit » recopié mot pour mot ; "
                "tu choisis seulement « type », « illustration », « fond » et « ecran » :\n" + "\n".join(phrases))
    try:
        images = _reparer(_demander_gemini(article, cfg, [consigne]))
        if len(images.get("scenes") or []) != len(phrases):
            raise ValueError(f"{len(images.get('scenes') or [])} scènes pour {len(phrases)} phrases")
        images = _reparer({**base, "scenes": [{**sc, "dit": p, "type": "accroche" if not k else
                                              ("explication" if sc.get("type") == "accroche" else sc.get("type")),
                                              **({} if k else {"ecran": p, "illustration": None})}
                                             for k, (sc, p) in enumerate(zip(images["scenes"], phrases))]})
        reste = [x for x in controler_v3(images, article) if not x.startswith("voix trop courte")]
        if reste:
            raise ValueError(" ; ".join(reste))
        return images
    except Exception as e:  # la voix compte plus que le choix des images
        journal(f"    ↪ images par défaut pour voix_short ({str(e)[:160]})")
        return base


def script_secours(article: dict) -> dict | None:
    """Sans IA : les phrases de l'article, mot pour mot, sur le visuel du lot. None si aucune ne peut être lue."""
    phrases = [p.strip() for p in re.split(r"(?<=[.!])\s+", article.get("body") or "")]
    gardees: list[str] = []
    for p in phrases:
        lisible = 20 <= len(p) <= PHRASE_MAX + 20 and "?" not in p and not (INTERDIT.search(p) or ADRESSE.search(p) or HORS_FAIT.search(p))
        if lisible and len(gardees) < 12 and sum(map(len, gardees)) + len(p) <= VOIX_MAX:
            gardees.append(p)
    if not gardees:
        return None
    hook = (article.get("etiquette_chiffre") or {}).get("texte") or article.get("title", "")
    question = question_du_public(article)
    if question:  # une réponse : la question, puis les phrases de l'article
        scenes = [{"type": "accroche", "fond": None, "ecran": question, "dit": question}]
        scenes += [{"type": "explication", "illustration": {"type": "photo"}, "fond": None, "ecran": ecran_secours(p), "dit": p}
                   for p in gardees[:4]]
        return {"titre": article.get("title", ""), "scenes": scenes}
    if antenne_afrique():
        # Afrique (23/11/2026, « l'accroche n'est pas terrible ») : la voix ouvre sur la phrase qui porte le chiffre du
        # visuel (accroche_appui, copiée mot pour mot du body par la production), pas sur la première phrase de contexte
        appui = str(article.get("accroche_appui") or "").strip()
        if 20 <= len(appui) <= 180 and appui in (article.get("body") or "") and "?" not in appui:
            gardees = [appui] + [g for g in gardees if g != appui]
            while len(gardees) > 1 and sum(map(len, gardees)) > VOIX_MAX:
                gardees.pop()
    scenes = [{"type": "accroche", "fond": None, "ecran": hook, "dit": gardees[0]}]
    scenes += [{"type": "explication", "illustration": graphique_secours(p) or {"type": "photo"}, "fond": None,
                "ecran": ecran_secours(p), "dit": p} for p in gardees[1:]]
    return {"titre": article.get("title", ""), "scenes": scenes}


# Graphique du script de secours (Afrique et Bénin, 01/12/2026, essai HyperFrames du Short BRVM retenu par Stéphane) :
# sans IA, toutes les scènes passaient sur le même visuel (BRVM du 30/11 : une photo figée 45 s). Une phrase qui dit
# « de 4 195 à 3 690 FCFA » ou « de 518,96 à 453,57 points » reçoit le graphique à barres à l'échelle, avec ses deux
# chiffres recopiés tels quels : aucun chiffre calculé, aucun chiffre absent de la phrase lue.
_ESPACES = "[ \u00a0\u202f]"  # espace, insécable, fine insécable
_NOMBRE = rf"\d{{1,3}}(?:{_ESPACES}\d{{3}})+(?:,\d+)?|\d+(?:,\d+)?"
_UNITE = r"%|(?:millions?|milliards?)(?: (?:de |d')?[\w$€]+)?|[A-Za-zÀ-ÿ$€]+"
_DE_A = re.compile(rf"\bde ({_NOMBRE}){_ESPACES}?(?:({_UNITE}))? à ({_NOMBRE}){_ESPACES}?({_UNITE})?", re.I)
# une date ou une durée (« de 10 h à 18 h », « de 3 à 5 ans ») n'est pas une valeur à dessiner ; un petit mot après le
# chiffre (« de 4 195 à 3 690 en novembre ») n'est simplement pas une unité
_TEMPS = re.compile(r"^(janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre|"
                    r"heures?|h|minutes?|min|ans?|années?|jours?|mois|semaines?|séances?)$", re.I)
_PAS_UNE_UNITE = re.compile(r"^(et|en|le|la|les|du|des|au|aux|sur|pour|dans|par|selon|soit|contre|avec)$", re.I)


def graphique_secours(phrase: str) -> dict | None:
    if not (antenne_afrique() or antenne_benin()):
        return None
    m = _DE_A.search(phrase or "")
    if not m:
        return None
    avant, u1, apres, u2 = m.group(1), m.group(2), m.group(3), m.group(4)
    if any(u and _TEMPS.match(u) for u in (u1, u2)):
        return None
    u1 = None if u1 and _PAS_UNE_UNITE.match(u1) else u1
    u2 = None if u2 and _PAS_UNE_UNITE.match(u2) else u2
    if u1 and u2 and u1.lower() != u2.lower():
        return None
    v1, v2 = (float(re.sub(_ESPACES, "", x).replace(",", ".")) for x in (avant, apres))
    if v1 <= 0 or v2 <= 0 or v1 == v2 or (not (u1 or u2) and all(1900 <= v <= 2100 and v == int(v) for v in (v1, v2))):
        return None  # « de 2025 à 2026 » : des années, pas des valeurs
    return {"type": "pourcent", "sens": "baisse" if v2 < v1 else "hausse", "avant": avant, "apres": apres,
            "texte": (u2 or u1 or "").strip(), "echelle": True}


# Série « Le point pays » (antenne Afrique, décision de Stéphane du 23/11/2026, test de 2 semaines) : 3 à 5 brèves sur un
# même pays, qui s'enchaînent avec un décompte à l'écran, 2 minutes au plus. Le script se construit sans IA, à partir des
# phrases que la production a écrites et contre-lues (champ `serie` du manifeste) : aucun chiffre ne peut s'y glisser.
SERIE_TYPE = "serie_pays"
BANQUES = ("banque_photos_af", "banque_photos", "banque_photos_bf", "banque_photos_bj")


def est_serie(article: dict) -> bool:
    return article.get("editorial_type") == SERIE_TYPE and bool((article.get("serie") or {}).get("breves"))


def script_serie(article: dict) -> dict | None:
    """Accroche de la série, puis pour chaque brève une carte « n/total » avec son titre et sa première phrase, et ses
    autres phrases sur sa photo, le compteur affiché. None si le champ serie est inutilisable."""
    se = article.get("serie") or {}
    breves = [b for b in se.get("breves") or [] if b.get("titre") and b.get("phrases")]
    if not 3 <= len(breves) <= 5:
        return None
    pays = article.get("country") or ""
    accroche = str(se.get("accroche") or article.get("title") or "")
    # « Le point Nigeria » contient déjà le pays : la voix ne le répète pas
    tete = accroche if not pays or pays.lower() in accroche.lower() else f"{accroche} {pays}"
    scenes = [{"type": "accroche", "fond": None, "ecran": accroche,
               "dit": f"{tete.rstrip(' .:')} : les {len(breves)} infos du jour.", "photo_page": breves[0].get("photo_page")}]
    for n, b in enumerate(breves, 1):
        c = {"n": n, "total": len(breves)}
        phrases = [str(x).strip() for x in b["phrases"] if str(x).strip()]
        scenes.append({"type": "breve", "ecran": b["titre"], "dit": phrases[0], "compteur": c, "photo_page": b.get("photo_page")})
        scenes += [{"type": "explication", "illustration": {"type": "photo"}, "fond": None, "ecran": "", "dit": x,
                    "compteur": c, "photo_page": b.get("photo_page")} for x in phrases[1:]]
    return {"titre": article.get("title", ""), "scenes": scenes}


def photo_de_banque(page: str | None, dossier: Path, nom: str) -> dict | None:
    """La photo d'une banque du dépôt (Afrique, Cameroun, Burkina) dont la page Commons est `page`, copiée pour le rendu."""
    from .lots import cle_photo
    if not page:
        return None
    for banque in BANQUES:
        racine = MOTION.parent / banque
        try:
            index = json.loads((racine / "index.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        e = next((e for e in index if cle_photo(e.get("page")) == cle_photo(page)), None)
        if e:
            cible = dossier / f"{nom}{Path(e['fichier']).suffix}"
            shutil.copy(racine / e["fichier"], cible)
            return {"src": f"_v3/{cible.name}", "video": False, "credit": e["credit"]}
    return None


def script_v3(article: dict, cfg: dict, journal=print, cache: Path | None = None) -> dict | None:
    fichier = cache / f"{article.get('id', 'article')}.json" if cache else None
    if fichier and fichier.exists():
        garde = json.loads(fichier.read_text(encoding="utf-8"))
        if "question" not in garde:  # un script de l'ancien modèle se réécrit
            return _reparer(garde)  # les règles de dessin ajoutées depuis valent aussi pour un script gardé
    import agent.script_video as sv
    gemini = bool(os.environ.get("GEMINI_API_KEY")) and not sv._IA_HORS_SERVICE  # saturé plus tôt : pas d'attente
    if not gemini and not voix_fournie(article):
        return None
    systeme, schema = sv.SYSTEME, sv.SCHEMA
    # même appel Gemini (modèles de secours, pauses), autres consignes ; la date du jour pour ne pas écrire au présent un fait ancien
    sv.SYSTEME = SYSTEME + f"\n\nDate du jour : {date.today().isoformat()}. Un fait daté de plus de 7 jours s'écrit au passé, hook compris." + consignes_reponse(article) + prudence_antenne() + (
        "\n\nAntenne Afrique (tout le continent) : l'accroche nomme le pays de l'article dès ses premiers mots "
        "(« L'Égypte… », « Au Nigeria… »), avec le chiffre ou le fait qui touche le plus le public. Une carte du pays et "
        "son drapeau sont ajoutés automatiquement après l'accroche : n'en mets pas toi-même." if antenne_afrique() else "") + (
        "\n\nDessin « pourcent » : c'est un graphique à barres à l'échelle. Donne aussi « a » et « b », les étiquettes "
        "courtes des deux barres prises dans la phrase lue (deux années, « 2026 » et « 2027 », ou « avant » et « après »), "
        "et dans « texte » l'unité des deux chiffres (« milliards FCFA », « % »). « avant » et « apres » sont les deux "
        "chiffres seuls, dans la même unité, recopiés de la phrase." if antenne_benin() or antenne_afrique() else "")
    sv.SCHEMA = SCHEMA
    remarques: list[str] = []
    court = None  # meilleur script dont le seul défaut est une voix un peu courte
    try:
        ecrit = fourni = script_fourni(article, cfg, journal)
        if fourni:
            journal("    ✍️ voix du Short écrite par la production")
        elif not gemini:
            return None
        for essai in range(0 if fourni else 3):
            ecrit = _reparer(_demander_gemini(article, cfg, remarques))
            remarques = controler_v3(ecrit, article)
            if remarques and all(r.startswith("voix trop courte") for r in remarques):
                voix = sum(len(sc.get("dit", "")) for sc in ecrit.get("scenes") or [])
                if court is None or voix > court[0]:
                    court = (voix, ecrit)
            if not remarques:
                break
            journal(f"    ↺ script V3 refusé ({essai + 1}/3) : " + " ; ".join(remarques)[:300])
        if not fourni and remarques:
            # lot test du 21/11/2026 : 830 à 875 caractères refusés trois fois, puis le script de secours en lisait 450.
            # Un script juste mais un peu court vaut mieux que le secours.
            if not court:
                return None
            journal(f"    ↪ script V3 gardé malgré une voix courte ({court[0]} caractères)")
            ecrit = court[1]
        if fichier:
            fichier.parent.mkdir(parents=True, exist_ok=True)
            fichier.write_text(json.dumps(ecrit, ensure_ascii=False, indent=2), encoding="utf-8")
        return ecrit
    finally:
        sv.SYSTEME, sv.SCHEMA = systeme, schema


def duree_scene(sc: dict) -> float:
    """Même calcul que longueur() dans GabaritV3.tsx (3 + 5 images autour de la voix)."""
    v = sc.get("voix")
    base = (v["duree"] + (0 if v.get("colle") else 8 / 30)) if v else float(sc.get("duree") or 3)
    return base + float(sc.get("tenue") or 0)


def etirer(scenes: list[dict], minimum: float = DUREE_MIN) -> float:
    """Porte le Short à `minimum` secondes : l'image reste un peu après chaque phrase (TENUE_MAX au plus), le reste va
    au générique. Rien ne change si la vidéo est déjà assez longue. Rend la durée finale. Voix d'une seule prise
    (« colle ») : aucun blanc entre les phrases, le générique prend GENERIQUE_MAX secondes de plus au plus et la vidéo
    garde sa durée naturelle (lot test du 21/11/2026 : jusqu'à 30 s de générique figé quand la voix durait 31 s)."""
    manque = minimum - sum(map(duree_scene, scenes))
    faits = [sc for sc in scenes if sc.get("type") != "outro"]
    continu = any((sc.get("voix") or {}).get("colle") for sc in scenes)
    if continu:
        manque = min(manque, GENERIQUE_MAX)
    if manque > 0 and faits and not continu:
        tenue = round(min(TENUE_MAX, manque / len(faits)), 2)
        for sc in faits:
            sc["tenue"] = tenue
        manque -= tenue * len(faits)
    if manque > 0 and scenes:
        scenes[-1]["tenue"] = round(float(scenes[-1].get("tenue") or 0) + manque + 0.05, 2)
    return sum(map(duree_scene, scenes))


def _fond(fond: dict, dossier: Path, nom: str, pris: set[str], journal) -> dict | None:
    from . import medias_commons
    if fond.get("logo"):
        trouve = medias_commons.chercher(fond["recherche"], dossier, nom, pris, logo=True)
        credit = "Logo : " + trouve[1] if trouve else None
    else:
        trouve = medias_commons.dans_banque(fond["recherche"], dossier, nom, pris)
        credit = trouve[1] if trouve else None
    if trouve:
        journal(f"      🖼 « {fond['recherche']} » : {credit}")
        return {"src": f"_v3/{trouve[0].name}", "video": False, "credit": credit, "logo": bool(fond.get("logo"))}
    journal(f"      · « {fond['recherche']} » : rien de vérifié, visuel du lot")
    return None


# Thèmes de la banque où une photo illustre le sujet sans montrer un lieu ou un bâtiment précis : un pylône pour
# l'électricité, un étal pour les prix. Hors liste (institutions, ville_habitat, port_aeroport, education, sante) : la
# photo d'un bâtiment ou d'une ville nommés ferait croire qu'il s'agit de celui de l'article.
THEMES_GENERIQUES = {"electricite", "solaire", "carburant", "marche", "transport", "agriculture", "elevage", "eau",
                     "travail", "bois_foret", "peche"}
PHOTOS_PAR_SHORT = 4
COUVERTURE_MS = 500
# Antenne Afrique (demande de Stéphane du 23/11/2026 : « monotone, on ne voit même pas le drapeau ou la carte du pays ») :
# le drapeau du pays dans l'en-tête, une scène carte + drapeau juste après l'accroche, d'autres photos du pays de la
# banque, et le portrait officiel d'une personne citée (banque vérifiée portraits_af). Rien ne change pour les autres.
DRAPEAUX = MOTION / "public" / "drapeaux"
PORTRAITS = MOTION.parent / "portraits_af"
THEMES_PAYS_EXCLUS = {"pouvoirs", "institutions_continentales", "finance"}  # un bâtiment nommé ferait croire à celui de l'article
# un portrait jamais pour un fait négatif (antenne-afrique.md) : l'article entier est écarté s'il en parle
NEGATIF = re.compile(r"accus|condamn|arrêt[ée]|arrestation|inculp|enquête|corruption|scandale|limog|destitu|sanction|fraude|"
                     r"détourn|procès|poursuit|mis en cause|coup d'[ÉE]tat|putsch|massacre|exaction|violences|démission", re.I)


def antenne_afrique() -> bool:
    return os.environ.get("DECIDE_ANTENNE") == "afrique"


def antenne_benin() -> bool:
    return os.environ.get("DECIDE_ANTENNE") == "benin"


def _cle_pays(t: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower().replace("’", "'").strip()


def drapeau_de(pays: str | None) -> str | None:
    """Chemin (sous motion/public) du drapeau du pays, ou de l'Union africaine pour « Afrique » ; None si inconnu."""
    try:
        index = json.loads((DRAPEAUX / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    e = index.get(_cle_pays(pays or ""))
    return f"drapeaux/{e['fichier']}" if e else None


def portraits_cites(article: dict) -> list[dict]:
    """Les personnes de la banque de portraits nommées dans l'article (nom ou variante exacte), dans l'ordre du texte.
    Liste vide si l'article parle d'un fait négatif : jamais un portrait pour ça."""
    texte = " ".join([article.get("title") or "", article.get("body") or ""])
    if NEGATIF.search(texte):
        return []
    try:
        index = json.loads((PORTRAITS / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    trouves = []
    for e in index:
        pos = [texte.find(n) for n in [e["nom"], *e.get("variantes", [])] if n and texte.find(n) >= 0]
        if pos:
            trouves.append((min(pos), e))
    return [e for _, e in sorted(trouves, key=lambda x: x[0])]  # instant de la couverture : texte du hook complet, secousse finie (Buffer → TikTok : thumbnailOffset)


def fond_trop_vague(fond: dict) -> bool:
    """Une recherche d'image réduite au nom du pays rend n'importe quoi : un panneau de réserve forestière ouvrait un sujet
    sur la SFI (essai du 25/12/2026). La scène prend alors une photo du sujet, dans la banque vérifiée."""
    if antenne_afrique():
        return False
    return (fond.get("recherche") or "").strip().lower() in {"cameroun", "cameroon", "burkina faso", "burkina"}


VILLES_VUES = ("Yaoundé", "Douala")


def complement_cameroun(sienne: dict, choisies: list[dict], index: list[dict], pris: set[str], recentes: dict) -> list[dict]:
    """Cameroun (25/12/2026, « comme le Burkina ») : ses Shorts tournaient sur une seule photo, ceux du Burkina sur quatre.
    Thème générique : les photos du thème déjà vues cette semaine, la plus ancienne d'abord. Bâtiment ou lieu nommé
    (institution, banque, hôpital…) : jamais un autre bâtiment à sa place, mais des vues générales de la même ville."""
    from .lots import cle_photo
    if sienne["theme"] in THEMES_GENERIQUES:
        def convient(e):
            return e["theme"] == sienne["theme"] and "panneau de" not in e["montre"]
    else:
        ville = next((v for v in VILLES_VUES if v in sienne["credit"].split("·")[0]), None)
        if not ville:
            return []

        def convient(e):
            return (e["theme"] == "ville_habitat" and ville in e["credit"].split("·")[0]
                    and not any(x in e["montre"] for x in ("stade", "palais des sports", "drain")))
    libres = [e for e in index if not any(e is c for c in choisies) and convient(e) and e["fichier"] not in pris
              and e["personnes"] in ("aucune", "loin") and not e["marque"]]
    libres.sort(key=lambda e: recentes.get(cle_photo(e.get("page")), ""))
    return libres[:max(0, PHOTOS_PAR_SHORT - len(choisies))]


def photos_du_sujet(article: dict, dossier: Path, pris: set[str], recentes: dict | None = None) -> list[dict]:
    """La photo vérifiée de l'article (banque_photos), puis jusqu'à 3 autres du même thème générique, sans visage
    reconnaissable ni marque, et pas déjà sorties ces 7 derniers jours. Liste vide si la photo de l'article n'est pas
    dans la banque : pas d'image devinée."""
    from .lots import cle_photo
    from .medias_commons import BANQUE
    page = cle_photo((article.get("image_provenance") or {}).get("page"))
    if not page:
        return []
    index = json.loads((BANQUE / "index.json").read_text(encoding="utf-8"))
    sienne = next((e for e in index if cle_photo(e.get("page")) == page), None)
    if not sienne and not antenne_afrique():
        return []
    if recentes is None:
        # Bénin (27/11/2026) : son propre registre ; le Cameroun et le Burkina lisent photos_utilisees.json, comme avant
        suffixe = {"afrique": "_af", "benin": "_bj"}.get(os.environ.get("DECIDE_ANTENNE", ""), "")
        f = MOTION.parent / "etat" / f"photos_utilisees{suffixe}.json"
        recentes = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    jour = str(article.get("_lot") or date.today().isoformat())

    def recente(e):
        vu = recentes.get(cle_photo(e.get("page")))
        try:
            return vu is not None and 0 <= (date.fromisoformat(jour) - date.fromisoformat(vu)).days <= 7
        except ValueError:
            return False

    choisies = [sienne] if sienne else []
    if antenne_afrique():  # tout le continent : d'autres photos du même pays, sans bâtiment officiel nommé
        # photo de l'article hors banque (24/11/2026, couverture TikTok sur la capture de l'article) : les photos du
        # pays seules ; pays sans photo : des vues générales du continent (pays « Afrique » de la banque)
        pays = article.get("country") or (sienne or {}).get("pays")

        def du_pays(p):
            return [e for e in index if e is not sienne and e.get("pays") == p and e["fichier"] not in pris
                    and e["theme"] not in THEMES_PAYS_EXCLUS and e["personnes"] in ("aucune", "loin")
                    and not e.get("marque") and not recente(e)]
        autres = du_pays(pays) or ([] if sienne else du_pays("Afrique"))
        choisies += autres[:PHOTOS_PAR_SHORT - len(choisies)]
    elif sienne["theme"] in THEMES_GENERIQUES:
        choisies += [e for e in index if e is not sienne and e["theme"] == sienne["theme"] and e["fichier"] not in pris
                     and e["personnes"] in ("aucune", "loin") and not e["marque"] and not recente(e)
                     and "panneau de" not in e["montre"]][:PHOTOS_PAR_SHORT - 1]
    if not os.environ.get("DECIDE_ANTENNE"):
        choisies += complement_cameroun(sienne, choisies, index, pris, recentes)
    sortie = []
    for k, e in enumerate(choisies):
        cible = dossier / f"theme{k}.jpg"
        shutil.copy(BANQUE / e["fichier"], cible)
        pris.add(e["fichier"])
        sortie.append({"src": f"_v3/{cible.name}", "video": False, "credit": e["credit"]})
    return sortie


INSERTS_PAR_SHORT = 2


def theme_du_sujet(article: dict) -> str | None:
    """Thème de banque_photos de la photo vérifiée de l'article, ou None si elle n'y est pas."""
    from .lots import cle_photo
    from .medias_commons import BANQUE
    page = cle_photo((article.get("image_provenance") or {}).get("page"))
    if not page:
        return None
    index = json.loads((BANQUE / "index.json").read_text(encoding="utf-8"))
    return next((e["theme"] for e in index if cle_photo(e.get("page")) == page), None)


def inserts_video(scenes: list[dict], article: dict, dossier: Path, pris: set[str], journal) -> None:
    """Capsules type reportage (02/12/2026) : 1 ou 2 extraits vidéo vérifiés de banque_videos, du thème de la photo de
    l'article, à la place de la photo sur les scènes plein écran après l'accroche. Rien sans thème connu : pas d'image
    devinée. La photo du lot reste sur l'accroche (couverture TikTok)."""
    from . import capsules
    theme = theme_du_sujet(article)
    clips = capsules.dans_banque(theme, article.get("country"), pris, INSERTS_PAR_SHORT) if theme else []
    places = [s for s in scenes[1:] if s["type"] == "media" and not (s.get("media") or {}).get("portrait")
              and not (s.get("media") or {}).get("logo")]
    for e, s in zip(clips, places):
        cible = dossier / f"insert{len(pris)}.mp4"
        shutil.copy(capsules.BANQUE / e["fichier"], cible)
        pris.add(e["fichier"])
        s["media"] = {"src": f"_v3/{cible.name}", "video": True, "duree": e["duree"], "credit": e["credit"]}
        journal(f"      🎬 insert vidéo : {e['montre']} ({e['credit']})")


def ouverture_pays(scenes: list[dict], article: dict, drapeau: str | None, journal) -> None:
    """Antenne Afrique : la première scène après l'accroche montre la carte qui zoome sur le pays, avec son drapeau.
    Une scène déjà illustrée d'un dessin chiffré (pourcentage, pile, calendrier…) le garde : on prend la suivante."""
    pays = article.get("country") or ""
    if not pays or est_serie(article):
        return
    texte = "" if pays == "Afrique" else pays  # « Afrique » : tout le continent, sans repère
    for s in scenes[1:4]:
        il = (s.get("illustration") or {}).get("type")
        if s["type"] == "explication" and not s.get("media") and il in (None, "photo", "carte"):
            s["illustration"] = {"type": "carte", "texte": texte}
            if drapeau:
                s["drapeau"] = drapeau
            journal(f"      🗺 ouverture pays : carte {pays or 'Afrique'}{' + drapeau' if drapeau else ''}")
            return


def portraits_dans_scenes(scenes: list[dict], dits: list[dict], article: dict, dossier: Path, journal) -> None:
    """Antenne Afrique : le portrait officiel (banque vérifiée) d'une personne citée, sur la première scène dont la phrase
    la nomme. Une personne une fois par vidéo ; jamais sur l'accroche ni sur la scène carte ; jamais pour un fait négatif."""
    for e in portraits_cites(article):
        noms = [e["nom"], *e.get("variantes", [])]
        for k, s in enumerate(scenes):
            if k == 0 or s.get("drapeau") or s.get("media") or s["type"] not in ("explication", "media"):
                continue
            if any(n in (dits[k].get("dit") or "") for n in noms):
                cible = dossier / f"portrait{k}{Path(e['fichier']).suffix}"
                shutil.copy(PORTRAITS / e["fichier"], cible)
                s.pop("illustration", None)
                s.update(type="media", media={"src": f"_v3/{cible.name}", "video": False, "credit": e["credit"], "portrait": True})
                journal(f"      👤 portrait : {e['nom']} ({e['credit']})")
                break


def rendre_production(article: dict, image: Path, sortie: Path, journal=print, essai: bool = False) -> Path:
    """Short V3 ; si Gemini ne fournit pas de script utilisable, les phrases de l'article sont lues telles quelles (la
    publication continue). Le script est gardé dans etat/scripts_v3/<id>.json : même vidéo pour tous les réseaux et tous
    les passages."""
    from .config import charger_config
    from .gabarit_v2 import rendre_v2
    if not est_serie(article) and not question_du_public(article):
        try:  # style « reportage » depuis le 01/01/2027 (Stéphane) ; tout échec rend la main au Short habituel
            cfg = charger_config(MOTION.parent / "config.yaml")
            if (cfg.get("video") or {}).get("reportage"):
                from . import reportage
                return reportage.rendre(article, image, sortie, journal, essai=essai)
        except Exception as e:
            journal(f"    ↺ reportage impossible, Short habituel : {str(e)[:300]}")
            sortie.unlink(missing_ok=True)
    ecrit = script_serie(article) if est_serie(article) else None
    if ecrit:
        journal(f"    serie {article.get('country')} : {sum(sc['type'] == 'breve' for sc in ecrit['scenes'])} brèves, script tiré du manifeste")
    try:
        ecrit = ecrit or script_v3(article, charger_config(MOTION.parent / "config.yaml"), journal, cache=SCRIPTS_V3)
    except Exception as e:  # l'IA ne bloque jamais la publication
        journal(f"⚠️ Script V3 indisponible ({type(e).__name__} : {str(e)[:200]})")
    if not ecrit:
        ecrit = script_secours(article)
        journal("    ↪ Script lu dans l'article, sans IA")
    if not ecrit:
        journal("    ↪ Short au gabarit V2")
        return rendre_v2(article, image, sortie, journal, essai=essai)
    return rendre_v3(article, image, sortie, journal, ecrit=ecrit, essai=essai)


def rendre_v3(article: dict, image: Path, sortie: Path, journal=print, ecrit: dict | None = None, essai: bool = False) -> Path:
    dossier = MOTION / "public" / "_v3"
    shutil.rmtree(dossier, ignore_errors=True)
    dossier.mkdir(parents=True)
    nom_image = f"visuel{image.suffix.lower()}"
    shutil.copy(image, dossier / nom_image)
    scenes, dits, pris = [], [], set()
    for k, sc in enumerate(ecrit["scenes"]):
        s = {"type": sc["type"], "ecran": _insecables(sc.get("ecran") or "") or None, "soustitre": _insecables(sc["dit"])}
        if sc.get("compteur"):
            s["compteur"] = sc["compteur"]
        if sc.get("photo_page"):  # série : la photo de la brève, prise dans une banque vérifiée
            media = photo_de_banque(sc["photo_page"], dossier, f"breve{k}")
            if media:
                s["media"] = media
                if sc["type"] == "explication":
                    s["type"] = "media"
        if s.get("media"):
            pass
        elif sc["type"] == "explication":
            s["illustration"] = {c: v for c, v in (sc.get("illustration") or {}).items() if v is not None} or {"type": "photo"}
        elif sc.get("fond"):
            media = None if fond_trop_vague(sc["fond"]) else _fond(sc["fond"], dossier, f"fond{k}", pris, journal)
            if media:
                s["media"] = media
            elif sc["type"] == "media":  # pas d'image libre : la scène passe sur le visuel du lot
                s.update(type="explication", illustration={"type": "photo"})
        scenes.append(s)
        dits.append({"cle": f"s{k}", "texte": sc["dit"]})
    drapeau = drapeau_de(article.get("country")) if antenne_afrique() else None
    if antenne_afrique():
        ouverture_pays(scenes, article, drapeau, journal)
        portraits_dans_scenes(scenes, ecrit["scenes"], article, dossier, journal)
    # plus d'images (demande du 05/11) : la photo de l'article et celles de son thème, à tour de rôle ; une scène
    # « photo » (le visuel du lot en carte) passe en plein écran, un dessin garde son fond photo très assombri
    photos = photos_du_sujet(article, dossier, pris)
    tour = 0
    for s in scenes:
        if not photos or s.get("media"):
            continue
        photo = dict(photos[tour % len(photos)])
        tour += 1
        if s["type"] == "accroche":
            s["media"] = photo
        elif s["type"] == "explication" and (s.get("illustration") or {}).get("type") == "photo":
            s.pop("illustration")
            s.update(type="media", media=photo)
        elif s["type"] == "explication":
            s["media"] = {**photo, "voile": True}
    if photos:
        journal(f"      🖼 {len(photos)} photo(s) du thème, {tour} scène(s) illustrée(s)")
    inserts_video(scenes, article, dossier, pris, journal)
    from .script_video import question_finale
    q = None if question_du_public(article) else question_finale(article)
    if q:  # débat (19/11/2026) : la question de l'article, avant le générique, pour lancer les commentaires
        scenes.append({"type": "explication", "ecran": _insecables(q), "soustitre": _insecables(f"{q} Dis-le en commentaire."),
                       "illustration": {"type": "photo"}})
        dits.append({"cle": f"s{len(scenes) - 1}", "texte": f"{q} Dis-le en commentaire."})
    scenes.append({"type": "outro", "duree": 3.5})
    dits.append({"cle": f"s{len(scenes) - 1}", "texte": "C'était Décide Média. Abonne-toi."})
    pistes, colle = {}, False
    from .config import charger_config
    from .voix import _reglages
    cfg_voix = _reglages()
    vif = bool(cfg_voix.get("vif"))

    def par_chirp() -> dict:
        try:
            return {p["cle"]: p for p in Voix(journal).narration(dits, dossier, "voix", forcer=essai, vif=vif) or []}
        except Exception as e:  # la voix ne bloque jamais la vidéo
            journal(f"⚠️ voix Chirp indisponible : {str(e)[:160]}")
            return {}

    if vif:  # voix et rythme approuvés par Stéphane le 22/12/2026, toutes antennes
        pistes = par_chirp()
        colle = bool(pistes)
    if not pistes and cfg_voix.get("journal_tv") and (cfg_voix.get("active") or essai):
        # secours : une seule prise Gemini, même voix Schedar, même ton, découpée aux silences
        from .voix_conseil import STYLE_EDITO, STYLE_JT, narration as narration_jt
        try:
            pistes = {p["cle"]: p for p in narration_jt(charger_config(MOTION.parent / "config.yaml"), dits, dossier, "voix",
                                                        journal, style=STYLE_EDITO if vif else STYLE_JT, continu=True,
                                                        modeles=cfg_voix.get("modeles_jt"),
                                                        voix=cfg_voix.get("gemini"))}  # voix propre à l'antenne
            colle = True
        except Exception as e:
            journal(f"    ↺ voix Gemini indisponible ({str(e)[:120]})")
    if not pistes and not vif:
        pistes = par_chirp()
    if not pistes:
        journal("⚠️ Voix off indisponible, Short sans voix")
    for k, sc in enumerate(scenes):
        if f"s{k}" in pistes:
            sc["voix"] = {"src": pistes[f"s{k}"]["src"], "duree": pistes[f"s{k}"]["duree"], **({"colle": True} if colle else {})}
            sc.pop("duree", None)
        elif "duree" not in sc:
            sc["duree"] = max(2.5, len(sc.get("soustitre") or "") / 15)
    avant = sum(map(duree_scene, scenes))
    if avant < DUREE_MIN:
        journal(f"      ⏱ {avant:.1f} s → {etirer(scenes):.1f} s ({DUREE_MIN:.0f} s au moins)")
    editeurs = list(dict.fromkeys((s or {}).get("publisher") for s in article.get("sources") or [] if (s or {}).get("publisher")))
    props = {"rubrique": "VOUS AVEZ DEMANDÉ" if question_du_public(article) else "LE POINT" if est_serie(article) else "INFO",
             "lieu": article.get("country"), "date": _date_fr(article.get("event_date")), "titre": ecrit.get("titre") or article.get("title", ""),
             "image": f"_v3/{nom_image}", "source": ("Source : " + ", ".join(editeurs[:3])) if editeurs else None,
             "scenes": scenes, "musique": "melodie.wav", "volume_musique": 0.10}
    if drapeau:
        props["drapeau"] = drapeau
    if antenne_afrique():  # couverture TikTok (24/11/2026) : photo plein écran, drapeau, nom du pays, accroche en grand
        props["couverture"] = {"pays": (article.get("country") or "Afrique").upper(), "drapeau": drapeau}
    from . import sons
    from .config import charger_config
    cfg = charger_config(MOTION.parent / "config.yaml")
    try:  # charte sonore « flash info » : un son manquant n'empêche jamais le Short
        props.update(sons.habiller(cfg, "video", scenes, cle=str(article.get("id") or props["titre"]), journal=journal,
                                   duree_scene=duree_scene))
        props.pop("credit_musique", None)
    except Exception as e:
        journal(f"    ⚠️ charte sonore non appliquée : {e}")
    # montage HyperFrames (antennes.<nom>.video.moteur, Burkina depuis le 01/12/2026) : vraies photos, carte satellite,
    # sommes et dates en typographie, sous-titres mot à mot ; au moindre échec, le Short est rendu par Remotion
    from .gabarit_hf import moteur
    hf = False
    if moteur() == "hyperframes":
        try:
            from .gabarit_hf import rendre_hf
            rendre_hf(props, MOTION / "public", sortie, journal)
            hf = True
        except Exception as e:
            journal(f"    ↺ HyperFrames indisponible, rendu Remotion : {str(e)[-400:]}")
            sortie.unlink(missing_ok=True)
    try:
        with tempfile.TemporaryDirectory() as d:
            fichier = Path(d) / "props.json"
            fichier.write_text(json.dumps(props, ensure_ascii=False), encoding="utf-8")
            npx = "npx.cmd" if shutil.which("npx.cmd") else "npx"
            r = subprocess.CompletedProcess([], 0, "", "") if hf else \
                subprocess.run([npx, "remotion", "render", "src/index.ts", "DecideShortV3",
                                str(sortie.resolve()), f"--props={fichier}", "--codec=h264", "--crf=22", "--log=warn"],
                               cwd=MOTION, capture_output=True, text=True, timeout=2400)
            if r.returncode == 0:
                # miniature JPEG (YouTube, 27/11/2026) : une image à part, le titre de la vidéo en très gros sur la photo
                # du sujet (avant : l'image de la vidéo à COUVERTURE_MS, qui montrait l'accroche et le titre en petit)
                mini = Path(d) / "miniature.json"
                mini.write_text(json.dumps({**props, "titre_miniature": miniature_titre(article, props["titre"])},
                                           ensure_ascii=False), encoding="utf-8")
                c = subprocess.run([npx, "remotion", "still", "src/index.ts", "DecideMiniatureV3", str(couverture(sortie).resolve()),
                                    f"--props={mini}", "--frame=0", "--image-format=jpeg",
                                    "--jpeg-quality=90", "--log=warn"], cwd=MOTION, capture_output=True, text=True, timeout=600)
                if c.returncode != 0:
                    journal(f"⚠️ couverture non fabriquée : {(c.stderr + c.stdout)[-300:]}")
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    if r.returncode != 0 or not sortie.exists():
        raise RuntimeError(f"rendu Remotion impossible (code {r.returncode}) : {(r.stderr + r.stdout)[-1500:]}")
    sons.niveler(cfg, "video", sortie, journal)
    return sortie


def miniature_titre(article: dict, defaut: str = "") -> str:
    """Le titre affiché sur la miniature : celui de la vidéo YouTube (le titre de l'article), sans balises ni étoiles."""
    net = lambda x: " ".join(str(x or "").replace("<", "").replace(">", "").replace("*", "").split())  # noqa: E731
    t, court = net(article.get("title")) or net(defaut), net(defaut)
    if len(t) > 45 and 8 <= len(court) < len(t):  # miniature percutante (Stéphane, 22/12/2026) : le titre court de la vidéo
        t = court
    return _insecables(" ".join(t.split()))  # « 18 000 FCFA », « +7,7 % » : un seul bloc, jamais coupés


def couverture(short: Path) -> Path:
    """Couverture JPEG d'un Short V3, à côté du MP4 (absente si le rendu de l'image fixe a échoué)."""
    return short.with_name(short.stem + "_couverture.jpg")

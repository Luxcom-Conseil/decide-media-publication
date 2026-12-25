"""Montage HyperFrames des Shorts V3 (HTML rendu en vidéo), à la place de Remotion pour les antennes qui le demandent
(config.yaml antennes.<nom>.video.moteur: hyperframes ; le Burkina depuis le 01/12/2026, le Cameroun depuis le
25/12/2026 par video.moteur, demandes de Stéphane).

Pilote du 30/11/2026 (Projets/decide-burkina/pilote-hyperframes) : Stéphane trouvait « enfantins » la pile de billets,
les calendriers et la carte dessinés. Ici, rien de dessiné : de vraies photos (banque vérifiée), une vraie vue
satellite pour un lieu dont la carte est prête (motion/public/hyperframes/cartes), les sommes et les dates en grande
typographie, les sous-titres mot à mot. Même script, mêmes voix, mêmes photos, mêmes bruitages et même durée que le
Short Remotion : seul le dessin de l'image change. Toute erreur lève une exception : gabarit_v3 repasse alors sur
Remotion, la publication ne s'arrête jamais.
"""
from __future__ import annotations

import html
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path

FPS = 30
VOIX_DEBUT, VOIX_FIN = 3, 5  # images, comme GabaritV3.tsx
ORANGE, NOIR = "#FF6A00", "#0A0A0A"
VERSION_CLI = "0.10.2"
GAUCHE, DROITE = 120, 192  # zone sûre 9:16 (TikTok : colonne de boutons à droite)


def moteur(antenne: str | None = None) -> str:
    """« hyperframes » si l'antenne du passage le demande (config.yaml antennes.<nom>.video.moteur ; Cameroun, sans
    antenne : video.moteur), sinon « remotion ». Le réglage du Cameroun ne vaut pas pour les autres antennes."""
    from .scenario import MOTION
    nom = antenne if antenne is not None else os.environ.get("DECIDE_ANTENNE", "")
    try:
        import yaml
        cfg = yaml.safe_load((MOTION.parent / "config.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        return "remotion"
    a = ((cfg.get("antennes") or {}).get(nom) or {}) if nom else cfg
    return str(((a.get("video") or {}).get("moteur")) or "remotion")


# ---------------------------------------------------------------------------------------------------- minutage

def longueur(sc: dict) -> int:
    """Durée d'une scène en images : même calcul que longueur() dans GabaritV3.tsx."""
    v = sc.get("voix")
    colle = bool(v and v.get("colle"))
    base = ((0 if colle else VOIX_DEBUT) + math.ceil(v["duree"] * FPS) + (0 if colle else VOIX_FIN)) if v \
        else round(float(sc.get("duree") or 3) * FPS)
    return base + round(float(sc.get("tenue") or 0) * FPS)


def plan(scenes: list[dict]) -> tuple[list[dict], int]:
    t, out = 0, []
    for i, sc in enumerate(scenes):
        n = longueur(sc)
        v = sc.get("voix")
        out.append({"i": i, "sc": sc, "debut": t, "long": n,
                    "voix": (t + (0 if v.get("colle") else VOIX_DEBUT)) if v else None})
        t += n
    return out, t


def s(images: float) -> float:
    return round(images / FPS, 3)


def _cle(m: str) -> str:
    m = unicodedata.normalize("NFD", m.lower())
    return re.sub(r"[^\w%]", "", "".join(c for c in m if unicodedata.category(c) != "Mn"))


def mots_cles(ecran: str | None) -> set[str]:
    """Les mots entre astérisques de l'écran (« Le crédit *coûte* plus cher » → {« coute »})."""
    out = set()
    for bloc in re.findall(r"\*([^*]+)\*", ecran or ""):
        out |= {_cle(m) for m in bloc.split() if _cle(m)}
    return out


def minuter_mots(texte: str, debut: float, duree: float, cles: set[str]) -> list[dict]:
    """Horaire de chaque mot dans sa phrase : réparti sur la durée de la voix au prorata de sa longueur, avec une petite
    pause après la ponctuation (la voix de la scène est connue à l'image près ; à l'intérieur, l'estimation suffit)."""
    mots = [m for m in (texte or "").replace("\u202f", " ").replace("\xa0", " ").split() if m]
    if not mots or duree <= 0:
        return []
    poids = [len(m) + 2 + (4 if re.search(r"[.,;:!?]$", m) else 0) for m in mots]
    total, t, out = sum(poids), 0.0, []
    utile = duree * 0.96
    for m, p in zip(mots, poids):
        d = debut + utile * t / total
        t += p
        out.append({"t": m, "d": round(d, 3), "f": round(debut + utile * t / total, 3),
                    "fort": bool(re.search(r"\d", m)) or _cle(m) in cles})
    return out


# ---------------------------------------------------------------------------------------------------- texte

def _txt(t: str | None) -> str:
    return html.escape((t or "").replace("*", "").strip())


def _surligne(t: str | None) -> str:
    """Texte d'écran : mots clés (*…*) et chiffres en orange."""
    out, cle = [], False
    for m in (t or "").split():
        debut, fin = m.startswith("*"), m.rstrip(".,!?:;»").endswith("*")
        mot = m.replace("*", "")
        orange = cle or debut or bool(re.search(r"\d", mot))
        out.append(f'<span class="o">{html.escape(mot)}</span>' if orange else html.escape(mot))
        if debut and not fin:
            cle = True
        if fin:
            cle = False
    return " ".join(out)


def taille_titre(t: str, grand: bool = False) -> int:
    n = len((t or "").replace("*", ""))
    base = [(14, 170), (24, 140), (36, 118), (52, 98), (80, 82), (999, 70)]
    v = next(px for lim, px in base if n <= lim)
    return v if grand else min(v, 130)


def montant(m) -> tuple[float | None, int, str]:
    """Somme telle qu'elle est écrite : (valeur, décimales, unité). « 1 080 000 » → (1080000, 0, ""),
    « + 40 000 FCFA » → (40000, 0, "FCFA"), « 1 407 milliards » → (1407, 0, "milliards"), « 2,5 milliards de FCFA »
    → (2.5, 1, "milliards FCFA"). Le nombre défile tel qu'il est écrit : 1 407 000 000 000 sortait de l'écran."""
    t = str(m or "").replace(" ", " ").replace("\xa0", " ").strip()
    chiffres = re.match(r"^[+\-]?\s*(\d{1,3}(?: \d{3})+|\d+)(?:[.,](\d+))?", t)
    if not chiffres:
        return None, 0, t
    dec = chiffres.group(2) or ""
    v = float(chiffres.group(1).replace(" ", "") + ("." + dec if dec else ""))
    reste = t[chiffres.end():].strip()
    grand = re.match(r"^(milliards?|millions?)\b\s*", reste, re.I)
    mot = grand.group(1).lower() if grand else ""
    reste = re.sub(r"^(de|d')\s*", "", reste[grand.end():] if grand else reste, flags=re.I).strip()
    n_dec = len(dec)
    if not mot and v >= 10 ** 7:  # « 1 407 000 000 000 » s'affiche « 1 407 milliards », comme la voix le dit
        v, mot = (v / 10 ** 9, "milliards") if v >= 10 ** 9 else (v / 10 ** 6, "millions")
        v = round(v, 2)
        n_dec = 0 if v == int(v) else len(f"{v:g}".split(".")[1])
    return v, n_dec, " ".join(x for x in (mot, reste) if x)


def echelle(valeur: float, dec: int, unite: str, phrase: str) -> str:
    """Le script note parfois « 732 » pour « 732 milliards de FCFA » (06/12/2026) : l'écran dirait « 732 FCFA ».
    L'ordre de grandeur est repris de la phrase, seulement s'il y suit ce nombre-là."""
    if re.search(r"milli(ard|on)|\bmille\b", unite, re.I):
        return unite
    entier, _, d = f"{valeur:.{dec}f}".partition(".")
    nombre = r"\s?".join(reversed([entier[max(0, i - 3):i] for i in range(len(entier), 0, -3)])) + (rf"[.,]{d}" if d else "")
    m = re.search(rf"(?<![\d.,]){nombre}\s+(milliards?|millions?)\b", phrase, re.I)
    return f"{m.group(1).lower()} {unite}".strip() if m else unite


def unite_sure(unite: str, phrase: str) -> str:
    """« FCFA » n'est ajouté à un nombre sans unité que si la phrase parle de francs, et d'aucune autre monnaie :
    « 30 000 nouveaux branchements » (24/12/2026) serait devenu « 30 000 FCFA »."""
    if re.search(r"FCFA|francs?|%|€|dollars?|euros?", unite, re.I):
        return unite
    francs = re.search(r"\bF\s?CFA\b|\bfrancs?\b", phrase, re.I)
    autre = re.search(r"\b(dollars?|euros?|yuans?|livres?|nairas?|dirhams?)\b|[€$]", phrase, re.I)
    return f"{unite} FCFA".strip() if francs and not autre else unite


def pourcentage(v, phrase: str) -> str:
    """« 40 » → « 40 % » quand la phrase parle de pourcentage ; une valeur qui a déjà son unité ne change pas."""
    t = str(v).strip()
    nu = re.fullmatch(r"[+\-]?\d+(?:[.,]\d+)?", t)
    return f"{t} %" if nu and re.search(r"%|pour cent", phrase, re.I) else t


def elements_liste(t: str | None) -> tuple[str, list[str]]:
    """« Dossier : Contrat | Reçus » → (« Dossier », [« Contrat », « Reçus »]) ; sans titre : (« », [...])."""
    parts = [x.strip() for x in (t or "").split("|") if x.strip()]
    titre = ""
    if len(parts) > 1 and " : " in parts[0].replace("\xa0", " "):
        titre, parts[0] = (x.strip() for x in parts[0].replace("\xa0", " ").split(" : ", 1))
    return titre, parts[:4]


def taille_nombre(valeur: float, dec: int, signe: str = "") -> int:
    """Corps (px) qui fait tenir le nombre dans les 768 px de la zone sûre (Anton : environ 0,47 em par signe)."""
    n = len(f"{valeur:,.{dec}f}") + len(signe)
    return int(max(90, min(190, 768 / (0.47 * n))))


MOIS_COURTS = {"janvier": "janv.", "février": "févr.", "avril": "avr.", "juillet": "juil.", "septembre": "sept.",
               "octobre": "oct.", "novembre": "nov.", "décembre": "déc."}


def date_courte(d: str | None) -> str:
    """« 28 novembre 2026 » → « 28 nov. 2026 » : le bandeau tient à gauche du logo."""
    return re.sub(r"\b(" + "|".join(MOIS_COURTS) + r")\b", lambda x: MOIS_COURTS[x.group(1).lower()], d or "", flags=re.I)


# ---------------------------------------------------------------------------------------------------- cartes

CARTES = Path(__file__).resolve().parent.parent / "motion" / "public" / "hyperframes" / "cartes"


CARTES_PAYS = {"burkina-faso", "cameroun"}  # vues d'un pays entier : pas de repère au centre


def carte_de(lieu: str) -> Path | None:
    """Vue satellite déjà calculée (globe → ville, 9 s) pour ce lieu, ou None."""
    sans_accent = "".join(c for c in unicodedata.normalize("NFD", (lieu or "").lower()) if unicodedata.category(c) != "Mn")
    f = CARTES / f"{re.sub(r'[^a-z0-9]+', '-', sans_accent).strip('-')}.mp4"  # « Bobo-Dioulasso » → bobo-dioulasso.mp4
    return f if lieu and f.exists() else None


# ---------------------------------------------------------------------------------------------------- composition

STYLE = f"""
  @font-face {{ font-family: 'Anton'; src: url('assets/Anton-Regular.ttf'); }}
  #root {{ position: absolute; inset: 0; overflow: hidden; background: {NOIR}; font-family: 'Montserrat', sans-serif; color: #fff; }}
  .fond {{ position: absolute; inset: 0; overflow: hidden; }}
  .fond img, .fond video {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
  .voile {{ position: absolute; inset: 0; background:
      linear-gradient(180deg, rgba(10,10,10,.85) 0%, rgba(10,10,10,.55) 22%, rgba(10,10,10,.5) 50%, rgba(10,10,10,.78) 62%, rgba(10,10,10,.94) 100%); }}
  .credit {{ position: absolute; left: {GAUCHE}px; right: {DROITE}px; top: 1268px; font-size: 19px; font-weight: 500;
      color: rgba(255,255,255,.78); }}
  .bloc {{ position: absolute; left: {GAUCHE}px; right: {DROITE}px; top: 460px; }}
  .surtitre {{ font-weight: 800; font-size: 30px; letter-spacing: .14em; text-transform: uppercase; color: {ORANGE};
      background: rgba(10,10,10,.82); padding: 4px 14px; display: inline; line-height: 1.75;
      -webkit-box-decoration-break: clone; box-decoration-break: clone; }}
  .anton {{ font-family: 'Anton', sans-serif; text-transform: uppercase; line-height: .95; text-shadow: 0 4px 24px rgba(0,0,0,.55); }}
  .o {{ color: {ORANGE}; }}
  .filet {{ height: 6px; width: 120px; background: {ORANGE}; transform-origin: left center; }}
  .flash {{ position: absolute; inset: 0; background: {ORANGE}; opacity: 0; }}
"""


class Montage:
    def __init__(self, props: dict, public: Path, dossier: Path):
        self.p, self.public, self.dir = props, public, dossier
        self.assets = dossier / "assets"
        self.assets.mkdir(parents=True, exist_ok=True)
        (dossier / "compositions").mkdir(exist_ok=True)
        self.plan, self.total = plan(props["scenes"])
        self.hotes: list[str] = []
        self.copies: dict[str, str] = {}
        self.derniere_photo: dict | None = None

    # -- fichiers
    def copier(self, src: str) -> str:
        """Copie un fichier de motion/public dans assets/ ; rend son chemin dans le projet."""
        if src not in self.copies:
            origine = self.public / src
            if not origine.exists():
                raise FileNotFoundError(f"média absent : {src}")
            nom = f"m{len(self.copies)}{origine.suffix.lower()}"
            shutil.copy(origine, self.assets / nom)
            self.copies[src] = f"assets/{nom}"
        return self.copies[src]

    def composition(self, cid: str, corps: str, js: str, style: str = "") -> None:
        (self.dir / "compositions" / f"{cid}.html").write_text(f"""<template>
<style>{STYLE}{style}</style>
<div id="root" data-composition-id="{cid}" data-width="1080" data-height="1920">
{corps}
</div>
<script>
  const tl = gsap.timeline({{ paused: true }});
{js}
  window.__timelines["{cid}"] = tl;
</script>
</template>
""", encoding="utf-8")

    def hote(self, cid: str, debut: float, duree: float, piste: int, z: int = 0, genre: str = "graphics") -> None:
        self.hotes.append(f"""      <div id="{cid}" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html"
        data-start="{debut}" data-duration="{duree}" data-track-index="{piste}" data-track-kind="{genre}"
        data-width="1080" data-height="1920"{f' style="z-index:{z}"' if z else ''}></div>""")

    # -- fonds
    def fond(self, cid: str, sc: dict, duree: float, k: int) -> tuple[str, str, str | None]:
        """(html, js, crédit) du fond de la scène : photo ou vidéo de la scène, sinon la dernière photo, sinon le visuel."""
        m = sc.get("media")
        if m and not m.get("logo") and not m.get("portrait"):
            self.derniere_photo = m
        elif not m:
            m = self.derniere_photo or {"src": self.p.get("image"), "video": False}
        src = self.copier(m["src"])
        if m.get("video"):
            corps = (f'  <div class="fond"><video id="{cid}-f" class="clip" src="{src}" muted playsinline data-start="0" '
                     f'data-duration="{duree}" data-track-index="0"></video></div>\n  <div class="voile"></div>')
            return corps, "", m.get("credit")
        if m.get("logo") or m.get("portrait"):
            fond = self.derniere_photo
            dessous = ""
            if fond:
                dessous = f'  <div class="fond" style="filter:blur(18px) brightness(.45)"><img src="{self.copier(fond["src"])}" /></div>\n'
            cadre = ("left:300px; top:560px; width:480px; height:480px; background:#fff; border-radius:28px; padding:48px"
                     if m.get("logo") else "left:290px; top:520px; width:500px; height:620px; border:6px solid " + ORANGE)
            objet = "contain" if m.get("logo") else "cover"
            corps = (dessous + f'  <div id="{cid}-cadre" style="position:absolute; {cadre}; overflow:hidden; box-shadow:0 30px 80px rgba(0,0,0,.6)">'
                     f'<img src="{src}" style="width:100%; height:100%; object-fit:{objet}" /></div>')
            js = f'  tl.fromTo("#{cid}-cadre", {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: .45, ease: "power3.out" }}, .05);'
            return corps, js, m.get("credit")
        sens = 1 if k % 2 else -1
        corps = f'  <div class="fond"><img id="{cid}-f" src="{src}" /></div>\n  <div class="voile"{" style=\"opacity:1\"" if m.get("voile") else ""}></div>'
        js = (f'  tl.fromTo("#{cid}-f", {{ scale: 1.12, xPercent: {-2 * sens} }}, {{ scale: 1.02, xPercent: {2 * sens}, '
              f'duration: {duree}, ease: "none" }}, 0);')
        return corps, js, m.get("credit")

    # -- scènes
    def scene(self, e: dict) -> None:
        sc, k = e["sc"], e["i"]
        cid = f"sc{k}"
        duree = s(e["long"])
        t_voix = s(e["voix"] - e["debut"]) if e["voix"] is not None else 0.0
        typ = sc.get("type")
        if typ == "outro":
            self.outro(cid, e, duree)
            return
        if typ not in ("accroche", "media", "explication"):
            raise ValueError(f"type de scène non géré : {typ}")
        mots = minuter_mots(sc.get("soustitre") or "", t_voix, (sc.get("voix") or {}).get("duree") or 0, mots_cles(sc.get("ecran")))
        il = sc.get("illustration") or {}
        dessin = il.get("type") if typ == "explication" else None
        corps, js = [], []
        carte = None
        if dessin == "carte":
            lieux = [x.strip() for x in str(il.get("texte") or "").split("|") if x.strip()]
            carte = carte_de(lieux[0]) if lieux else None
        if carte:
            corps.append(f'  <div class="fond"><video id="{cid}-f" class="clip" src="{self.copier_absolu(carte)}" muted playsinline '
                         f'data-start="0" data-duration="{duree}" data-track-index="0"></video></div>\n'
                         f'  <div class="voile" style="opacity:.55"></div>')
            credit = "Imagerie : Esri, Maxar, Earthstar Geographics"
        else:
            c, j, credit = self.fond(cid, sc, duree, k)
            corps.append(c)
            js.append(j)
        bloc, jb = self.texte(cid, sc, dessin, il, mots, t_voix, duree, carte)
        corps.append(bloc)
        js.append(jb)
        if credit:
            corps.append(f'  <div class="credit">{html.escape(credit)}</div>')
        if k > 0:
            corps.append(f'  <div id="{cid}-flash" class="flash"></div>')
            js.append(f'  tl.fromTo("#{cid}-flash", {{ opacity: .28 }}, {{ opacity: 0, duration: .14, ease: "none" }}, 0);')
        self.composition(cid, "\n".join(corps), "\n".join(x for x in js if x))
        self.hote(cid, s(e["debut"]), duree, 1)

    def copier_absolu(self, f: Path) -> str:
        cle = str(f)
        if cle not in self.copies:
            nom = f"carte{len(self.copies)}{f.suffix}"
            shutil.copy(f, self.assets / nom)
            self.copies[cle] = f"assets/{nom}"
        return self.copies[cle]

    def texte(self, cid, sc, dessin, il, mots, t_voix, duree, carte: Path | None) -> tuple[str, str]:
        ecran = sc.get("ecran") or ""
        phrase = f"{sc.get('soustitre') or ''} {ecran}".replace("\u202f", " ").replace("\xa0", " ").replace("*", "")
        t_chiffre = next((w["d"] for w in mots if re.search(r"\d", w["t"])), t_voix + .2)
        entree = f'  tl.fromTo("#{cid}-t", {{ opacity: 0, y: 40 }}, {{ opacity: 1, y: 0, duration: .45, ease: "power3.out" }}, .12);'
        if sc["type"] == "accroche":
            taille = taille_titre(ecran, grand=True)
            return (f'  <div class="bloc" style="top:500px"><div id="{cid}-t" class="anton" style="font-size:{taille}px">{_surligne(ecran)}</div>'
                    f'<div id="{cid}-filet" class="filet" style="margin-top:34px"></div></div>',
                    f'  tl.fromTo("#{cid}-t", {{ opacity: 0, scale: 1.08 }}, {{ opacity: 1, scale: 1, duration: .35, ease: "power3.out", transformOrigin: "left center" }}, 0);\n'
                    f'  tl.fromTo("#{cid}-filet", {{ scaleX: 0 }}, {{ scaleX: 1, duration: .5, ease: "power3.out" }}, .25);')
        valeur, dec, unite = montant(il.get("montant")) if dessin in ("pile", "frais", "calendrier") else (None, 0, "")
        if valeur is not None:
            signe = "+ " if dessin == "frais" else ""
            unite = unite_sure(echelle(valeur, dec, unite, phrase), phrase)
            if dessin == "calendrier" and "mois" not in unite.lower():
                unite = f"{unite} par mois"
            return (f'  <div class="bloc"><div id="{cid}-s" class="surtitre">{_txt(ecran)}</div>'
                    f'<div id="{cid}-n" class="anton" style="font-size:{taille_nombre(valeur, dec, signe)}px; margin-top:14px; white-space:nowrap; font-variant-numeric:tabular-nums">{signe}0</div>'
                    f'<div id="{cid}-u" class="anton o" style="font-size:72px; margin-top:8px">{_txt(unite)}</div></div>',
                    f'  tl.fromTo("#{cid}-s", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: .4, ease: "power3.out" }}, .1);\n'
                    f'  const c{cid} = {{ v: 0 }};\n'
                    f'  const f{cid} = v => "{signe}" + v.toFixed({dec}).replace(".", ",").replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, "\\u202f");\n'
                    f'  tl.set("#{cid}-n", {{ opacity: 0 }}, 0);\n'
                    f'  tl.fromTo("#{cid}-n", {{ opacity: 0 }}, {{ opacity: 1, duration: .25 }}, {round(t_chiffre, 2)});\n'
                    f'  tl.fromTo(c{cid}, {{ v: 0 }}, {{ v: {valeur}, duration: 1.3, ease: "power2.out", '
                    f'onUpdate: () => {{ document.querySelector("#{cid}-n").textContent = f{cid}(c{cid}.v); }} }}, {round(t_chiffre, 2)});\n'
                    f'  tl.fromTo("#{cid}-u", {{ opacity: 0, y: 24 }}, {{ opacity: 1, y: 0, duration: .4, ease: "power3.out" }}, {round(t_chiffre + .3, 2)});')
        if dessin == "calendrier" and il.get("texte"):
            return (f'  <div class="bloc"><div id="{cid}-s" class="surtitre">{_txt(ecran)}</div>'
                    f'<div id="{cid}-t" class="anton" style="font-size:{taille_titre(il["texte"])}px; margin-top:12px">{_txt(il["texte"])}</div>'
                    f'<div id="{cid}-filet" class="filet" style="margin-top:28px"></div></div>',
                    f'  tl.fromTo("#{cid}-s", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: .4, ease: "power3.out" }}, .1);\n' + entree.replace(".12);", ".3);")
                    + f'\n  tl.fromTo("#{cid}-filet", {{ scaleX: 0 }}, {{ scaleX: 1, duration: .5, ease: "power3.out" }}, .5);')
        if dessin == "pourcent" and il.get("avant") and il.get("apres"):
            fleche = "▼" if str(il.get("sens") or "").startswith("b") else "▲"
            return (f'  <div class="bloc"><div id="{cid}-s" class="surtitre">{_txt(ecran)}</div>'
                    f'<div style="display:flex; align-items:baseline; gap:28px; margin-top:20px">'
                    f'<div id="{cid}-a" class="anton" style="font-size:96px; color:rgba(255,255,255,.7)">{_txt(pourcentage(il["avant"], phrase))}</div>'
                    f'<div id="{cid}-fl" class="anton o" style="font-size:80px">{fleche}</div></div>'
                    f'<div id="{cid}-b" class="anton o" style="font-size:170px; margin-top:6px">{_txt(pourcentage(il["apres"], phrase))}</div></div>',
                    f'  tl.fromTo("#{cid}-s", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: .4, ease: "power3.out" }}, .1);\n'
                    f'  tl.fromTo("#{cid}-a", {{ opacity: 0, x: -40 }}, {{ opacity: 1, x: 0, duration: .4, ease: "power3.out" }}, .3);\n'
                    f'  tl.fromTo("#{cid}-fl", {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: .35, ease: "power3.out" }}, .7);\n'
                    f'  tl.fromTo("#{cid}-b", {{ opacity: 0, scale: 1.1 }}, {{ opacity: 1, scale: 1, duration: .45, ease: "power3.out", transformOrigin: "left center" }}, {round(max(1.0, t_chiffre), 2)});')
        if dessin == "liste":
            titre, points = elements_liste(il.get("texte"))
            if len(points) > 1:  # les points arrivent un par un, pendant la phrase
                pas = max(.35, min(1.1, (duree - .8) / len(points)))
                taille = min(84, *(int(720 / (0.47 * max(1, len(x)))) for x in points))
                lignes = "".join(f'<div id="{cid}-p{i}" style="display:flex; align-items:center; gap:22px; margin-top:22px">'
                                 f'<span style="width:14px; height:{taille}px; background:{ORANGE}; flex:none"></span>'
                                 f'<span class="anton" style="font-size:{taille}px; line-height:1.1; white-space:nowrap">{_txt(x)}</span></div>'
                                 for i, x in enumerate(points))
                return (f'  <div class="bloc"><div id="{cid}-s" class="surtitre">{_txt(titre or ecran)}</div>{lignes}</div>',
                        f'  tl.fromTo("#{cid}-s", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: .4, ease: "power3.out" }}, .1);\n'
                        + "\n".join(f'  tl.fromTo("#{cid}-p{i}", {{ opacity: 0, x: -40 }}, {{ opacity: 1, x: 0, duration: .35, ease: "power3.out" }}, '
                                    f'{round(.3 + i * pas, 2)});' for i in range(len(points))))
        if dessin == "carte":
            lieux = [x.strip() for x in str(il.get("texte") or "").split("|") if x.strip()]
            if lieux:
                noms = "<br/>".join(_txt(x) for x in lieux[:3])
                pin = ""
                jpin = ""
                if carte and carte.stem not in CARTES_PAYS:  # un point orange sur une ville, pas au milieu d'un pays
                    pin = (f'  <div id="{cid}-pin" style="position:absolute; left:528px; top:948px; width:24px; height:24px; border-radius:50%; '
                           f'background:{ORANGE}; box-shadow:0 0 0 6px rgba(255,106,0,.35)"></div>\n')
                    jpin = f'\n  tl.fromTo("#{cid}-pin", {{ scale: 0 }}, {{ scale: 1, duration: .35, ease: "back.out(2)" }}, {round(min(duree - .5, 6.5), 2)});'
                return (pin + f'  <div class="bloc"><div id="{cid}-s" class="surtitre">{"Les lieux" if len(lieux) > 1 else "Le lieu"}</div>'
                        f'<div id="{cid}-t" class="anton" style="font-size:{taille_titre(" ".join(lieux[:3]))}px; margin-top:12px">{noms}</div>'
                        f'<div style="font-size:40px; font-weight:700; margin-top:22px; text-shadow:0 3px 14px rgba(0,0,0,.75)">{_txt(ecran)}</div></div>',
                        f'  tl.fromTo("#{cid}-s", {{ opacity: 0, y: 20 }}, {{ opacity: 1, y: 0, duration: .4, ease: "power3.out" }}, .1);\n' + entree + jpin)
        taille = taille_titre(ecran)
        return (f'  <div class="bloc"><div id="{cid}-t" class="anton" style="font-size:{taille}px">{_surligne(ecran)}</div>'
                f'<div id="{cid}-filet" class="filet" style="margin-top:28px"></div></div>' if ecran.strip() else "",
                (entree + f'\n  tl.fromTo("#{cid}-filet", {{ scaleX: 0 }}, {{ scaleX: 1, duration: .5, ease: "power3.out" }}, .35);')
                if ecran.strip() else "")

    def outro(self, cid: str, e: dict, duree: float) -> None:
        logo = self.copier_absolu(LOGO)
        src = html.escape(self.p.get("source") or "")
        self.composition(cid, f"""
  <div style="position:absolute; inset:0; background:radial-gradient(ellipse at 50% 45%, #2a1404 0%, {NOIR} 60%)"></div>
  <div style="position:absolute; left:0; right:0; top:560px; text-align:center">
    <img id="{cid}-logo" src="{logo}" style="width:420px; height:420px; border-radius:50%" />
    <div id="{cid}-abo" class="anton" style="font-size:88px; color:{ORANGE}; margin-top:40px">Abonne-toi</div>
    <div id="{cid}-src" style="font-size:30px; font-weight:600; margin-top:22px; color:rgba(255,255,255,.8)">{src}</div>
  </div>""", f"""
  tl.fromTo("#{cid}-logo", {{ scale: .85, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: .5, ease: "power3.out" }}, .1);
  tl.fromTo("#{cid}-abo", {{ y: 30, opacity: 0 }}, {{ y: 0, opacity: 1, duration: .45, ease: "power3.out" }}, .45);
  tl.fromTo("#{cid}-src", {{ opacity: 0 }}, {{ opacity: 1, duration: .4 }}, .8);""")
        self.hote(cid, s(e["debut"]), duree, 1)

    def habillage(self, fin: float) -> None:
        logo = self.copier_absolu(LOGO)
        # « VOUS AVEZ DEMANDÉ » prend la place du pays : le bandeau s'arrête avant le logo
        lieu = self.p.get("lieu") if len(self.p.get("rubrique") or "") <= 8 else None
        kicker = " · ".join(x for x in [lieu, date_courte(self.p.get("date"))] if x).upper()
        titre = (self.p.get("titre") or "").replace("*", "")
        self.composition("habillage", f"""
  <div style="position:absolute; left:0; right:0; top:0; height:8px; background:rgba(255,255,255,.18)">
    <div id="hab-avance" style="height:8px; width:1080px; background:{ORANGE}; transform-origin:left center"></div></div>
  <div style="position:absolute; left:{GAUCHE}px; right:300px; top:300px">
    <div style="display:flex; align-items:center; gap:14px">
      <span style="background:{ORANGE}; color:{NOIR}; font-weight:800; font-size:28px; padding:5px 12px; letter-spacing:.08em; white-space:nowrap">{html.escape(self.p.get("rubrique") or "INFO")}</span>
      <span id="hab-kicker" style="font-weight:700; font-size:28px; letter-spacing:.02em; white-space:nowrap; overflow:hidden; color:rgba(255,255,255,.88)">{html.escape(kicker)}</span>
    </div>
    <div style="font-weight:800; font-size:{34 if len(titre) <= 48 else 30}px; margin-top:12px; line-height:1.15; text-wrap:balance; text-shadow:0 3px 12px rgba(0,0,0,.9)">{html.escape(titre)}</div>
  </div>
  <img src="{logo}" style="position:absolute; left:792px; top:296px; width:96px; height:96px; border-radius:50%" />""",
                         f'  tl.fromTo("#hab-avance", {{ scaleX: 0 }}, {{ scaleX: {round(fin / s(self.total), 4)}, duration: {fin}, ease: "none" }}, 0);',
                         style="#root { background: transparent; }")
        self.hote("habillage", 0, fin, 2, z=20)

    def soustitres(self, fin: float) -> int:
        groupes = []
        for e in self.plan:
            sc = e["sc"]
            if sc.get("type") == "outro" or not sc.get("voix"):
                continue
            mots = minuter_mots(sc.get("soustitre") or "", s(e["voix"]), sc["voix"]["duree"], mots_cles(sc.get("ecran")))
            g = []
            for w in mots:
                g.append(w)
                if len(g) >= 4 or re.search(r"[.,;:!?]$", w["t"]):
                    groupes.append(g)
                    g = []
            if g:
                groupes.append(g)
        corps, js = [], []
        for k, g in enumerate(groupes):
            a = round(max(0.05, g[0]["d"] - .05), 2)
            suivant = groupes[k + 1][0]["d"] - .05 if k + 1 < len(groupes) else fin
            f = round(min(max(g[-1]["f"] + .25, a + .4), suivant, fin), 2)
            if f - a < .1:
                continue
            spans = " ".join(f'<span id="st-{k}-{i}" class="mt{" fort" if w["fort"] else ""}">{html.escape(w["t"])}</span>'
                             for i, w in enumerate(g))
            corps.append(f'  <div id="st-{k}" class="clip groupe" data-start="{a}" data-duration="{round(f - a, 2)}"><div>{spans}</div></div>')
            js.append(f'  tl.fromTo("#st-{k} > div", {{ y: 18, opacity: 0 }}, {{ y: 0, opacity: 1, duration: .14, ease: "power2.out" }}, {a});')
            for i, w in enumerate(g):
                js.append(f'  tl.fromTo("#st-{k}-{i}", {{ opacity: .5 }}, {{ opacity: 1, duration: .08 }}, {round(max(a, w["d"]), 2)});')
        self.composition("soustitres", "\n".join(corps), "\n".join(js), style=f"""
  #root {{ background: transparent; }}
  .groupe {{ position: absolute; left: {GAUCHE}px; right: 300px; top: 1040px; height: 200px; display: flex; align-items: flex-end;
     justify-content: center; text-align: center; }}
  .groupe > div {{ font-weight: 800; font-size: 54px; line-height: 1.12; text-shadow: 0 3px 14px rgba(0,0,0,.75); }}
  .mt {{ display: inline-block; }}
  .fort {{ color: {ORANGE}; }}""")
        self.hote("soustitres", 0, fin, 3, z=30, genre="captions")
        return len(groupes)

    def son(self, ffmpeg: str) -> None:
        """Mixe en une piste : voix à leur image, bruitages, musique en boucle baissée pendant la parole (comme Remotion)."""
        duree = s(self.total)
        entrees, filtres, etiquettes = [], [], []

        def entree(src: str) -> int:
            entrees.extend(["-i", str(self.public / src)])
            return len(entrees) // 2 - 1

        parole = []
        for e in self.plan:
            v = e["sc"].get("voix")
            if v:
                n = entree(v["src"])
                ms = int(round(s(e["voix"]) * 1000))
                filtres.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{n}]")
                etiquettes.append(f"[v{n}]")
                parole.append((s(e["voix"]), s(e["voix"]) + v["duree"]))
            for b in e["sc"].get("sons") or []:
                n = entree(b["src"])
                debut = s(e["debut"]) + float(b.get("a", 0)) - float(b.get("avance", 0))
                coupe = max(0.0, -debut)
                ms = int(round(max(0.0, debut) * 1000))
                filtres.append(f"[{n}:a]atrim=start={coupe:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,"
                               f"volume={float(b.get('gain', 1)):.4f},adelay={ms}|{ms}[b{n}]")
                etiquettes.append(f"[b{n}]")
        if self.p.get("musique"):
            n = entree(self.p["musique"])
            vol = float(self.p.get("volume_musique") or 0.10)
            baisse = "+".join(f"between(t,{a - .27:.2f},{b + .27:.2f})" for a, b in parole) or "0"
            filtres.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,aloop=loop=-1:size=2000000000,atrim=0:{duree:.3f},"
                           f"volume='{vol}*if(gt({baisse},0),0.35,1)':eval=frame,afade=t=in:d=0.5,afade=t=out:st={max(0, duree - 1):.3f}:d=1[mu]")
            etiquettes.append("[mu]")
        if not etiquettes:
            raise ValueError("aucune piste audio")
        filtres.append("".join(etiquettes) + f"amix=inputs={len(etiquettes)}:normalize=0:duration=longest,atrim=0:{duree:.3f},"
                       f"apad=whole_dur={duree:.3f}[out]")
        # filtre passé en argument : -filter_complex_script n'existe plus dans le ffmpeg 8 d'imageio-ffmpeg sous Linux
        # (GitHub, 02-11/12/2026 : tous les Shorts Burkina repassaient sur Remotion, « Unrecognized option »)
        r = subprocess.run([ffmpeg, "-y", "-v", "error", *entrees, "-filter_complex", ";".join(filtres), "-map", "[out]",
                            "-ar", "48000", "-ac", "2", str(self.assets / "son.wav")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        if r.returncode != 0:
            raise RuntimeError(f"mixage impossible : {r.stderr[-800:]}")

    def ecrire(self, ffmpeg: str) -> dict:
        for e in self.plan:
            self.scene(e)
        outro = next((e for e in self.plan if e["sc"].get("type") == "outro"), None)
        fin = s(outro["debut"]) if outro else s(self.total)
        self.habillage(fin)
        n = self.soustitres(fin)
        self.son(ffmpeg)
        duree = s(self.total)
        (self.dir / "index.html").write_text(f"""<!doctype html>
<html lang="fr">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: {NOIR}; }}
      #root {{ width: 100%; height: 100%; position: relative; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{duree}" data-width="1080" data-height="1920">
{chr(10).join(self.hotes)}
      <audio id="son" src="assets/son.wav" data-start="0" data-duration="{duree}" data-track-index="4"></audio>
    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
""", encoding="utf-8")
        shutil.copy(POLICE, self.assets / "Anton-Regular.ttf")
        return {"duree": duree, "scenes": len(self.plan), "groupes": n}


RESSOURCES = Path(__file__).resolve().parent.parent / "motion" / "public" / "hyperframes"
LOGO = RESSOURCES / "logo-decide-media.jpg"
POLICE = RESSOURCES / "Anton-Regular.ttf"


def _cli() -> list[str]:
    for nom in ("hyperframes.cmd", "hyperframes"):
        if shutil.which(nom):
            return [shutil.which(nom)]
    npx = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    return [npx, "--yes", f"hyperframes@{VERSION_CLI}"]


def _chrome() -> str | None:
    for c in (os.environ.get("HYPERFRAMES_BROWSER_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
              "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium"):
        if c and Path(c).exists():
            return c
    return None


def rendre_hf(props: dict, public: Path, sortie: Path, journal=print, garder: Path | None = None) -> Path:
    """Rend le Short décrit par `props` (les mêmes que pour Remotion, médias sous `public`) en MP4 avec HyperFrames.
    `garder` : copie le projet HTML à cet endroit (essais). Lève une exception en cas d'échec."""
    import time
    from .sons import _ffmpeg
    ffmpeg = _ffmpeg()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:  # Windows : Chrome garde parfois un fichier ouvert
        projet = Path(d) / "short"
        info = Montage(props, public, projet).ecrire(ffmpeg)
        if garder:
            shutil.rmtree(garder, ignore_errors=True)
            shutil.copytree(projet, garder)
        env = dict(os.environ)
        chrome = _chrome()
        if chrome:
            env["HYPERFRAMES_BROWSER_PATH"] = chrome
        env["PATH"] = str(Path(ffmpeg).parent) + os.pathsep + env.get("PATH", "")
        sortie.parent.mkdir(parents=True, exist_ok=True)
        debut = time.monotonic()
        r = subprocess.run([*_cli(), "render", str(projet), "-o", str(sortie.resolve()), "--crf", "21", "--quiet"],
                           cwd=Path(d), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3000)
        if r.returncode != 0 or not sortie.exists():
            raise RuntimeError(f"rendu HyperFrames impossible (code {r.returncode}) : {(r.stderr + r.stdout)[-1500:]}")
        journal(f"    🎬 HyperFrames : {info['scenes']} scènes, {info['groupes']} groupes de sous-titres, "
                f"{info['duree']:.1f} s rendues en {time.monotonic() - debut:.0f} s")
    return sortie

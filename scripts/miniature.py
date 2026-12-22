"""Miniature YouTube 1280x720 (style adopté par Stéphane le 22/12/2026) : sujet découpé en noir et blanc, aplat de couleur,
titre épais en minuscules, une preuve tirée de la source.

python scripts/miniature.py --sujet DECOUPE.png --lignes "La règle" "a changé ?" --couleur orange --sortie F.jpg
    --loi "…tenir compte des différentes|*composantes sociologiques*|de la circonscription concernée."
 ou --recherche "variable d'ajustement" --resultat "0 résultat"   [--nomme "Mfoundi : Kamto écarté"]
--sujet : PNG à fond transparent (scripts/detourer.py). *mots* = surlignés au marqueur ; | = à la ligne.
Une citation se recopie mot pour mot ; « 0 résultat » seulement après une vraie recherche dans le texte.
"""
import argparse
import html
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

RACINE = Path(__file__).resolve().parent.parent
COULEURS = {"orange": "#ff5a00", "vert": "#0b7a45", "bleu": "#1746d1", "rouge": "#d3202a"}
CSS = """@font-face{font-family:M;src:url(%s);font-weight:100 900}
*{margin:0;box-sizing:border-box}body{width:1280px;height:720px;overflow:hidden;position:relative;background:#fff;font-family:M;color:#0a0a0a}
.a{position:absolute;white-space:nowrap}
.t{left:52px;top:52px;font-weight:900;letter-spacing:-.045em;line-height:.92;font-size:152px}
.p{left:56px;bottom:52px;width:690px}
.s{position:absolute;width:905px;left:606px;bottom:-6px;filter:grayscale(1) contrast(1.22) brightness(1.08) drop-shadow(5px 0 0 #fff) drop-shadow(-5px 0 0 #fff) drop-shadow(0 -5px 0 #fff) drop-shadow(0 18px 30px #0006)}
.l{font:500 47px/1.36 Georgia,serif;letter-spacing:-.01em;color:#8b8b8b;margin-bottom:78px}
mark{color:#0a0a0a;font-weight:700;background:linear-gradient(100deg,#ffd21f00 0,#ffd21f 2%%,#ffd21f 98%%,#ffd21f00);padding:.02em .16em;margin:0 -.16em}
.r{display:flex;align-items:center;gap:14px;width:660px;height:96px;border:4px solid #0a0a0a;border-radius:48px;padding:0 26px;font-weight:700;font-size:46px;letter-spacing:-.03em}
.z{font-weight:900;font-size:68px;letter-spacing:-.045em;line-height:1;color:#d92500;margin-top:20px}
.n{font-weight:800;font-size:44px;letter-spacing:-.03em;line-height:1;margin-top:26px}"""
LOUPE = ('<svg width=42 height=42 viewBox="0 0 42 42" fill=none stroke=#0a0a0a stroke-width=6 stroke-linecap=round>'
         '<circle cx=17 cy=17 r=13 /><path d="M27 27L38 38"/></svg>')
AJUSTE = """<script>document.fonts.load("900 50px M").then(()=>{const f=(e,l)=>{let t=parseFloat(getComputedStyle(e).fontSize);
while(e.scrollWidth>l&&t>20)e.style.fontSize=(t-=2)+"px"};f(document.querySelector(".t"),745);
document.querySelectorAll(".l,.n").forEach(e=>{e.style.width="max-content";let t=parseFloat(getComputedStyle(e).fontSize);while(e.offsetWidth>672&&t>20)e.style.fontSize=(t-=1)+"px"});
const q=document.querySelector(".q");if(q){let t=46;while(q.offsetWidth>550&&t>20)q.style.fontSize=(t-=1)+"px"}})</script>"""


def navigateur() -> str:
    for c in (os.environ.get("NAVIGATEUR"), shutil.which("google-chrome"), shutil.which("chromium"),
              r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if c and Path(c).exists():
            return c
    raise RuntimeError("aucun navigateur pour dessiner la miniature : renseigne NAVIGATEUR")


def page(sujet: str, lignes: list[str], couleur: str, loi: str = "", recherche: str = "", resultat: str = "", nomme: str = "") -> str:
    assert 1 <= len(lignes) <= 2 and 2 <= len(re.findall(r"[^\W_]+(?:['’][^\W_]+)?", " ".join(lignes))) <= 5, "2 à 5 mots, 2 lignes au plus"
    assert bool(loi) != bool(recherche), "une preuve et une seule : --loi ou --recherche"
    e = html.escape
    police = RACINE / "scripts/polices/Montserrat-wght.ttf"
    if loi:
        preuve = '<div class=l>' + re.sub(r"\*(.+?)\*", r"<mark>\1</mark>", e(loi)).replace("|", "<br>") + "</div>"
    else:
        preuve = f'<div class=r>{LOUPE}<span class=q>{e(recherche)}</span></div><div class=z>{e(resultat or "0 résultat")}</div>'
    if nomme:
        preuve += f"<div class=n>{e(nomme)}</div>"
    return (f'<meta charset=utf-8><style>{CSS % police.as_uri()}</style><body><div style="position:absolute;left:818px;top:0;width:470px;height:720px;'
            f'background:{COULEURS.get(couleur, couleur)}"></div><div class="a p">{preuve}</div><img class=s src="{Path(sujet).resolve().as_uri()}">'
            f'<div class="a t">{"<br>".join(map(e, lignes))}</div>{AJUSTE}')


def miniature(sortie: str, **k) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        f, png = Path(d) / "m.html", Path(d) / "m.png"
        f.write_text(page(**k), encoding="utf-8")
        subprocess.run([navigateur(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                        f"--user-data-dir={Path(d) / 'p'}", "--window-size=1400,900", "--virtual-time-budget=3000",
                        f"--screenshot={png}", f.as_uri()], capture_output=True, timeout=60)
        im = Image.open(png).convert("RGB").crop((0, 0, 1280, 720))
        im.save(sortie, quality=94)
    assert Path(sortie).stat().st_size < 2_000_000


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--sujet", required=True)
    p.add_argument("--sortie", required=True)
    p.add_argument("--lignes", nargs="+", required=True)
    p.add_argument("--couleur", default="orange")
    for a in ("loi", "recherche", "resultat", "nomme"):
        p.add_argument("--" + a, default="")
    miniature(**vars(p.parse_args()))

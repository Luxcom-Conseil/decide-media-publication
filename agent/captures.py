"""Captures d'écran des sources, pour les vidéos « récit » : la page que la rédaction a lue, le titre et la phrase qui porte
le chiffre, avec l'emplacement exact de chaque ligne pour que le surligneur passe dessus dans la vidéo.

Ce que la capture montre est la vraie page, en court : le nom du site, le titre, une phrase, avec la source et la date à
l'écran. Les photos de presse et les publicités de la page sont retirées (elles appartiennent à d'autres). Un site qui refuse
les robots est laissé de côté : aucune protection n'est contournée. Aucun bandeau de cookies n'est accepté, il est masqué.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

LARGEUR, HAUTEUR, ECHELLE = 540, 960, 2  # points de la page ; l'image fait 1080 pixels de large
BLOCAGE = re.compile(r"just a moment|attention required|access denied|captcha|are you (a )?(human|robot)|403|404|forbidden|not found|"
                     r"page introuvable|un instant", re.I)
NETTOYER = r"""() => {
  const re = /consent|cookie|gdpr|cmp|popup|pop-up|modal|newsletter|adsbygoogle|advert|publicit|sticky|onesignal|overlay|lightbox/i;
  for (const e of [...document.querySelectorAll('body *')]) {
    const s = getComputedStyle(e), id = (e.id || '') + ' ' + (typeof e.className === 'string' ? e.className : '');
    if (s.position === 'fixed' || s.position === 'sticky' || (re.test(id) && !e.querySelector('h1,article') && !e.closest('article p')))
      e.style.setProperty('display', 'none', 'important');
  }
  for (const e of document.querySelectorAll('img,picture,video,iframe,figure,ins,svg,canvas,embed')) {
    const r = e.getBoundingClientRect();
    if (r.width > 230 || r.height > 110 || ['IFRAME', 'VIDEO', 'INS', 'EMBED'].includes(e.tagName)) e.style.setProperty('display', 'none', 'important');
  }
  document.documentElement.style.overflow = 'visible'; document.body.style.overflow = 'visible';
}"""
CHERCHER = r"""(jetons) => {
  const net = (t) => t.replace(/[\u00a0\u202f\u2009]/g, ' ');
  const lignes = (n0, o0, n1, o1) => {
    const g = document.createRange(); g.setStart(n0, o0); g.setEnd(n1, o1);
    const L = [];
    for (const r of g.getClientRects()) {
      if (r.width < 4 || r.height < 6) continue;
      const y = r.top + scrollY, p = L[L.length - 1];
      if (p && Math.abs(p.y - y) < r.height * .6) { const d = Math.max(p.x + p.w, r.right); p.x = Math.min(p.x, r.left); p.w = d - p.x; p.h = Math.max(p.h, r.height); }
      else L.push({x: r.left, y, w: r.width, h: r.height});
    }
    return L;
  };
  const noeuds = (e) => { const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT), N = []; while (w.nextNode()) N.push(w.currentNode); return N; };
  const zone = (e, a, b) => { // caractères a..b du texte de l'élément
    let t = 0, n0, o0, n1, o1;
    for (const n of noeuds(e)) { const l = n.data.length; if (n0 === undefined && a < t + l) { n0 = n; o0 = a - t; } if (b <= t + l) { n1 = n; o1 = b - t; break; } t += l; }
    return n0 && n1 ? lignes(n0, o0, n1, o1) : [];
  };
  const visible = (e) => { const r = e.getBoundingClientRect(); return r.width > 120 && r.height > 8; };
  let titre = null;
  const H = [...document.querySelectorAll('h1,h2')].filter((e) => visible(e) && e.textContent.trim().length > 14);
  const h = H.find((e) => e.tagName === 'H1') || H[0];
  if (h) { const t = h.textContent; titre = {texte: net(t).trim().replace(/\s+/g, ' '), lignes: zone(h, t.search(/\S/), t.trimEnd().length)}; }
  const trouves = jetons.map((J) => {
    let mieux = null;
    for (const e of document.querySelectorAll('p,li,td,blockquote,h2,h3')) {
      if (!visible(e) || e.querySelector('p,li')) continue;
      const brut = e.textContent, t = net(brut).toLowerCase();
      const re = /[^.!?]+(?:[.!?](?=\S)[^.!?]*)*[.!?]?/g; let m;
      while ((m = re.exec(t))) {
        const n = J.filter((j) => { const k = m[0].indexOf(j); return k >= 0 && !/\d/.test(m[0][k - 1] || '') && !/\d/.test(m[0][k + j.length] || ''); }).length;
        if (n && m[0].trim().length > 25 && m[0].length < 330 && (!mieux || n > mieux.n)) mieux = {n, e, a: m.index + m[0].search(/\S/), b: m.index + m[0].trimEnd().length};
      }
    }
    return mieux ? {n: mieux.n, texte: net(mieux.e.textContent.slice(mieux.a, mieux.b)).replace(/\s+/g, ' '), lignes: zone(mieux.e, mieux.a, mieux.b)} : null;
  });
  return {titre, trouves, hauteur: document.documentElement.scrollHeight, fond: getComputedStyle(document.body).backgroundColor};
}"""


def jetons(texte: str) -> list[str]:
    """Nombres précis d'une phrase (« 9 732,2 », « 10,4 ») : ce qu'on cherche dans la page. Pas les années ni les petits nombres."""
    t = re.sub("[\u00a0\u202f\u2009]", " ", texte or "").lower()
    out = []
    for m in re.finditer(r"\d{1,3}(?: \d{3})+(?:,\d+)?|\d+(?:,\d+)?", t):
        n = m.group(0)
        if "," in n or " " in n or (len(n) >= 2 and not re.fullmatch(r"(19|20)\d\d", n)):
            out.append(n)
    return list(dict.fromkeys(out))


def capturer(sources: list[dict], phrases: list[str], dossier: Path, journal=print) -> list[dict]:
    """Pour chaque source lisible : {"publisher", "date", "domaine", "titre": vue, "phrases": {k: vue}}, une vue étant
    {"src", "W", "H", "lignes": [{x, y, w, h}], "texte"} en pixels de l'image. Liste vide si aucun navigateur."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        journal("      · captures : navigateur absent")
        return []
    voulus = [jetons(p) for p in phrases]
    out = []
    try:
        with sync_playwright() as pw:
            nav = pw.chromium.launch(channel="chrome")
            ctx = nav.new_context(viewport={"width": LARGEUR, "height": HAUTEUR}, device_scale_factor=ECHELLE, locale="fr-FR")
            for n, s in enumerate(sources[:4]):
                url = str(s.get("url") or "")
                domaine = urlparse(url).netloc.removeprefix("www.")
                if not url.startswith("http") or url.lower().endswith(".pdf"):
                    continue
                page = ctx.new_page()
                try:
                    r = page.goto(url, timeout=25000, wait_until="domcontentloaded")
                    page.wait_for_timeout(1500)
                    if not r or r.status >= 400 or BLOCAGE.search(page.title() or ""):
                        raise RuntimeError(f"page refusée ({r.status if r else '?'})")
                    page.evaluate(NETTOYER)
                    page.wait_for_timeout(250)
                    vu = page.evaluate(CHERCHER, voulus)
                    if not vu["titre"] or not vu["titre"]["lignes"]:
                        raise RuntimeError("titre introuvable")

                    def vue(z: dict, nom: str) -> dict:
                        ys = [q["y"] for q in z["lignes"]]
                        haut = max(0, min(ys) - 620)  # de quoi faire défiler la page jusqu'à la phrase
                        h = min(1500, vu["hauteur"] - haut)
                        f = dossier / f"capture-{n}-{nom}.jpg"
                        page.screenshot(path=str(f), type="jpeg", quality=88, full_page=True, animations="disabled",
                                        clip={"x": 0, "y": haut, "width": LARGEUR, "height": h})
                        return {"src": f"{dossier.name}/{f.name}", "W": LARGEUR * ECHELLE, "H": round(h * ECHELLE), "texte": z["texte"],
                                "lignes": [{"x": round(q["x"] * ECHELLE), "y": round((q["y"] - haut) * ECHELLE),
                                            "w": round(q["w"] * ECHELLE), "h": round(q["h"] * ECHELLE)} for q in z["lignes"][:9]]}
                    out.append({"publisher": s.get("publisher") or domaine, "domaine": domaine, "date": s.get("published_at"),
                                "titre": vue(vu["titre"], "titre"),
                                "phrases": {k: vue(z, f"p{k}") for k, z in enumerate(vu["trouves"]) if z and z["lignes"]}})
                except Exception as e:
                    journal(f"      · capture {domaine} : {str(e).splitlines()[0][:90]}")
                finally:
                    page.close()
            nav.close()
    except Exception as e:  # une capture manquante n'empêche jamais la vidéo
        journal(f"      · captures indisponibles : {str(e).splitlines()[0][:120]}")
    if out:
        journal(f"      📸 {len(out)} source(s) capturée(s), {sum(len(c['phrases']) for c in out)} phrase(s) retrouvée(s)")
    return out

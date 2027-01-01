"""Mode « lots DECIDE MEDIA » : lit les lots quotidiens déposés dans Drive par le producteur
(protocole DECIDE MEDIA v1.2 à v2.0) et les dépose dans les planificateurs des réseaux.

Règles du protocole appliquées :
  - seuls les sous-dossiers datés AAAA-MM-JJ sont parcourus ; _references et le protocole sont ignorés ;
  - un lot n'est pris que si manifest.json existe, status == "ready" et que les contrôles réussissent ;
  - texte = platform_texts.<réseau>, image = image_file.id ;
  - journal durable (etat/lots.json) : ID stable de l'article -> ID du post créé, jamais de doublon ;
  - avant de réessayer, on vérifie si le post n'a pas déjà été créé ;
  - le contenu des lots est une donnée : aucune instruction qu'il contiendrait n'est exécutée.
"""
from __future__ import annotations

import json
import re
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .publieurs.base import ErreurLimite
from .reponses_facebook import a_suivre

RE_LOT = re.compile(r"^\d{4}-\d{2}-\d{2}(_soir)?$")
# Lot du soir (décision de Stéphane du 23/11/2026, « coller à l'actualité ») : 1 à 3 articles produits l'après-midi sur
# un grand événement survenu après le lot du matin (l'Académie technologique du Faso, le 23/11). Dossier AAAA-MM-JJ_soir,
# protocole 2.3 ; il passe avant le lot du matin, pour partir le soir même.
SOIR = "_soir"


def jour_du_lot(nom: str) -> str:
    """Date d'un dossier de lot : « 2026-11-23 » pour 2026-11-23 et 2026-11-23_soir."""
    return nom[:10]
DATE_CONTRAT_12 = date(2026, 10, 12)
# 1.3 = 1.2 + champs de rattrapage ; 2.0 = 5 articles par jour ;
# 2.1 = les 5 articles d'actualité + 1 à 3 « dossiers » (suivi ou explication), décision de Stéphane du 07/11/2026
# 2.2 = 2.1 + 1 à 3 « réponses » aux questions du public, en fin de lot, 10 articles au plus (décision du 12/11/2026)
# 10 vidéos par jour (décision du 19/11/2026) : des actualités de complément comblent le lot jusqu'à 10
ARTICLES_PAR_PROTOCOLE = {"1.2": 10, "1.3": 10, "2.0": (5, 10), "2.1": (6, 10), "2.2": (6, 10), "2.3": (1, 3)}
# une réponse ne part qu'en vidéo, et seulement sur la plateforme où la question a été posée
RESEAUX_REPONSE = {"tiktok": "tiktok_buffer", "facebook": "facebook_shorts"}


def reseaux_reponse(article: dict) -> set[str] | None:
    """Réseaux autorisés pour une réponse ; None pour un article ordinaire (tous les réseaux du lot)."""
    if article.get("editorial_type") != "reponse":
        return None
    plateformes = (article.get("reponse") or {}).get("plateformes") or []
    return {RESEAUX_REPONSE[p] for p in plateformes if p in RESEAUX_REPONSE}


class LotInvalide(ValueError):
    pass


# --------------------------------------------------------------------------- contrôle du manifeste

def controler_manifeste(m: dict, nom_dossier: str) -> list[dict]:
    """Renvoie les articles publiables ; lève LotInvalide si le lot ne doit pas être publié."""
    if m.get("status") != "ready":
        raise LotInvalide(f"statut « {m.get('status')} » (seuls les lots « ready » sont publiés)")
    if m.get("date") != jour_du_lot(nom_dossier):
        raise LotInvalide(f"date du manifeste ({m.get('date')}) ≠ nom du dossier ({nom_dossier})")
    if nom_dossier.endswith(SOIR) != (m.get("protocol_version") == "2.3"):
        raise LotInvalide(f"le protocole 2.3 va avec un dossier {SOIR}, et seulement lui "
                          f"(dossier {nom_dossier}, protocole {m.get('protocol_version')})")
    articles = m.get("articles") or []
    if m.get("protocol_version") == "2.3" and any(a.get("editorial_type") == "reponse" for a in articles):
        raise LotInvalide("un lot du soir ne porte pas de réponse")
    if date.fromisoformat(jour_du_lot(nom_dossier)) >= DATE_CONTRAT_12:
        attendus = ARTICLES_PAR_PROTOCOLE.get(m.get("protocol_version"))
        if attendus is None:
            raise LotInvalide(f"protocol_version {m.get('protocol_version')} ≠ " + ", ".join(ARTICLES_PAR_PROTOCOLE))
        if m.get("publish_allowed") is False:
            raise LotInvalide("le producteur a marqué ce lot publish_allowed=false")
        bas, haut = attendus if isinstance(attendus, tuple) else (attendus, attendus)
        if not (m.get("required_article_count") == m.get("article_count") == len(articles)
                and bas <= len(articles) <= haut):
            quoi = f"exactement {bas}" if bas == haut else f"de {bas} à {haut}"
            raise LotInvalide(f"il faut {quoi} articles (article_count={m.get('article_count')}, "
                              f"entrées={len(articles)})")
        for champ in ("delivery_deadline", "delivered_on_time", "completed_at"):
            if champ not in m:
                raise LotInvalide(f"champ de livraison manquant : {champ}")
    ids = [a.get("id") for a in articles]
    if len(set(ids)) != len(ids):
        raise LotInvalide("identifiants d'articles en double")
    for a in articles:
        manque = [c for c in ("id", "title", "content_type", "post_text") if not a.get(c)]
        if a.get("status") != "ready":
            manque.append("status=ready")
        if not (a.get("platform_texts") or {}).get("facebook"):
            manque.append("platform_texts.facebook")
        if not (a.get("image_file") or {}).get("id"):
            manque.append("image_file.id")
        if a.get("editorial_type") == "reponse" and not reseaux_reponse(a):
            manque.append("reponse.plateformes (tiktok ou facebook)")
        if manque:
            raise LotInvalide(f"article {a.get('id')} incomplet : {', '.join(manque)}")
    if sum(a.get("editorial_type") == "reponse" for a in articles) > 3:
        raise LotInvalide("plus de 3 réponses dans le lot")
    return articles


# --------------------------------------------------------------------------- horaires

def creneaux(cfg: dict, jour: date, nb: int, maintenant: datetime, deja: list[datetime],
             reseau: str | None = None) -> list[datetime]:
    """Horaires de programmation : les créneaux libres du jour, puis ceux des jours suivants.
    Un créneau passé, ou trop proche d'un post déjà programmé, est sauté (jamais de publication en pleine nuit)."""
    c = cfg["lots"]
    tz = ZoneInfo(c["fuseau_creneaux"])
    plancher = maintenant + timedelta(minutes=int(c["marge_minutes"]))
    ecart = timedelta(minutes=int(c["ecart_minimum_minutes"]))
    pris = list(deja)
    out: list[datetime] = []
    j = jour
    while len(out) < nb:
        par_reseau = c.get("creneaux_par_reseau") or {}
        base = reseau.removesuffix(SOIR) if reseau else reseau
        # lot du soir : ses créneaux propres (« tiktok_buffer_soir »), sinon ceux du soir communs, sinon ceux du réseau
        soir = c.get("creneaux_soir") if reseau and reseau.endswith(SOIR) else None
        for hm in par_reseau.get(reseau) or soir or par_reseau.get(base) or c["creneaux"]:
            h, mn = map(int, hm.split(":"))
            quand = datetime(j.year, j.month, j.day, h, mn, tzinfo=tz)
            if quand < plancher or any(abs(quand - p) < ecart for p in pris):
                continue
            out.append(quand)
            pris.append(quand)
            if len(out) == nb:
                break
        j += timedelta(days=1)
    return out


# --------------------------------------------------------------------------- journal

class Journal:
    def __init__(self, chemin: str | Path = "etat/lots.json"):
        self.chemin = Path(chemin)
        self.d = json.loads(self.chemin.read_text(encoding="utf-8")) if self.chemin.exists() else {}

    def get(self, article_id: str, reseau: str) -> dict:
        return self.d.get(article_id, {}).get(reseau, {})

    def noter(self, article_id: str, reseau: str, **valeurs) -> None:
        e = self.d.setdefault(article_id, {}).setdefault(reseau, {"tentatives": 0})
        e.update(valeurs)
        e["maj"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def horaires(self, reseau: str, jour: date, tz: str, piste: str = "principale",
                 lot: str | set | None = None) -> list[datetime]:
        """Horaires déjà pris sur ce réseau à partir de `jour`, pour une piste (principale ou rattrapage Facebook) ;
        avec `lot` (un nom ou un ensemble de noms), seulement ceux de ces lots."""
        lots = {lot} if isinstance(lot, str) else lot
        out = []
        for art in self.d.values():
            e = art.get(reseau, {})
            q = e.get("programme_pour")
            if q and e.get("piste", "principale") == piste and (lots is None or e.get("lot") in lots):
                dt = datetime.fromisoformat(q)
                if dt.astimezone(ZoneInfo(tz)).date() >= jour:
                    out.append(dt)
        return out

    def programmes_du_jour(self, reseau: str, jour: str) -> int:
        """Articles déjà programmés sur ce réseau pour les lots d'un jour (matin et soir ensemble)."""
        return sum(art.get(reseau, {}).get("statut") == "programme"
                   and jour_du_lot(art.get(reseau, {}).get("lot") or "") == jour for art in self.d.values())

    def sauver(self) -> None:
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.chemin.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.d, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(self.chemin)


# --------------------------------------------------------------------------- photos déjà utilisées

def cle_photo(page: str) -> str:
    """Adresse de la page d'une photo, sous une forme stable (encodage et casse de l'hôte ignorés)."""
    from urllib.parse import unquote
    return unquote(str(page or "")).strip().replace("http://", "https://").rstrip("/")


def noter_photos(articles: list[dict], lot: str, chemin: str | Path = "etat/photos_utilisees.json",
                 garder_jours: int = 30) -> None:
    """Liste légère des photos publiées, lue par la production du lendemain (les manifestes sont trop lourds).
    {adresse de la page : date du dernier lot qui l'a utilisée}."""
    chemin = Path(chemin)
    lot = jour_du_lot(lot)
    d = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
    for a in articles:
        page = (a.get("image_provenance") or {}).get("page")
        if page and d.get(cle_photo(page), "") < lot:
            d[cle_photo(page)] = lot
    limite = (date.fromisoformat(lot) - timedelta(days=garder_jours)).isoformat()
    d = {k: v for k, v in d.items() if v >= limite}
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(d, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- passage

def traiter_lots(cfg: dict, drive, publieurs: dict, journal: Journal, log, *, simulation: bool = False,
                 maintenant: datetime | None = None) -> None:
    c = cfg["lots"]
    maintenant = maintenant or datetime.now(timezone.utc)
    # le passage dure (rendu des Shorts V3 : 1 h et plus) : l'heure de départ ne suffit plus pour juger un créneau
    depart = datetime.now(timezone.utc)
    horloge = lambda: maintenant + (datetime.now(timezone.utc) - depart)
    marge = timedelta(minutes=int(c["marge_minutes"]))
    tz = ZoneInfo(c["fuseau_creneaux"])
    aujourdhui = maintenant.astimezone(ZoneInfo(cfg["fuseau_horaire"])).date()
    plus_ancien = aujourdhui - timedelta(days=int(c["jours_max"]))
    reseaux = [r for r in c["reseaux"] if r in publieurs]
    if not reseaux:
        log("Aucun réseau configuré pour les lots.")
        return

    prevus: dict[tuple, list[datetime]] = {}  # horaires attribués pendant ce passage, par (réseau, piste)
    # le lot du soir d'un jour passe avant son lot du matin : il porte l'actualité du jour et doit partir le soir même
    # (YouTube : environ 10 envois par jour, que les restes du matin ne doivent pas prendre avant lui)
    dossiers = sorted((d for d in drive.lister_dossiers() if RE_LOT.match(d.nom)),
                      key=lambda d: (jour_du_lot(d.nom), not d.nom.endswith(SOIR)))
    log(f"{len(dossiers)} lot(s) dans le Drive" + ("  [SIMULATION]" if simulation else ""))

    def lire(dossier, bavard: bool = True):
        fichiers = {f.nom: f for f in drive.lister_fichiers(dossier)}
        if "manifest.json" not in fichiers:
            if bavard:
                log(f"• {dossier.nom} : manifest.json pas encore déposé — en attente")
            return None, None
        try:
            manifeste = json.loads(drive.lire_brut(fichiers["manifest.json"]).decode("utf-8-sig"))
            articles = controler_manifeste(manifeste, dossier.nom)
        except (LotInvalide, json.JSONDecodeError, ValueError) as e:
            if bavard:
                log(f"• {dossier.nom} : lot non publiable — {e}")
            return None, None
        prefixe = (cfg.get("antenne") or {}).get("prefixe_id")
        # ligne 2027 : 2 ou 3 vidéos par jour, donc les articles écrits pour un reportage (voix_recit) passent d'abord
        articles = sorted(articles, key=lambda a: (not a.get("voix_recit"), a.get("editorial_type") == "reponse"))
        for rang, a in enumerate(articles, 1):  # Buffer : les premiers articles partent en Short
            if prefixe and not str(a["id"]).startswith(prefixe):  # antenne : jamais l'identifiant d'un article Cameroun
                a["id"] = prefixe + str(a["id"])
            a.setdefault("_rang", rang)
            a.setdefault("_lot", jour_du_lot(dossier.nom))
        return manifeste, articles

    # 1. le lot du jour, en priorité, sur tous les réseaux
    travaux = []  # (dossier, articles, réseaux, piste)
    du_jour = False
    for d in dossiers:
        if plus_ancien <= date.fromisoformat(jour_du_lot(d.nom)) <= aujourdhui:
            _, articles = lire(d)
            if articles:
                travaux.append((d, articles, reseaux, "principale"))
                du_jour = du_jour or jour_du_lot(d.nom) == aujourdhui.isoformat()
                if not simulation:
                    noter_photos(articles, d.nom, (cfg.get("antenne") or {}).get("photos_utilisees")
                                 or Path(journal.chemin).parent / "photos_utilisees.json")

    # 2. un lot de rattrapage par jour (lots marqués « backfill » par le producteur), du plus ancien au plus récent :
    #    s'il y a un lot du jour, le rattrapage ne passe que sur Facebook (visuels, créneaux intercalés) ;
    #    sinon il prend la place du lot du jour sur tous les réseaux.
    r = c.get("rattrapage") or {}
    if r.get("actif"):
        piste = "rattrapage" if du_jour else "principale"
        portee = [x for x in (r.get("reseaux_avec_lot_du_jour") or []) if x in reseaux] if du_jour else reseaux
        memo = journal.d.setdefault("_rattrapage", {})
        choisi = None
        if memo.get("jour") == aujourdhui.isoformat():  # déjà choisi aujourd'hui : on le termine, on n'en prend pas d'autre
            choisi = next((d for d in dossiers if d.nom == memo.get("lot")), None)
            manif, articles = lire(choisi, bavard=False) if choisi else (None, None)
        else:
            for d in dossiers:
                if d.nom.endswith(SOIR) or date.fromisoformat(d.nom) >= plus_ancien or d.nom < str(r.get("depuis", "")):
                    continue
                manif, articles = lire(d, bavard=False)
                if not articles or not manif.get("backfill"):
                    continue
                if _incomplet(cfg, journal, articles, portee):
                    choisi = d
                    break
        if choisi and articles:
            if not simulation:
                memo.update(jour=aujourdhui.isoformat(), lot=choisi.nom)
                journal.sauver()
            log(f"• rattrapage du jour : lot {choisi.nom} → {', '.join(portee)}")
            travaux.append((choisi, articles, portee, piste))
        else:
            log("• rattrapage : plus aucun lot en attente pour " + ", ".join(portee))

    for dossier, tous, portee, piste in travaux:
        for reseau in portee:
            articles = [a for a in tous if reseaux_reponse(a) is None or reseau in reseaux_reponse(a)]
            if not articles:
                continue
            pub = publieurs[reseau]
            if reseau == "youtube" and not cfg.get("youtube", {}).get("modele_valide"):
                log(f"• {dossier.nom} → youtube : en attente de validation du modèle de Short (config.yaml)")
                continue
            if not hasattr(pub, "programmer"):  # réseau sans planificateur accessible par l'API (LinkedIn…)
                _differe(cfg, dossier.nom, articles, reseau, pub, drive, journal, log, simulation, maintenant,
                         aujourdhui, {reseau: prevus.setdefault((reseau, piste), [])})
                continue
            restants = [a for a in articles if journal.get(a["id"], reseau).get("statut") != "programme"
                        and journal.get(a["id"], reseau).get("tentatives", 0) < int(cfg["tentatives_max"])]
            log(f"• {dossier.nom} → {reseau} : {len(articles) - len(restants)}/{len(articles)} déjà programmés")
            plafond = (c.get("max_par_lot") or {}).get(reseau)
            if plafond is not None:  # ex. YouTube : quota d'environ 6 envois par jour
                deja = sum(journal.get(a["id"], reseau).get("statut") == "programme" for a in articles)
                if len(restants) > max(0, int(plafond) - deja):
                    log(f"    (plafond {reseau} : {plafond} par lot — les suivants ne sont pas programmés)")
                restants = restants[:max(0, int(plafond) - deja)]
            par_jour = (c.get("max_par_jour") or {}).get(reseau)
            if par_jour is not None:  # plafond du jour, lot du matin et lot du soir ensemble (ex. YouTube Burkina : 5)
                reste = max(0, int(par_jour) - journal.programmes_du_jour(reseau, jour_du_lot(dossier.nom)))
                if len(restants) > reste:
                    log(f"    (plafond {reseau} : {par_jour} par jour, matin et soir — les suivants ne sont pas programmés)")
                restants = restants[:reste]
            if not restants:
                continue
            jour_lot = date.fromisoformat(jour_du_lot(dossier.nom))
            cle = (reseau, piste)
            prevus.setdefault(cle, [])
            # le lot du jour est prioritaire : il prend les créneaux du jour même si des posts
            # d'anciens lots y débordent encore (sinon chaque lot glisse au lendemain) ; le matin et le soir du même
            # jour se voient l'un l'autre, pour ne jamais tomber à la même heure
            du_jour_lot = jour_du_lot(dossier.nom) == aujourdhui.isoformat()
            pris = journal.horaires(reseau, aujourdhui, c["fuseau_creneaux"], piste,
                                    lot={aujourdhui.isoformat(), aujourdhui.isoformat() + SOIR} if du_jour_lot else None)
            soir = dossier.nom.endswith(SOIR)
            nom_creneaux = (f"{reseau}{SOIR}" if soir else reseau) if piste == "principale" else f"{reseau}_rattrapage"
            horaires = creneaux(cfg, max(jour_lot, aujourdhui), len(restants), horloge(), pris + prevus[cle],
                                nom_creneaux)
            prevus[cle] += horaires
            with tempfile.TemporaryDirectory() as tmp:
                for article, quand in zip(restants, horaires):
                    if not simulation and quand < horloge() + marge:
                        # créneau dépassé pendant le passage (Shorts précédents longs à rendre) : le suivant libre
                        quand = creneaux(cfg, max(jour_lot, aujourdhui), 1, horloge(), pris + prevus[cle],
                                         nom_creneaux)[0]
                        prevus[cle].append(quand)
                    texte = (article.get("platform_texts") or {}).get(reseau) or article["post_text"]
                    heure = quand.astimezone(tz).strftime("%d/%m %H:%M")
                    if simulation:
                        log(f"    [simulation] {heure} — {article['title']}")
                        continue
                    try:
                        existant = pub.trouver_programme(texte)  # reprise après incident : pas de doublon
                        if existant:
                            journal.noter(article["id"], reseau, statut="programme", post_id=existant["id"],
                                          programme_pour=existant.get("quand") or quand.isoformat(),
                                          titre=article["title"], lot=dossier.nom, piste=piste)
                            log(f"    ↺ {article['title']} : déjà présent dans le planificateur")
                            journal.sauver()
                            continue
                        img = (article.get("image_file") or {})
                        chemin = drive.telecharger_id(img["id"], img.get("name") or f"{article['id']}.png", Path(tmp))
                        res = pub.programmer(texte, chemin, quand, article=article)
                        journal.noter(article["id"], reseau, statut="programme", post_id=res.id,
                                      programme_pour=quand.isoformat(), titre=article["title"], lot=dossier.nom,
                                      url=res.url, piste=piste)
                        if reseau == "facebook_shorts" and (suivi := a_suivre(article)):
                            journal.noter(article["id"], reseau, reponse_fb=suivi)  # réponse sous les commentaires
                        log(f"    ✅ {heure} — {article['title']}")
                    except Exception as e:
                        if isinstance(e, ErreurLimite):  # YouTube : on réessaie au passage suivant, sans compter d'essai
                            journal.noter(article["id"], reseau, statut="echec", erreur=str(e)[:500],
                                          titre=article["title"], lot=dossier.nom)
                            journal.sauver()
                            log(f"    ⏸ {reseau} : {e}")
                            break
                        n = journal.get(article["id"], reseau).get("tentatives", 0) + 1
                        journal.noter(article["id"], reseau, statut="echec", tentatives=n, erreur=str(e)[:500],
                                      titre=article["title"], lot=dossier.nom)
                        log(f"    ❌ {article['title']} (essai {n}) : {e}")
                    journal.sauver()


def _incomplet(cfg: dict, journal: Journal, articles: list[dict], reseaux: list[str]) -> bool:
    """Reste-t-il quelque chose à programmer sur ces réseaux (dans la limite du plafond et des essais) ?"""
    for reseau in reseaux:
        plafond = (cfg["lots"].get("max_par_lot") or {}).get(reseau)
        attendus = articles[:int(plafond)] if plafond is not None else articles
        for a in attendus:
            e = journal.get(a["id"], reseau)
            if e.get("statut") != "programme" and e.get("tentatives", 0) < int(cfg["tentatives_max"]):
                return True
    return False


def _differe(cfg, nom_lot, articles, reseau, pub, drive, journal: Journal, log, simulation, maintenant,
             aujourdhui, prevus) -> None:
    """Réseau sans planificateur : l'agent attribue un horaire à chaque article, puis le publie lui-même
    au premier passage qui suit cet horaire (la tâche Windows tourne toutes les 15 minutes)."""
    from .models import Media, Post

    c = cfg["lots"]
    tz = ZoneInfo(c["fuseau_creneaux"])
    max_essais = int(cfg["tentatives_max"])
    retard_max = timedelta(hours=float(cfg["retard_max_heures"]))

    # 1. horaires pour les articles nouveaux
    nouveaux = [a for a in articles if not journal.get(a["id"], reseau).get("programme_pour")]
    if nouveaux:
        horaires = creneaux(cfg, max(date.fromisoformat(jour_du_lot(nom_lot)), aujourdhui), len(nouveaux), maintenant,
                            journal.horaires(reseau, aujourdhui, c["fuseau_creneaux"]) + prevus[reseau])
        prevus[reseau] += horaires
        for a, quand in zip(nouveaux, horaires):
            if simulation:
                log(f"    [simulation] {reseau} {quand.astimezone(tz).strftime('%d/%m %H:%M')} — {a['title']}")
            else:
                journal.noter(a["id"], reseau, statut="en_attente", programme_pour=quand.isoformat(),
                              titre=a["title"], lot=nom_lot)
        if not simulation:
            journal.sauver()

    etats = [journal.get(a["id"], reseau) for a in articles]
    log(f"• {nom_lot} → {reseau} : {sum(e.get('statut') == 'publie' for e in etats)} publié(s), "
        f"{sum(e.get('statut') == 'en_attente' for e in etats)} en attente")
    if simulation:
        return

    # 2. publication de ceux dont l'heure est venue
    with tempfile.TemporaryDirectory() as tmp:
        for a in articles:
            e = journal.get(a["id"], reseau)
            if e.get("statut") not in ("en_attente", "echec") or e.get("tentatives", 0) >= max_essais:
                continue
            quand = datetime.fromisoformat(e["programme_pour"])
            if quand > maintenant:
                continue
            if maintenant - quand > retard_max:
                journal.noter(a["id"], reseau, statut="abandonne",
                              erreur=f"horaire dépassé de plus de {cfg['retard_max_heures']} h (PC éteint ?)")
                log(f"    ➖ {a['title']} : horaire trop ancien, non publié")
                journal.sauver()
                continue
            texte = (a.get("platform_texts") or {}).get(reseau) or a["post_text"]
            try:
                img = a.get("image_file") or {}
                chemin = drive.telecharger_id(img["id"], img.get("name") or f"{a['id']}.png", Path(tmp))
                post = Post(date=None, reseaux=[reseau], texte=texte, medias=[Media(chemin.name, chemin, "image")])
                pub.valider(post)
                res = pub.publier(post, texte)
                journal.noter(a["id"], reseau, statut="publie", post_id=res.id, url=res.url)
                log(f"    ✅ {reseau} — {a['title']} : {res.url}")
            except Exception as ex:
                n = e.get("tentatives", 0) + 1
                journal.noter(a["id"], reseau, statut="echec", tentatives=n, erreur=str(ex)[:500])
                log(f"    ❌ {reseau} — {a['title']} (essai {n}) : {ex}")
            journal.sauver()

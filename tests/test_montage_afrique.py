"""Montage Afrique (demande de Stéphane du 23/11/2026) : drapeau, carte d'ouverture, photos du pays, portraits, accroche.
Le Cameroun et le Burkina (sans DECIDE_ANTENNE=afrique) ne changent pas."""
import json

import pytest

from agent import gabarit_v3 as g


def _scenes():
    return [{"type": "accroche"}, {"type": "explication", "illustration": {"type": "photo"}},
            {"type": "explication", "illustration": {"type": "pourcent"}}]


def test_drapeaux_des_54_pays_et_de_l_ua():
    from pathlib import Path
    index = json.loads((g.DRAPEAUX / "index.json").read_text(encoding="utf-8"))
    assert len(index) == 55 and all(e["licence"] == "Public domain" for e in index.values())
    assert all((g.DRAPEAUX / e["fichier"]).exists() for e in index.values())
    assert g.drapeau_de("Égypte") == "drapeaux/egypte.png"
    assert g.drapeau_de("Côte d'Ivoire") and g.drapeau_de("RD Congo") and g.drapeau_de("Afrique")
    assert g.drapeau_de("Atlantide") is None


def test_ouverture_pays_met_carte_et_drapeau_apres_l_accroche():
    sc = _scenes()
    g.ouverture_pays(sc, {"country": "Égypte"}, "drapeaux/egypte.png", lambda *_: None)
    assert sc[1]["illustration"] == {"type": "carte", "texte": "Égypte"} and sc[1]["drapeau"] == "drapeaux/egypte.png"
    assert sc[2]["illustration"]["type"] == "pourcent"  # un dessin chiffré n'est pas écrasé


def test_ouverture_pays_garde_un_dessin_chiffre():
    sc = [{"type": "accroche"}, {"type": "explication", "illustration": {"type": "pile"}},
          {"type": "explication", "illustration": {"type": "photo"}}]
    g.ouverture_pays(sc, {"country": "Kenya"}, None, lambda *_: None)
    assert sc[1]["illustration"]["type"] == "pile" and sc[2]["illustration"]["type"] == "carte"


def test_portrait_jamais_pour_un_fait_negatif(monkeypatch, tmp_path):
    (tmp_path / "index.json").write_text(json.dumps([{"nom": "Paul Kagame", "variantes": [], "fichier": "x.jpg", "credit": "c"}]),
                                         encoding="utf-8")
    monkeypatch.setattr(g, "PORTRAITS", tmp_path)
    assert [e["nom"] for e in g.portraits_cites({"title": "", "body": "Paul Kagame a inauguré le pont."})] == ["Paul Kagame"]
    assert g.portraits_cites({"title": "", "body": "Paul Kagame est accusé par un rapport."}) == []


def test_secours_afrique_ouvre_sur_la_phrase_du_chiffre(monkeypatch):
    art = {"title": "T", "etiquette_chiffre": {"texte": "2,3 milliards"},
           "body": "Le FMI et l'Égypte ont conclu un accord sur le dernier examen du programme. "
                   "L'Égypte recevrait environ 2,3 milliards de dollars si le conseil approuve. Rien n'est versé pour l'instant.",
           "accroche_appui": "L'Égypte recevrait environ 2,3 milliards de dollars si le conseil approuve."}
    monkeypatch.setenv("DECIDE_ANTENNE", "afrique")
    assert g.script_secours(art)["scenes"][0]["dit"].startswith("L'Égypte recevrait")
    monkeypatch.delenv("DECIDE_ANTENNE")
    assert g.script_secours(art)["scenes"][0]["dit"].startswith("Le FMI")  # Cameroun et Burkina : comme avant


def test_sans_antenne_afrique_rien_ne_change(monkeypatch):
    monkeypatch.delenv("DECIDE_ANTENNE", raising=False)
    assert not g.antenne_afrique()


def test_photos_du_pays_meme_sans_photo_d_article_en_banque(monkeypatch, tmp_path):
    """Couverture TikTok du 24/11/2026 : la photo de l'article hors banque ne laisse plus l'accroche sans photo."""
    from pathlib import Path
    from agent import medias_commons
    monkeypatch.setenv("DECIDE_ANTENNE", "afrique")
    monkeypatch.setattr(medias_commons, "BANQUE", Path(g.MOTION.parent / "banque_photos_af"))
    art = {"country": "Kenya", "image_provenance": {"page": "https://commons.wikimedia.org/wiki/File:Inconnue.jpg"}}
    photos = g.photos_du_sujet(art, tmp_path, set(), recentes={})
    assert photos and len(photos) <= g.PHOTOS_PAR_SHORT
    assert isinstance(g.photos_du_sujet({"country": "Atlantide", "image_provenance": art["image_provenance"]}, tmp_path, set(),
                                        recentes={}), list)  # pays sans photo : la couverture prend le grand drapeau
    monkeypatch.delenv("DECIDE_ANTENNE")
    assert g.photos_du_sujet(art, tmp_path, set(), recentes={}) == []  # Cameroun et Burkina : inchangés


def test_graphique_du_script_de_secours(monkeypatch):
    """Sans IA, une phrase « de X à Y » reçoit le graphique à barres à l'échelle, chiffres recopiés (BRVM du 30/11/2026)."""
    from agent.gabarit_v3 import graphique_secours, script_secours
    monkeypatch.setenv("DECIDE_ANTENNE", "afrique")
    g = graphique_secours("L'action Sonatel a reculé de 12 %, de 4 195 à 3 690 FCFA, soit 505 milliards FCFA.")
    assert g == {"type": "pourcent", "sens": "baisse", "avant": "4 195", "apres": "3 690", "texte": "FCFA", "echelle": True}
    assert graphique_secours("Son indice est passé de 518,96 à 453,57 points.")["texte"] == "points"
    for p in ("Le plan court de 2025 à 2030.", "Ouvert de 10 h à 18 h.", "Un délai de 3 à 5 ans.", "Le recul touche tous les secteurs."):
        assert graphique_secours(p) is None, p
    art = {"title": "La Bourse régionale perd son souffle", "body": "L'indice BRVM Composite a perdu 12,6 % en 10 séances. "
           "Son indice est passé de 518,96 à 453,57 points. Le recul touche tous les secteurs de la cote régionale."}
    types = [(sc.get("illustration") or {}).get("type") for sc in script_secours(art)["scenes"][1:]]
    assert types == ["pourcent", "photo"]
    monkeypatch.delenv("DECIDE_ANTENNE")
    assert graphique_secours("Son indice est passé de 518,96 à 453,57 points.") is None  # Cameroun inchangé

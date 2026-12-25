import json

from agent.gabarit_v3 import PHOTOS_PAR_SHORT, photos_du_sujet
from agent.lots import cle_photo
from agent.medias_commons import BANQUE

INDEX = json.loads((BANQUE / "index.json").read_text(encoding="utf-8"))


def _article(entree):
    return {"_lot": "2026-11-05", "image_provenance": {"page": entree["page"]}}


def _premiere(theme):
    return next(e for e in INDEX if e["theme"] == theme and e["personnes"] in ("aucune", "loin") and not e["marque"])


def test_photo_hors_banque_rien(tmp_path):
    assert photos_du_sujet({"image_provenance": {"page": "https://exemple.org/x.jpg"}}, tmp_path, set(), {}) == []
    assert photos_du_sujet({}, tmp_path, set(), {}) == []


def test_theme_generique_donne_la_photo_puis_le_theme(tmp_path):
    e = _premiere("bois_foret")
    photos = photos_du_sujet(_article(e), tmp_path, set(), {})
    assert photos[0]["credit"] == e["credit"]  # la photo de l'article d'abord
    assert 2 <= len(photos) <= PHOTOS_PAR_SHORT
    assert all((tmp_path / p["src"].split("/")[-1]).exists() for p in photos)


def test_theme_precis_vues_de_la_meme_ville(tmp_path, monkeypatch):
    e = _premiere("institutions")  # un bâtiment nommé : pas d'autre bâtiment à sa place, des vues de sa ville
    monkeypatch.delenv("DECIDE_ANTENNE", raising=False)
    photos = photos_du_sujet(_article(e), tmp_path, set(), {})
    ville = e["credit"].split(",")[0]
    vues = {x["credit"] for x in INDEX if x["theme"] == "ville_habitat"}
    assert len(photos) == PHOTOS_PAR_SHORT and photos[0]["credit"] == e["credit"]
    assert all(ville in p["credit"] and p["credit"] in vues for p in photos[1:])
    monkeypatch.setenv("DECIDE_ANTENNE", "burkina")  # le Burkina ne change pas
    assert len(photos_du_sujet(_article(e), tmp_path, set(), {})) == 1


def test_photos_recentes_ecartees(tmp_path, monkeypatch):
    monkeypatch.setenv("DECIDE_ANTENNE", "burkina")
    e = _premiere("bois_foret")
    autres = [x for x in INDEX if x["theme"] == "bois_foret" and x is not e]
    recentes = {cle_photo(x["page"]): "2026-11-03" for x in autres}
    photos = photos_du_sujet(_article(e), tmp_path, set(), recentes)
    assert [p["credit"] for p in photos] == [e["credit"]]


def test_cameroun_complete_avec_la_plus_ancienne(tmp_path, monkeypatch):
    monkeypatch.delenv("DECIDE_ANTENNE", raising=False)
    e = _premiere("bois_foret")
    autres = [x for x in INDEX if x["theme"] == "bois_foret" and x is not e and x["personnes"] in ("aucune", "loin")
              and not x["marque"] and "panneau de" not in x["montre"]]
    recentes = {cle_photo(x["page"]): f"2026-11-0{4 - min(k, 3)}" for k, x in enumerate(autres)}
    photos = photos_du_sujet(_article(e), tmp_path, set(), recentes)
    assert len(photos) == min(PHOTOS_PAR_SHORT, 1 + len(autres))
    assert photos[1]["credit"] == min(autres, key=lambda x: recentes[cle_photo(x["page"])])["credit"]


def test_fond_reduit_au_pays_refuse(monkeypatch):
    from agent.gabarit_v3 import fond_trop_vague
    monkeypatch.delenv("DECIDE_ANTENNE", raising=False)
    assert fond_trop_vague({"source": "commons", "recherche": "Cameroun"})
    assert not fond_trop_vague({"source": "commons", "recherche": "Yaoundé"})
    assert not fond_trop_vague({"source": "commons", "recherche": None})

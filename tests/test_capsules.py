"""Inserts vidéo (agent/capsules.py) : seules les sources permises passent, et seuls les extraits génériques vont
tout seuls dans un Short."""
import json

import pytest

from agent import capsules


@pytest.mark.parametrize("cle", ["medias", "onu", "parlement_europeen", "presidence_cm", "inconnue"])
def test_sources_refusees(cle):
    with pytest.raises(capsules.Refus):
        capsules.source_active(cle)


def test_sources_permises():
    for cle in ("commons", "youtube_cc", "commission_europeenne"):
        assert capsules.source_active(cle)["niveau"] == 1


@pytest.mark.parametrize("kw, motif", [
    ({"personnes": "identifiable"}, "visage"),
    ({"marque": "Total"}, "marque"),
    ({"duree": 30}, "durée"),
    ({"theme": "cinema"}, "thème"),
])
def test_extrait_refuse_sans_reseau(kw, motif):
    args = {"url": "https://www.youtube.com/watch?v=x", "source": "youtube_cc", "debut": 0, "duree": 8, "theme": "marche",
            "montre": "étal", "lieu": "Douala", "date": None, "personnes": "aucune", **kw}
    with pytest.raises(capsules.Refus, match=motif):
        capsules.extraire(**args)


def test_youtube_exige_le_producteur():
    with pytest.raises(capsules.Refus, match="producteur"):
        capsules.extraire("https://www.youtube.com/watch?v=x", "youtube_cc", 0, 8, "marche", "étal", "Douala", None, "aucune")


def test_dans_banque_ne_prend_que_les_generiques(tmp_path, monkeypatch):
    index = [
        {"theme": "eau", "fichier": "eau/crue.mp4", "lieu": "Bepanda, Douala", "personnes": "aucune", "marque": None, "generique": False},
        {"theme": "eau", "fichier": "eau/riviere.mp4", "lieu": "Sanaga", "personnes": "aucune", "marque": None, "generique": True},
        {"theme": "eau", "fichier": "eau/foule.mp4", "lieu": "Douala", "personnes": "identifiable", "marque": None, "generique": True},
    ]
    (tmp_path / "index.json").write_text(json.dumps(index), encoding="utf-8")
    monkeypatch.setattr(capsules, "BANQUE", tmp_path)
    assert [e["fichier"] for e in capsules.dans_banque("eau", None, set())] == ["eau/riviere.mp4"]
    assert capsules.dans_banque("eau", None, {"eau/riviere.mp4"}) == []
    assert capsules.dans_banque("marche", None, set()) == []


def test_credit_signale_les_changements():
    c = capsules.credit({"source": "commons", "auteur": "Minette Lontsie", "licence": "CC BY-SA 4.0"}, "Bepanda, Douala", "2020")
    assert c == "Images : Bepanda, Douala, 2020 · Minette Lontsie / Wikimedia Commons · CC BY-SA 4.0 · recadrées, sans son"

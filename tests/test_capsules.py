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
    assert capsules.dans_banque("eau", "Burkina Faso", set()) == []  # 11/12/2026 : pas de plans du Cameroun ailleurs


def test_credit_signale_les_changements():
    c = capsules.credit({"source": "commons", "auteur": "Minette Lontsie", "licence": "CC BY-SA 4.0"}, "Bepanda, Douala", "2020")
    assert c == "Images : Bepanda, Douala, 2020 · Minette Lontsie / Wikimedia Commons · CC BY-SA 4.0 · recadrées, sans son"


def test_reperer_ne_montre_que_les_videos_jamais_vues(tmp_path, monkeypatch):
    banque, rep = tmp_path / "banque", tmp_path / "reperage"
    banque.mkdir()
    (banque / "index.json").write_text(json.dumps([{"page": "p/dans-banque"}]), encoding="utf-8")
    monkeypatch.setattr(capsules, "BANQUE", banque)
    monkeypatch.setattr(capsules, "REPERAGE", rep)

    def video(page, duree=120, titre="Hôpital de Douala"):
        return {"source": "youtube_cc", "url": page, "page": page, "titre": titre, "auteur": "a", "licence": "CC BY 3.0",
                "duree": duree}
    monkeypatch.setattr(capsules, "chercher_commons", lambda q, n: [video("p/dans-banque"), video("p/trop-longue", 7200),
                                                                   video("p/ailleurs", titre="Hôpital de Libreville")])
    monkeypatch.setattr(capsules, "chercher_youtube_cc", lambda q, n, garder=None: [video("p/nouvelle"), video("p/nouvelle")])
    monkeypatch.setattr(capsules, "planche_source", lambda c, sortie: [0, 60])
    assert [c["page"] for c in capsules.reperer("sante", requetes=["hôpital"])] == ["p/nouvelle"]
    assert capsules.reperer("sante", requetes=["hôpital"]) == []  # déjà vue : ne revient pas
    assert json.loads((rep / "sante.json").read_text(encoding="utf-8"))[0]["planche"] == "001.png"


def test_chaque_theme_a_ses_requetes():
    assert set(capsules.REQUETES) == set(capsules.THEMES)


def test_au_cameroun():
    assert capsules.au_cameroun("Marché Mokolo, Yaoundé") and capsules.au_cameroun("Kribi deep sea port")
    assert not capsules.au_cameroun("Stations d'essence à Bamako")


def test_pixabay_exige_une_page_pixabay(monkeypatch):
    monkeypatch.setattr(capsules, "_pixabay", lambda params: [{"page": params["id"]}])
    with pytest.raises(capsules.Refus):
        capsules.infos("https://exemple.com/videos/id-123/", "pixabay")
    assert capsules.infos("https://pixabay.com/videos/id-166796/", "pixabay")["page"] == "166796"

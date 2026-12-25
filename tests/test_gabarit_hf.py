"""Montage HyperFrames des Shorts (agent/gabarit_hf.py) : même minutage que Remotion, sommes lues, page écrite."""
from pathlib import Path

from agent import gabarit_hf as hf
from agent.gabarit_v3 import duree_scene


def test_moteur_par_antenne():
    assert hf.moteur("burkina") == "hyperframes"
    assert hf.moteur("afrique") == "remotion"
    assert hf.moteur("benin") == "remotion"
    assert hf.moteur("") == "hyperframes"  # Cameroun, depuis le 25/12/2026


def test_minutage_identique_a_remotion():
    scenes = [{"type": "accroche", "voix": {"src": "a.wav", "duree": 2.5}},
              {"type": "explication", "voix": {"src": "b.wav", "duree": 4.1}, "tenue": 0.5},
              {"type": "explication", "voix": {"src": "c.wav", "duree": 3.0, "colle": True}},
              {"type": "outro", "duree": 3.5}]
    _, total = hf.plan(scenes)
    assert abs(total / hf.FPS - sum(map(duree_scene, scenes))) < 4 / hf.FPS


def test_montants():
    assert hf.montant("1 080 000") == (1080000, 0, "")
    assert hf.montant("+ 40 000 FCFA") == (40000, 0, "FCFA")
    assert hf.montant("1 407 milliards") == (1407, 0, "milliards")  # 1 407 000 000 000 sortait de l'écran (01/12)
    assert hf.montant("2,5 milliards de FCFA") == (2.5, 1, "milliards FCFA")
    assert hf.montant("1 407 000 000 000") == (1407, 0, "milliards")
    assert hf.montant("15 000 000") == (15, 0, "millions")
    assert hf.montant("2 500 000 000 FCFA") == (2.5, 1, "milliards FCFA")
    assert hf.montant("beaucoup")[0] is None
    assert hf.taille_nombre(1407, 0) == 190 and hf.taille_nombre(15000000, 0) < 190


def test_unite_jamais_inventee():
    assert hf.unite_sure("milliards", "un prêt de 137 milliards de francs CFA") == "milliards FCFA"
    assert hf.unite_sure("", "30 000 nouveaux branchements sont prévus") == ""  # pas « 30 000 FCFA »
    assert hf.unite_sure("milliards", "2,5 milliards de dollars, soit 1 470 milliards de francs") == "milliards"
    assert hf.pourcentage("40", "de 40 % à 61 % des habitants") == "40 %"
    assert hf.pourcentage("2 500 FCFA", "le prix monte de 10 %") == "2 500 FCFA"


def test_liste():
    assert hf.elements_liste("Dossier : Contrat | Reçus | Réclamations") == ("Dossier", ["Contrat", "Reçus", "Réclamations"])
    assert hf.elements_liste("Montant | Conditions") == ("", ["Montant", "Conditions"])


def test_cartes_trouvees():
    assert hf.carte_de("Ouagadougou").name == "ouagadougou.mp4"
    assert hf.carte_de("Tombouctou") is None


def test_date_courte():
    assert hf.date_courte("28 novembre 2026") == "28 nov. 2026"


def test_mots_forts_et_minutage():
    mots = hf.minuter_mots("Le prix double en mai 2026.", 1.0, 3.0, hf.mots_cles("Le prix *double*"))
    assert [m["t"] for m in mots if m["fort"]] == ["double", "2026."]
    assert mots[0]["d"] == 1.0 and all(a["d"] < b["d"] for a, b in zip(mots, mots[1:])) and mots[-1]["f"] <= 4.0


def test_page_ecrite(tmp_path, monkeypatch):
    public = tmp_path / "public"
    public.mkdir()
    (public / "photo.jpg").write_bytes(b"x")
    props = {"rubrique": "INFO", "lieu": "Burkina Faso", "date": "27 novembre", "titre": "Titre", "image": "photo.jpg",
             "source": "Source : Lefaso.net",
             "scenes": [{"type": "accroche", "ecran": "*400* projets", "soustitre": "400 projets en lice.",
                         "media": {"src": "photo.jpg", "video": False, "credit": "Photo"}, "duree": 3},
                        {"type": "explication", "ecran": "Le *gagnant* reçoit", "soustitre": "15 millions de francs.",
                         "illustration": {"type": "pile", "montant": "15 000 000"}, "duree": 3},
                        {"type": "explication", "ecran": "La date", "soustitre": "Le 27 novembre.",
                         "illustration": {"type": "calendrier", "texte": "27 novembre 2026"}, "duree": 3},
                        {"type": "outro", "duree": 3.5}]}
    m = hf.Montage(props, public, tmp_path / "projet")
    monkeypatch.setattr(m, "son", lambda ffmpeg: None)
    info = m.ecrire("ffmpeg")
    assert info["scenes"] == 4
    page = (tmp_path / "projet" / "index.html").read_text(encoding="utf-8")
    assert "compositions/sc1.html" in page and "soustitres" in page
    argent = (tmp_path / "projet" / "compositions" / "sc1.html").read_text(encoding="utf-8")
    assert "v: 15.0" in argent and "millions FCFA" in argent  # la somme défile, plus de pile de billets dessinée
    assert (tmp_path / "projet" / "assets" / "Anton-Regular.ttf").exists()


def test_echelle_reprise_de_la_phrase():
    assert hf.echelle(732.0, 0, "", "environ 732 milliards de FCFA") == "milliards"
    assert hf.echelle(1089.0, 0, "", "près de 1 089 milliards de FCFA") == "milliards"
    assert hf.echelle(4.92, 2, "", "un prêt de 4,92 milliards de FCFA") == "milliards"
    assert hf.echelle(92.0, 0, "", "un prêt de 4,92 milliards de FCFA") == ""
    assert hf.echelle(137.0, 0, "milliards", "137 milliards") == "milliards"


def test_texte_sur_une_carte():
    m = hf.Montage.__new__(hf.Montage)
    for nom in ("cameroun", "yaounde"):  # 25/12/2026 : plantait dès qu'une carte satellite était présente
        bloc, js = m.texte("s1", {"type": "explication", "ecran": "64,9 % dans la *Cemac*", "soustitre": "x"}, "carte",
                           {"type": "carte", "texte": nom}, [], .2, 5.0, hf.CARTES / f"{nom}.mp4")
        assert bloc

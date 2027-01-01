"""Reportage (agent/reportage.py) : ce qui protège l'antenne, sans réseau."""
from pathlib import Path

from agent import reportage as r

ARTICLE = {"title": "Budget 2027", "country": "Cameroun", "body": "Le budget atteint 9 732,2 milliards de FCFA, contre 8 816,4 milliards. "
           "« Cela est inacceptable », dit le président.", "voix_short": ["Une phrase."]}


def test_recit_en_chapitres_ou_repli_sur_la_minute():
    long = {**ARTICLE, "voix_recit": [{"chapitre": "", "phrases": ["a" * 150] * 6}, {"chapitre": "Les faits", "phrases": ["b" * 150] * 6}]}
    p = r.phrases_du_recit(long)
    assert len(p) == 12 and p[0]["chapitre"] is None and p[6]["chapitre"] == "Les faits" and p[7]["chapitre"] is None
    assert r.phrases_du_recit({**ARTICLE, "voix_recit": [{"chapitre": "", "phrases": ["court"]}]}) == [{"dit": "Une phrase.", "chapitre": None}]


def test_un_chiffre_invente_est_refuse():
    bonnes = [{"dit": "Le budget atteint 9 732,2 milliards de FCFA et la question reste entière, qui va payer tout cela à la fin.", "chapitre": None}] * 10
    assert r.controler(bonnes, ARTICLE) == []
    assert any("chiffres absents" in x for x in r.controler(bonnes + [{"dit": "Et 777 routes.", "chapitre": None}], ARTICLE))


def test_vous_admis_dans_une_citation_seulement():
    base = [{"dit": "Le budget atteint 9 732,2 milliards de FCFA et la question reste entière, qui va payer tout cela à la fin.", "chapitre": None}] * 10
    assert r.controler(base + [{"dit": "« Je vous remercie », dit-il au rendez-vous.", "chapitre": None}], ARTICLE) == []
    assert any("vouvoiement" in x for x in r.controler(base + [{"dit": "Vous allez payer.", "chapitre": None}], ARTICLE))


def test_infographie_retiree_au_moindre_doute():
    dit = "Le budget atteint 9 732,2 milliards de FCFA."
    assert r.valider_info({"type": "chiffre", "valeur": "9 732,2", "unite": "milliards de FCFA"}, dit, ARTICLE)
    assert r.valider_info({"type": "chiffre", "valeur": "9 999", "unite": "milliards de FCFA"}, dit, ARTICLE) is None
    assert r.valider_info({"type": "citation", "texte": "Cela est inacceptable", "auteur": "Le président"}, dit, ARTICLE)
    assert r.valider_info({"type": "citation", "texte": "Tout va très bien ici", "auteur": "Le président"}, dit, ARTICLE) is None


def test_la_banque_ne_montre_que_le_pays_de_l_article(monkeypatch):
    from agent import medias_commons
    monkeypatch.setattr(medias_commons, "BANQUE", Path(r.RACINE) / "banque_photos")
    assert any(c["video"] for c in r.catalogue({"country": "Cameroun"})) and not r.catalogue({"country": "France"})
    monkeypatch.setattr(medias_commons, "BANQUE", Path(r.RACINE) / "banque_photos_bf")
    bf = r.catalogue({"country": "Burkina Faso"})
    assert bf and not any(c["video"] for c in bf)


def test_drame_et_decors_etrangers():
    assert r.DRAME.search("21 morts et 31 blessés") and r.LIEU_PRECIS.search("stade Paul-Biya en construction")
    assert r.AILLEURS.search("woman, cash, US dollar") and not r.AILLEURS.search("street market, vegetables")


def test_un_portrait_ne_montre_que_la_personne_nommee():
    corps = r._plat("Le président Paul Biya parle, au stade Paul-Biya comme à Yaoundé.")
    assert r._portrait("Paul Biya vœux", corps, "File:Biya at Andrews Air Force Base 1 (cropped).JPEG Cameroon President") == "biya"
    for titre in ("File:Bayero Fadil & Paul Biya.jpg", "File:Paul Biya with Obamas.jpg", "File:Paul Biya stadium.jpg", "File:CavayeYeguie3.jpg le président Paul Biya"):
        assert r._portrait("Paul Biya", corps, titre) == ""


def test_les_textes_a_l_ecran_ne_disent_que_la_phrase():
    dit = "Sur les jeunes, le président parle de nombreux projets financés et de « milliers d'emplois »."
    assert r.valider_info({"type": "mots", "texte": "Des *projets financés* par milliers"}, dit, ARTICLE) is None
    assert r.valider_info({"type": "mots", "texte": "nombreux *projets financés*"}, dit, ARTICLE)
    assert not r._fidele("Enquête gouvernementale ouverte", "Il demande au gouvernement de faire toute la lumière.")
    assert r._fidele("Accord signé avec une raffinerie africaine", "Un important accord est signé avec une raffinerie africaine.")


def test_sans_relecture_les_bandeaux_tombent(monkeypatch):
    def panne(*a, **k):
        raise RuntimeError("503")
    monkeypatch.setattr(r, "_demander", panne)
    plans = [{"synthe": {"titre": "Appel à la paix", "detail": ""}, "info": {"type": "chiffre", "valeur": "21"}}]
    r.relire_ecran({}, ARTICLE, [{"dit": "21 morts."}], plans, lambda *_: None)
    assert plans[0]["synthe"] is None and plans[0]["info"]


def test_une_fourchette_reste_une_fourchette():
    dit = "Le programme vise 3 000 à 5 000 kilomètres par an, pour 21 communes."
    for v in ("3 000", "5 000"):
        assert r.valider_info({"type": "chiffre", "valeur": v, "unite": "km"}, dit, {**ARTICLE, "body": dit}) is None
    assert r.valider_info({"type": "chiffre", "valeur": "21", "unite": "communes"}, dit, {**ARTICLE, "body": dit})


def test_une_source_d_images_en_panne_a_une_seconde_chance(monkeypatch, tmp_path):
    essais = []

    def photo(q, *a, **k):
        essais.append(q)
        if len(essais) == 1:
            raise RuntimeError("429")
        return [{"fichier": tmp_path / "x.jpg", "video": False, "legende": q, "source": "Commons", "lieu_sur": True, "credit": ""}]
    monkeypatch.setattr(r, "_commons_photo", photo)
    for f in ("_openverse", "_commons_video", "_youtube_cc"):
        monkeypatch.setattr(r, f, lambda *a, **k: [])
    monkeypatch.setattr(r.time, "sleep", lambda s: None)
    plan = {"banque": [], "video": "", "photo": "Hôtel de Matignon", "lieux": []}
    out = r.chercher_matiere({"title": "T", "country": "France", "body": ""}, None, [plan], tmp_path)
    assert len(essais) == 2 and out[-1]["requete"] == "Hôtel de Matignon" and out[-1]["pour"] == [0]


def test_un_decor_sans_pays_n_illustre_jamais_un_sujet_africain(monkeypatch, tmp_path):
    from PIL import Image
    f = tmp_path / "a.jpg"
    Image.new("RGB", (640, 640)).save(f)
    c = [{"fichier": f, "video": False, "legende": t, "source": "Pixabay", "lieu_sur": False, "credit": "", "pour": [0], "requete": "q"}
         for t in ("highway, cars, traffic", "hands, counting, documents")]
    monkeypatch.setattr(r, "_demander", lambda *a, **k: {"images": [{"n": n, "ok": True, "personne": False, "x": 50, "note": 8, "phrases": [0], "raison": ""} for n in range(8)]})
    ph = [{"dit": "Une phrase.", "chapitre": None}]
    gardees = lambda pays: [x["legende"] for x in r.verifier_matiere({}, {**ARTICLE, "country": pays}, ph, [dict(x) for x in c], lambda *_: None)]  # noqa: E731
    assert gardees("Burkina Faso") == ["hands, counting, documents"]
    assert len(gardees("France")) == 2


MOTS = [[0.0, 0.4, " Certes,"], [0.5, 0.8, " les"], [0.8, 1.3, " élections"], [1.3, 1.9, " passeront,"], [2.2, 2.4, " le"], [2.4, 2.9, " Camus"],
        [2.9, 3.0, " ne"], [3.0, 3.6, " restera."], [4.0, 4.5, " Merci."]]


def test_la_phrase_du_discours_est_retrouvee_en_entier_ou_pas_du_tout():
    from agent import discours as d
    x = d.situer("Les élections passeront, le Cameroun restera.", MOTS)
    assert (x["debut"], x["fin"]) == (0.5, 3.6)
    assert d.situer("Les impôts baisseront dès le mois de janvier.", MOTS) is None
    m = d.minuter("Les élections passeront, le Cameroun restera.", MOTS, 0.5, 3.6)
    assert [w for w, _ in m] == "Les élections passeront, le Cameroun restera.".split()
    assert [t for _, t in m] == sorted(t for _, t in m)


def test_un_extrait_s_insere_apres_sa_phrase_et_jamais_au_dela_d_un_tiers(tmp_path, monkeypatch):
    from agent import discours as d
    v, a = tmp_path / "v.mp4", tmp_path / "a.wav"
    v.write_bytes(b"x"), a.write_bytes(b"x")
    sortie = tmp_path / "s"
    sortie.mkdir()
    x = {"apres": 0, "texte": "t", "auteur": "A", "source": "S", "video": str(v), "audio": str(a), "duree": 10.0, "mots": []}
    pistes = {"s0": {"duree": 30.0}}
    art = {"extraits": [x, x], "extraits_discours": [{"id": "inconnu", "apres": "ouverture"}]}
    assert len(r._extraits(art, [], sortie, pistes, lambda *_: None)) == 1
    monkeypatch.setattr(d, "catalogue", lambda: {"extraits": []})
    assert d.demandes(art, [], sortie, lambda *_: None) == []


def test_une_date_a_l_ecran_est_dite_dans_la_phrase():
    a = {**ARTICLE, "body": "Le 31 décembre 2026, le budget 2027 est adopté. Le vote a lieu le 7 février 2027."}
    dit = "Une mesure adoptée dans le budget 2027 qui concerne les sommes perçues dès 2026."
    assert r.valider_info({"type": "date", "valeur": "31 décembre 2026", "detail": "Sommes perçues dès 2026"}, dit, a) is None
    assert r.valider_info({"type": "date", "valeur": "7 février 2027", "detail": "Le vote"}, "Le vote a lieu le 7 février.", a)


def test_l_ouverture_dit_qui_est_concerne():
    from agent.actu import generalise
    suite = " Ces indemnités seront imposables au-dessus de 48 060 euros."
    a, b = "Ton indemnité de licenciement va être lourdement taxée.", "Au-delà de 48 060 euros, ton indemnité de licenciement sera taxée."
    assert generalise(a, a + suite) and not generalise(b, b + suite)
    assert not generalise("Ton loyer augmente en janvier.", "Ton loyer augmente en janvier. Le propriétaire doit prévenir.")

import agent.gabarit_v3 as g


def test_un_script_juste_mais_court_est_garde_plutot_que_le_secours(monkeypatch, tmp_path):
    # lot test du 21/11/2026 : trois refus « voix trop courte », puis le secours lisait moins encore
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    longueurs = iter([600, 800, 700])
    monkeypatch.setattr(g, "_demander_gemini", lambda a, c, r: {"n": next(longueurs)})
    monkeypatch.setattr(g, "_reparer", lambda e: {"scenes": [{"dit": "a" * e["n"]}]})
    monkeypatch.setattr(g, "controler_v3", lambda e, a: ["voix trop courte (… caractères)"])
    ecrit = g.script_v3({"id": "t"}, {}, journal=lambda *_: None, cache=tmp_path)
    assert len(ecrit["scenes"][0]["dit"]) == 800 and (tmp_path / "t.json").exists()


def test_un_autre_defaut_garde_le_refus(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(g, "_demander_gemini", lambda a, c, r: {})
    monkeypatch.setattr(g, "_reparer", lambda e: {"scenes": []})
    monkeypatch.setattr(g, "controler_v3", lambda e, a: ["voix trop courte (…)", "chiffres absents de l'article : 13"])
    assert g.script_v3({"id": "t"}, {}, journal=lambda *_: None) is None


PHRASES = ["La taxe passe à 30 % à Douala.", "Elle était de 15 %. Fais le compte.", "La date : le 3 mars. Un dimanche.",
           "La mairie a publié le texte. C'est déjà ça.", "Et le débat, il est où ?", "Le texte vaut pour tout Douala.",
           "La mairie répond que le texte est public.", "Public, oui. Discuté, non.", "Une règle qu'on découvre après coup pèse deux fois."]
SOURCE = {"id": "t", "title": "La taxe double", "voix_short": PHRASES,
          "body": "La taxe passe de 15 % à 30 % à Douala le 3 mars. La mairie a publié le texte."}


def test_la_voix_ecrite_par_la_production_est_dite_mot_pour_mot(monkeypatch):
    # 22/12/2026 : Gemini choisit seulement les images ; sans lui, la voix reste celle de la production
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    s = g.script_v3(SOURCE, {}, journal=lambda *_: None)
    assert [x["dit"] for x in s["scenes"]] == PHRASES and s["scenes"][0]["type"] == "accroche"
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    images = {"scenes": [{"type": "explication", "illustration": {"type": "inconnu"}, "fond": None, "ecran": "x " * 12, "dit": "autre"}
                         for _ in PHRASES]}
    monkeypatch.setattr(g, "_demander_gemini", lambda a, c, r: images)
    s = g.script_v3(SOURCE, {}, journal=lambda *_: None)
    assert [x["dit"] for x in s["scenes"]] == PHRASES and s["scenes"][3]["illustration"] == {"type": "photo"}


def test_une_voix_fournie_avec_un_chiffre_invente_est_ecartee(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    faux = {**SOURCE, "voix_short": PHRASES[:-1] + ["La taxe rapporte 900 millions."]}
    assert g.script_v3(faux, {}, journal=lambda *_: None) is None


def test_trois_refus_ne_laissent_pas_passer_le_dernier_script(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(g, "_demander_gemini", lambda a, c, r: {"scenes": [{"dit": "non", "type": "accroche"}]})
    assert g.script_v3({"id": "t", "body": ""}, {}, journal=lambda *_: None) is None


def test_deux_nombres_voisins_ne_se_collent_pas(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    article = {**SOURCE, "body": SOURCE["body"] + " Le ticket passe à 500 FCFA.",
               "voix_short": PHRASES[:-1] + ["500 FCFA le ticket. Oui, 500."]}
    assert g.script_v3(article, {}, journal=lambda *_: None)

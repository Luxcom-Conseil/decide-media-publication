from agent.medias_commons import LICENCES, _mots, credit
from agent.medias_libres import _hors_sujet


def test_licences_libres_seulement():
    assert all(LICENCES.match(x) for x in ("CC BY-SA 4.0", "CC BY 2.0", "CC0", "Public domain"))
    assert not any(LICENCES.match(x) for x in ("Fair use", "All rights reserved", ""))


def test_mots_du_titre_sans_accents():
    assert {"universite", "yaounde", "i"} <= _mots("File:Université de Yaoundé I.jpg")
    assert "logo" not in _mots("Beac logo.svg")


def test_credit_court():
    assert credit("Kondah (talk)", "CC BY-SA 4.0") == "Kondah / Wikimedia Commons · CC BY-SA 4.0"


def test_pixabay_hors_sujet():
    assert _hors_sujet("students campus africa", "desert, landscape, africa")
    assert not _hors_sujet("students campus africa", "student, university, campus")
    assert not _hors_sujet("african market", "africa, market, vegetables")


def test_lieux_de_la_carte():
    from agent.gabarit_v3 import lieu_connu
    assert lieu_connu("Yaoundé") and lieu_connu("Côte d’Ivoire") and lieu_connu("Lomé")
    assert not lieu_connu("Mumbai") and not lieu_connu("_")


ARTICLE = {"title": "La taxe double", "body": "La taxe passe de 15 % à 30 % le 3 mars à Douala. La mairie a publié le texte lundi. Le montant total reste inconnu.",
           "etiquette_chiffre": {"texte": "30 %"}}
FOND = {"source": "commons", "recherche": "Douala", "logo": False, "secours": None}


def _script(*dits):
    scenes = [{"type": "accroche", "illustration": None, "fond": FOND, "ecran": dits[0], "dit": dits[0]}]
    scenes += [{"type": "media", "illustration": None, "fond": FOND, "ecran": "La *taxe* double", "dit": d} for d in dits[1:]]
    return {"accroches": ["a", "b", "c"], "titre": "La taxe double", "scenes": scenes}


def test_script_information_accepte():
    from agent.gabarit_v3 import controler_v3
    s = _script("La taxe passe à 30 % à Douala.", "Elle était de 15 %.", "Le changement date du 3 mars.", "La mairie a publié le texte.",
                "Le texte vaut pour Douala.", "La mairie l'a publié lundi.", "Le montant total reste inconnu.",
                "La taxe passe de 15 % à 30 %.", "Le texte date de lundi.")  # 65 s environ (21/11/2026) : 9 scènes
    assert controler_v3(s, ARTICLE) == []


def test_refuse_question_adresse_analyse_et_chiffre_invente():
    from agent.gabarit_v3 import controler_v3
    fin = ("Elle était de 15 %.", "Le changement date du 3 mars.", "La mairie a publié le texte.")
    for hook, attendu in (("La taxe va-t-elle doubler ?", "question"), ("Votre taxe passe à 30 %.", "vouvoiement"),
                          ("À retenir : la taxe est à 30 %.", "creuse"), ("La taxe passe à 2 %.", "chiffres absents")):
        assert any(attendu in p for p in controler_v3(_script(hook, *fin), ARTICLE)), hook


def test_ton_editorial_questions_et_tutoiement_mais_jamais_d_accusation_ajoutee(monkeypatch):
    """Ton demandé par Stéphane le 22/12/2026 : offensif, jamais vindicatif ; l'accusation reste interdite sans source."""
    from agent.gabarit_v3 import controler_v3
    monkeypatch.delenv("DECIDE_ANTENNE", raising=False)
    hook, suite = "La taxe passe à 30 % à Douala.", ["Elle était de 15 %.", "Regarde bien la date : le 3 mars.",
                                                      "La mairie a publié le texte.", "Et toi, tu étais au courant ?",
                                                      "Le texte est là. Le débat, lui, manque.", "Le montant reste inconnu.",
                                                      "La taxe passe de 15 % à 30 %.", "Le texte date de lundi."]
    assert controler_v3(_script(hook, *suite), ARTICLE) == []
    trop = [s + " Vraiment ?" for s in suite]
    assert any("questions" in p for p in controler_v3(_script(hook, *trop), ARTICLE))
    accuse = suite[:-1] + ["La mairie a caché le texte exprès."]
    assert any("accusation" in p for p in controler_v3(_script(hook, *accuse), ARTICLE))
    armee = suite[:-1] + ["L'argent ira à l'armée."]
    assert controler_v3(_script(hook, *armee), ARTICLE) == []
    monkeypatch.setenv("DECIDE_ANTENNE", "burkina")
    assert any("sensible" in p for p in controler_v3(_script(hook, *armee), ARTICLE))


def test_refuse_trop_de_parties_et_personnage():
    from agent.gabarit_v3 import controler_v3
    fait = "La mairie a publié le texte."
    assert any("scènes" in p for p in controler_v3(_script(*[fait] * 15), ARTICLE))
    s = _script("La taxe passe à 30 % à Douala.", fait, fait, fait)
    s["scenes"][1].update(type="explication", fond=None, illustration={"type": "personnage"})
    assert any("dessin" in p for p in controler_v3(s, ARTICLE))


def _dessin(dit, **il):
    from agent.gabarit_v3 import _reparer
    sc = {"type": "explication", "ecran": "x", "dit": dit, "illustration": il}
    return _reparer({"scenes": [sc]})["scenes"][0]["illustration"]["type"]


def test_un_dessin_dit_le_meme_chiffre_que_la_voix():
    assert _dessin("Un milliard pour un seul motif.", type="pourcent", sens="hausse", texte="44 %") == "photo"
    assert _dessin("La taxe passe de 15 % à 30 %.", type="pourcent", sens="hausse", avant="15 %", apres="30 %") == "pourcent"
    assert _dessin("492 dossiers examinés.", type="pile", montant="2 270 000 000") == "photo"
    assert _dessin("2,27 milliards d'amendes.", type="pile", montant="2 270 000 000") == "pile"


def test_photos_seulement_depuis_la_banque(tmp_path):
    from agent.medias_commons import dans_banque
    assert dans_banque("Littoral", tmp_path, "f", set()) is None
    pris = set()
    fichier, credit_photo = dans_banque("Douala", tmp_path, "f", pris)
    assert fichier.is_file() and "Douala" in credit_photo and len(pris) == 1
    assert dans_banque("Douala", tmp_path, "g", pris) and len(pris) == 2  # jamais deux fois la même photo


def test_secours_lit_les_phrases_de_l_article():
    from agent.gabarit_v3 import script_secours
    s = script_secours(ARTICLE)
    assert s["scenes"][0]["ecran"] == "30 %"
    assert [sc["dit"] for sc in s["scenes"]][1] == "La mairie a publié le texte lundi."
    assert script_secours({"title": "x", "body": ""}) is None
    methode = {"title": "x", "body": "Cet article s'appuie sur un texte du journal. Voici l'angle critique du dossier. Ils sont menés par la police."}
    assert script_secours(methode) is None

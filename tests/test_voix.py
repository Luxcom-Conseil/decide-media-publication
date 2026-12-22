import pytest

from agent.voix import normaliser, preparer

CAS = [
    ("L'inflation atteint 3,5 % en septembre.", "L'inflation atteint trois virgule cinq pour cent en septembre."),
    ("Le taux passe à 12,75.", "Le taux passe à douze virgule soixante-quinze."),
    ("Soit 3,05 points.", "Soit trois virgule zéro cinq points."),
    ("6 471 candidats", "six mille quatre cent soixante et onze candidats"),
    ("50 000 FCFA par mois", "cinquante mille francs CFA par mois"),
    ("un prêt de 1.200 €", "un prêt de mille deux cents euros"),
    ("un logement de 120 m²", "un logement de cent vingt mètres carrés"),
    ("la 2e édition et le 1er forum", "la deuxième édition et le premier forum"),
    ("la 12ème session", "la douzième session"),
    ("le 22 octobre 2026", "le vingt-deux octobre deux mille vingt-six"),
    ("à 14h30", "à quatorze heures trente"),
    ("$5 millions", "cinq millions de dollars"),
    ("pour $40", "pour quarante dollars"),
    ("1,5 milliard de dollars", "un virgule cinq milliard de dollars"),
]


@pytest.mark.parametrize("brut,attendu", CAS)
def test_normaliser(brut, attendu):
    assert normaliser(brut) == attendu


def test_preparer_lexique_apres_nombres():
    assert preparer("Dion Ngute, 2e fois", [("Ngute", "Ngouté")]) == "Dion Ngouté, deuxième fois"


def test_elisions_collees_au_mot_suivant():
    t = preparer("Tu veux t’inscrire à l'Université de Yaoundé I, date d'inscription, l’argent de l'État.",
                 [("Yaoundé I", "Yaoundé un")])
    assert t == "Tu veux t'inscrire à luniversité de Yaoundé un, date dinscription, largent de létat."


def test_preparer_garde_les_elisions_pour_la_voix_de_conseil():
    assert preparer("Dans l'État, c'est d'abord l’argent.", [], coller=False) == "Dans l'État, c'est d'abord l'argent."


def test_couper_silences_garde_la_voix_et_reduit_le_blanc(tmp_path):
    import math
    import struct
    import wave

    from agent.voix import couper_silences
    son = b"".join(struct.pack("<h", int(12000 * math.sin(i / 8))) for i in range(24000))  # 1 s
    f = tmp_path / "a.wav"
    with wave.open(str(f), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
        w.writeframes(son + b"\0\0" * 24000 + son)
    assert 2.2 < couper_silences(f, 0.3) < 2.4  # 3 s avant

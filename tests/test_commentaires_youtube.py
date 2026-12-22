from agent.commentaires_youtube import controler_reponse

DESC = "Selon le ministère, l'aide est de 275 000 FCFA par jeune. Inscriptions jusqu'au 31 décembre 2026."


def test_reponse_sourcee_acceptee():
    assert controler_reponse("Selon le ministère, c'est 275 000 FCFA par jeune.", DESC) == []


def test_chiffre_invente_refuse():
    assert any("chiffres" in r for r in controler_reponse("Selon le ministère, c'est 300 000 FCFA.", DESC))


def test_lien_et_numero_refuses():
    r = controler_reponse("Selon le ministère, écrivez au 6 99 12 34 56 ou sur www.exemple.com", DESC)
    assert any("lien" in x for x in r) and any("numéro" in x for x in r)


def test_sans_source_refusee():
    assert any("source" in r for r in controler_reponse("C'est 275 000 FCFA par jeune.", DESC))

from agent.publieurs.youtube import YouTube


class _Svc:
    def channels(self):
        return self

    def list(self, **k):
        return self

    def execute(self):
        return {"items": [{"id": "UCabc"}]}


def test_lien_abonnement_et_echec_silencieux():
    y = YouTube.__new__(YouTube)
    y._service = lambda: _Svc()
    assert y._lien_abonnement().endswith("https://www.youtube.com/channel/UCabc?sub_confirmation=1")
    z = YouTube.__new__(YouTube)
    z._service = lambda: (_ for _ in ()).throw(RuntimeError("pas d'accès"))
    assert z._lien_abonnement() == ""


def test_mauvaise_chaine_bloque_l_envoi():
    import pytest

    from agent.publieurs.base import ErreurPublication
    from agent.publieurs.youtube import YouTubeBenin

    class S(_Svc):
        def execute(self):
            return {"items": [{"id": "UCperso", "snippet": {"title": "Lux Communication"}}]}
    y = YouTubeBenin.__new__(YouTubeBenin)
    y._service = lambda: S()
    with pytest.raises(ErreurPublication):
        y._controler_chaine()

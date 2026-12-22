"""Miniature des vidéos longues : règles de texte et de preuve (sans navigateur)."""
import importlib.util
from pathlib import Path

import pytest

_s = importlib.util.spec_from_file_location("miniature", Path(__file__).resolve().parent.parent / "scripts/miniature.py")
m = importlib.util.module_from_spec(_s)
_s.loader.exec_module(m)


def test_surligne_et_echappe():
    p = m.page("x.png", ["La règle", "a changé ?"], "orange", loi="…des|*composantes sociologiques*|<b>")
    assert "<mark>composantes sociologiques</mark>" in p and "&lt;b&gt;" in p and "#ff5a00" in p


@pytest.mark.parametrize("k", [
    {"lignes": ["Un titre beaucoup", "trop long pour ça"], "loi": "a"},
    {"lignes": ["Pas dans", "la loi !"]},
    {"lignes": ["Pas dans", "la loi !"], "loi": "a", "recherche": "b"},
])
def test_refus(k):
    with pytest.raises(AssertionError):
        m.page("x.png", couleur="vert", **k)

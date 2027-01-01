"""Essai du moteur de reportage sur un serveur : rien n'est publié, aucun crédit voix (bips muets à la place de la voix).

python scripts/essai_reportage.py tests/essai_reportage_bf.json banque_photos_bf sortie.mp4
"""
import json
import sys
import wave
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
from agent import cartes, medias_commons, reportage  # noqa: E402


def bips(phrases: list[dict], dossier: Path) -> dict:
    """Un bruit très faible de la durée qu'aurait la phrase."""
    import numpy as np
    pistes, hasard = {}, np.random.default_rng(1)
    for cle, texte in [(f"s{k}", p["dit"]) for k, p in enumerate(phrases)] + [("fin", "C'était Décide Média.")]:
        duree, f = max(1.5, len(texte) / 17), dossier / f"voix-{cle}.wav"
        with wave.open(str(f), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
            w.writeframes((hasard.normal(0, 900, int(duree * 24000))).astype("<i2").tobytes())
        pistes[cle] = {"cle": cle, "src": f"{dossier.name}/{f.name}", "duree": duree}
    return pistes


if __name__ == "__main__":
    article, banque, sortie = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), RACINE / sys.argv[2], Path(sys.argv[3])
    medias_commons.BANQUE = banque
    image = next(p for p in sorted(banque.iterdir()) if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    fond = cartes.fond(str(article.get("country")), print)
    print("carte :", "oui" if fond else "NON")
    reportage.rendre(article, image, sortie, voix=bips)

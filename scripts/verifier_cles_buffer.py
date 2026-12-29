"""Teste les trois clés Buffer en lisant le nom de chaque chaîne TikTok visée. Ne publie rien, n'affiche aucune clé.

Lancé par .github/workflows/verifier-cles.yml. Sortie 1 si une clé est refusée ou ne voit pas sa chaîne.
"""
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

import yaml  # noqa: E402

from agent.publieurs.buffer import requete  # noqa: E402

cfg = yaml.safe_load((RACINE / "config.yaml").read_text(encoding="utf-8"))
CIBLES = [
    ("Cameroun", "BUFFER_API_KEY", cfg["buffer"]["canaux"]["tiktok_buffer"]),
    ("Burkina", "BUFFER_API_KEY_BURKINA", cfg["antennes"]["burkina"]["buffer"]["canaux"]["tiktok_buffer"]),
    ("Afrique", "BUFFER_API_KEY_BURKINA", cfg["antennes"]["afrique"]["buffer"]["canaux"]["tiktok_buffer"]),
    ("Histoires vraies", "BUFFER_API_KEY_HISTOIRES", cfg["histoires"]["canaux"]["tiktok"]),
]
refus = 0
for nom, cle, canal in CIBLES:
    try:
        c = requete("query($id: ChannelId!) { channel(input: {id: $id}) { name service } }", {"id": canal}, cle=cle)["channel"]
        print(f"✅ {nom} ({cle}) : {c['service']} « {c['name']} »")
    except Exception as e:
        refus += 1
        print(f"❌ {nom} ({cle}) : {type(e).__name__} : {str(e)[:220]}")
sys.exit(1 if refus else 0)

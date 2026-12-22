"""Obtenir l'accès YouTube (une seule fois) et l'enregistrer dans .env — rien n'est affiché.

Prérequis : identifiant OAuth « Application de bureau » du projet Google Cloud, téléchargé (fichier
client_secret_….json, laissé dans Téléchargements ou passé en argument).

    python scripts/jeton_youtube.py [chemin/vers/client_secret.json] [--antenne burkina|afrique|benin] [--secrets]

Sans chemin : le client_secret….json du bon projet Google est pris dans Téléchargements. --secrets : les valeurs
partent aussi dans les secrets GitHub du dépôt (outil gh), sans être affichées.

--antenne burkina : chaîne « Actu Burkina - Decide Media », enregistrée sous YOUTUBE_…_BURKINA (son propre projet
Google Cloud, donc son propre quota). --antenne afrique : chaîne « DECIDE MEDIA AFRIQUE », sous YOUTUBE_…_AFRIQUE. --antenne benin : chaîne « Actu Bénin - DECIDE MEDIA », sous YOUTUBE_…_BENIN. Sans l'option : la chaîne du Cameroun, comme avant.

Une page Google s'ouvre : choisissez le compte, puis la chaîne DECIDE MEDIA, et autorisez.
"""
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# force-ssl (22/12/2026) : répondre aux commentaires et masquer le spam (agent/commentaires_youtube.py)
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly",
          "https://www.googleapis.com/auth/youtube.force-ssl"]
PROJETS = {"": "decide-publication", "_BURKINA": "decide-media-burkina-youtube", "_AFRIQUE": "decide-media-afrique-youtube",
           "_BENIN": "decide-media-benin-youtube", "_HISTOIRES": "histoires-argent-youtube"}
DEPOT = "Luxcom-Conseil/decide-media-publication"
ENV = Path(__file__).resolve().parent.parent / ".env"


def ecrire_env(valeurs: dict) -> None:
    lignes = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    lignes = [l for l in lignes if l.split("=", 1)[0].strip() not in valeurs]
    lignes += [f"{k}={v}" for k, v in valeurs.items()]
    ENV.write_text("\n".join(lignes) + "\n", encoding="utf-8")


args = sys.argv[1:]
SECRETS = "--secrets" in args  # envoie aussi les 3 valeurs dans les secrets GitHub du dépôt (gh, rien n'est affiché)
args = [a for a in args if a != "--secrets"]
SUFFIXE, ATTENDU = "", "decide"
if "--antenne" in args:
    i = args.index("--antenne")
    antennes = {"burkina": ("_BURKINA", "burkina"), "afrique": ("_AFRIQUE", "afrique"),
                "histoires": ("_HISTOIRES", "histoires"),  # chaîne « Histoires vraies d'argent » (24/11/2026)
                "benin": ("_BENIN", "bénin")}  # chaîne « Actu Bénin - DECIDE MEDIA » (27/11/2026)
    if args[i + 1] not in antennes:
        raise SystemExit("--antenne : « burkina », « afrique », « histoires » ou « benin »")
    SUFFIXE, ATTENDU = antennes[args[i + 1]]
    del args[i:i + 2]
if args:
    fichier = Path(args[0])
else:
    import json as _json

    def _projet(f):
        try:
            d = _json.loads(f.read_text(encoding="utf-8"))
            return next(iter(d.values())).get("project_id")
        except Exception:
            return None
    candidats = sorted((p for p in (Path.home() / "Downloads").glob("client_secret*.json")
                        if _projet(p) == PROJETS[SUFFIXE]), key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidats:
        raise SystemExit(f"Fichier client_secret….json du projet {PROJETS[SUFFIXE]} introuvable dans Téléchargements.")
    fichier = candidats[0]
print(f"Identifiant utilisé : {fichier.name}")
print(f"Une page Google s'ouvre : choisissez votre compte, puis la chaîne « {ATTENDU} », et cliquez sur « Autoriser ».")

flow = InstalledAppFlow.from_client_secrets_file(str(fichier), SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent",
                              success_message="C'est bon, vous pouvez fermer cet onglet et revenir au terminal.")
if not creds.refresh_token:
    raise SystemExit("Google n'a pas fourni de jeton durable : relancez le script.")

valeurs = {"YOUTUBE_CLIENT_ID" + SUFFIXE: creds.client_id, "YOUTUBE_CLIENT_SECRET" + SUFFIXE: creds.client_secret,
           "YOUTUBE_REFRESH_TOKEN" + SUFFIXE: creds.refresh_token}
ecrire_env(valeurs)  # enregistré d'abord : une erreur ensuite ne fait rien perdre
if SECRETS:
    import subprocess

    for nom, valeur in valeurs.items():
        r = subprocess.run(["gh", "secret", "set", nom, "-R", DEPOT], input=valeur, text=True, capture_output=True)
        print(f"  secret GitHub {nom} : {'mis à jour' if r.returncode == 0 else 'ÉCHEC (' + r.stderr.strip()[:120] + ')'}")
try:
    chaine = build("youtube", "v3", credentials=creds, cache_discovery=False).channels().list(
        part="snippet", mine=True).execute().get("items", [])
    nom = chaine[0]["snippet"]["title"] if chaine else "?"
except Exception as e:
    raise SystemExit(f"Accès enregistré, mais lecture de la chaîne impossible : {e}")
print(f"\n✅ Chaîne YouTube « {nom} » enregistrée dans {ENV}")
if ATTENDU not in nom.lower():
    print("⚠ Ce n'est pas la bonne chaîne : relancez le script et choisissez-la.")

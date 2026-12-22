# Consignes de production DECIDE MEDIA

Ce fichier est lu à chaque lot (matin et soir, toutes antennes) par le skill `decide-media-production`, juste après son
chargement. Il sert à changer les règles éditoriales sans réimporter le skill sur claude.ai : une consigne ajoutée ici
et poussée sur `main` s'applique dès le lot suivant.

Règles de lecture pour la production :

- Une consigne s'applique à l'antenne qu'elle nomme (Cameroun, Burkina, Afrique, Bénin) ou à toutes si elle dit « toutes ».
- Une consigne datée ne s'applique qu'entre ses dates (heure de Paris). Hors de ces dates, ignore-la.
- En cas de désaccord avec le skill, la consigne l'emporte, sauf sur les règles non négociables du skill et sur les
  règles de prudence de l'antenne, qui restent au-dessus de tout.
- Une consigne n'autorise jamais à publier soi-même, à contourner le contrôle `verifier_lot.py` ni à déposer
  autrement que par `deposer_lot.py`.
- Note dans le compte rendu les consignes appliquées ce jour-là.

Les décisions déjà écrites dans le skill (buzz du moment jusqu'au 22/02/2027, rubrique Président du Faso) n'ont pas
besoin d'être répétées ici.

## Consignes en vigueur

Aucune pour le moment.

"""Catalogue des sujets des Reels « conseils et astuces psychologiques » du compte Instagram de Stéphane.

Première partie adaptée du skill marketing-psychology de Corey Haines (github.com/coreyhaines31/marketingskills,
licence MIT) : chaque modèle mental y est repris en français, tourné vers la vie de tous les jours et le travail.
Seconde partie (27/10/2026, demande de Stéphane : « la psychologie touche tous les aspects de la vie ») : émotions,
relations, confiance en soi, mémoire, travail, famille, corps et esprit, réseaux sociaux. Des notions établies, sans
chiffre ni étude. Chaque fiche est la seule source de faits du Reel : Gemini met en forme, il n'ajoute ni étude, ni
chiffre, ni chercheur. Un sujet déjà traité revient sous un autre angle (ANGLES) au cycle suivant.
"""
from __future__ import annotations

CATEGORIES = {
    "cerveau": "Les pièges du cerveau",
    "emotions": "Émotions et stress",
    "influence": "Influence et persuasion",
    "relations": "Relations et couple",
    "action": "Passer à l'action",
    "confiance": "Confiance en soi",
    "penser": "Penser mieux",
    "memoire": "Mémoire et apprentissage",
    "argent": "Psychologie de l'argent",
    "travail": "Au travail",
    "famille": "Famille et éducation",
    "corps": "Corps et esprit",
    "ecrans": "Écrans et réseaux sociaux",
    "reussir": "Réussir sur la durée",
    "foi": "Travail et foi",  # hors rotation ordinaire : sujets dans SUJETS_FOI
}

# Un sujet déjà traité revient avec un angle différent : même mécanisme, autres situations, autre accroche.
ANGLES = [
    "",  # premier passage : l'angle le plus parlant
    "au travail et avec les collègues",
    "en couple et en amitié",
    "avec l'argent et les achats",
    "en famille et avec les enfants",
    "sur les réseaux sociaux et le téléphone",
    "dans tes décisions importantes",
    "pour mieux te comprendre toi-même",
]

# (id, catégorie, nom, l'idée, l'astuce)
SUJETS: list[tuple[str, str, str, str, str]] = [
    # --- les pièges du cerveau
    ("attribution", "cerveau", "L'erreur fondamentale d'attribution",
     "On explique le comportement des autres par leur caractère, et rarement par leur situation. « Il est en retard parce qu'il "
     "est désorganisé », alors qu'il était peut-être bloqué par la circulation.",
     "Avant de juger quelqu'un, cherche d'abord ce qui, dans sa situation, a pu le pousser à agir ainsi. Le problème est "
     "souvent dans le contexte, pas dans la personne."),
    ("exposition", "cerveau", "L'effet de simple exposition",
     "On aime davantage ce qu'on a déjà vu. La familiarité crée la préférence, même sans qu'on s'en rende compte.",
     "Pour te faire connaître, la régularité compte plus qu'un coup d'éclat. Et quand tu préfères une marque, demande-toi si "
     "c'est la meilleure ou juste la plus vue."),
    ("disponibilite", "cerveau", "L'heuristique de disponibilité",
     "On juge qu'une chose est fréquente quand des exemples nous viennent facilement à l'esprit. Ce qui est récent ou "
     "spectaculaire paraît plus courant qu'il ne l'est.",
     "Quand une peur ou une envie te semble évidente, cherche les vrais chiffres avant de décider. Et pour convaincre, raconte "
     "un exemple concret : il marque plus qu'une statistique."),
    ("confirmation", "cerveau", "Le biais de confirmation",
     "On cherche les informations qui confirment ce qu'on pense déjà, et on ignore celles qui le contredisent.",
     "Avant une décision importante, cherche volontairement trois arguments contre ton idée. Et pour convaincre quelqu'un, "
     "pars de ce qu'il croit déjà au lieu de l'attaquer de front."),
    ("lindy", "cerveau", "L'effet Lindy",
     "Plus une idée ou une pratique a duré, plus elle a de chances de durer encore. Les vieilles idées survivent souvent aux "
     "nouvelles modes.",
     "Avant de tout changer pour une nouveauté, vérifie que tu gardes les bases qui ont fait leurs preuves."),
    ("mimetique", "cerveau", "Le désir mimétique",
     "On désire une chose parce que d'autres la désirent. L'envie se transmet comme une contagion.",
     "Avant d'acheter, demande-toi si tu veux vraiment cette chose ou si tu veux ce que les autres ont. Et sache qu'une file "
     "d'attente donne envie d'entrer."),
    ("sunk_cost", "cerveau", "Le piège des coûts irrécupérables",
     "On continue d'investir dans un projet parce qu'on y a déjà mis beaucoup, même quand ce n'est plus raisonnable.",
     "Pose-toi une seule question : si je partais de zéro aujourd'hui, est-ce que je choisirais encore ça ? Ce que tu as déjà "
     "dépensé ne doit pas décider à ta place."),
    ("possession", "cerveau", "L'effet de possession",
     "On accorde plus de valeur à une chose dès qu'on la possède.",
     "C'est pour ça que les essais gratuits marchent si bien. Avant de garder un abonnement après l'essai, demande-toi si tu "
     "l'achèterais aujourd'hui."),
    ("ikea", "cerveau", "L'effet IKEA",
     "On accorde plus de valeur à ce qu'on a construit soi-même, même imparfait.",
     "Pour qu'une équipe ou un client tienne à un projet, fais-le participer à sa construction. Et méfie-toi de ton attachement "
     "à tes propres idées."),
    ("gratuit", "cerveau", "L'effet du prix zéro",
     "Gratuit n'est pas seulement un prix bas : c'est un déclencheur à part, qui nous fait faire des choix peu rationnels.",
     "Devant un « offert », demande-toi ce que tu donnes en échange : ton temps, tes données ou un achat que tu n'avais pas "
     "prévu."),
    ("present", "cerveau", "Le biais du présent",
     "On préfère fortement une récompense immédiate à une récompense future, même plus grande.",
     "Pour tenir un objectif, donne-toi une petite récompense tout de suite. Pour convaincre, montre ce que la personne gagne "
     "dès aujourd'hui."),
    ("statu_quo", "cerveau", "Le biais du statu quo",
     "On préfère que les choses restent comme elles sont. Changer demande un effort et paraît risqué.",
     "Si tu veux faire changer quelqu'un d'habitude, rends le changement facile et rassurant. Et demande-toi si tu gardes "
     "quelque chose par choix ou par habitude."),
    ("defaut", "cerveau", "L'effet de l'option par défaut",
     "On accepte très souvent l'option déjà cochée. Le choix par défaut est puissant.",
     "Relis toujours les cases déjà cochées avant de valider. Et dans ta vie, fais de la bonne habitude l'option par défaut."),
    ("paradoxe_choix", "cerveau", "Le paradoxe du choix",
     "Trop d'options nous paralysent. Moins de choix mène souvent à plus de décisions.",
     "Quand tu proposes quelque chose, limite-toi à trois options et recommande-en une. Quand tu bloques sur un choix, "
     "élimine d'abord les options qui ne te conviennent pas."),
    ("gradient", "cerveau", "L'effet de gradient d'objectif",
     "Plus on se rapproche d'un but, plus on accélère l'effort. Voir sa progression motive.",
     "Découpe tes objectifs en étapes visibles et coche-les. Une barre de progression qui avance donne envie de finir."),
    ("pic_fin", "cerveau", "La règle du pic et de la fin",
     "On juge une expérience surtout sur son moment le plus fort et sur sa fin, pas sur sa moyenne.",
     "Soigne la fin d'un rendez-vous, d'un événement ou d'un service. C'est elle dont on se souviendra."),
    ("zeigarnik", "cerveau", "L'effet Zeigarnik",
     "Une tâche inachevée occupe plus l'esprit qu'une tâche terminée. Une boucle ouverte crée une tension.",
     "Pour te remettre au travail, commence juste la tâche : ton esprit voudra la finir. Et note ce qui reste à faire pour "
     "libérer ta tête le soir."),
    ("pratfall", "cerveau", "L'effet de la gaffe",
     "Une personne compétente devient plus sympathique quand elle montre un petit défaut. La perfection rapproche moins.",
     "N'aie pas peur d'avouer une petite faiblesse. « Je ne suis pas le moins cher, mais… » inspire souvent plus confiance."),
    ("malediction", "cerveau", "La malédiction du savoir",
     "Quand on sait quelque chose, on n'arrive plus à imaginer ce que c'est de ne pas le savoir. Les experts expliquent mal "
     "aux débutants.",
     "Fais relire ton message par quelqu'un qui ne connaît pas ton domaine. S'il ne comprend pas, ce n'est pas lui le problème."),
    ("regret", "cerveau", "L'aversion au regret",
     "On évite les décisions qui pourraient nous faire regretter, même quand elles sont probablement bonnes.",
     "Pour rassurer quelqu'un qui hésite, enlève le risque du regret : un essai, une garantie, une sortie facile."),
    ("preuve_sociale", "cerveau", "La preuve sociale",
     "On suit ce que font les autres. Ce qui est populaire paraît bon et sûr.",
     "Un avis client vaut souvent plus qu'un long argument. Mais devant la foule, demande-toi si elle a raison ou si elle suit "
     "juste les autres."),
    # --- influence et persuasion
    ("reciprocite", "influence", "La réciprocité",
     "Quand on reçoit, on se sent obligé de rendre. Donner en premier crée l'envie de donner en retour.",
     "Donne de la valeur avant de demander quoi que ce soit. Et quand on t'offre quelque chose, tu as le droit de dire non "
     "quand même."),
    ("engagement", "influence", "L'engagement et la cohérence",
     "Une fois qu'on s'est engagé, même un peu, on veut rester cohérent avec ce choix.",
     "Pour avancer, demande d'abord un petit oui. Pour toi-même, annonce ton objectif à quelqu'un : tu voudras rester cohérent."),
    ("autorite", "influence", "Le biais d'autorité",
     "On fait davantage confiance aux experts et aux personnes qui ont un titre.",
     "Montre tes compétences et tes résultats sans fausse modestie. Mais devant une blouse ou un titre, vérifie quand même ce "
     "qu'on te dit."),
    ("sympathie", "influence", "La sympathie et la ressemblance",
     "On dit plus facilement oui aux gens qu'on apprécie et à ceux qui nous ressemblent.",
     "Cherche sincèrement ce que tu as en commun avec la personne en face. Et quand un vendeur te ressemble trop, garde la tête "
     "froide."),
    ("unite", "influence", "Le principe d'unité",
     "Le sentiment d'appartenir au même groupe influence fortement. « Il est des nôtres » ouvre des portes.",
     "Parle le langage de ta communauté et partage ses valeurs pour de vrai. Une appartenance jouée se sent vite."),
    ("rarete", "influence", "La rareté et l'urgence",
     "Ce qui est rare ou limité dans le temps paraît plus précieux.",
     "Devant « plus que deux en stock » ou « offre valable aujourd'hui », prends une minute avant d'acheter. Et si tu utilises "
     "la rareté, qu'elle soit vraie."),
    ("pied_porte", "influence", "Le pied dans la porte",
     "Quelqu'un qui a accepté une petite demande accepte plus facilement une demande plus grande ensuite.",
     "Commence par une petite étape facile à accepter. Et si on te demande toujours un peu plus, arrête-toi et regarde où ça "
     "mène."),
    ("porte_au_nez", "influence", "La porte au nez",
     "On fait d'abord une demande énorme, puis on recule vers ce qu'on voulait vraiment. Par contraste, la deuxième demande "
     "paraît raisonnable.",
     "Quand une proposition te semble soudain « raisonnable » après une première exagérée, juge-la seule, sans la comparer."),
    ("perte", "influence", "L'aversion à la perte",
     "Une perte fait environ deux fois plus mal qu'un gain équivalent fait plaisir. On se bat plus pour ne pas perdre que pour "
     "gagner.",
     "Pour motiver, montre ce qu'on risque de perdre en n'agissant pas. Et quand tu as peur de perdre, rappelle-toi que cette "
     "peur grossit le danger."),
    ("ancrage", "influence", "L'effet d'ancrage",
     "Le premier chiffre qu'on entend influence fortement tous les jugements qui suivent.",
     "Dans une négociation, annonce ton chiffre en premier. Et quand on t'annonce un prix barré, juge le prix final, pas la "
     "réduction."),
    ("leurre", "influence", "L'effet leurre",
     "Ajouter une troisième option moins intéressante rend l'une des deux autres beaucoup plus attirante.",
     "Quand une option semble « évidente », regarde si une autre n'a pas été placée là juste pour la faire briller."),
    ("cadrage", "influence", "L'effet de cadrage",
     "La façon de présenter les mêmes faits change la façon dont on les perçoit. « 90 % de réussite » et « 10 % d'échec » "
     "disent la même chose.",
     "Présente tes propositions sous leur angle positif. Et quand on te présente un chiffre, retourne-le pour voir l'autre "
     "face."),
    ("contraste", "influence", "L'effet de contraste",
     "Une chose paraît différente selon ce à quoi on la compare.",
     "Pour montrer un progrès, montre d'abord clairement l'avant. Et avant d'acheter, compare avec ce qui compte vraiment, pas "
     "avec ce qu'on te met à côté."),
    # --- psychologie de l'argent
    ("prix_9", "argent", "Le prix qui finit par 9",
     "Un prix qui finit par 9 paraît nettement plus bas que le chiffre rond suivant : 99 semble bien moins cher que 100. Le "
     "premier chiffre domine la perception.",
     "Arrondis toujours les prix au chiffre supérieur dans ta tête avant de décider."),
    ("prix_rond", "argent", "Le prix rond",
     "Les chiffres ronds paraissent plus haut de gamme et sont plus faciles à lire. 100 évoque la qualité, 99 la bonne affaire.",
     "Si tu vends une prestation haut de gamme, choisis un prix rond. Pour une offre économique, un prix en 9."),
    ("regle_100", "argent", "La règle des 100",
     "Sous 100, une réduction en pourcentage paraît plus grande (« 20 % »). Au-dessus de 100, une réduction en montant paraît "
     "plus grande (« 50 de moins »).",
     "Quand tu fais une promotion, choisis la forme qui paraît la plus grande. Quand tu en vois une, calcule le montant réel."),
    ("trois_offres", "argent", "Les trois offres",
     "On juge un prix par rapport aux autres options présentées. L'offre du milieu paraît raisonnable entre une offre chère "
     "et une offre basique.",
     "Si tu proposes trois formules, mets au milieu celle que tu recommandes. Si on t'en propose trois, demande-toi si tu as "
     "vraiment besoin de celle du milieu."),
    ("compte_mental", "argent", "La comptabilité mentale",
     "On traite l'argent différemment selon d'où il vient ou à quoi il est destiné, alors que c'est le même argent. « 1 par "
     "jour » paraît moins cher que « 30 par mois ».",
     "Ramène toujours un prix à la même unité, par mois ou par an, avant de comparer. Une prime ou un cadeau en argent reste "
     "de l'argent."),
    # --- passer à l'action
    ("hick", "action", "La loi de Hick",
     "Plus il y a de choix et plus ils sont complexes, plus on met de temps à décider, et plus on abandonne.",
     "Simplifie : une seule demande claire à la fois. Un seul bouton vaut mieux que trois."),
    ("fogg", "action", "Le modèle de Fogg",
     "Un comportement arrive quand trois choses sont réunies en même temps : la motivation, la capacité et un déclencheur.",
     "Si une habitude ne prend pas, cherche ce qui manque : l'envie, la facilité ou le rappel. Souvent, c'est le rappel."),
    ("east", "action", "La méthode EAST",
     "Pour qu'on adopte un comportement, il doit être facile, attirant, social et proposé au bon moment.",
     "Pour une bonne habitude : rends-la facile, agréable, fais-la avec d'autres, et place-la au bon moment de ta journée."),
    ("comb", "action", "Le modèle COM-B",
     "Pour agir, il faut trois choses : la capacité, l'occasion et la motivation.",
     "Avant de reprocher à quelqu'un de ne pas agir, vérifie s'il sait le faire, s'il en a l'occasion, et s'il en a envie."),
    ("activation", "action", "L'énergie d'activation",
     "Le plus dur, c'est de commencer. Une première étape trop lourde bloque l'action, même si le reste est facile.",
     "Rends la première étape ridiculement simple : enfiler ses chaussures, ouvrir le document, écrire une phrase."),
    ("nudge", "action", "Le coup de pouce",
     "De petits changements dans la façon de présenter un choix influencent beaucoup la décision, sans rien interdire.",
     "Arrange ton environnement pour que le bon choix soit le plus simple : les fruits en vue, le téléphone dans l'autre pièce."),
    ("cobra", "action", "L'effet cobra",
     "Une récompense mal pensée peut produire l'effet inverse de celui qu'on cherchait.",
     "Avant de créer une prime ou une règle, demande-toi comment quelqu'un pourrait la contourner à son avantage."),
    ("aida", "action", "La méthode AIDA",
     "Pour convaincre, on suit quatre étapes : attirer l'attention, susciter l'intérêt, éveiller le désir, puis appeler à "
     "l'action.",
     "Avant de demander quoi que ce soit, assure-toi d'avoir d'abord capté l'attention et l'intérêt."),
    ("sept", "action", "La règle des 7 contacts",
     "Il faut en général environ 7 contacts avant qu'une personne passe à l'action. Une seule publicité convainc rarement.",
     "Ne te décourage pas après un premier message sans réponse. La présence régulière finit par compter."),
    # --- penser mieux
    ("premiers_principes", "penser", "Les premiers principes",
     "On décompose un problème jusqu'aux vérités de base, puis on reconstruit à partir de là, au lieu de copier les autres. On "
     "peut demander « pourquoi » cinq fois de suite pour trouver la vraie cause.",
     "Devant un problème, demande « pourquoi » cinq fois avant de chercher la solution."),
    ("jtbd", "penser", "Le travail à accomplir",
     "On n'achète pas un produit, on l'« embauche » pour accomplir une tâche. Celui qui achète une perceuse veut un trou, pas "
     "une perceuse.",
     "Parle du résultat que ton client veut obtenir, pas des caractéristiques de ce que tu vends."),
    ("competence", "penser", "Le cercle de compétence",
     "Il faut savoir où l'on est vraiment bon, et y rester, ou en sortir seulement en apprenant ou en se faisant aider.",
     "Concentre ton énergie là où tu es vraiment fort, et entoure-toi pour le reste."),
    ("inversion", "penser", "L'inversion",
     "Au lieu de se demander comment réussir, on se demande ce qui garantirait l'échec, puis on l'évite.",
     "Pour ton prochain projet, fais la liste de tout ce qui le ferait échouer, et règle chaque point un par un."),
    ("ockham", "penser", "Le rasoir d'Ockham",
     "L'explication la plus simple est souvent la bonne.",
     "Quand quelque chose ne marche pas, vérifie d'abord l'évidence avant d'imaginer une cause compliquée."),
    ("pareto", "penser", "La loi de Pareto",
     "Environ 80 % des résultats viennent de 20 % des efforts.",
     "Repère les quelques actions qui produisent l'essentiel de tes résultats, et donne-leur la priorité."),
    ("goulot", "penser", "La théorie des contraintes",
     "Tout système a un point de blocage qui limite tout le reste. Améliorer ailleurs ne sert à rien tant qu'il n'est pas "
     "réglé.",
     "Trouve ce qui te freine le plus en ce moment et concentre-toi uniquement là-dessus."),
    ("cout_opportunite", "penser", "Le coût d'opportunité",
     "Chaque choix a un coût caché : ce à quoi on renonce en ne choisissant pas autre chose.",
     "Avant de dire oui, demande-toi à quoi tu dis non en même temps."),
    ("rendements", "penser", "Les rendements décroissants",
     "Au-delà d'un certain point, chaque effort supplémentaire rapporte de moins en moins.",
     "Quand tes efforts rapportent de moins en moins, change d'approche au lieu d'insister."),
    ("second_ordre", "penser", "La pensée de second ordre",
     "On regarde non seulement les effets immédiats d'une décision, mais aussi les effets de ces effets.",
     "Avant de décider, demande-toi : « et ensuite, qu'est-ce qui se passe ? » Une promotion fait vendre aujourd'hui, mais "
     "peut habituer les clients à attendre les soldes."),
    ("carte", "penser", "La carte n'est pas le territoire",
     "Nos modèles et nos chiffres décrivent la réalité, mais ne sont pas la réalité.",
     "Ne te fie pas qu'aux tableaux et aux statistiques : va parler aux vraies personnes."),
    ("probabilites", "penser", "Penser en probabilités",
     "On raisonne en chances plutôt qu'en certitudes, et on prépare plusieurs scénarios.",
     "Ne mise jamais tout sur une seule option. Prévois ce que tu feras si ton plan principal ne marche pas."),
    ("haltere", "penser", "La stratégie de l'haltère",
     "On combine une base très sûre avec quelques petits paris audacieux, en évitant le milieu tiède.",
     "Garde l'essentiel de ton énergie sur ce qui marche, et réserve une petite part à l'essai de nouvelles choses."),
    ("survivant", "penser", "Le biais du survivant",
     "On regarde seulement ceux qui ont réussi, en oubliant tous ceux qui ont échoué et qu'on ne voit pas.",
     "Avant de copier une réussite, demande-toi combien ont essayé la même chose sans réussir."),
    # --- réussir sur la durée
    ("boucles", "reussir", "Les boucles de rétroaction",
     "Le résultat d'une action devient le point de départ de la suivante. Une boucle positive accélère, une boucle négative "
     "fait décliner.",
     "Repère ce qui s'auto-entretient dans ta vie, en bien ou en mal, et nourris les bonnes boucles."),
    ("interets_composes", "reussir", "L'effet cumulé",
     "De petits progrès réguliers s'additionnent et finissent par produire de grands résultats.",
     "Commence tôt et reste régulier. Un petit effort chaque jour bat un gros effort de temps en temps."),
    ("volant", "reussir", "L'effet volant d'inertie",
     "Un effort soutenu crée un élan qui finit par se maintenir presque tout seul. Dur à lancer, facile à entretenir.",
     "Les débuts sont toujours les plus lourds : tiens bon, l'élan vient après."),
    ("changer_coute", "reussir", "Le coût du changement",
     "Changer de fournisseur, d'outil ou d'habitude coûte du temps, de l'argent et de l'effort. C'est ce qui retient les gens.",
     "Pour fidéliser, rends ton service vraiment utile au quotidien. Et pour toi, ne reste pas quelque part seulement parce "
     "que partir te fatigue."),
    ("explorer", "reussir", "Explorer ou exploiter",
     "Il faut trouver l'équilibre entre essayer de nouvelles choses et tirer le meilleur de ce qui marche déjà.",
     "N'abandonne pas ce qui fonctionne pour la dernière nouveauté, mais garde un peu de place pour l'essai."),
    ("masse_critique", "reussir", "La masse critique",
     "Il existe un seuil au-delà duquel la croissance se nourrit d'elle-même.",
     "Concentre-toi sur un seul groupe de personnes jusqu'à y être solidement installé avant de t'élargir."),
    ("reseau", "reussir", "L'effet de réseau",
     "Une chose prend de la valeur à mesure que plus de gens l'utilisent.",
     "Investis dans les communautés où tu es déjà : chaque nouveau membre augmente la valeur pour tous."),

    # ===================================================================== toute la vie (ajout du 27/10/2026)
    # --- les pièges du cerveau
    ("negativite", "cerveau", "Le biais de négativité",
     "Le cerveau retient davantage le négatif que le positif. Une critique pèse plus lourd que plusieurs compliments.",
     "Le soir, note trois choses qui se sont bien passées dans ta journée. Tu rééquilibres ce que ton cerveau garde."),
    ("dunning_kruger", "cerveau", "L'effet Dunning-Kruger",
     "Quand on débute dans un domaine, on a tendance à surestimer son niveau, parce qu'on ne voit pas encore tout ce qu'on "
     "ne sait pas. Les plus compétents, eux, doutent souvent davantage.",
     "Plus tu es sûr de toi sur un sujet que tu connais peu, plus il est utile de demander l'avis de quelqu'un d'expérimenté."),
    ("halo", "cerveau", "L'effet de halo",
     "Une seule qualité visible, comme l'apparence ou l'assurance, colore tout le jugement qu'on porte sur une personne.",
     "Quand tu évalues quelqu'un, juge chaque point séparément. Et soigne la première impression : elle colore la suite."),
    ("projecteur", "cerveau", "L'effet projecteur",
     "On croit que les autres remarquent nos erreurs et nos défauts bien plus qu'ils ne le font vraiment. Chacun est surtout "
     "occupé par lui-même.",
     "La prochaine fois que tu as honte d'une petite erreur, rappelle-toi que la plupart des gens l'ont déjà oubliée."),
    ("planification", "cerveau", "L'erreur de planification",
     "On sous-estime presque toujours le temps nécessaire pour finir une tâche, même quand on s'est déjà trompé avant.",
     "Pour estimer un délai, regarde combien de temps ça t'a pris les fois précédentes, puis ajoute une marge."),
    ("optimisme", "cerveau", "Le biais d'optimisme",
     "On pense que les ennuis arrivent surtout aux autres. On se croit moins exposé aux accidents ou aux échecs.",
     "Garde ton optimisme, mais prévois un plan B pour les risques importants : santé, argent, travail."),
    ("recul_retrospectif", "cerveau", "Le biais rétrospectif",
     "Une fois qu'on connaît le résultat, on a l'impression qu'on l'avait vu venir. « Je le savais ! »",
     "Avant une décision, note ce que tu prévois. Tu verras ensuite honnêtement si tu avais raison."),
    ("faux_consensus", "cerveau", "L'effet de faux consensus",
     "On croit que la plupart des gens pensent comme nous et partagent nos goûts et nos opinions.",
     "Avant d'affirmer « tout le monde pense ça », demande l'avis de personnes très différentes de toi."),
    ("statu_ego", "cerveau", "Le biais d'auto-complaisance",
     "On attribue nos réussites à nos qualités, et nos échecs aux circonstances ou aux autres.",
     "Après un échec, cherche aussi ce qui dépendait de toi. Après une réussite, remercie ce qui t'a aidé."),
    ("dissonance", "cerveau", "La dissonance cognitive",
     "Quand nos actes et nos convictions se contredisent, on ressent un malaise. Pour l'apaiser, on modifie souvent nos "
     "convictions plutôt que nos actes.",
     "Quand tu te surprends à te trouver de bonnes excuses, demande-toi si tu ne cherches pas juste à calmer ce malaise."),
    ("reactance", "cerveau", "La réactance",
     "Quand on sent qu'on nous retire une liberté ou qu'on nous force la main, on a envie de faire exactement l'inverse.",
     "Pour convaincre, propose au lieu d'imposer, et laisse toujours un choix à la personne."),
    ("illusion_controle", "cerveau", "L'illusion de contrôle",
     "On croit avoir de l'influence sur des événements qui dépendent en réalité du hasard.",
     "Sépare ce qui dépend vraiment de toi de ce qui n'en dépend pas, et mets ton énergie dans le premier."),
    # --- émotions et stress
    ("etiqueter", "emotions", "Nommer ses émotions",
     "Mettre des mots précis sur ce qu'on ressent aide à calmer l'émotion. « Je suis frustré parce que… » apaise plus que de "
     "ruminer en silence.",
     "Quand une émotion monte, dis ou écris précisément ce que tu ressens et pourquoi. Plus le mot est précis, mieux c'est."),
    ("rumination", "emotions", "La rumination",
     "Ressasser une situation en boucle donne l'impression de chercher une solution, mais entretient surtout l'anxiété.",
     "Donne-toi un moment fixe pour réfléchir à un problème, par écrit, puis passe à une activité qui occupe tes mains."),
    ("respiration", "emotions", "Respirer pour se calmer",
     "Une respiration lente, avec une expiration plus longue que l'inspiration, aide le corps à sortir de l'état d'alerte.",
     "Avant une situation stressante, inspire calmement, puis expire lentement, plus longtemps. Recommence quelques fois."),
    ("colere", "emotions", "La colère qui monte",
     "La colère pousse à agir tout de suite, souvent d'une façon qu'on regrette ensuite.",
     "Quand tu sens la colère monter, ne réponds pas tout de suite : éloigne-toi, respire, et reviens quand tu es calme."),
    ("anxiete_anticipation", "emotions", "L'anxiété d'anticipation",
     "On souffre souvent plus en imaginant un événement difficile qu'en le vivant réellement.",
     "Écris le pire scénario, puis ce que tu ferais s'il arrivait. Avoir un plan réduit la peur."),
    ("gratitude", "emotions", "La gratitude",
     "Remarquer régulièrement ce qui va bien aide à se sentir mieux et rend plus attentif aux bons côtés de sa vie.",
     "Chaque soir, pense à une chose ou une personne qui t'a fait du bien aujourd'hui, et dis-le-lui de temps en temps."),
    ("acceptation", "emotions", "Accepter ses émotions",
     "Lutter contre une émotion désagréable a tendance à la renforcer. L'accueillir, sans la juger, l'aide à passer.",
     "Au lieu de te dire « je ne devrais pas ressentir ça », dis-toi « c'est normal de ressentir ça, ça va passer »."),
    ("surcharge", "emotions", "La surcharge mentale",
     "Garder en tête une longue liste de choses à faire fatigue l'esprit et donne une impression d'être débordé.",
     "Vide ta tête sur papier : note tout ce que tu dois faire, puis choisis seulement trois priorités pour la journée."),
    ("contagion_emotionnelle", "emotions", "La contagion émotionnelle",
     "Les émotions se transmettent d'une personne à l'autre, souvent sans qu'on s'en rende compte.",
     "Fais attention à l'humeur des gens que tu fréquentes le plus, et à celle que tu apportes toi-même aux autres."),
    ("hedonique", "emotions", "L'adaptation hédonique",
     "On s'habitue vite aux bonnes choses : le plaisir d'un achat ou d'une augmentation finit par retomber.",
     "Investis plutôt dans des expériences et des moments partagés, dont le souvenir dure plus longtemps."),
    # --- relations et couple
    ("ecoute_active", "relations", "L'écoute active",
     "Écouter vraiment, c'est chercher à comprendre l'autre avant de préparer sa réponse.",
     "Reformule ce que l'autre vient de dire avant de donner ton avis : « Si je comprends bien, tu… »."),
    ("je_tu", "relations", "Dire « je » plutôt que « tu »",
     "« Tu ne m'écoutes jamais » déclenche la défense. « Je me sens ignoré quand… » ouvre la discussion.",
     "Dans un désaccord, parle de ce que tu ressens et de ce dont tu as besoin, sans accuser."),
    ("benjamin_franklin", "relations", "L'effet Benjamin Franklin",
     "Quand quelqu'un nous rend un service, il a tendance à nous apprécier davantage ensuite.",
     "N'hésite pas à demander un petit service à quelqu'un dont tu veux te rapprocher."),
    ("proximite", "relations", "L'effet de proximité",
     "On se lie plus facilement avec les gens qu'on croise souvent. Les amitiés naissent de la répétition des rencontres.",
     "Pour créer des liens, fréquente régulièrement les mêmes lieux et les mêmes groupes."),
    ("prenom", "relations", "Le pouvoir du prénom",
     "Entendre son prénom attire l'attention et fait se sentir reconnu.",
     "Retiens le prénom des gens et utilise-le naturellement dans la conversation, sans en abuser."),
    ("reconnaissance_couple", "relations", "Les petites attentions",
     "Dans un couple, ce sont souvent les petits gestes répétés qui entretiennent le lien, plus que les grandes occasions.",
     "Remarque et remercie les petites choses que l'autre fait pour toi, même quand elles sont devenues habituelles."),
    ("langages", "relations", "Chacun sa façon d'aimer",
     "Tout le monde n'exprime pas son affection de la même manière : des mots, du temps, des gestes, des services, des "
     "cadeaux.",
     "Observe comment tes proches montrent leur affection : c'est souvent comme ça qu'ils aiment la recevoir."),
    ("conflit_cause", "relations", "Le vrai sujet de la dispute",
     "Dans une dispute, le sujet visible (la vaisselle, un retard) cache souvent un besoin plus profond : être respecté, "
     "écouté, aidé.",
     "Pendant un conflit, demande-toi : « de quoi est-ce qu'on parle vraiment ? »"),
    ("miroir", "relations", "L'effet miroir",
     "On se sent plus à l'aise avec quelqu'un dont l'attitude ressemble à la nôtre, comme le ton, le rythme ou la posture.",
     "Adapte un peu ton rythme et ton ton à ceux de la personne en face, sans la singer."),
    ("dire_non", "relations", "Savoir dire non",
     "Dire oui à tout par peur de décevoir épuise et finit par abîmer les relations.",
     "Dis non à la demande, pas à la personne : « Je ne peux pas cette fois, mais je pense à toi. »"),
    # --- confiance en soi
    ("imposteur", "confiance", "Le syndrome de l'imposteur",
     "Beaucoup de personnes compétentes ont l'impression de ne pas mériter leur place et craignent d'être « démasquées ».",
     "Garde une liste de tes réussites et des retours positifs reçus. Relis-la quand le doute revient."),
    ("comparaison_sociale", "confiance", "La comparaison sociale",
     "On évalue sa valeur en se comparant aux autres, souvent à ce qu'ils montrent de meilleur.",
     "Compare-toi à la personne que tu étais il y a un an, pas aux autres."),
    ("discours_interieur", "confiance", "Le discours intérieur",
     "La façon dont on se parle à soi-même influence notre confiance et notre manière d'agir.",
     "Parle-toi comme tu parlerais à un ami qui traverse la même situation."),
    ("etat_esprit", "confiance", "L'état d'esprit de progression",
     "Croire qu'on peut progresser avec l'effort aide à persévérer. Croire que les capacités sont figées pousse à éviter les "
     "défis.",
     "Ajoute « pas encore » à tes phrases : « je ne sais pas encore faire ça »."),
    ("posture", "confiance", "Le corps et l'assurance",
     "Notre posture et notre façon de bouger influencent la manière dont les autres nous perçoivent, et dont on se sent.",
     "Avant un rendez-vous important, redresse-toi, détends tes épaules et prends ton temps pour parler."),
    ("petites_victoires", "confiance", "Les petites victoires",
     "La confiance se construit en tenant de petits engagements envers soi-même, l'un après l'autre.",
     "Fixe-toi un petit objectif facile chaque jour et tiens-le. C'est une preuve que tu peux compter sur toi."),
    ("perfectionnisme", "confiance", "Le piège du perfectionnisme",
     "Vouloir que tout soit parfait pousse souvent à repousser, voire à ne jamais commencer.",
     "Vise « suffisamment bien » pour une première version, puis améliore ensuite."),
    ("critique", "confiance", "Recevoir une critique",
     "Une critique touche souvent notre estime de nous, alors qu'elle porte sur un acte, pas sur notre valeur.",
     "Avant de répondre, demande un exemple précis. Puis garde ce qui est utile et laisse le reste."),
    # --- passer à l'action
    ("deux_minutes", "action", "La règle des deux minutes",
     "Une tâche qui prend moins de deux minutes coûte plus d'énergie à être repoussée qu'à être faite.",
     "Si ça prend moins de deux minutes, fais-le tout de suite."),
    ("procrastination", "action", "La procrastination",
     "On repousse surtout les tâches qui nous mettent mal à l'aise : ennuyeuses, floues ou qui font peur d'échouer.",
     "Découpe la tâche en une toute première action précise, et engage-toi seulement sur celle-là."),
    ("empilement", "action", "Accrocher une habitude",
     "Une nouvelle habitude tient mieux quand on l'accroche à une habitude qu'on a déjà.",
     "Utilise la formule : « Après avoir… (habitude existante), je… (nouvelle habitude) »."),
    ("intention", "action", "Le plan « si… alors »",
     "Décider à l'avance quand et où on fera quelque chose augmente beaucoup les chances de le faire.",
     "Écris : « Si c'est lundi à 7 h, alors je vais marcher 15 minutes. » Plus c'est précis, mieux ça marche."),
    ("environnement", "action", "L'environnement décide",
     "Notre environnement influence nos comportements plus que notre volonté.",
     "Rends la bonne habitude visible et facile, et la mauvaise cachée et difficile."),
    ("fatigue_decision", "action", "La fatigue décisionnelle",
     "Plus on prend de décisions dans la journée, plus la qualité des suivantes baisse.",
     "Prends tes décisions importantes le matin, et simplifie les petites : repas, tenue, routine."),
    ("parkinson", "action", "La loi de Parkinson",
     "Le travail s'étire pour occuper tout le temps qu'on lui donne.",
     "Fixe-toi un délai plus court et précis pour chaque tâche."),
    # --- penser mieux
    ("journal_decision", "penser", "Juger une décision, pas son résultat",
     "Une bonne décision peut mal tourner par malchance, et une mauvaise peut réussir par chance.",
     "Après coup, juge ta décision sur les informations que tu avais au moment de choisir."),
    ("steelman", "penser", "Comprendre l'avis contraire",
     "On comprend mieux un sujet quand on est capable d'expliquer la meilleure version de l'avis opposé.",
     "Avant de contredire quelqu'un, résume son point de vue jusqu'à ce qu'il te dise « oui, c'est ça »."),
    ("dix_dix_dix", "penser", "La règle 10-10-10",
     "Une décision paraît différente selon qu'on pense à ses effets dans 10 minutes, 10 mois ou 10 ans.",
     "Devant un choix difficile, demande-toi ce que tu en penseras dans 10 minutes, dans 10 mois et dans 10 ans."),
    ("pre_mortem", "penser", "Le pré-mortem",
     "On imagine que le projet a déjà échoué, puis on cherche pourquoi. Ça fait apparaître les risques qu'on ne voulait pas "
     "voir.",
     "Avant de lancer un projet, écris : « Six mois plus tard, c'est un échec parce que… », et corrige ces points."),
    ("correlation", "penser", "Corrélation n'est pas cause",
     "Deux choses qui arrivent ensemble ne sont pas forcément liées par une cause.",
     "Devant un lien qui paraît évident, cherche une troisième explication possible."),
    # --- mémoire et apprentissage
    ("oubli", "memoire", "La courbe de l'oubli",
     "On oublie très vite ce qu'on vient d'apprendre si on ne le revoit pas.",
     "Revois une notion le lendemain, puis quelques jours après, puis la semaine suivante."),
    ("rappel_actif", "memoire", "Se tester plutôt que relire",
     "Essayer de se rappeler une information la grave mieux que la relire plusieurs fois.",
     "Ferme ton cahier et essaie de réexpliquer de mémoire ce que tu viens de lire."),
    ("feynman", "memoire", "Expliquer pour comprendre",
     "Expliquer une notion avec des mots simples, comme à un enfant, montre tout de suite ce qu'on n'a pas compris.",
     "Explique ce que tu apprends à quelqu'un, ou à voix haute. Là où tu bloques, retourne étudier."),
    ("multitache", "memoire", "Le mythe du multitâche",
     "Le cerveau ne fait pas vraiment deux choses à la fois : il passe de l'une à l'autre, et perd du temps à chaque passage.",
     "Fais une seule chose à la fois, par blocs de temps, notifications coupées."),
    ("pauses", "memoire", "Le pouvoir des pauses",
     "Les pauses et le sommeil aident le cerveau à consolider ce qu'il a appris.",
     "Travaille par périodes concentrées, puis fais une vraie pause, loin de l'écran."),
    ("emotion_memoire", "memoire", "Les émotions et la mémoire",
     "On retient mieux ce qui nous a fait ressentir quelque chose.",
     "Pour retenir ou faire retenir, raconte une histoire ou relie l'information à quelque chose qui compte pour toi."),
    ("primaute", "memoire", "Le début et la fin",
     "Dans une liste ou un discours, on retient surtout ce qui vient au début et à la fin.",
     "Mets ton message le plus important au début, et répète-le à la fin."),
    # --- au travail
    ("peter", "travail", "Le principe de Peter",
     "Dans une organisation, on a tendance à promouvoir les gens jusqu'à un poste où ils ne sont plus aussi à l'aise.",
     "Avant d'accepter ou de proposer une promotion, vérifie qu'elle demande les mêmes forces que le poste actuel."),
    ("pygmalion", "travail", "L'effet Pygmalion",
     "Les attentes qu'on a envers quelqu'un influencent souvent ses performances.",
     "Montre à tes collègues ou à ton équipe que tu crois en leurs capacités, avec des exemples concrets."),
    ("feedback_sandwich", "travail", "Faire un retour utile",
     "Un retour vague comme « c'est bien » ou « c'est nul » n'aide personne à progresser.",
     "Dis ce que tu as observé, l'effet que ça a eu, et ce que tu proposes pour la prochaine fois."),
    ("reunion", "travail", "Les réunions sans fin",
     "Une réunion sans objectif clair s'allonge et décide peu.",
     "Commence chaque réunion par une question : « Qu'est-ce qu'on doit avoir décidé en sortant ? »"),
    ("ringelmann", "travail", "L'effet Ringelmann",
     "Dans un grand groupe, chacun a tendance à fournir moins d'effort, parce que sa part se voit moins.",
     "Donne à chacun une responsabilité précise et visible."),
    ("flow", "travail", "L'état de flow",
     "On est pleinement absorbé quand une tâche est assez difficile pour nous stimuler, sans l'être trop.",
     "Choisis des défis juste au-dessus de ton niveau, et protège de longues plages sans interruption."),
    ("reconnaissance_travail", "travail", "La reconnaissance au travail",
     "Se sentir reconnu pour son travail motive souvent autant qu'une récompense matérielle.",
     "Remercie précisément : dis ce que la personne a fait et ce que ça a permis."),
    # --- famille et éducation
    ("feliciter_effort", "famille", "Féliciter l'effort",
     "Féliciter un enfant pour son effort plutôt que pour son intelligence l'encourage à persévérer face aux difficultés.",
     "Dis « tu as bien travaillé pour y arriver » plutôt que « tu es intelligent »."),
    ("choix_limite", "famille", "Le choix limité",
     "Un enfant coopère plus facilement quand on lui laisse choisir entre deux options acceptables.",
     "Au lieu de « mets ton manteau », propose : « tu mets le bleu ou le rouge ? »"),
    ("exemple", "famille", "L'exemple compte plus que les mots",
     "Les enfants apprennent surtout en imitant ce que font les adultes autour d'eux.",
     "Avant de demander quelque chose à ton enfant, vérifie que tu le fais toi-même."),
    ("attention", "famille", "Le besoin d'attention",
     "Un enfant qui manque d'attention peut chercher à l'obtenir par des bêtises : même une réprimande vaut mieux que rien.",
     "Accorde chaque jour un petit moment d'attention complète, sans écran, à chaque enfant."),
    ("emotions_enfant", "famille", "Accueillir les émotions de l'enfant",
     "Un enfant se calme plus vite quand on reconnaît son émotion plutôt que de la nier.",
     "Dis-lui : « Je vois que tu es en colère parce que… » avant de poser la limite."),
    ("routine", "famille", "La force des routines",
     "Des routines prévisibles rassurent et réduisent les conflits du quotidien.",
     "Installe les mêmes étapes, dans le même ordre, au réveil et au coucher."),
    # --- corps et esprit
    ("sommeil", "corps", "Le sommeil et l'humeur",
     "Un manque de sommeil rend plus irritable, plus impulsif et moins concentré.",
     "Garde des horaires de coucher réguliers, et laisse le téléphone hors de la chambre."),
    ("mouvement", "corps", "Bouger pour le moral",
     "L'activité physique régulière aide à réduire le stress et améliore l'humeur.",
     "Commence petit : une marche de dix minutes après le repas, tous les jours."),
    ("faim", "corps", "La faim et les décisions",
     "La faim rend plus irritable et pousse à des choix impulsifs, notamment en faisant les courses.",
     "Évite les décisions importantes et les courses le ventre vide."),
    ("nature", "corps", "Le pouvoir de la nature",
     "Passer du temps dehors, au calme ou au vert, aide à se détendre et à récupérer de la fatigue mentale.",
     "Fais une pause dehors chaque jour, même courte, sans téléphone."),
    ("ennui", "corps", "Le pouvoir de l'ennui",
     "S'ennuyer laisse l'esprit vagabonder, ce qui favorise les idées et la créativité.",
     "Accorde-toi des moments sans écran ni musique : ton esprit fera le reste."),
    # --- écrans et réseaux sociaux
    ("recompense_variable", "ecrans", "La récompense imprévisible",
     "Ce qui récompense de façon imprévisible, comme une notification ou un nouveau like, donne envie d'y revenir sans cesse.",
     "Désactive les notifications non essentielles et consulte ton téléphone à des moments choisis."),
    ("defilement", "ecrans", "Le défilement sans fin",
     "Sans fin naturelle, le fil d'actualité ne donne aucun signal d'arrêt : on continue sans s'en rendre compte.",
     "Fixe-toi une limite avant d'ouvrir l'application : un temps ou un nombre de vidéos."),
    ("vitrine", "ecrans", "La vitrine des réseaux",
     "Sur les réseaux, chacun montre surtout le meilleur de sa vie, ce qui fausse la comparaison.",
     "Rappelle-toi que tu compares tes coulisses avec la vitrine des autres."),
    ("fomo", "ecrans", "La peur de rater quelque chose",
     "La crainte de manquer une information ou un événement pousse à rester connecté en permanence.",
     "Choisis consciemment ce que tu acceptes de manquer. Rien d'important ne disparaît en une heure."),
    ("chambre_echo", "ecrans", "La chambre d'écho",
     "Les réseaux nous montrent surtout des contenus proches de ce qu'on pense déjà, ce qui renforce nos opinions.",
     "Suis volontairement quelques sources sérieuses qui ne pensent pas comme toi."),
    ("telephone_table", "ecrans", "Le téléphone sur la table",
     "Un téléphone visible pendant une conversation la rend moins profonde, même s'il ne sonne pas.",
     "Pendant un repas ou une discussion importante, range ton téléphone hors de vue."),
]

# Travail et foi (demande de Stéphane, 30/11/2026) : quand les sujets « travail » sont traités, les Reels sur le travail
# passent à ces sujets, dans cet ordre : le travail et la foi, puis la foi en Dieu et en Jésus-Christ, puis le travail
# dans la Bible. Hors de la rotation ordinaire (prochain) : seul prochain_foi les choisit. Versets : Louis Segond
# (domaine public), relevés mot pour mot sur BibleGateway (version LSG) le 30/11/2026 ; le Reel les cite tels quels.
SUJETS_FOI: list[tuple[str, str, str, str, str]] = [
    # --- le travail et la foi
    ("foi_sens_travail", "foi", "Travailler comme pour Dieu",
     "Colossiens 3.23 : « Tout ce que vous faites, faites-le de bon coeur, comme pour le Seigneur et non pour des "
     "hommes. » Un travail fait pour Dieu ne dépend plus seulement du regard du chef ou des collègues.",
     "Avant de commencer ta journée, dédie ton travail à Dieu ; fais la tâche la plus ingrate avec le même soin que "
     "celle qui se voit."),
    ("foi_inquietude", "foi", "Travailler sans angoisse du lendemain",
     "Matthieu 6.34 : « Ne vous inquiétez donc pas du lendemain; car le lendemain aura soin de lui-même. A chaque jour "
     "suffit sa peine. » L'inquiétude pour demain vole l'énergie dont on a besoin aujourd'hui.",
     "Le soir, écris les trois tâches de demain, confie-les à Dieu dans une courte prière, puis arrête d'y penser."),
    ("foi_repos", "foi", "Le repos voulu par Dieu",
     "Exode 20.9-10 : « Tu travailleras six jours, et tu feras tout ton ouvrage. Mais le septième jour est le jour du "
     "repos de l'Éternel, ton Dieu: tu ne feras aucun ouvrage. » Le repos fait partie du commandement, pas de la paresse.",
     "Garde chaque semaine un vrai jour sans travail ni mails professionnels, pour Dieu, ta famille et ton corps."),
    ("foi_confier_projets", "foi", "Confier ses projets à Dieu",
     "Proverbes 16.3 : « Recommande à l'Éternel tes oeuvres, Et tes projets réussiront. » Travailler avec sérieux et "
     "remettre le résultat à Dieu libère de la peur d'échouer.",
     "Avant un rendez-vous important, prépare-le à fond, puis prie pour le confier et y aller en paix."),
    ("foi_integrite", "foi", "Fidèle dans les petites choses",
     "Luc 16.10 : « Celui qui est fidèle dans les moindres choses l'est aussi dans les grandes, et celui qui est injuste "
     "dans les moindres choses l'est aussi dans les grandes. » L'honnêteté se joue dans les détails : une note de frais, "
     "une heure déclarée, une promesse.",
     "Choisis un petit domaine où tu arrondis la vérité au travail et sois irréprochable là-dessus cette semaine."),
    # --- la foi en Dieu et en Jésus-Christ
    ("jesus_charpentier", "foi", "Jésus, un artisan",
     "Marc 6.3 : « N'est-ce pas le charpentier, le fils de Marie, le frère de Jacques, de Joses, de Jude et de Simon? » "
     "Avant d'enseigner, Jésus a travaillé de ses mains : aucun métier honnête n'est trop petit.",
     "Regarde ton travail de tous les jours, même répétitif, comme un lieu où Dieu est présent."),
    ("jesus_repos", "foi", "Venir à Jésus quand on est épuisé",
     "Matthieu 11.28 : « Venez à moi, vous tous qui êtes fatigués et chargés, et je vous donnerai du repos. » La fatigue "
     "du travail n'est pas une faiblesse à cacher : Jésus invite à la lui apporter.",
     "Quand la pression monte, prends deux minutes à l'écart, respire et dis-lui simplement ce qui te pèse."),
    ("jesus_serviteur", "foi", "Diriger en servant",
     "Marc 10.43-44 : « quiconque veut être grand parmi vous, qu'il soit votre serviteur; et quiconque veut être le "
     "premier parmi vous, qu'il soit l'esclave de tous. » Pour Jésus, l'autorité se mesure au service rendu.",
     "Si tu encadres une équipe, demande chaque semaine à chacun : « De quoi as-tu besoin pour bien travailler ? »"),
    ("foi_recommencer", "foi", "Recommencer sur sa parole",
     "Luc 5.5 : « Simon lui répondit: Maître, nous avons travaillé toute la nuit sans rien prendre; mais, sur ta parole, "
     "je jetterai le filet. » Pierre, épuisé et bredouille, accepte d'essayer encore une fois.",
     "Après un échec, ne recommence pas par orgueil ni par peur : prie, écoute un bon conseil, puis relance une seule fois, "
     "autrement."),
    ("foi_force", "foi", "La force pour tenir",
     "Philippiens 4.13 : « Je puis tout par celui qui me fortifie. » Paul l'écrit en prison : il ne parle pas de tout "
     "réussir, mais de tenir dans l'abondance comme dans le manque.",
     "Dans une période dure au travail, demande chaque matin la force pour la journée, pas pour toute l'année."),
    # --- le travail dans la Bible
    ("bible_eden", "foi", "Le travail avant la chute",
     "Genèse 2.15 : « L'Éternel Dieu prit l'homme, et le plaça dans le jardin d'Éden pour le cultiver et pour le "
     "garder. » Dans la Bible, le travail existe avant la faute : il fait partie de la vocation de l'homme.",
     "Cultiver et garder : demande-toi ce que ton travail fait grandir et ce qu'il protège."),
    ("bible_fourmi", "foi", "La leçon de la fourmi",
     "Proverbes 6.6-8 : « Va vers la fourmi, paresseux; Considère ses voies, et deviens sage. Elle n'a ni chef, Ni "
     "inspecteur, ni maître; Elle prépare en été sa nourriture, Elle amasse pendant la moisson de quoi manger. »",
     "Travaille sans attendre qu'on te surveille, et mets de côté pendant les bonnes périodes pour les mois difficiles."),
    ("bible_talents", "foi", "La parabole des talents",
     "Matthieu 25.21 : « Son maître lui dit: C'est bien, bon et fidèle serviteur; tu as été fidèle en peu de chose, je te "
     "confierai beaucoup; entre dans la joie de ton maître. » Dieu confie des capacités pour qu'on les fasse fructifier, "
     "pas pour les enterrer par peur.",
     "Note un don que tu n'utilises pas au travail et trouve une occasion concrète de t'en servir ce mois-ci."),
    ("bible_diligence", "foi", "La main diligente",
     "Proverbes 10.4 : « Celui qui agit d'une main lâche s'appauvrit, Mais la main des diligents enrichit. » La Bible "
     "valorise le travail fait avec soin et constance.",
     "Choisis une tâche que tu bâcles d'habitude et fais-la en entier, avec soin, sans la remettre à plus tard."),
    ("bible_joseph", "foi", "Joseph, fidèle même en prison",
     "Joseph, vendu par ses frères puis jeté en prison, y travaille avec sérieux au point qu'on lui confie la "
     "responsabilité des autres prisonniers, Genèse 39.23 : « parce que l'Éternel était avec lui. »",
     "Dans un poste que tu n'as pas choisi, fais ton travail comme si c'était déjà le bon : la fidélité se remarque."),
    ("bible_nehemie", "foi", "Néhémie et le chantier de la muraille",
     "Néhémie fait rebâtir la muraille de Jérusalem en confiant à chaque famille la portion devant sa maison, "
     "Néhémie 4.6 : « Nous rebâtîmes la muraille, qui fut partout achevée jusqu'à la moitié de sa hauteur. »",
     "Pour un grand projet, découpe-le en portions claires et donne à chacun la sienne, près de ce qui le concerne."),
    ("bible_paul_tentes", "foi", "Paul, faiseur de tentes",
     "Actes 18.3 : « et, comme il avait le même métier, il demeura chez eux et y travailla: ils étaient faiseurs de "
     "tentes. » L'apôtre Paul gagnait sa vie de ses mains tout en annonçant l'Évangile.",
     "Ton métier n'est pas un obstacle à ta foi : vis-la là où tu travailles, par ta manière de travailler."),
    ("bible_salaire", "foi", "L'ouvrier mérite son salaire",
     "Luc 10.7 : « car l'ouvrier mérite son salaire. » Être payé justement pour son travail n'a rien de honteux, et payer "
     "justement les autres est un devoir.",
     "Ose demander un prix juste pour ton travail, et paie toujours à temps ceux qui travaillent pour toi."),
    ("bible_deux_valent_mieux", "foi", "Deux valent mieux qu'un",
     "Ecclésiaste 4.9-10 : « Deux valent mieux qu'un, parce qu'ils retirent un bon salaire de leur travail. Car, s'ils "
     "tombent, l'un relève son compagnon; mais malheur à celui qui est seul et qui tombe, sans avoir un second pour le "
     "relever! »",
     "Trouve un collègue ou un ami de confiance avec qui faire le point chaque semaine sur ton travail."),
    ("bible_travailler", "foi", "Travailler pour vivre dignement",
     "2 Thessaloniciens 3.10 : « Si quelqu'un ne veut pas travailler, qu'il ne mange pas non plus. » Paul vise ceux qui "
     "refusent de travailler en comptant sur les autres, pas ceux qui ne peuvent pas.",
     "Fais ta part, et aide ceux qui cherchent du travail plutôt que de les juger."),
]

PAR_ID = {s[0]: s for s in SUJETS + SUJETS_FOI}


def prochain(publies: list[str]) -> tuple[tuple[str, str, str, str, str], str]:
    """(sujet, angle) suivant : les catégories tournent dans l'ordre ; dans chacune, le sujet le moins traité (le premier
    du catalogue à égalité). Un sujet déjà traité n fois revient avec l'angle ANGLES[n]."""
    compte: dict[str, int] = {}
    for p in publies:
        compte[p] = compte.get(p, 0) + 1
    ordre = list(CATEGORIES)
    derniere = PAR_ID[publies[-1]][1] if publies and publies[-1] in PAR_ID else ordre[-1]
    minimum = min(compte.get(s[0], 0) for s in SUJETS)  # on finit un tour du catalogue avant d'en commencer un autre
    for k in range(1, len(ordre) + 1):
        cat = ordre[(ordre.index(derniere) + k) % len(ordre)]
        for s in SUJETS:
            if s[1] == cat and compte.get(s[0], 0) == minimum:
                return s, ANGLES[minimum % len(ANGLES)]
    return SUJETS[0], ""


def prochain_travail(publies: list[str]) -> tuple[tuple[str, str, str, str, str], str]:
    """(sujet, angle) pour un Reel sur le travail : un sujet de la catégorie encore jamais traité, sinon le sujet suivant
    de la rotation, pris sous l'angle du travail."""
    for s in SUJETS:
        if s[1] == "travail" and s[0] not in publies:
            return s, ""
    return prochain(publies)[0], ANGLES[1]


def prochain_foi(publies: list[str]) -> tuple[tuple[str, str, str, str, str], str] | None:
    """Le premier sujet « travail et foi » jamais traité, dans l'ordre du catalogue (du plus général au plus biblique) ;
    None quand ils sont tous traités."""
    for s in SUJETS_FOI:
        if s[0] not in publies:
            return s, ""
    return None

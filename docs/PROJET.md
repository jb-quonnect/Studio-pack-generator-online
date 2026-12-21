# Studio Pack Generator Online : état du projet

Mis à jour le 21 décembre 2026. Ce document dit ce que fait l'appli, ce qui marche, ce qui ne marche pas et ce qu'on fait ensuite. L'historique des sessions de travail est dans [JOURNAL.md](JOURNAL.md).

## Ce que fait l'appli

L'appli web fabrique des packs d'histoires audio pour les boîtes Lunii et les installe sur l'appareil depuis le navigateur. On part d'un podcast (recherche iTunes et Radio France, ou adresse d'un flux RSS), de fichiers audio ou d'un dossier zippé. On range les épisodes en chapitres dans l'atelier : un explorateur à glisser-déposer, et à côté un panneau où l'on règle le titre, l'image et la voix de chaque chapitre ou histoire. La voix est générée (Piper, ou gTTS en secours) ou enregistrée par l'utilisateur. L'appli convertit ensuite le pack au format natif Lunii. L'onglet « Ma Lunii » installe, trie et supprime les packs sur l'appareil branché en USB, avec Chrome ou Edge.

Le code est en Python avec Streamlit, hébergé sur Coolify à partir du Dockerfile (vérifié dans Coolify le 21/12/2026). Chaque push sur `main` part en production. Les statistiques de visite passent par Umami, qui fonctionne. Le site sert à JB et à quelques membres de la communauté des bidouilleurs Lunii. Le dépôt GitHub est public. C'est un projet personnel : aucune société ne doit être citée dans le dépôt ni sur le site.

## Où on en est

| Fonction | État |
|---|---|
| Recherche de podcasts (iTunes, Radio France) | Marche. Radio France passe par une API interne et un jeton écrit dans le code. |
| Import d'un flux RSS | Marche. Deux épisodes de même titre s'écrasent. |
| Import de fichiers audio ou d'un dossier zippé | Marche. Un ZIP de plus de deux niveaux est aplati ; les ZIP créés sur Mac ajoutent des fichiers parasites. |
| Atelier (explorateur à glisser-déposer et panneau de réglages) | Nouveau le 21/12/2026, testé en local. Un second « Appliquer » dans l'éditeur peut encore aplatir les chapitres. |
| Voix de navigation | Marche, générée ou enregistrée par l'utilisateur. Un échec de synthèse est signalé après la génération. |
| Simulateur | Approximatif : la touche maison revient toujours au début. |
| Éditeur d'images | Marche, depuis l'atelier : couverture, chapitres et histoires, titre mis en page ou image importée, aperçu du rendu en 16 gris de la Lunii. |
| Conversion Lunii | Vérifiée sur une V2 en juillet 2026. Corrigée le 21/12/2026 (démarrage sur la première histoire, retour sur l'histoire jouée, `bt` des petits packs) : à revérifier sur la V2. |
| Gestionnaire « Ma Lunii » sur V2 | Marche ; à revérifier avec les correctifs du 21/12/2026. |
| Lunii V3 | Validée sur l'appareil le 21/12/2026. Un pack Radio France (« Grandir avec Doudou ») converti par l'appli et installé par « Ma Lunii » (bouton « Installer un autre pack (.zip) ») s'affiche, se lit, survit à l'extinction. Le bouton « Installer sur ma Lunii » de l'étape 4 n'a pas fonctionné (voir étape 2 ci-dessous). |
| ZIP « Studio » téléchargeable | Lisible par l'appli seulement : STUdio et les autres lecteurs ne retrouvent pas les fichiers audio des histoires. |

Chaque visiteur a désormais son propre dossier de travail (corrigé le 21/12/2026). Les défauts restants sont dans [AUDIT-2026-12.md](AUDIT-2026-12.md).

## La Lunii V3

JB a acheté fin 2026 une Lunii de dernière génération, une V3 à chiffrement AES. Le code actuel ne sait pas installer de pack dessus : il copie un pack chiffré pour la V2.

L'outil Lunii.QT publie une méthode pour ce type d'appareil, qui dépend de la version du fichier `.md` de l'appareil. Le détail est dans [LUNII-FORMAT.md](LUNII-FORMAT.md#3-chiffrement).

Le 21 décembre, un premier pack de test a été copié sur la Lunii, alors en firmware 3.1.5 avec un `.md` version 6. La Lunii est restée bloquée sur son écran d'initialisation : elle exige l'application mobile au premier démarrage. JB a créé un second compte Lunii, le premier ayant atteint la limite de trois appareils, et a initialisé l'appareil. Cette initialisation a effacé le pack de test, installé le pack offert par Lunii, mis à jour le firmware en 3.3.4 et fait passer le `.md` en version 7.

Le 21 décembre, un second pack de test, chiffré selon la méthode de la version 7 avec le marqueur « pack d'usine » à 0, a été installé avec l'accord de JB. Il s'affiche, se lit jusqu'au bout, démarre sur sa première histoire et revient au menu des histoires en fin de lecture. « Ma Lunii » applique maintenant cette méthode à l'installation : le navigateur lit le `.md`, rechiffre chaque fichier en AES et écrit le `bt`. Le résultat est identique octet pour octet au pack qui a fonctionné.

Deux risques sont à surveiller : une synchronisation avec l'application mobile peut effacer les packs installés par USB, et une mise à jour du firmware peut fermer la méthode.

## Décisions

Prises le 21 décembre 2026 :

- l'appli doit gérer toutes les générations de Lunii, V2 comprise ;
- la cible est la Lunii : la compatibilité avec STUdio, Telmi ou Conty n'est pas un objectif ;
- pas de préproduction : on teste en local, puis on pousse sur `main` ;
- le dépôt reste public, sous réserve de l'audit juridique ([AUDIT-JURIDIQUE.md](AUDIT-JURIDIQUE.md)) ;
- c'est un projet personnel : aucune mention de société dans le dépôt ni sur le site ;
- le code est publié sous licence PolyForm Noncommercial 1.0.0, au nom du pseudo « jbq » : partage autorisé, sans usage commercial, avec citation de la source ;
- on garde l'import de dossier zippé ; on retire l'onglet Extraction, le sélecteur basique/expert, le diagnostic affiché aux visiteurs et le choix V2/V3 avec saisie de clés AES (fait le 21/12/2026) ;
- l'atelier se limite à un arbre de chapitres et d'histoires, sans histoire interactive ; chaque titre peut avoir une voix générée ou la voix de l'utilisateur ;
- l'option « Mode nuit » est retirée : elle n'avait aucun effet sur le pack Lunii.

## Prochaines étapes

1. Tester sur les appareils les changements du 21/12/2026 (JB, sur la V2 le soir même) :
   - V2, pack de 1 à 3 histoires installé par « Ma Lunii » : il se lit jusqu'au bout et revient au menu (vérifie le `bt` sans rembourrage) ;
   - V2, pack avec chapitres : démarrage sur le premier élément, retour sur l'histoire écoutée en fin de lecture ;
   - atelier : un titre avec la voix de JB, l'image d'un chapitre modifiée, résultat écouté sur la Lunii ;
   - V3 : installation complète d'un nouveau pack par « Ma Lunii », jamais faite par l'écran du site (le pack de test 1479FCC3 est encore sur l'appareil).
   - V3 : ne pas accepter la réparation Windows, installer un pack, éjecter proprement, rebrancher : le pack est-il toujours là, le popup revient-il ? (les packs de test ont disparu le 21/12/2026 après une réparation du lecteur, voir JOURNAL.md).
   En cas d'échec, noter le modèle, le pack, l'écran ou le message affiché, et à quel moment de la navigation.
2. Retours de JB après l'essai V3 du 21/12/2026 :
   - Installation directe : après « Installer sur ma Lunii » (étape 4), rien ne s'installait ; il a fallu télécharger le pack puis le choisir par « Installer un autre pack (.zip) ». Cause non établie, à reproduire dans un navigateur. Le `fetch` du ZIP préparé partait de `document.referrer`, qui peut être vide dans l'iframe du composant : il part maintenant de l'adresse de la page parente, et les erreurs restent affichées 15 s. À vérifier sur l'appareil.
   - Étapes 3 et 4 de « Créer un pack » mal expliquées : l'étape 3 (télécharger le pack Studio) paraît inutile puisqu'il faut toujours reconvertir au format Lunii. Une fois la conversion finie, l'étape 4 se replie et cache le téléchargement et l'installation. Fait : un seul bloc « 3. Mon pack pour la Lunii » qui reste ouvert après la conversion, le ZIP Studio rangé dans un volet « Autre appareil » (à valider à l'écran).
   - Bug d'affichage en revenant sur « Créer un pack » après une installation : l'atelier s'affiche vide à gauche (arbre et contenu absents), seul le panneau « Accueil du pack » est visible. Cause probable : le cadre du composant était dimensionné d'après une mesure faite alors qu'il était masqué (10 px de haut). Corrigé par un plancher de hauteur et un ResizeObserver dans `pack_explorer/index.html` ; à vérifier dans un navigateur.
   - Simulateur de navigation : audit fait le 21/12/2026 (voir JOURNAL.md). Corrigés : position périmée après une régénération (« Nœud actuel introuvable »), Home qui ramenait toujours à l'accueil au lieu de suivre la transition du pack, pas de fin d'histoire, liste de 195 options affichée en entier, clics qui relançaient toute la page (le simulateur est maintenant un fragment). Reste à faire : audio non lu automatiquement (chaque lecteur est à cliquer), un seul pas de molette par clic (ajout de ±10 seulement), aucune pause ni durée simulées, aucun test dans un navigateur.
3. Rendre la génération fiable (titres tronqués et épisodes RSS homonymes corrigés le 21/12/2026) : empêcher l'éditeur de réappliquer un ancien état de l'organiseur.
4. « Ma Lunii » : liste à la façon de l'atelier, écrite le 21/12/2026 et testée sous Node avec un faux appareil (sélection Ctrl/Maj, clavier, glisser-déposer, Suppr, Ctrl+Z, bouton « Appliquer sur la Lunii » qui écrit le `.pi` une fois puis supprime les dossiers après confirmation). **Jamais essayée avec la Lunii branchée** : à tester par JB (glisser-déposer, Alt+↑↓, retrait puis « Appliquer », installation refusée tant que des modifications sont en attente). Pas de vignettes ni de titres pour les packs officiels de la V3.
5. Protéger le serveur : filtrer les adresses que le serveur télécharge, ajouter des délais maximaux et des plafonds de taille, sortir le jeton Radio France du code, corriger la mention légale.
6. Figer les versions des dépendances, faire vérifier l'appli elle-même par le contrôle de santé Docker.
7. Défauts mineurs connus : une régénération donne un nouvel UUID, donc un second pack sur l'appareil au lieu de remplacer le premier ; le ZIP « Studio » reste illisible par STUdio.

## Questions ouvertes

- Pourquoi le lecteur de la Lunii V3 était-il signalé « à réparer » dès le premier branchement, et la réparation Windows a-t-elle détaché les packs ? Le popup est apparu avant toute installation de notre part. Après la réinstallation d'un pack, une extinction propre et un rebranchement, le popup n'est pas revenu et les packs étaient présents (21/12/2026) : cause toujours inconnue, à surveiller.

- Le dépôt GitHub est rangé sous un compte dont le nom contient celui de la société. JB ne veut pas le déplacer pour l'instant (21/12/2026).

## Documents du projet

| Document | Contenu |
|---|---|
| [../README.md](../README.md) | Présentation publique |
| [../CLAUDE.md](../CLAUDE.md) | Consignes et pièges pour les sessions avec Claude Code |
| [LUNII-FORMAT.md](LUNII-FORMAT.md) | Format natif Lunii, V2 et V3 |
| [AUDIT-2026-12.md](AUDIT-2026-12.md) | Défauts relevés en décembre 2026, inventaire des fonctions |
| [AUDIT-JURIDIQUE.md](AUDIT-JURIDIQUE.md) | Points juridiques à surveiller |
| [JOURNAL.md](JOURNAL.md) | Journal des sessions |
| [archive/](archive/) | Spécifications d'origine et cadrage, périmés |

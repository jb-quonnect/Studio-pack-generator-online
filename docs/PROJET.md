# Studio Pack Generator Online : état du projet

Mis à jour le 21 décembre 2026. Ce document dit ce que fait l'appli, ce qui marche, ce qui ne marche pas et ce qu'on fait ensuite. L'historique des sessions de travail est dans [JOURNAL.md](JOURNAL.md).

## Ce que fait l'appli

L'appli web fabrique des packs d'histoires audio pour les boîtes Lunii et les installe sur l'appareil depuis le navigateur. On part d'un podcast (recherche iTunes et Radio France, ou adresse d'un flux RSS), de fichiers audio ou d'un dossier zippé. On range les épisodes en chapitres dans un explorateur à glisser-déposer, l'appli génère les voix de navigation (Piper, ou gTTS en secours), puis convertit le pack au format natif Lunii. L'onglet « Ma Lunii » installe, trie et supprime les packs sur l'appareil branché en USB, avec Chrome ou Edge.

Le code est en Python avec Streamlit, hébergé sur Coolify à partir du Dockerfile. Chaque push sur `main` part en production. Le site sert à JB et à quelques membres de la communauté des bidouilleurs Lunii. Le dépôt GitHub est public.

## Où on en est

| Fonction | État |
|---|---|
| Recherche de podcasts (iTunes, Radio France) | Marche. Radio France passe par une API interne et un jeton écrit dans le code. |
| Import d'un flux RSS | Marche. Deux épisodes de même titre s'écrasent. |
| Import de fichiers audio ou d'un dossier zippé | Marche. Un ZIP de plus de deux niveaux est aplati ; les ZIP créés sur Mac ajoutent des fichiers parasites. |
| Organiseur (explorateur à glisser-déposer) | Marche. Un second « Appliquer » dans l'éditeur peut aplatir les chapitres. |
| Voix de navigation | Marche. Un échec de synthèse passe inaperçu et donne un pack partiellement muet. |
| Simulateur | Approximatif : la touche maison revient toujours au début. |
| Conversion Lunii V2 | Marche, vérifiée sur une Lunii V2 en juillet 2026. |
| Gestionnaire « Ma Lunii » sur V2 | Marche. |
| Lunii V3 | Ne marche pas. Méthode trouvée, test sur appareil en cours (voir plus bas). |
| ZIP « Studio » téléchargeable | Lisible par l'appli seulement : STUdio et les autres lecteurs ne retrouvent pas les fichiers audio des histoires. |
| Extraction d'un pack en dossier | Défaillante : elle copie l'annonce à la place de l'histoire. |

Le défaut le plus grave touche le serveur : tous les visiteurs partagent le même dossier de travail. Un nouveau visiteur efface les fichiers de celui qui génère un pack, et un pack peut contenir les fichiers d'un autre. Le détail de ce point et des autres défauts est dans [AUDIT-2026-12.md](AUDIT-2026-12.md).

## La Lunii V3

JB a acheté fin 2026 une Lunii de dernière génération. Elle se présente comme une V3 : fichier `.md` en version 6, firmware 3.1.5, chiffrement AES. Le code actuel ne sait pas installer de pack dessus : il copie un pack chiffré pour la V2.

L'outil Lunii.QT publie une méthode pour ce type d'appareil : la clé AES se calcule à partir du numéro de série, et le fichier `bt` de chaque pack se copie depuis le `.md`. Le détail est dans [LUNII-FORMAT.md](LUNII-FORMAT.md#3-chiffrement). Le 21 décembre, un pack de test (« Choses à savoir - Histoire », 7 épisodes) a été chiffré de cette façon et copié sur l'appareil. Il reste à vérifier qu'il se lance et se termine sans erreur.

La Lunii n'a pas encore été initialisée avec l'application mobile : le compte de JB a atteint la limite de trois appareils. On ne sait pas encore si l'initialisation est nécessaire pour lire des packs installés par USB.

## Décisions

Prises le 21 décembre 2026 :

- l'appli doit gérer toutes les générations de Lunii, V2 comprise ;
- la cible est la Lunii : la compatibilité avec STUdio, Telmi ou Conty n'est pas un objectif ;
- pas de préproduction : on teste en local, puis on pousse sur `main` ;
- le dépôt reste public, sous réserve de l'audit juridique ([AUDIT-JURIDIQUE.md](AUDIT-JURIDIQUE.md)).

## Prochaines étapes

1. Lire le résultat du test sur la Lunii V3. S'il est bon, ajouter la V3 au gestionnaire « Ma Lunii » : le navigateur rechiffre le pack au moment de l'installation, le serveur continue de produire un seul format. Retirer le choix V2/V3 et la saisie de clés AES de l'écran de conversion.
2. Donner à chaque visiteur son propre dossier de travail, vider le dossier de sortie avant chaque génération et oublier le pack Lunii converti quand le pack change.
3. Rendre la génération fiable : ne plus tronquer les titres, afficher les échecs de conversion et de synthèse vocale, nommer les épisodes RSS sans collision, corriger l'organiseur et la limite de profondeur.
4. Protéger le serveur : filtrer les adresses que le serveur télécharge, ajouter des délais maximaux et des plafonds de taille, sortir le jeton Radio France du code, corriger la mention légale.
5. Retirer les fonctions inutilisées, une fois la liste validée par JB ([AUDIT-2026-12.md](AUDIT-2026-12.md#inventaire-des-fonctions)). Figer les versions des dépendances, faire vérifier l'appli elle-même par le contrôle de santé Docker, ajouter des tests automatiques sur la conversion Lunii.
6. Vérifier sur une Lunii la position de la molette à l'entrée d'un chapitre. Le générateur utilise une valeur que STUdio interprète comme « option au hasard ».

## Questions ouvertes

- Sous quelle licence publier le code ? Le README annonçait MIT jusqu'au 21 décembre 2026, sans fichier de licence.
- Les statistiques Umami fonctionnent-elles ? Le code laisse penser que non.
- Faut-il garder l'éditeur d'images, l'import de dossier zippé et l'extraction de pack ?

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

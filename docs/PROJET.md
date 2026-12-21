# Studio Pack Generator Online : état du projet

Mis à jour le 21 décembre 2026. Ce document dit ce que fait l'appli, ce qui marche, ce qui ne marche pas et ce qu'on fait ensuite. L'historique des sessions de travail est dans [JOURNAL.md](JOURNAL.md).

## Ce que fait l'appli

L'appli web fabrique des packs d'histoires audio pour les boîtes Lunii et les installe sur l'appareil depuis le navigateur. On part d'un podcast (recherche iTunes et Radio France, ou adresse d'un flux RSS), de fichiers audio ou d'un dossier zippé. On range les épisodes en chapitres dans un explorateur à glisser-déposer, l'appli génère les voix de navigation (Piper, ou gTTS en secours), puis convertit le pack au format natif Lunii. L'onglet « Ma Lunii » installe, trie et supprime les packs sur l'appareil branché en USB, avec Chrome ou Edge.

Le code est en Python avec Streamlit, hébergé sur Coolify à partir du Dockerfile (vérifié dans Coolify le 21/12/2026). Chaque push sur `main` part en production. Les statistiques de visite passent par Umami, qui fonctionne. Le site sert à JB et à quelques membres de la communauté des bidouilleurs Lunii. Le dépôt GitHub est public. C'est un projet personnel : aucune société ne doit être citée dans le dépôt ni sur le site.

## Où on en est

| Fonction | État |
|---|---|
| Recherche de podcasts (iTunes, Radio France) | Marche. Radio France passe par une API interne et un jeton écrit dans le code. |
| Import d'un flux RSS | Marche. Deux épisodes de même titre s'écrasent. |
| Import de fichiers audio ou d'un dossier zippé | Marche. Un ZIP de plus de deux niveaux est aplati ; les ZIP créés sur Mac ajoutent des fichiers parasites. |
| Organiseur (explorateur à glisser-déposer) | Marche. Un second « Appliquer » dans l'éditeur peut aplatir les chapitres. |
| Voix de navigation | Marche. Un échec de synthèse passe inaperçu et donne un pack partiellement muet. |
| Simulateur | Approximatif : la touche maison revient toujours au début. |
| Éditeur d'images (onglet « Modifier ») | Marche : couverture, chapitres et histoires, titre mis en page ou image importée, aperçu du rendu en 16 gris de la Lunii. |
| Conversion Lunii V2 | Marche, vérifiée sur une Lunii V2 en juillet 2026. |
| Gestionnaire « Ma Lunii » sur V2 | Marche. |
| Lunii V3 | Ne marche pas encore. Méthode trouvée, test sur appareil en cours (voir plus bas). |
| ZIP « Studio » téléchargeable | Lisible par l'appli seulement : STUdio et les autres lecteurs ne retrouvent pas les fichiers audio des histoires. |

Le défaut le plus grave touche le serveur : tous les visiteurs partagent le même dossier de travail. Un nouveau visiteur efface les fichiers de celui qui génère un pack, et un pack peut contenir les fichiers d'un autre. Le détail de ce point et des autres défauts est dans [AUDIT-2026-12.md](AUDIT-2026-12.md).

## La Lunii V3

JB a acheté fin 2026 une Lunii de dernière génération, une V3 à chiffrement AES. Le code actuel ne sait pas installer de pack dessus : il copie un pack chiffré pour la V2.

L'outil Lunii.QT publie une méthode pour ce type d'appareil, qui dépend de la version du fichier `.md` de l'appareil. Le détail est dans [LUNII-FORMAT.md](LUNII-FORMAT.md#3-chiffrement).

Le 21 décembre, un premier pack de test a été copié sur la Lunii, alors en firmware 3.1.5 avec un `.md` version 6. La Lunii est restée bloquée sur son écran d'initialisation : elle exige l'application mobile au premier démarrage. JB a créé un second compte Lunii, le premier ayant atteint la limite de trois appareils, et a initialisé l'appareil. Cette initialisation a effacé le pack de test, installé le pack offert par Lunii, mis à jour le firmware en 3.3.4 et fait passer le `.md` en version 7.

Un second pack de test est prêt, chiffré selon la méthode de la version 7. Le marqueur « pack d'usine » de son en-tête vaut 0 : un utilisateur de Lunii.QT a montré en novembre 2026 que ce réglage rend un pack lisible sur une V3 en firmware 3.3.4. Il reste à l'installer, avec l'accord de JB, puis à vérifier qu'il se lance et se termine sans erreur.

Deux risques sont à surveiller : une synchronisation avec l'application mobile peut effacer les packs installés par USB, et une mise à jour du firmware peut fermer la méthode.

## Décisions

Prises le 21 décembre 2026 :

- l'appli doit gérer toutes les générations de Lunii, V2 comprise ;
- la cible est la Lunii : la compatibilité avec STUdio, Telmi ou Conty n'est pas un objectif ;
- pas de préproduction : on teste en local, puis on pousse sur `main` ;
- le dépôt reste public, sous réserve de l'audit juridique ([AUDIT-JURIDIQUE.md](AUDIT-JURIDIQUE.md)) ;
- c'est un projet personnel : aucune mention de société dans le dépôt ni sur le site ;
- le code est publié sous licence PolyForm Noncommercial 1.0.0, au nom du pseudo « jbq » : partage autorisé, sans usage commercial, avec citation de la source ;
- on garde l'import de dossier zippé ; on retire l'onglet Extraction, le sélecteur basique/expert, le diagnostic affiché aux visiteurs et le choix V2/V3 avec saisie de clés AES (fait le 21/12/2026).

## Prochaines étapes

1. Installer le second pack de test sur la Lunii V3 et lire le résultat. S'il est bon, ajouter la V3 au gestionnaire « Ma Lunii » : le navigateur rechiffre le pack au moment de l'installation, selon la version du `.md`, et met le marqueur d'usine à 0. Le serveur continue de produire un seul format.
2. Donner à chaque visiteur son propre dossier de travail, vider le dossier de sortie avant chaque génération et oublier le pack Lunii converti quand le pack change.
3. Rendre la génération fiable : ne plus tronquer les titres, afficher les échecs de conversion et de synthèse vocale, nommer les épisodes RSS sans collision, corriger l'organiseur et la limite de profondeur.
4. Protéger le serveur : filtrer les adresses que le serveur télécharge, ajouter des délais maximaux et des plafonds de taille, sortir le jeton Radio France du code, corriger la mention légale.
5. Figer les versions des dépendances, faire vérifier l'appli elle-même par le contrôle de santé Docker, ajouter des tests automatiques sur la conversion Lunii. Le retrait des fonctions inutilisées est fait ; le mode nuit reste à tester sur la Lunii.
6. Vérifier sur une Lunii la position de la molette à l'entrée d'un chapitre. Le générateur utilise une valeur que STUdio interprète comme « option au hasard ».

## Questions ouvertes

- Le dépôt GitHub est rangé sous un compte dont le nom contient celui de la société. JB ne veut pas le déplacer pour l'instant (21/12/2026).
- Le mode nuit sert-il sur la Lunii ?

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

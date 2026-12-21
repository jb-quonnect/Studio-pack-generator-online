# Journal des sessions

Une entrée par session de travail, la plus récente en haut. L'état du projet et les prochaines étapes sont dans [PROJET.md](PROJET.md).

## 21 décembre 2026 : reprise du projet et Lunii V3

Reprise après quatre mois sans changement (dernier commit : sélection au clavier dans l'explorateur, août 2026).

**Audit.** Relecture complète du code par trois passes parallèles (génération et organiseur, application et déploiement, partie Lunii). Résultats dans [AUDIT-2026-12.md](AUDIT-2026-12.md). Le défaut le plus grave est le dossier de travail partagé entre tous les visiteurs du site. Audit juridique dans [AUDIT-JURIDIQUE.md](AUDIT-JURIDIQUE.md).

**Lunii V3.** Nouvelle Lunii branchée en USB : `.md` version 6, firmware 3.1.5, jamais initialisée avec l'application mobile (le compte de JB a atteint la limite de trois appareils). L'appareil a créé lui-même un `.content/` et un `.pi` vides au deuxième branchement. Le pack d'accueil `.onboarding/` est entièrement en clair. Le code actuel ne gère pas la V3. Méthode trouvée dans le code source de Lunii.QT : clé AES dérivée du numéro de série, `bt` copié du `.md`. Un pack de test (« Choses à savoir - Histoire », REF `1479FCC3`) a été converti par l'appli, rechiffré en V3 par un script Node, puis copié sur l'appareil avec son UUID dans `.pi`, avec l'accord de JB. Résultat de lecture en attente.

Pour annuler le test : supprimer `.content/1479FCC3` et remettre `.pi` à zéro octet.

**Ménage.** Spécifications d'origine et cadrage Gemini déplacés dans [archive/](archive/). Fichiers de test locaux supprimés (deux ZIP, `test.py`, `story.json`, clone `studio_repo_tmp/`). README, CLAUDE.md, LICENSES.md et LUNII-FORMAT.md corrigés : build pack Dockerfile, section V3 réécrite, affirmations fausses retirées.

**Réponses de JB.** Gérer toutes les générations de Lunii, V2 comprise. Cible Lunii uniquement. Utilisateurs : JB et quelques curieux. Dépôt public. Pas de préproduction. Sur la V2, la molette démarre sur le premier épisode d'un chapitre (à revérifier).

**Suite, l'après-midi.** La Lunii restait bloquée sur son écran d'initialisation, le pack de test n'a donc pas pu être lu. JB a créé un second compte Lunii et initialisé l'appareil dans l'application mobile. Résultat, constaté en lecture seule : `.content/` et `.pi` ne contiennent plus que le pack offert (REF `9CB718F5`), le firmware est passé de 3.1.5 à 3.3.4 et le `.md` de la version 6 (112 o) à la version 7 (128 o). De nouveaux fichiers sont apparus : `.cfg`, `.logo`, `.syncextras`, `etc/wifi.prefs`, `st/ke`.

Les tickets #91 et #94 de Lunii.QT (novembre 2026) décrivent le même cas : sur une V3 en firmware 3.3.x, un pack importé affiche « Error SD card », et il devient lisible quand l'octet 24 de l'en-tête `ni` (marqueur « pack d'usine ») passe de 1 à 0. Le pack officiel de l'appareil a bien 0 à cet endroit. Un second pack de test a été préparé selon la méthode v7 (clé et IV tirés du `.md`, `bt` construit à partir du numéro de série, marqueur à 0). Il n'est pas encore installé : il attend l'accord de JB.

JB a confirmé le build pack Dockerfile et le bon fonctionnement d'Umami dans leurs tableaux de bord. Il a validé l'inventaire des fonctions, en gardant l'import de dossier zippé. Retirés et poussés en production (commit `4a9c3b3`) : l'onglet Extraction, le sélecteur basique/expert, le diagnostic affiché, le choix V2/V3 avec saisie de clés AES, `ui/lucide_icons.py` et environ 35 fonctions sans appel, ainsi que `pandas` et `pydub` des dépendances. Testé en local : les trois écrans s'affichent sans erreur et tous les modules s'importent. La mention légale ne prétend plus que les fichiers sont supprimés après la génération.

**Fin de journée.** Second pack de test installé sur la Lunii V3 avec l'accord de JB : dossier `.content/1479FCC3` (29 fichiers, sans le fichier `md` de métadonnées, absent des packs officiels et de ceux de Lunii.QT) et UUID ajouté au `.pi` après celui du pack offert. Copie de l'ancien `.pi` dans le dossier de travail de Claude. Pour annuler : supprimer le dossier et ramener `.pi` à ses 16 premiers octets. Résultat de lecture en attente.

Licence : PolyForm Noncommercial 1.0.0 au nom du pseudo « jbq » (fichier `LICENSE`), mention MIT de jersou recopiée dans `LICENSES.md`. JB garde le dépôt sous son compte actuel pour l'instant.

Éditeur d'images gardé et amélioré. Défaut trouvé au passage : l'image Docker n'installait aucune police, donc toutes les vignettes de titre générées en production avaient un texte de 10 px. Ajout de `fonts-dejavu-core` et d'un repli à la bonne taille. Le texte des vignettes s'ajuste désormais à l'image ; l'éditeur couvre aussi les chapitres, montre le rendu en 16 gris de la Lunii, avertit quand texte et fond se confondent, respecte l'orientation des photos et propose « image entière » ou « plein écran ».

Le projet est personnel : toute mention de la société a été retirée du dépôt. Elle subsiste dans l'historique git et dans le nom du compte GitHub qui héberge le dépôt. Licence proposée : PolyForm Noncommercial 1.0.0, en attente de confirmation.

**Soir, V3 validée et atelier.** JB a vérifié le second pack de test sur la V3 : il s'affiche, démarre sur la première histoire, se lit jusqu'au bout et revient au menu. « Ma Lunii » rechiffre désormais les packs pour la V3 à l'installation ; le code du navigateur produit un pack identique octet pour octet à celui qui a fonctionné.

Vérification de la conversion pour tous les modèles par un agent de relecture, puis par un banc de huit packs (plat, une histoire, chapitres, sans voix, accents, dix niveaux, titres en double). Corrigés : `optionIndex` -1, retour en fin d'histoire, chapitres vides, `bt` des petits packs, silence des nœuds sans audio, audio manquant, fins de ligne du `md`, versions de `.md` 2, 4 et 5. Le détail est dans AUDIT-2026-12.md. Option « Mode nuit » retirée : elle n'avait aucun effet sur le pack Lunii. Dossier de travail propre à chaque visiteur.

Atelier de construction : l'explorateur garde le glisser-déposer, un panneau à côté règle le titre, l'image et la voix de l'élément sélectionné (voix générée, ou enregistrée au micro, ou fichier importé), pour les trois sources d'import et pour l'éditeur. Les images portant le nom d'un fichier audio lui sont associées à l'import.

Premiers tests automatiques (`tests/`, 38 tests unittest) : génération, navigation lue dans les fichiers `ni`/`li`, chiffrement V3 et `bt` du JS exécuté par Node sur un `.md` fictif, panneau de l'atelier, trois vues de l'appli. L'explorateur lui-même n'a pas été testé dans un navigateur. À tester par JB : la V2 ce soir.

**Fin de session.** Code et documentation poussés en production (commits `d1384be` et `0bf0864`). JB teste la V2 le soir même, selon la liste de l'étape 1 de PROJET.md ; la session suivante commence par ses résultats. Le dossier `studio_repo_tmp` reste à supprimer à la main (Google Drive bloque la suppression).


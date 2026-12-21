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

**Nuit, les packs de la V3 ont disparu.** Au branchement, `.content/` et `.pi` étaient vides (le pack de test 1479FCC3 n'y était plus) et un dossier `FOUND.000` d'une centaine de fichiers `.CHK` était apparu. JB avait cliqué pour la première fois sur « Réparer le lecteur » du popup Windows, puis synchronisé avec l'appli Lunii pour remettre le pack offert. Il a aussi eu ce popup dès le tout premier branchement de la Lunii sortie d'usine, avant toute installation de notre part : le lecteur est donc marqué « sale » sans que notre code y soit pour rien.

Observation de la synchro par l'appli Windows (lecture seule, relevé du lecteur toutes les 2 secondes) : création de `.cfg` et `.logo`, écriture du pack dans `.content/9CB718F5.tmp`, renommage en `9CB718F5`, écriture de `bt`, puis du `.pi` (16 o) en dernier. `.md`, `st/` et `etc/` inchangés. Le pack officiel a le marqueur d'usine à 0, 44 nœuds, 15 images, 32 sons, et pas de fichier `md`. Notre installation fait déjà `bt` puis `.pi` en dernier ; elle n'a pas de dossier temporaire, le navigateur ne pouvant pas renommer un dossier sur un disque local.

Les `.CHK` contiennent des morceaux de packs sans nom : une archive tar du pack offert (47 Mo), deux `ni` (9 et 44 nœuds), des BMP, des MP3 et une vingtaine de blocs chiffrés de 1 à 4 Mo. La réparation Windows a détaché les fichiers de l'arborescence. Ce qui a corrompu le système de fichiers avant n'est pas établi, et le journal Windows ne garde pas le rapport de réparation.

Correctif dans `lunii_manager.js` : si l'installation échoue avant l'ajout au `.pi`, le dossier du pack à moitié écrit est supprimé. Tests : 38 OK.

Test à faire : ne pas accepter la réparation Windows, installer un pack avec « Ma Lunii », éjecter proprement, rebrancher. Un popup au premier branchement après l'appli officielle seule indiquerait que c'est la Lunii qui laisse le lecteur sale ; un popup seulement après nos installations ferait chercher un défaut d'écriture côté navigateur.

**Essai du pack Radio France sur la V3.** JB a cherché « Grandir avec Doudou » (France Inter), l'a converti, puis installé sur la V3. Le bouton « Installer sur ma Lunii » de l'étape 4 n'a rien déclenché ; il a téléchargé le ZIP Lunii et l'a choisi par « Installer un autre pack (.zip) » : le pack s'installe, la navigation fonctionne, la première histoire se lit jusqu'au bout. Après extinction et redémarrage, tous les packs sont là ; après un rebranchement en USB, le popup de réparation n'est plus revenu.

Retours notés dans PROJET.md (étape 2) : étapes 3 et 4 confuses, l'étape 4 se replie après la conversion, bug d'affichage au retour sur « Créer un pack » après une installation, simulateur à auditer. Pour l'installation directe, le `fetch` du ZIP préparé part maintenant de l'adresse de la page parente au lieu de `document.referrer`, et les messages d'erreur restent 15 s. Non vérifié dans un navigateur.

**Suite : étapes 3 et 4, atelier vide, simulateur.** « Créer un pack » n'a plus que trois étapes : import, aperçu, puis « Mon pack pour la Lunii », bloc qui reste ouvert après la conversion et propose l'installation, le téléchargement et la reconversion. Le ZIP Studio est rangé dans un volet « Autre appareil ». Atelier vide au retour sur la vue : le cadre de l'explorateur se dimensionnait d'après une mesure faite pendant qu'il était masqué ; plancher de hauteur et `ResizeObserver` ajoutés. Non vérifié dans un navigateur.

Audit du simulateur (`ui/simulator.py`). Défauts trouvés et corrigés : l'état n'était jamais réinitialisé après une régénération, et comme les UUID changent, le simulateur affichait « Nœud actuel introuvable » ; Home ramenait toujours à l'accueil, sans suivre `homeTransition` (le pack ramène au chapitre ou au menu parent, le simulateur le fait maintenant) ; une histoire sans option n'avait aucune fin ; la liste affichait les 195 options d'un coup ; chaque clic relançait toute la page, alors que le simulateur est un `st.fragment` ; le texte promettait de « reproduire le comportement réel de l'appareil ». Trois tests ajoutés (`tests/test_simulator.py`), 41 au total.

Constat à garder : dans le pack Studio, Home depuis une histoire mène au chapitre (option 0 du nœud d'action), pas à l'histoire écoutée ; c'est le convertisseur Lunii qui ramène sur le titre de l'histoire jouée. Le simulateur montre donc la navigation du pack Studio, pas celle de la Lunii.

**Titres et épisodes RSS.** `clean_name` ne coupe plus « Dr. Seuss raconte » en « Dr » ni « Questions/Réponses » en « Réponses », et garde « 3 petits cochons » ; il retire toujours « 01 - », « 12_ », « 1. », « 01 » et les extensions connues. Deux épisodes de même titre donnent deux fichiers (« Bonus », « Bonus (2) »), et l'image prend le nom de l'audio. 44 tests.

Idée de JB : donner à « Ma Lunii » la même interface que l'atelier. Ajoutée en étape 4 de PROJET.md.

**Interface « Ma Lunii ».** La liste des packs de l'appareil (`lunii_manager.js`) reprend les gestes de l'atelier : clic, Ctrl/Maj + clic, ↑↓ (Maj pour étendre), Alt + ↑↓ pour déplacer, glisser-déposer, Suppr pour retirer, Ctrl + A, Ctrl + Z, Échap. Déplacements et retraits se préparent sur une copie de travail ; rien n'est écrit avant « Appliquer sur la Lunii », qui écrit le `.pi` une seule fois (avant la suppression des dossiers) après confirmation avec la liste des packs supprimés. Avant, chaque flèche réécrivait le `.pi`. L'installation d'un pack est refusée tant que des modifications sont en attente, car elle relit le `.pi` de l'appareil. Menu « ⋯ », flèches par ligne et suppression immédiate retirés. Tests Node avec faux DOM et faux appareil (`tests/test_lunii_list_js.py`), 49 tests au total ; rien d'essayé sur la vraie Lunii.

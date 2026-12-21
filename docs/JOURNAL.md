# Journal des sessions

Une entrée par session de travail, la plus récente en haut. L'état du projet et les prochaines étapes sont dans [PROJET.md](PROJET.md).

## 21 décembre 2026 : reprise du projet et Lunii V3

Reprise après quatre mois sans changement (dernier commit : sélection au clavier dans l'explorateur, août 2026).

**Audit.** Relecture complète du code par trois passes parallèles (génération et organiseur, application et déploiement, partie Lunii). Résultats dans [AUDIT-2026-12.md](AUDIT-2026-12.md). Le défaut le plus grave est le dossier de travail partagé entre tous les visiteurs du site. Audit juridique dans [AUDIT-JURIDIQUE.md](AUDIT-JURIDIQUE.md).

**Lunii V3.** Nouvelle Lunii branchée en USB : `.md` version 6, firmware 3.1.5, jamais initialisée avec l'application mobile (le compte de JB a atteint la limite de trois appareils). L'appareil a créé lui-même un `.content/` et un `.pi` vides au deuxième branchement. Le pack d'accueil `.onboarding/` est entièrement en clair. Le code actuel ne gère pas la V3. Méthode trouvée dans le code source de Lunii.QT : clé AES dérivée du numéro de série, `bt` copié du `.md`. Un pack de test (« Choses à savoir - Histoire », REF `1479FCC3`) a été converti par l'appli, rechiffré en V3 par un script Node, puis copié sur l'appareil avec son UUID dans `.pi`, avec l'accord de JB. Résultat de lecture en attente.

Pour annuler le test : supprimer `.content/1479FCC3` et remettre `.pi` à zéro octet.

**Ménage.** Spécifications d'origine et cadrage Gemini déplacés dans [archive/](archive/). Fichiers de test locaux supprimés (deux ZIP, `test.py`, `story.json`, clone `studio_repo_tmp/`). README, CLAUDE.md, LICENSES.md et LUNII-FORMAT.md corrigés : build pack Dockerfile, section V3 réécrite, affirmations fausses retirées.

**Réponses de JB.** Gérer toutes les générations de Lunii, V2 comprise. Cible Lunii uniquement. Utilisateurs : JB et quelques curieux. Dépôt public. Pas de préproduction. Sur la V2, la molette démarre sur le premier épisode d'un chapitre (à revérifier).

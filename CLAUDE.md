# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Le projet

Application web Streamlit (Python 3.11+) pour créer des packs audio au format [Studio](https://github.com/marian-m12l/studio) destinés aux boîtes à histoires (Lunii, Telmi, Conty…). Fork fonctionnel de [jersou/studio-pack-generator](https://github.com/jersou/studio-pack-generator) (Deno/CLI) réécrit en Python/Streamlit. Documentation et échanges en **français**.

**En début de session, lire [docs/PROJET.md](docs/PROJET.md)** (état du projet, décisions, prochaines étapes). En fin de session, ajouter une entrée datée dans [docs/JOURNAL.md](docs/JOURNAL.md) et mettre à jour PROJET.md si l'état ou les prochaines étapes ont changé. Le relevé des défauts connus est dans [docs/AUDIT-2026-12.md](docs/AUDIT-2026-12.md).

## Workflow git & déploiement — IMPORTANT

- Commits **directement sur `main`**, poussés au fil de l'eau sur `origin` (dépôt GitHub public).
- **Chaque push sur `main` déclenche un déploiement automatique en production via Coolify (build pack **Dockerfile** depuis février 2026, port 8501).** Toujours tester localement avant de pousser.
- Style de commit : conventional commits en anglais (`feat:`, `fix:`, `chore:`), éventuellement avec scope (`fix(nav): …`).

## Commandes

```powershell
# Lancer l'app en local (Windows, venv dans .venv/)
.venv\Scripts\streamlit run app.py    # → http://localhost:8501

# Installer les dépendances
.venv\Scripts\pip install -r requirements.txt
```

- Prérequis système : **FFmpeg** dans le PATH (conversion audio).
- Le venv local tourne en Python 3.14 (la prod en 3.11) et n'a ni gTTS ni Piper : la génération des voix de navigation échoue en local tant qu'on n'installe pas gTTS.
- En production (Docker/`start.sh`) : Linux avec ffmpeg + espeak-ng ; Piper TTS n'est fonctionnel que sous Linux — en local Windows, le TTS bascule sur gTTS (nécessite internet et le paquet `gTTS`).
- Tests (unittest, besoin de FFmpeg ; Node.js pour les tests du gestionnaire Lunii, ignorés sinon) :
  ```bash
  PYTHONIOENCODING=utf-8 PYTHONPATH=. .venv/Scripts/python.exe -m unittest discover -s tests -t .
  ```
  Ils couvrent la génération (choix de l'atelier, sortie propre), la navigation du pack converti lue dans `ni`/`li`, le chiffrement V3 et le `bt` de [static/lunii_manager.js](static/lunii_manager.js) exécuté par Node, le panneau de l'atelier et les trois vues de l'appli (AppTest). Le composant explorateur ne s'exécute pas dans AppTest : à tester dans un navigateur. Pas de linter.

## Architecture

Flux global : **entrée (RSS / fichiers / ZIP) → arbre de navigation → conversion des médias → story.json → ZIP Studio → (optionnel) format Lunii natif / transfert sur l'appareil**.

- [app.py](app.py) — Monolithe Streamlit : deux parcours pilotés par `st.session_state.view` (`home`/`create`/`lunii`), barre d'onglets maison. **« Créer un pack »** : import (`render_input_tabs`) → aperçu/éditeur → téléchargement → conversion Lunii. **« Ma Lunii »** (`render_lunii_view`) : gestionnaire d'appareil autonome + import d'un ZIP Studio/Lunii (conversion auto via `_prepare_lunii_pack`) prêt à installer. Point d'entrée `main()`. Téléchargements servis par `serve_download_link()`/`_write_download_file()` (fichiers statiques, cf. Pièges connus).
- [modules/pack_builder.py](modules/pack_builder.py) — Orchestrateur de la génération : parse la structure en `TreeNode`, convertit les médias, génère les audios de navigation manquants (TTS), construit le story.json. C'est ici que se joue la logique des `stageNodes`/`actionNodes` (controlSettings, optionIndex, transitions home) — zone sensible, plusieurs bugs de navigation y ont été corrigés (voir historique git).
- [modules/story_generator.py](modules/story_generator.py) — Génération/chargement du story.json (structure de navigation Studio).
- [modules/lunii_converter.py](modules/lunii_converter.py) — Conversion du pack Studio vers le **format Lunii natif** : BMP 4-bit grayscale RLE, MP3 mono 44100Hz 64kbps sans ID3, chiffrement XXTEA (V2) ou AES-CBC (V3), fichiers d'index binaires (.ni, .li, .ri, .si, .bt). Référence : [docs/LUNII-FORMAT.md](docs/LUNII-FORMAT.md). Il ne produit que la forme V2 : une V3 reçoit le même pack, rechiffré en AES par le navigateur à l'installation (cf. LUNII-FORMAT.md §3).
- [static/lunii_manager.js](static/lunii_manager.js) — Gestionnaire d'appareil Lunii côté navigateur (File System Access API), injecté via `components.html` depuis app.py : détection V2/V3, liste/réordonnancement/suppression/installation des packs. Sur V3, il rechiffre chaque fichier du pack (forme V2 ou en clair) en AES avec les clés tirées du `.md`, met le marqueur d'usine du `ni` à 0, n'écrit pas de fichier `md` dans le dossier du pack et garde les titres dans le `localStorage`. Installe un ZIP soit choisi localement (`<input type=file>`), soit **préparé côté serveur et récupéré par `fetch` d'URL** (`installPrepared()`, via `window.LUNII_AUTOINSTALL` — évite d'embarquer un gros ZIP dans la page). Basé sur l'architecture d'olup/lunii-admin-web. Le chiffrement XXTEA y est réimplémenté en JS et doit rester cohérent avec la version Python de lunii_converter.py.
- [modules/rss_handler.py](modules/rss_handler.py) + [modules/radiofrance_api.py](modules/radiofrance_api.py) + [modules/podcast_search.py](modules/podcast_search.py) — Import podcast : parsing RSS (feedparser), API interne Radio France (historique complet des épisodes au-delà de la limite RSS), recherche unifiée iTunes + Radio France. Les épisodes sont triés chronologiquement et numérotés.
- [modules/audio_processor.py](modules/audio_processor.py) / [modules/image_processor.py](modules/image_processor.py) — Formats cibles : MP3 44100Hz mono normalisé (FFmpeg) ; PNG 320x240 avec padding noir (Pillow).
- [modules/tts_engine.py](modules/tts_engine.py) — TTS pour les audios de navigation : Piper (voix française HD, Linux) avec fallback gTTS ; cache dans `.tts_cache/`.
- [modules/zip_handler.py](modules/zip_handler.py) — Import/export/extraction/agrégation de ZIP de packs.
- [modules/session_manager.py](modules/session_manager.py) — Dossier temporaire de travail **propre à chaque visiteur** (rangé dans `st.session_state`, objet global seulement hors Streamlit, ex. tests). Les dossiers `spg_*` inutilisés depuis 6 h sont purgés. `clear_output()` vide la sortie avant chaque génération.
- **[ui/organizer.py](ui/organizer.py) — Organiseur de pack, composant commun aux 4 sources** (RSS, fichiers, ZIP, pack généré). Modèle plat `OrgItem`/`OrgFolder`/`OrgState` en session (`org_state_<ns>`), dont l'**ordre des listes porte l'ordre du pack** ; `build_children()` le retraduit en `TreeNode` (récursif : **profondeur quelconque**, jusqu'aux 10 niveaux que génère `_build_node`). Le rendu est délégué à l'explorateur ci-dessous ; ce module garde le modèle, les opérations et `_apply_payload()` qui réintègre la structure renvoyée. À lire avant toute modification de l'UI d'organisation (cf. Pièges connus).
- **[custom_components/pack_explorer/](custom_components/pack_explorer/) — Explorateur de pack (composant Streamlit bidirectionnel)**. Contrairement à `components.html` (sens unique), il **renvoie son état à Python**, ce qui permet le glisser-déposer. Deux panneaux (arbre des chapitres / contenu), sélection multiple à la souris (Ctrl/Maj + clic) **et au clavier** (↑↓, Maj+↑↓ pour étendre, Début/Fin, Entrée pour ouvrir un chapitre), réordonnancement, menu contextuel, F2, Suppr, Ctrl+Z, recherche globale. La sélection est renvoyée à Python de façon **différée** (300 ms) : elle déclenche un rerun Streamlit, qu'une flèche maintenue multiplierait sinon par le nombre de frappes. Ni dépendance ni étape de build : `declare_component(path=…)` sert le dossier et `index.html` implémente le protocole postMessage à la main.
- [ui/workspace.py](ui/workspace.py) — **Atelier** : l'explorateur à gauche, un panneau à droite pour l'élément sélectionné (titre, image via l'éditeur d'images, voix du titre : générée, ou celle de l'utilisateur enregistrée au micro / importée). Rien de sélectionné = accueil du pack (`root_meta`). Les choix vont dans `OrgItem.meta`/`OrgFolder.meta` (`image_path`, `voice_path`) et `apply_overrides()` les traduit en `item_image`/`item_audio` du `TreeNode`. Utilisé par les trois sources d'import et par l'éditeur.
- [ui/](ui/) — Autres composants Streamlit : simulateur de navigation (`simulator.py`), éditeur du pack généré (`editor.py`, bâti sur l'organiseur : les modifications sont différées puis appliquées en **reconstruisant** le pack via `PackBuilder`, ce qui évite de rafistoler le graphe de transitions), éditeur d'images (`image_editor.py`).

## Références du domaine

- [docs/PROJET.md](docs/PROJET.md) — État du projet, décisions, prochaines étapes.
- [docs/AUDIT-2026-12.md](docs/AUDIT-2026-12.md) — Défauts relevés en décembre 2026 et inventaire des fonctions ; [docs/AUDIT-JURIDIQUE.md](docs/AUDIT-JURIDIQUE.md) — points juridiques (ne jamais ajouter de déchiffrement de packs officiels).
- [docs/archive/](docs/archive/) — Spécifications d'origine (jersou, lunii-admin-web) et cadrage initial : **périmés**, à ne consulter que pour l'historique.
- **[docs/LUNII-FORMAT.md](docs/LUNII-FORMAT.md) — Référence technique complète du format Lunii natif** (issue de l'étude croisée code actuel / STUdio Java / lunii-admin-web / analyse d'une vraie Lunii V2). À lire avant toute modification de [lunii_converter.py](modules/lunii_converter.py) ou [lunii_manager.js](static/lunii_manager.js).
- Structure d'un pack Studio : `story.json` + `thumbnail.png` + `assets/` (images 320x240, MP3). La cohérence des `controlSettings` et `optionIndex` entre nœuds de menu, nœuds d'annonce et nœuds d'histoire est critique pour la navigation réelle sur Lunii (le simulateur ne reproduit pas tous les comportements de l'appareil).

### Format Lunii — points critiques (résumé, détails dans docs/LUNII-FORMAT.md)

- **Deux formes** : bibliothèque (assets en clair) vs appareil (premier bloc de 512 o de chaque fichier chiffré). Le convertisseur génère directement la **forme appareil**.
- **Structure pack** : `.content/REF/` avec `ni` (nodes, **en clair**, en-tête 512 o + nœuds 44 o), `li`/`ri`/`si` (index, 1er bloc chiffré), `rf/`/`sf/` (BMP 4-bit RLE 320×240 / MP3 mono 44100Hz sans ID3, 1er bloc chiffré), `bt` (boot). REF = 8 derniers hex de l'UUID en majuscules.
- **Chiffrement V2** : XXTEA clé commune ; piège d'endianness — **données en little-endian, clé en big-endian**. Le `bt` = `XXTEA(ri_chiffré[:64], specificKey_de_l'appareil)` → il est **régénéré à l'installation par le JS** (clé propre à l'appareil, pas au pack). Appareils : `.md` offset 0 = 1/3 → V2, 6/7 → V3 (AES).
- **V3 (AES-CBC)** : méthode Lunii.QT selon la version du `.md` : v6 → clé/IV dérivés du numéro de série (offset 0x1A), `bt` = `md[0x40:0x60]` ; v7 → clé/IV = `md[0x40:0x60]` (octets inversés par groupe de 4), `bt` = série + 10 NUL + 8 premiers caractères de la série. Dans les deux cas le `bt` est le même pour tous les packs, et le marqueur d'usine du `ni` doit valoir 0. Détails dans docs/LUNII-FORMAT.md §3. **Validée le 21/12/2026** sur la V3 de JB (firmware 3.3.4, `.md` v7) : le pack s'affiche, se lit jusqu'au bout et revient au menu. La v6 n'est vérifiée que par comparaison avec Lunii.QT. Un pack V2 copié tel quel sur une V3 est illisible, et une synchronisation avec l'appli mobile Lunii peut effacer les packs installés par USB.
- **`.pi`** à la racine = liste brute des UUID (16 o chacun) des packs installés ; un pack absent du `.pi` est invisible. **`factory=1`** dans l'en-tête `ni` évite l'inspection par l'appli officielle sur V2 ; **sur V3 il doit valoir 0**, sinon « Error SD card » en firmware 3.3.x.
- **Règle d'or navigation** : tout nœud avec `autoplay = true` DOIT avoir une transition OK valide — le firmware déclenche automatiquement la transition OK en fin d'audio ; une transition OK nulle = **crash (icône erreur) à la fin de l'épisode**. Bug corrigé en juillet 2026 dans l'expansion `storyAudio` de [lunii_converter.py](modules/lunii_converter.py) (les nœuds de lecture pointaient OK vers rien) + filet de sécurité dans `generate_ni()`. Détails et preuve : docs/LUNII-FORMAT.md §7.
- **État vérifié (juillet 2026)** : structure/index/BMP/MP3/bt corrects (contrôlés octet par octet sur une Lunii V2 et par conversion réelle). Divergences résiduelles avec la référence Java (non bloquantes) : pas de dédoublonnage SHA1 des assets, 1 s de silence ajoutée à chaque audio. Le silence des nœuds sans audio est généré par ffmpeg (`blank_mp3()`), et un audio d'histoire manquant fait échouer la conversion (`converter.last_error`) au lieu de donner une histoire muette. (Le bitrate est passé à 64k, aligné sur la référence.)
- **⚠️ Ne jamais écrire sur `.pi`/`.cfg`/`.md` d'un appareil branché** hors du flux d'installation testé : risque de brique.

## Pièges connus

- **Téléchargements volumineux** : ne pas utiliser `st.download_button` pour les packs — il embarque tout le ZIP en base64 dans la page (via le websocket) et **fige le navigateur** sur les gros packs au clic. Utiliser le helper `serve_download_link()` d'[app.py](app.py), qui écrit le fichier sous `static/downloads/` (service de fichiers statiques Streamlit activé dans [.streamlit/config.toml](.streamlit/config.toml)) et rend un lien HTTP `<a download>` normal. Fichiers nommés par hash de contenu et nettoyés après 1 h.
- **Limite 200 Mo du service statique Streamlit** : le service de fichiers statiques refuse tout fichier **> 200 Mo** avec un HTTP 404 (`MAX_APP_STATIC_FILE_SIZE`, constante non configurable). Les gros packs Lunii dépassent ce seuil. Deux parades en place : (1) `_raise_streamlit_static_limit()` en tête d'[app.py](app.py) relève la limite à 4 Go par monkey-patch (best-effort, s'exécute à chaque run de script donc avant tout clic) ; (2) l'audio Lunii est encodé en **64 kbps** (et non 128k) — format recommandé par la référence, qui divise la taille par ~2. Si une future montée de version Streamlit casse le patch, le 64k garde les packs courants sous la limite.
- **Ne jamais revenir à des widgets Streamlit par ligne pour organiser le pack.** Deux implémentations ont été abandonnées pour cela : une liste de 195 épisodes × 5 boutons (≈ 1000 widgets re-rendus à chaque clic, d'où la lenteur des flèches ↑↓), puis un `st.data_editor` unique (fiable, mais manipulation indirecte : cocher → choisir une destination → cliquer). L'organisation vit désormais **dans le navigateur** ([custom_components/pack_explorer/](custom_components/pack_explorer/)) : N déplacements sans aucun rerun, Python n'étant resynchronisé qu'au changement de structure.
- **La `signature` envoyée au composant ne doit dépendre que de la source, jamais du contenu.** Le composant se ré-initialise à chaque changement de signature. Si elle intégrait le nombre d'items ou de chapitres, la moindre action de l'utilisateur l'écraserait en cours de route. Une modification faite **côté Python** (ex. découpage par saison, qui a besoin de `OrgItem.meta`) doit au contraire incrémenter `OrgState.sync_rev` pour forcer la resynchronisation.
- **Le `nonce` filtre les rejeux du composant.** Streamlit renvoie la dernière valeur d'un composant à *chaque* rerun. Sans le garde-fou `OrgState.last_nonce`, une structure périmée serait ré-appliquée et écraserait une modification faite côté Python.
- **`declare_component()` n'enregistre le composant que dans un contexte d'exécution de script** (cf. `streamlit/components/v1/component_registry.py`). Le déclarer à l'import d'un module serait fragile : ses fichiers ne seraient jamais servis et l'iframe resterait vide. D'où la déclaration paresseuse au premier rendu dans [custom_components/pack_explorer/__init__.py](custom_components/pack_explorer/__init__.py).
- **Profondeur des chapitres** : l'explorateur autorise une imbrication libre, mais le pack **s'arrête à 10 niveaux** sous la racine ([modules/pack_builder.py](modules/pack_builder.py)) — au-delà, le contenu est absent du pack. `render_organizer()` avertit dès 9 niveaux. `_process_tree` compte la racine comme niveau 0, `_build_node` ses enfants : d'où `depth > 9` dans l'un et `> 10` dans l'autre. Un chapitre sans histoire n'est pas construit (il bloquerait la molette). L'import d'un dossier zippé aplatit en outre tout ce qui dépasse deux niveaux.
- **Navigation Lunii** : toute transition écrite par l'appli a un `optionIndex` ≥ 0 (dans STUdio, -1 = option au hasard). En fin d'histoire, OK et HOME ramènent sur le titre de l'histoire jouée, dans sa liste. Vérifié par `tests/test_lunii_navigation.py`.

## Conventions locales

- Machine de dev : Windows 11 ; la prod tourne sous Linux (Docker/Nixpacks). Attention aux différences de chemins et à la disponibilité de Piper.
- Les fichiers de test locaux (packs .zip, story.json extraits, scripts de test à la racine, `studio_repo_tmp/`) sont ignorés par git — ne pas les committer. Ils ont été supprimés le 21/12/2026 ; le code source de STUdio se re-clone au besoin depuis github.com/marian-m12l/studio.

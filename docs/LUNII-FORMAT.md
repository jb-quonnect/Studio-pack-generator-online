# Format Lunii natif — Référence technique

Document de référence sur la construction d'un pack Lunii, issu de l'étude croisée de :

- l'algorithme actuel du projet ([modules/lunii_converter.py](../modules/lunii_converter.py) + [static/lunii_manager.js](../static/lunii_manager.js)) ;
- l'implémentation de référence Java **marian-m12l/studio** (`FsStoryPackWriter.java`, `XXTEACipher.java`, `BinaryStoryPackReader.java`) ;
- **olup/lunii-admin-web** (chiffrement, `bt`, index) ;
- l'**analyse en lecture seule d'une vraie Lunii V2** (54 packs : 2 officiels natifs, ~22 officiels transférés, ~29 communautaires, 1 généré par cette appli).

> Résumé exécutif : le format ci-dessous (structure, index, chiffrement, assets) est correct dans le convertisseur. **Un bug de navigation provoquait un crash (icône erreur) à la fin de chaque épisode** : les nœuds de lecture avaient AUTOPLAY activé mais **aucune transition OK**, or le firmware déclenche automatiquement la transition OK en fin d'audio → transition nulle → crash. Corrigé (voir [§7](#7-diagnostic-du-pack-généré-par-lappli-et-correctif)). Autres points d'attention : **divergences avec la référence** (dédoublonnage, silence ajouté, blank MP3), non bloquantes — voir [§8](#8-divergences-connues-avec-la-référence).
>
> **Règle d'or à ne jamais violer : tout nœud avec `autoplay = true` DOIT avoir une transition OK valide** (offset 8 du nœud `ni` ≠ -1). Vérifié sur tous les packs officiels et communautaires.

---

## 1. Vue d'ensemble

Un pack Lunii vit sous deux formes :

| Forme | Où | Assets | Chiffrement |
|-------|-----|--------|-------------|
| **Bibliothèque (STUdio local / archive)** | disque STUdio | BMP + MP3 en clair | aucun (fichier marqueur `.cleartext`) |
| **Appareil (FS format, firmware ≥ 2.4)** | clé USB Lunii, `/.content/REF/` | idem | **premier bloc (512 o) de chaque fichier chiffré** |

Ce projet génère **directement la forme appareil** (assets déjà chiffrés dans le ZIP livré), puis le composant JS copie sur la clé et régénère le `bt` avec la clé propre à l'appareil.

### Racine de l'appareil

```
F:\ (clé Lunii montée)
├── .md            # métadonnées appareil (version, firmware, série, UUID appareil) — NE PAS modifier
├── .pi            # index des packs : concaténation brute des UUID (16 o chacun)
├── .cfg           # configuration appareil (langue, volume…) — NE PAS modifier
└── .content/
    └── XXXXXXXX/   # un dossier par pack, REF = 8 derniers hex de l'UUID, en MAJUSCULES
```

### Contenu d'un dossier pack

| Fichier | Rôle | Chiffré ? |
|---------|------|-----------|
| `ni` | Node Index — en-tête (512 o) + nœuds de 44 o | **non** (en clair) |
| `li` | List Index — options des menus (int32 = index de stage node) | oui (1er bloc) |
| `ri` | Resource Index — chemins des images `000\XXXXXXXX` (12 o/asset) | oui (1er bloc) |
| `si` | Sound Index — chemins des sons `000\XXXXXXXX` (12 o/asset) | oui (1er bloc) |
| `rf/000/00000000…` | images BMP 4-bit RLE | oui (1er bloc) |
| `sf/000/00000000…` | sons MP3 mono | oui (1er bloc) |
| `bt` | Boot — `min(64, taille)` premiers octets de `ri` (déjà chiffré) re-chiffrés avec la **clé spécifique de l'appareil**, sans rembourrage : un pack de 1 à 3 histoires a un `ri` et donc un `bt` de moins de 64 o | oui (double) |
| `nm` | Night mode (fichier vide, présent seulement si dispo) | — |
| `md` | Métadonnées YAML (title/uuid/ref…) — **lues par les outils, ignorées par le firmware** | non |

> ⚠️ Le `ni` est **en clair** ; seuls `li`, `ri`, `si`, les assets et `bt` ont leur premier bloc chiffré. C'est ce que fait le convertisseur actuel.

---

## 2. Détection de l'appareil (`.md`)

Lu par `getDeviceModel()` dans lunii_manager.js — `uint16` little-endian à l'offset 0 :

| Valeur offset 0 | Modèle | Version chiffrement |
|-----------------|--------|---------------------|
| 1 à 5 | Lunii v1 / v2 (3 sur l'appareil testé) | **V2** (XXTEA clé commune) |
| 6 ou 7 | Lunii v3 | V3 (AES-CBC, voir §3) |
| autre | inconnu | installation refusée |

**Appareil testé** : offset 0 = `3` → **Lunii V2**, firmware `2.22` (offsets 6/8), UUID appareil aux octets `256..512` du `.md` (256 o) qui sert à calculer la *specific key* pour le `bt`.

---

## 3. Chiffrement

### V2 — XXTEA, clé commune

- Clé commune (16 o) : `91 BD 7A 0A A7 54 40 A9 BB D4 9D 6C E0 DC C0 E3`
- Delta : `0x9E3779B9`
- **Endianness (piège majeur)** : les **données** sont lues en uint32 *little-endian*, mais la **clé** en *big-endian* (voir `_bytes_to_uint32_le` vs `_bytes_to_uint32_be`). Toute réimplémentation doit respecter cette asymétrie, sinon le pack est illisible.
- **Chiffrement partiel** : seul le premier bloc de `min(512, taille)` octets est chiffré (`encrypt_first_block`), le reste du fichier reste en clair. Identique côté olup/lunii-admin-web.

### Specific key (pour le `bt`)

`v2_compute_specific_key(uuid)` = XXTEA-**décrypte** l'UUID (16 o) avec la clé commune, puis réordonne les octets `[11,10,9,8, 15,14,13,12, 3,2,1,0, 7,6,5,4]`. Pour le `bt` d'un pack, l'UUID utilisé est **celui de l'appareil** (pas du pack) — c'est pourquoi le `bt` est régénéré à l'installation par le JS, pas par Python.

### V3 — AES-CBC

> Section réécrite le 21/12/2026. L'ancienne version affirmait qu'un appareil V3 convertissait lui-même un pack chiffré pour la V2 au moment de la copie. C'est faux : un pack V2 copié tel quel sur une V3 n'est pas lisible.

Méthode publiée par Lunii.QT (`pkg/api/device_lunii.py`, lu le 21/12/2026) et reprise par LuniiKit. Elle dépend de la version du `.md` (offset 0, uint16 little-endian) :

| `.md` | Clé et IV de chiffrement des histoires | Fichier `bt` de chaque pack |
|-------|----------------------------------------|-----------------------------|
| version 6 (112 o) | dérivés du numéro de série, voir ci-dessous | copie de `md[0x40:0x60]` (32 o), identique pour tous les packs |
| version 7 (128 o) | `clé = inv32(md[0x40:0x50])`, `IV = inv32(md[0x50:0x60])` | `série_ascii + 00×10 + 8 premiers caractères de la série` (32 o), identique pour tous les packs |

Numéro de série : 14 caractères ASCII à l'offset `0x1A`. Pour un `.md` en version 6 :

```
clé = inv32( série_ascii_minuscules + 00 00 )
IV  = inv32( 00×8 + 8 premiers caractères de la série )
```

`inv32` inverse l'ordre des octets dans chaque groupe de 4. Exemple avec une série fictive `12345678901234` : clé `34333231383736353231303900003433`, IV `00000000000000003433323138373635`. Ne jamais publier la série ni la clé d'un vrai appareil.

Chiffrement : AES-128-CBC sur les 512 premiers octets de `li`, `ri`, `si` et de chaque fichier de `rf/` et `sf/`, sans rembourrage pour les fichiers de 512 o ou plus. Un fichier plus court est complété par des zéros jusqu'à un multiple de 16, et ces zéros restent dans le fichier. `ni` et `nm` restent en clair.

Sur V3, l'octet 24 de l'en-tête `ni` (marqueur « pack d'usine ») doit valoir **0**, comme dans les packs officiels et les packs créés par Mon Studio Lunii. Avec la valeur 1, celle des packs V2, un appareil en firmware 3.3.x affiche « Error SD card » à la sélection du pack (Lunii.QT, tickets #91 et #94 de novembre 2026 ; lecture réussie sur une V3 en firmware 3.3.4 et `.md` v7 avec le marqueur à 0).

Pour passer d'un pack V2 à un pack V3, Lunii.QT déchiffre le premier bloc avec la clé commune XXTEA puis le rechiffre en AES, et ignore le `bt` de l'archive. C'est la stratégie retenue pour l'appli : le serveur produit un seul format, chiffré pour la V2, et le navigateur le rechiffre à l'installation sur une V3. WebCrypto ne propose AES-CBC qu'avec rembourrage PKCS7 : chiffrer les 512 octets puis garder les 512 premiers octets du résultat donne le même chiffré.

**Appareil de JB (V3, décembre 2026)** : livré avec un `.md` version 6 et le firmware 3.1.5. Le pack d'accueil `.onboarding/` est stocké en clair, ce qui ne permet pas de valider la clé. Un premier pack de test, chiffré par la méthode v6, a été copié le 21/12/2026, mais l'appareil n'a pas pu le lire : il restait bloqué sur l'écran d'initialisation. L'initialisation dans l'application mobile Lunii a ensuite effacé `.content/` et `.pi` (seul le pack offert est resté), mis à jour le firmware en 3.3.4 et réécrit le `.md` en version 7. Elle a aussi créé `.cfg`, `.logo`, `.syncextras`, `etc/wifi.prefs` et `st/ke`. Un second pack de test, chiffré par la méthode v7 avec le marqueur d'usine à 0, a été installé le 21/12/2026 : il s'affiche, se lit jusqu'au bout et revient au menu des histoires. Le code du navigateur produit un pack identique octet pour octet (28 fichiers et `bt`), à partir du ZIP V2 comme d'un pack en clair. Les tests `tests/test_lunii_manager_js.py` vérifient clé, IV et `bt` sur un `.md` fictif (v6 et v7) et déchiffrent le résultat avec OpenSSL.

Conséquences : une V3 neuve doit être initialisée dans l'application mobile avant tout essai, et une synchronisation avec cette application peut effacer les packs installés par USB. Lunii.QT recommande d'éviter les mises à jour du firmware des V3, qui pourraient fermer cette possibilité.

---

## 4. Fichier `ni` (Node Index)

En-tête (512 o, little-endian) — cf. `FsStoryPackWriter.write()` et `generate_ni()` :

| Offset | Type | Champ | Valeur |
|--------|------|-------|--------|
| 0 | uint16 | version format NI | `1` |
| 2 | int16 | version du story pack | `story.version` (souvent 1 ou 2) |
| 4 | int32 | offset du 1er nœud | `512` |
| 8 | int32 | taille d'un nœud | `44` |
| 12 | int32 | nombre de stage nodes | |
| 16 | int32 | nombre d'images (distinctes côté Java) | |
| 20 | int32 | nombre de sons (distincts côté Java) | |
| 24 | int8 | **factory flag** : `1` sur V2, **`0` sur V3** | sur V2, `1` évite l'inspection par l'appli Luniistore officielle ; sur V3 en firmware 3.3.x, `1` rend le pack illisible (voir §3) |

Chaque **stage node** (44 o) :

| Offset | Type | Champ |
|--------|------|-------|
| 0 | int32 | index image dans `ri` (`-1` si aucune) |
| 4 | int32 | index son dans `si` (`-1` si aucun) |
| 8 | int32 | OK transition → position absolue dans `li` (`-1` = aucune) |
| 12 | int32 | OK transition → nombre d'options |
| 16 | int32 | OK transition → optionIndex sélectionné (toujours ≥ 0 dans les packs de l'appli) |
| 20 | int32 | HOME transition → position absolue dans `li` |
| 24 | int32 | HOME transition → nombre d'options |
| 28 | int32 | HOME transition → optionIndex |
| 32 | int16 | WHEEL activée |
| 34 | int16 | OK activée |
| 36 | int16 | HOME activée |
| 38 | int16 | PAUSE activée |
| 40 | int16 | AUTOPLAY (auto-jump) activé |
| 42 | int16 | padding (0) |

### Sémantique des `controlSettings` (observée)

- **Nœud menu / entrée** : `WHEEL=1 OK=1` (+ `HOME=1` sauf au sommet), `PAUSE=0 AUTOPLAY=0`. L'`optionIndex` d'une transition désigne l'option sur laquelle la molette arrive. Dans STUdio, `-1` signifie « option au hasard » (`ActionNodeModel.js`) : depuis le 21/12/2026 l'appli écrit toujours `0` pour arriver sur la première histoire ou le premier chapitre (vérifié sur la V3 : le pack de test démarre sur sa première histoire).
- **Nœud d'histoire (playback)** : `WHEEL=0 OK=0 HOME=1 PAUSE=1 AUTOPLAY=1`. Dans l'appli, ses transitions OK (fin d'audio) et HOME pointent vers la liste qui contient l'histoire, avec `optionIndex` = position de l'histoire dans cette liste : on revient sur le titre de l'histoire jouée (vérifié sur la V3).
- **Nœud d'annonce** (titre d'épisode) : comme un nœud menu, `okTransition` → nœud playback.

C'est exactement le schéma que produit l'expansion `storyAudio` du convertisseur : chaque épisode devient **annonce (image + court audio) → playback (audio complet, sans image)**. Un `controlSettings` incohérent (ex. AUTOPLAY sur un menu, ou `optionIndex` hors bornes) est la **cause classique de plantage / NPE STUdio** — d'où la série de correctifs de l'historique git.

---

## 5. Fichiers `li`, `ri`, `si`

- **`li`** : pour chaque action node (menu), et pour chaque option, un `int32` = index du stage node cible. La **position absolue** d'un action node = somme des tailles des action nodes précédents. Référence Java : les action nodes sont indexés **dans l'ordre de première référence** par les stage nodes ; le convertisseur Python les indexe **dans l'ordre du tableau `actionNodes`**. Les deux sont *auto-cohérents* (le `ni` pointe correctement dans son propre `li`), donc valides, mais l'ordre peut différer.
- **`ri` / `si`** : concaténation de chaînes ASCII de 12 o, format `000\%08d` (backslash littéral, index **décimal** sur 8 chiffres). Identique Java/Python.

---

## 6. Images et audio

### Image → BMP 4-bit grayscale RLE

- 320×240, 16 niveaux de gris, compression **BI_RLE4** (`comp=2`), palette 16 entrées `(255/16)*i`.
- BMP *bottom-up* → flip vertical avant encodage.
- Le firmware (et le lecteur Java) **rejettent** tout ce qui n'est pas exactement 4-bit / RLE / 320×240.
- Vérifié sur le pack de l'appli : `sig=BM bpp=4 comp=2 320x240` ✓.

### Audio → MP3 mono 44100 Hz

- Mono, 44100 Hz, **sans tags ID3** (le lecteur Java rejette tout ID3v1/ID3v2).
- Référence Java : 64 kbps recommandé. Le convertisseur exporte désormais en **64 kbps** (aligné sur la référence ; réduit aussi la taille des packs de moitié, ce qui évite la limite de 200 Mo du service statique Streamlit — voir CLAUDE.md « Pièges connus »).
- Vérifié sur le pack de l'appli : sync MPEG valide, `id3=False`, en-tête `FF FB 90 C0` = MPEG1-L3 128k / 44100 / mono ✓.

---

## 7. Diagnostic du pack généré par l'appli, et correctif

Packs concernés : `B14E6B99` (« Les aventures de Tina ») et « La discomobile » — même symptôme : **crash avec icône « error » à la fin de la lecture d'un épisode**.

### Ce qui est correct

- en-tête `ni` cohérent (fmt=1, offset=512, nsize=44, factory=1) ;
- comptages cohérents (`rf = imgcount = ri`, `sf = sndcount = si`), aucun index hors bornes ;
- `bt` identique au recalcul `XXTEA(ri_chiffré[:64], specificKey_appareil)` ✓ ;
- assets BMP (4-bit RLE 320×240) et MP3 (mono 44100Hz sans ID3) au bon format.

### La cause du crash (confirmée)

Les **nœuds de lecture** (playback) issus de l'expansion `storyAudio` avaient :

```
flags : W0 O0 H1 P1 A1   (autoplay activé)
okTransition : -1         ← AUCUNE transition OK
homeTransition : → menu racine
```

Sur l'appareil, **AUTOPLAY signifie « déclencher automatiquement la transition OK à la fin de l'audio »**. Avec `okTransition = -1`, le firmware suit une transition nulle en fin d'épisode → **icône erreur / crash**. Comparaison sans appel (nœuds autoplay `00111` / `01101`) :

| Pack | Nœud de lecture (autoplay) | Transition OK |
|------|----------------------------|---------------|
| Officiel `F3C18541` (Douce Nuit) | oui | `ok(17,1,0)` ✓ |
| Officiel `10880D15` | oui | `ok(43,1,0)`… ✓ |
| Communautaire `03507E09` | oui | `ok(5,1,0)` ✓ |
| **App (avant correctif)** | oui | **`ok(-1,-1,-1)` ✗ → crash** |

> ⚠️ Le premier script de diagnostic ne testait pas cette règle et avait conclu à tort « aucun problème ». Le défaut était bien réel et présent dans les packs générés.

### Correctif appliqué

Dans l'expansion `storyAudio` de [lunii_converter.py](../modules/lunii_converter.py), le nœud de lecture reçoit désormais une **transition OK vers le menu parent** (repris du `homeTransition` d'origine du nœud d'histoire, sinon menu racine), en plus du `homeTransition` — exactement le schéma des packs officiels. Filet de sécurité universel ajouté dans `generate_ni()` : si un nœud a `autoplay` sans transition OK, l'autoplay est **désactivé** (log d'alerte) pour empêcher tout crash, quelle que soit l'origine du story.json.

**Vérification de bout en bout** : conversion réelle d'un pack Studio à 7 épisodes → 8 nœuds autoplay, **tous avec transition OK valide** (`ok(0,1,0)` → menu), 0 violation. ➡️ **Régénérer et réinstaller les packs avec cette version pour corriger le crash.**

---

## 8. Divergences connues avec la référence

Ces points ne cassent pas le pack testé mais s'écartent de l'implémentation Java de référence et constituent des risques/dettes :

1. **Pas de dédoublonnage par SHA1.** Java dédoublonne images *et* sons par hash ; le convertisseur écrit un asset **par nœud** (`build_audio_asset_list` : une entrée par stage node, même identique). Conséquence : packs plus lourds, transferts plus longs, risque d'approcher les limites sur de très gros packs. À porter si on veut coller à la référence.
2. **1 seconde de silence ajoutée** en tête de chaque audio (`convert_audio_to_lunii_mp3`) — contournement d'une troncature firmware. Non standard : retarde la lecture et gonfle les fichiers. À réévaluer / rendre optionnel.
3. **Silence des nœuds sans audio** : depuis le 21/12/2026, `blank_mp3()` le génère avec ffmpeg (mono, 44,1 kHz, 64 kbps, sans ID3), comme la référence Java ; l'ancien `BLANK_MP3` fait main ne sert plus qu'en secours. Un audio d'histoire manquant ou non convertible arrête désormais la conversion au lieu d'être remplacé par du silence.
4. **`md` réécrit à l'installation** par le JS en `packType: archive` + `installedBy: StudioPackGenerator`, perdant `description`/`ref` écrits par Python (`packType: custom`). Purement cosmétique (le firmware ignore `md`), mais c'est le marqueur qui identifie l'origine d'un pack.
5. **`nm` et `.cleartext` non générés.** Correct pour la forme appareil (`.cleartext` = forme bibliothèque uniquement ; `nm` optionnel).

---

## 9. Classification des packs (appareil testé, 54 packs)

| Origine | `packType` (md) | Nommage assets | Exemple |
|---------|-----------------|----------------|---------|
| Officiel natif (Luniistore) | `lunii` | **hash hex** (`0CD1F8A0`) | Douce Nuit, Les Animaux de Versailles |
| Officiel transféré (ancien outil) | `unknown` | séquentiel (`00000000`) | Cornebidouille, J'aime Lire, OLI 1-4 |
| Communautaire (STUdio / lunii-admin) | `custom` | séquentiel | Le Petit Nicolas, Tintin, France Inter… |
| **Généré par cette appli** | `archive` + `installedBy: StudioPackGenerator` | séquentiel | Les aventures de Tina |

Différence notable : les packs **officiels natifs** nomment leurs assets par **hash** et déclarent `packType: lunii` ; tout le reste (dont notre appli) utilise un nommage **séquentiel** `000\00000000…`, ce que le firmware accepte parfaitement (le nom réel vient de `ri`/`si`, pas du nom de fichier).

---

## 10. Reproduire l'analyse (lecture seule)

Scripts jetables utilisés (adapter la lettre de lecteur) : parser `.pi` (UUID 16 o), lister `.content/*/md`, déchiffrer le 1er bloc de `ri`/`si`/`li` à la clé commune V2, parser les nœuds `ni`, recalculer le `bt` avec la specific key issue du `.md`. **Ne jamais écrire sur l'appareil** : toute modification de `.pi`/`.cfg`/`.md` peut le rendre inutilisable.

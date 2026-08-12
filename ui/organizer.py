"""
Studio Pack Generator Online - Organiseur de pack (composant UI commun)

Organiseur en **explorateur de fichiers** (glisser-déposer, sélection multiple,
chapitres imbriqués sans limite), commun à toutes les sources : RSS, fichiers,
ZIP, pack déjà généré.

Le rendu est délégué au composant navigateur `custom_components/pack_explorer` ;
ce module garde le modèle de données, les opérations et la traduction vers
l'arbre de génération.

Modèle de données
-----------------
- `OrgItem`   : une histoire (un épisode, un fichier audio, un nœud story).
- `OrgFolder` : un chapitre, à n'importe quelle profondeur (`parent`).
- `OrgState`  : l'ensemble, dont l'ORDRE DES LISTES porte l'ordre du pack.

`state.items` est maintenu dans l'ordre du pack (cf. `normalize`) : le tableau
affiché correspond exactement à ce que l'enfant entendra.

Deux règles à respecter impérativement en cas de modification
------------------------------------------------------------
1. **La `signature` envoyée au composant ne doit changer que si la source
   change.** Le composant se ré-initialise à chaque changement de signature :
   si elle dépendait du contenu (nombre d'items, de dossiers…), la moindre
   action de l'utilisateur la ferait changer et effacerait son travail en cours.
   Une modification faite *côté Python* doit au contraire incrémenter
   `state.sync_rev` pour forcer la resynchronisation du composant.
2. **Le `nonce` du composant filtre les rejeux.** Streamlit renvoie la dernière
   valeur du composant à chaque rerun ; sans le garde-fou `state.last_nonce`,
   une structure périmée serait ré-appliquée et écraserait une modification
   faite côté Python.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import streamlit as st

from custom_components.pack_explorer import pack_explorer
from modules.utils import generate_uuid


# ── Valeurs spéciales de `OrgItem.folder` ────────────────────────────────────
ROOT = None              # à la racine du pack (pas dans un chapitre)
DROPPED = "__dropped__"  # écarté : conservé dans l'UI mais absent du pack

# Au-delà, `_build_node` (modules/pack_builder.py) cesse de descendre.
MAX_GENERATED_DEPTH = 10


@dataclass
class OrgFolder:
    """Un chapitre, à n'importe quelle profondeur (`parent` = chapitre parent)."""

    id: str
    name: str
    parent: Optional[str] = None
    payload: Any = None  # objet source (TreeNode, StageNode…)


@dataclass
class OrgItem:
    """Une histoire à placer dans le pack."""

    id: str
    title: str
    folder: Optional[str] = ROOT
    duration: Optional[float] = None
    payload: Any = None                      # objet source (RssEpisode, fichier, uuid…)
    meta: Dict[str, Any] = field(default_factory=dict)  # clés de découpage auto

    @property
    def is_dropped(self) -> bool:
        return self.folder == DROPPED


@dataclass
class OrgState:
    """État complet de l'organiseur pour un espace de noms donné."""

    items: List[OrgItem] = field(default_factory=list)
    folders: List[OrgFolder] = field(default_factory=list)
    selected: set = field(default_factory=set)  # ids sélectionnés dans l'explorateur
    sig: str = ""            # identité de la source (cf. règle 1 en en-tête)
    sync_rev: int = 0        # incrémenté par les modifications faites côté Python
    last_nonce: Optional[int] = None  # dernière structure reçue (cf. règle 2)

    # ── Lecture ──────────────────────────────────────────────────────────────
    def folder_by_id(self, fid: Optional[str]) -> Optional[OrgFolder]:
        if fid in (ROOT, DROPPED):
            return None
        return next((f for f in self.folders if f.id == fid), None)

    def children_of(self, parent: Optional[str]) -> List[OrgFolder]:
        return [f for f in self.folders if f.parent == parent]

    def items_of(self, fid: Optional[str]) -> List[OrgItem]:
        return [i for i in self.items if i.folder == fid]

    @property
    def kept(self) -> List[OrgItem]:
        """Les items réellement inclus dans le pack, dans l'ordre."""
        return [i for i in self.items if not i.is_dropped]

    def tree(self) -> List[Any]:
        """L'arbre du pack dans l'ordre : chapitres racine, puis histoires racine."""
        out: List[Any] = list(self.children_of(None))
        out.extend(self.items_of(ROOT))
        return out


# ── Gestion de l'état en session ─────────────────────────────────────────────

def _key(ns: str) -> str:
    return f"org_state_{ns}"


def get_state(ns: str) -> Optional[OrgState]:
    """Retourne l'état de l'organiseur `ns`, ou None s'il n'est pas initialisé."""
    return st.session_state.get(_key(ns))


def init_state(
    ns: str,
    items: List[OrgItem],
    folders: Optional[List[OrgFolder]] = None,
    signature: Optional[str] = None,
) -> OrgState:
    """
    Initialise l'organiseur `ns`, ou le laisse tel quel s'il porte déjà la même
    `signature` (permet de ne pas écraser le travail de l'utilisateur à chaque rerun).
    """
    sig_key = f"{_key(ns)}_sig"
    existing = st.session_state.get(_key(ns))
    if existing is not None and signature is not None and st.session_state.get(sig_key) == signature:
        return existing

    state = OrgState(items=list(items), folders=list(folders or []),
                     sig=signature or generate_uuid())
    normalize(state)
    st.session_state[_key(ns)] = state
    st.session_state[sig_key] = signature
    return state


def reset_state(ns: str) -> None:
    st.session_state.pop(_key(ns), None)
    st.session_state.pop(f"{_key(ns)}_sig", None)


# ── Ordre canonique ──────────────────────────────────────────────────────────

def _folder_rank(state: OrgState) -> Dict[Optional[str], int]:
    """
    Rang de chaque dossier dans l'ordre du pack, en profondeur d'abord.

    Un dossier précède ses sous-dossiers : ses propres histoires sont donc
    entendues avant celles de ses sous-chapitres, comme le produit
    `build_children` (racine et écartés en dernier).
    """
    rank: Dict[Optional[str], int] = {}
    counter = 0
    seen: set = set()

    def walk(parent: Optional[str]) -> None:
        nonlocal counter
        for folder in state.children_of(parent):
            if folder.id in seen:      # garde-fou : cycle éventuel
                continue
            seen.add(folder.id)
            rank[folder.id] = counter
            counter += 1
            walk(folder.id)

    walk(None)
    rank[ROOT] = counter + 1
    rank[DROPPED] = counter + 2
    return rank


def max_depth(state: OrgState) -> int:
    """Profondeur maximale de l'arborescence des chapitres (0 = aucun chapitre)."""
    best = 0
    for folder in state.folders:
        depth, cur, guard = 1, folder, 0
        while cur.parent and guard < 64:
            parent = state.folder_by_id(cur.parent)
            if parent is None:
                break
            cur, depth, guard = parent, depth + 1, guard + 1
        best = max(best, depth)
    return best


def normalize(state: OrgState) -> None:
    """
    Réordonne `state.items` selon l'ordre du pack (tri stable : l'ordre relatif
    à l'intérieur d'un dossier est préservé) et purge les références mortes.
    """
    known = {f.id for f in state.folders}
    for item in state.items:
        if item.folder not in known and item.folder not in (ROOT, DROPPED):
            item.folder = ROOT

    # Parent disparu, ou cycle : le chapitre remonte à la racine
    for folder in state.folders:
        if folder.parent is not None and folder.parent not in known:
            folder.parent = None
    for folder in state.folders:
        cur, guard = folder, 0
        while cur.parent is not None and guard < 64:
            parent = state.folder_by_id(cur.parent)
            if parent is None:
                break
            cur, guard = parent, guard + 1
        if guard >= 64:
            folder.parent = None

    rank = _folder_rank(state)
    state.items.sort(key=lambda i: rank.get(i.folder, 10**6))
    state.selected &= {i.id for i in state.items} | {f.id for f in state.folders}


# ── Opérations ───────────────────────────────────────────────────────────────

def add_folder(state: OrgState, name: str, parent: Optional[str] = None) -> OrgFolder:
    folder = OrgFolder(id=generate_uuid(), name=name, parent=parent)
    state.folders.append(folder)
    return folder


def delete_folder(state: OrgState, fid: str) -> None:
    """Supprime un dossier : son contenu remonte au parent."""
    folder = state.folder_by_id(fid)
    if not folder:
        return
    fallback = folder.parent
    for item in state.items:
        if item.folder == fid:
            item.folder = fallback
    for sub in state.folders:
        if sub.parent == fid:
            sub.parent = fallback
    state.folders = [f for f in state.folders if f.id != fid]


def move_folder(state: OrgState, fid: str, delta: int) -> None:
    """Déplace un dossier parmi ses frères (mêmes parents)."""
    folder = state.folder_by_id(fid)
    if not folder:
        return
    siblings = state.children_of(folder.parent)
    pos = siblings.index(folder)
    new_pos = pos + delta
    if not (0 <= new_pos < len(siblings)):
        return
    other = siblings[new_pos]
    i, j = state.folders.index(folder), state.folders.index(other)
    state.folders[i], state.folders[j] = state.folders[j], state.folders[i]


def assign(state: OrgState, item_ids: set, target: Optional[str]) -> None:
    """Déplace les items vers `target`, en fin de dossier de destination."""
    moved = [i for i in state.items if i.id in item_ids]
    if not moved:
        return

    by_folder: Dict[Optional[str], List[OrgItem]] = {}
    for item in state.items:
        if item.id not in item_ids:
            by_folder.setdefault(item.folder, []).append(item)

    for item in moved:
        item.folder = target
    by_folder.setdefault(target, []).extend(moved)

    rank = _folder_rank(state)
    state.items = [
        item
        for fid in sorted(by_folder, key=lambda f: rank.get(f, 10**6))
        for item in by_folder[fid]
    ]


def sort_items(state: OrgState, key: Callable[[OrgItem], Any], reverse: bool = False,
               only: Optional[set] = None) -> None:
    """Trie les items à l'intérieur de chaque dossier."""
    by_folder: Dict[Optional[str], List[OrgItem]] = {}
    for item in state.items:
        by_folder.setdefault(item.folder, []).append(item)

    for fid, lst in by_folder.items():
        if only is not None and not any(i.id in only for i in lst):
            continue
        lst.sort(key=key, reverse=reverse)

    rank = _folder_rank(state)
    state.items = [
        item
        for fid in sorted(by_folder, key=lambda f: rank.get(f, 10**6))
        for item in by_folder[fid]
    ]


def split_by_count(state: OrgState, size: int, prefix: str = "Chapitre") -> None:
    """Redécoupe tous les items conservés en chapitres de `size` éléments."""
    kept = state.kept
    if not kept or size < 1:
        return
    state.folders = []
    for start in range(0, len(kept), size):
        folder = add_folder(state, f"{prefix} {start // size + 1}")
        for item in kept[start:start + size]:
            item.folder = folder.id


def split_by_meta(state: OrgState, meta_key: str, label: str = "") -> int:
    """
    Redécoupe par une métadonnée (`season`, `year`…). Les items sans valeur
    restent à la racine. Retourne le nombre de chapitres créés.
    """
    kept = state.kept
    if not kept:
        return 0

    order: List[Any] = []
    for item in kept:
        value = item.meta.get(meta_key)
        if value is not None and value not in order:
            order.append(value)
    if not order:
        return 0

    state.folders = []
    mapping: Dict[Any, str] = {}
    for value in order:
        name = f"{label} {value}".strip() if label else str(value)
        mapping[value] = add_folder(state, name).id

    for item in kept:
        value = item.meta.get(meta_key)
        item.folder = mapping.get(value, ROOT)
    return len(order)


# ── Passage à l'arbre de génération ──────────────────────────────────────────

def build_children(
    state: OrgState,
    make_story: Callable[[OrgItem], Any],
    make_folder: Callable[[OrgFolder, List[OrgItem]], Any],
) -> List[Any]:
    """
    Traduit l'organiseur en enfants de la racine du pack (`TreeNode`), à
    **profondeur quelconque** (`_build_node` descend jusqu'à 10 niveaux).

    Les dossiers vides (sans histoire téléchargeable, y compris dans leurs
    sous-chapitres) sont ignorés. L'ordre suit celui affiché : histoires propres
    au chapitre, puis sous-chapitres, puis les histoires restées à la racine.

    Args:
        make_story: item → nœud histoire, ou None si inutilisable (audio manquant).
        make_folder: (dossier, items indicatifs) → nœud dossier vide, à remplir.
    """
    seen: set = set()

    def build_folder(folder: OrgFolder) -> Optional[Any]:
        if folder.id in seen:          # garde-fou : cycle éventuel
            return None
        seen.add(folder.id)

        own_items = state.items_of(folder.id)
        own_stories = [s for s in (make_story(i) for i in own_items) if s is not None]

        sub_nodes = []
        hint: List[OrgItem] = list(own_items)
        for sub in state.children_of(folder.id):
            node = build_folder(sub)
            if node is None:
                continue
            sub_nodes.append(node)
            if not hint:
                hint = list(state.items_of(sub.id))

        if not own_stories and not sub_nodes:
            return None

        top_node = make_folder(folder, hint)
        top_node.children.extend(own_stories)
        top_node.children.extend(sub_nodes)
        return top_node

    out: List[Any] = []
    for top in state.children_of(None):
        node = build_folder(top)
        if node is not None:
            out.append(node)

    out.extend(s for s in (make_story(i) for i in state.items_of(ROOT)) if s is not None)
    return out


# ── Rendu ────────────────────────────────────────────────────────────────────

def _apply_payload(state: OrgState, payload: Dict[str, Any]) -> None:
    """
    Reporte dans le modèle la structure renvoyée par l'explorateur.

    Les objets `OrgItem`/`OrgFolder` existants sont réutilisés (ils portent
    `payload` et `meta`, indispensables à la génération) : seuls le titre, le
    dossier, le parent et l'ordre sont repris du composant.
    """
    items_by_id = {i.id: i for i in state.items}
    new_items: List[OrgItem] = []
    for row in payload.get("items") or []:
        item = items_by_id.get(row.get("id"))
        if item is None:
            continue
        title = (row.get("title") or "").strip()
        if title:
            item.title = title
        folder = row.get("folder")
        item.folder = DROPPED if folder == DROPPED else (ROOT if folder is None else folder)
        new_items.append(item)

    # Un item que le composant n'aurait pas renvoyé n'est jamais perdu
    seen_ids = {i.id for i in new_items}
    new_items.extend(i for i in state.items if i.id not in seen_ids)
    state.items = new_items

    folders_by_id = {f.id: f for f in state.folders}
    new_folders: List[OrgFolder] = []
    for row in payload.get("folders") or []:
        fid = row.get("id")
        if not fid:
            continue
        folder = folders_by_id.get(fid)
        if folder is None:  # chapitre créé dans l'explorateur
            folder = OrgFolder(id=fid, name=row.get("name") or "Chapitre")
        folder.name = (row.get("name") or folder.name).strip() or folder.name
        folder.parent = row.get("parent") or None
        new_folders.append(folder)
    state.folders = new_folders

    state.selected = set(payload.get("selected") or [])
    normalize(state)


def _render_autosplit(state: OrgState, ns: str, autosplit: List[Tuple[str, str, str]]) -> None:
    """
    Découpages fondés sur les métadonnées (saison, année…).

    Ils restent côté Python : seul le serveur connaît `OrgItem.meta`. Comme ils
    modifient la structure hors du composant, ils incrémentent `sync_rev` pour
    forcer sa resynchronisation (cf. règle 1 en en-tête).
    """
    cols = st.columns(len(autosplit) + 2)
    for col, (label, meta_key, prefix) in zip(cols, autosplit):
        with col:
            if st.button(label, key=f"org_{ns}_split_{meta_key}", use_container_width=True,
                         help="Réorganise le pack d'après cette information"):
                if split_by_meta(state, meta_key, prefix) == 0:
                    st.warning("Aucune information disponible pour ce découpage.")
                else:
                    normalize(state)
                    state.sync_rev += 1
                    st.rerun()


def render_organizer(
    ns: str,
    *,
    height: int = 520,
    autosplit: Optional[List[Tuple[str, str, str]]] = None,
    item_noun: str = "histoire",
) -> OrgState:
    """
    Affiche l'explorateur de pack et retourne l'état à jour.

    Args:
        ns: espace de noms (une instance par source : "rss", "files", "zip", "pack").
        height: hauteur des panneaux en pixels (défilement interne).
        autosplit: découpages automatiques proposés, sous forme de tuples
            (libellé du bouton, clé dans `OrgItem.meta`, préfixe des chapitres).
        item_noun: nom des éléments, pour les libellés ("histoire", "épisode"…).

    Returns:
        L'`OrgState` courant.
    """
    state = get_state(ns)
    if state is None:
        st.warning("Rien à organiser pour le moment.")
        return OrgState()

    if autosplit:
        _render_autosplit(state, ns, autosplit)

    payload = pack_explorer(
        [{"id": f.id, "name": f.name, "parent": f.parent} for f in state.folders],
        [{"id": i.id, "title": i.title, "folder": i.folder, "duration": i.duration}
         for i in state.items],
        signature=f"{state.sig}:{state.sync_rev}",
        height=height,
        item_noun=item_noun,
        key=f"org_explorer_{ns}",
    )

    if isinstance(payload, dict):
        nonce = payload.get("nonce")
        if nonce is not None and nonce != state.last_nonce:
            state.last_nonce = nonce
            _apply_payload(state, payload)

    depth = max_depth(state)
    if depth > MAX_GENERATED_DEPTH - 2:
        st.warning(
            f"⚠️ Vos chapitres atteignent {depth} niveaux d'imbrication. "
            f"Au-delà de {MAX_GENERATED_DEPTH}, le contenu le plus profond ne serait pas généré."
        )

    return state

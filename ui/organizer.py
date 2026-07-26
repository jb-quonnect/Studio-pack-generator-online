"""
Studio Pack Generator Online - Organiseur de pack (composant UI commun)

Remplace les listes de boutons ligne-par-ligne (flèches ↑↓, selectbox « Déplacer
vers ») par un tableau unique éditable, commun à toutes les sources : RSS,
fichiers, ZIP, pack déjà généré.

Modèle de données
-----------------
- `OrgItem`   : une histoire (un épisode, un fichier audio, un nœud story).
- `OrgFolder` : un chapitre (niveau 1) ou un sous-chapitre (niveau 2).
- `OrgState`  : l'ensemble, dont l'ORDRE DES LISTES porte l'ordre du pack.

`state.items` est maintenu en permanence dans l'ordre du pack (cf. `normalize`)
pour que le tableau affiché soit exactement ce que l'enfant entendra.

Deux règles à respecter impérativement en cas de modification
------------------------------------------------------------
1. **Aucune clé de widget positionnelle.** Toutes les clés sont dérivées d'un id
   stable (`f"...{folder.id}"`). Une clé du type `f"mv_{ch_idx}_{ep_idx}"` fait
   qu'après un déplacement l'élément qui prend la place libérée hérite de la
   valeur du widget précédent et se déplace à son tour, en cascade.
2. **Toute modification de l'ordre doit incrémenter `state.rev`**, qui entre dans
   la clé du `st.data_editor`. Sinon les `edited_rows` (indexés par position)
   du run précédent se ré-appliquent aux mauvaises lignes.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

from modules.utils import generate_uuid


# ── Valeurs spéciales de `OrgItem.folder` ────────────────────────────────────
ROOT = None              # à la racine du pack (pas dans un chapitre)
DROPPED = "__dropped__"  # écarté : conservé dans l'UI mais absent du pack

ROOT_LABEL = "« Racine du pack »"
DROP_LABEL = "⨯ Écarté (hors pack)"

# Libellés des colonnes du tableau (servent aussi de clés dans le DataFrame)
COL_SEL = "☑"
COL_POS = "#"
COL_TITLE = "Titre"
COL_INFO = "Durée"
COL_FOLDER = "Dossier"


@dataclass
class OrgFolder:
    """Un chapitre (parent=None) ou un sous-chapitre (parent=id d'un chapitre)."""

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
    selected: set = field(default_factory=set)  # ids cochés (persistant)
    rev: int = 0                                # invalide le tableau quand l'ordre change
    visible_ids: List[str] = field(default_factory=list)  # lignes affichées au run précédent
    editor_key: str = ""                        # clé exacte du tableau au run précédent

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
        """
        L'arbre du pack dans l'ordre : liste mêlant `OrgFolder` (avec leurs
        enfants accessibles via `children_of`/`items_of`) et `OrgItem` racine.

        Ordre retenu : chapitres d'abord, puis les histoires restées à la racine.
        """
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

    state = OrgState(items=list(items), folders=list(folders or []))
    normalize(state)
    st.session_state[_key(ns)] = state
    st.session_state[sig_key] = signature
    return state


def reset_state(ns: str) -> None:
    st.session_state.pop(_key(ns), None)
    st.session_state.pop(f"{_key(ns)}_sig", None)


# ── Ordre canonique ──────────────────────────────────────────────────────────

def _folder_rank(state: OrgState) -> Dict[Optional[str], int]:
    """Rang de chaque destination dans l'ordre du pack (racine et écartés à la fin)."""
    rank: Dict[Optional[str], int] = {}
    n = 0
    for top in state.children_of(None):
        rank[top.id] = n
        n += 1
        for sub in state.children_of(top.id):
            rank[sub.id] = n
            n += 1
    rank[ROOT] = n + 1
    rank[DROPPED] = n + 2
    return rank


def normalize(state: OrgState) -> None:
    """
    Réordonne `state.items` selon l'ordre du pack (tri stable : l'ordre relatif
    à l'intérieur d'un dossier est préservé) et purge les références mortes.
    """
    known = {f.id for f in state.folders}
    for item in state.items:
        if item.folder not in known and item.folder not in (ROOT, DROPPED):
            item.folder = ROOT

    # Un sous-chapitre dont le parent a disparu remonte au niveau 1
    for folder in state.folders:
        if folder.parent is not None and folder.parent not in known:
            folder.parent = None

    rank = _folder_rank(state)
    state.items.sort(key=lambda i: rank.get(i.folder, 10**6))
    state.selected &= {i.id for i in state.items}


# ── Libellés hiérarchiques de la colonne « Dossier » ──────────────────────────

def _folder_options(state: OrgState) -> Tuple[List[str], Dict[str, Optional[str]], Dict[Optional[str], str]]:
    """
    Construit les options de la colonne « Dossier ».

    Les libellés sont numérotés (`2.1 · Partie A`) : cela affiche la hiérarchie
    sur 2 niveaux dans une seule colonne et garantit leur unicité même si deux
    chapitres portent le même nom.
    """
    options: List[str] = [ROOT_LABEL]
    to_id: Dict[str, Optional[str]] = {ROOT_LABEL: ROOT}
    to_label: Dict[Optional[str], str] = {ROOT: ROOT_LABEL}

    for i, top in enumerate(state.children_of(None), 1):
        label = f"{i} · {top.name or 'Sans nom'}"
        options.append(label)
        to_id[label] = top.id
        to_label[top.id] = label
        for j, sub in enumerate(state.children_of(top.id), 1):
            sub_label = f"{i}.{j} · {sub.name or 'Sans nom'}"
            options.append(sub_label)
            to_id[sub_label] = sub.id
            to_label[sub.id] = sub_label

    options.append(DROP_LABEL)
    to_id[DROP_LABEL] = DROPPED
    to_label[DROPPED] = DROP_LABEL
    return options, to_id, to_label


def _duration_str(seconds: Optional[float]) -> str:
    if not seconds:
        return ""
    minutes = int(seconds) // 60
    return f"{minutes} min" if minutes else f"{int(seconds)} s"


# ── Opérations ───────────────────────────────────────────────────────────────

def add_folder(state: OrgState, name: str, parent: Optional[str] = None) -> OrgFolder:
    folder = OrgFolder(id=generate_uuid(), name=name, parent=parent)
    state.folders.append(folder)
    return folder


def delete_folder(state: OrgState, fid: str) -> None:
    """Supprime un dossier : ses items remontent au parent, ses sous-dossiers au niveau 1."""
    folder = state.folder_by_id(fid)
    if not folder:
        return
    fallback = folder.parent  # None si c'était déjà un chapitre de niveau 1
    for item in state.items:
        if item.folder == fid:
            item.folder = fallback
    for sub in state.folders:
        if sub.parent == fid:
            sub.parent = None  # le sous-chapitre devient un chapitre, avec ses histoires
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
    """
    Déplace les items vers `target`, **en fin de dossier de destination**.

    (Un simple tri stable les replacerait à leur ancienne position globale, ce qui
    est déroutant : on attend qu'un élément déplacé arrive au bout du chapitre.)
    """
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


def move_items(state: OrgState, item_ids: set, delta: int, to_edge: bool = False) -> None:
    """
    Déplace les items sélectionnés d'un cran (ou à l'extrémité) **au sein de leur
    propre dossier**. Les items d'un même dossier se déplacent en bloc.
    """
    if not item_ids:
        return

    by_folder: Dict[Optional[str], List[OrgItem]] = {}
    for item in state.items:
        by_folder.setdefault(item.folder, []).append(item)

    for fid, lst in by_folder.items():
        if not any(i.id in item_ids for i in lst):
            continue

        if to_edge:
            picked = [i for i in lst if i.id in item_ids]
            rest = [i for i in lst if i.id not in item_ids]
            by_folder[fid] = picked + rest if delta < 0 else rest + picked
            continue

        new = list(lst)
        if delta < 0:
            for k in range(len(new)):
                if new[k].id in item_ids and k > 0 and new[k - 1].id not in item_ids:
                    new[k - 1], new[k] = new[k], new[k - 1]
        else:
            for k in range(len(new) - 1, -1, -1):
                if new[k].id in item_ids and k < len(new) - 1 and new[k + 1].id not in item_ids:
                    new[k + 1], new[k] = new[k], new[k + 1]
        by_folder[fid] = new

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
    Traduit l'organiseur en enfants de la racine du pack (`TreeNode`), sur 2 niveaux.

    Les dossiers vides (sans histoire téléchargeable) sont ignorés. L'ordre suit
    celui affiché : histoires propres au chapitre, puis sous-chapitres, puis les
    histoires restées à la racine.

    Args:
        make_story: item → nœud histoire, ou None si inutilisable (audio manquant).
        make_folder: (dossier, items indicatifs) → nœud dossier vide, à remplir.
    """
    out: List[Any] = []

    for top in state.children_of(None):
        own_items = state.items_of(top.id)
        own_stories = [s for s in (make_story(i) for i in own_items) if s is not None]

        sub_nodes = []
        hint: List[OrgItem] = list(own_items)
        for sub in state.children_of(top.id):
            sub_items = state.items_of(sub.id)
            sub_stories = [s for s in (make_story(i) for i in sub_items) if s is not None]
            if not sub_stories:
                continue
            sub_node = make_folder(sub, sub_items)
            sub_node.children.extend(sub_stories)
            sub_nodes.append(sub_node)
            if not hint:
                hint = list(sub_items)

        if not own_stories and not sub_nodes:
            continue

        top_node = make_folder(top, hint)
        top_node.children.extend(own_stories)
        top_node.children.extend(sub_nodes)
        out.append(top_node)

    out.extend(s for s in (make_story(i) for i in state.items_of(ROOT)) if s is not None)
    return out


# ── Rendu ────────────────────────────────────────────────────────────────────

def _render_toolbar(state: OrgState, ns: str, options: List[str],
                    to_id: Dict[str, Optional[str]],
                    autosplit: List[Tuple[str, str, str]]) -> Optional[Tuple]:
    """
    Barre d'actions groupées. Retourne une action à appliquer, ou None.

    Rendue dans un conteneur créé AVANT le tableau mais exécutée APRÈS, pour que
    l'état des cases à cocher du tableau soit déjà connu (cf. `render_organizer`).
    """
    n_sel = len(state.selected)
    action: Optional[Tuple] = None

    st.caption(
        f"**{n_sel}** ligne(s) cochée(s) — les actions ci-dessous s'appliquent à la sélection."
    )

    col_dest, col_apply, col_up, col_down, col_top, col_bottom, col_clear = st.columns(
        [3, 1.2, 0.8, 0.8, 0.9, 0.9, 1.2]
    )
    with col_dest:
        dest = st.selectbox(
            "Déplacer vers",
            options=options,
            key=f"org_{ns}_dest",
            label_visibility="collapsed",
        )
    with col_apply:
        if st.button("→ Déplacer", key=f"org_{ns}_do_move", use_container_width=True,
                     disabled=n_sel == 0, help="Envoyer les lignes cochées dans ce dossier"):
            action = ("assign", to_id.get(dest, ROOT))
    with col_up:
        if st.button("↑", key=f"org_{ns}_up", use_container_width=True,
                     disabled=n_sel == 0, help="Monter d'un cran dans le dossier"):
            action = ("move", -1, False)
    with col_down:
        if st.button("↓", key=f"org_{ns}_down", use_container_width=True,
                     disabled=n_sel == 0, help="Descendre d'un cran dans le dossier"):
            action = ("move", 1, False)
    with col_top:
        if st.button("⤒", key=f"org_{ns}_top", use_container_width=True,
                     disabled=n_sel == 0, help="Placer en tête du dossier"):
            action = ("move", -1, True)
    with col_bottom:
        if st.button("⤓", key=f"org_{ns}_bottom", use_container_width=True,
                     disabled=n_sel == 0, help="Placer en fin de dossier"):
            action = ("move", 1, True)
    with col_clear:
        if st.button("Décocher", key=f"org_{ns}_clear", use_container_width=True,
                     disabled=n_sel == 0):
            action = ("clear_selection",)

    with st.expander("🔀 Découpage automatique en chapitres", expanded=False):
        st.caption("Remplace l'organisation actuelle en réutilisant l'ordre affiché.")
        col_n, col_go = st.columns([3, 1])
        with col_n:
            size = st.slider("Épisodes par chapitre", 1, 50,
                             value=st.session_state.get(f"org_{ns}_split_n", 10),
                             key=f"org_{ns}_split_n")
        with col_go:
            st.markdown("<div style='height:1.8rem'></div>", unsafe_allow_html=True)
            if st.button("Découper", key=f"org_{ns}_do_split", use_container_width=True):
                action = ("split_count", size)

        if autosplit:
            cols = st.columns(len(autosplit))
            for col, (label, meta_key, prefix) in zip(cols, autosplit):
                with col:
                    if st.button(label, key=f"org_{ns}_split_{meta_key}",
                                 use_container_width=True):
                        action = ("split_meta", meta_key, prefix)

        col_flat, col_sort_az, col_sort_za = st.columns(3)
        with col_flat:
            if st.button("Tout à la racine", key=f"org_{ns}_flat", use_container_width=True,
                         help="Supprime les chapitres : un pack à plat"):
                action = ("flatten",)
        with col_sort_az:
            if st.button("Trier A → Z", key=f"org_{ns}_az", use_container_width=True):
                action = ("sort", False)
        with col_sort_za:
            if st.button("Trier Z → A", key=f"org_{ns}_za", use_container_width=True):
                action = ("sort", True)

    return action


def _render_folders(state: OrgState, ns: str) -> Optional[Tuple]:
    """Gestion des chapitres (renommage, niveau, ordre, suppression)."""
    action: Optional[Tuple] = None

    with st.expander(f"📚 Chapitres ({len(state.folders)})", expanded=bool(state.folders)):
        if not state.folders:
            st.caption("Aucun chapitre : toutes les histoires sont à la racine du pack.")

        for top_idx, top in enumerate(state.children_of(None), 1):
            rows = [(top_idx, "", top)] + [
                (top_idx, f".{k}", sub) for k, sub in enumerate(state.children_of(top.id), 1)
            ]
            for num, suffix, folder in rows:
                is_sub = folder.parent is not None
                col_num, col_name, col_up, col_dn, col_sub, col_del = st.columns(
                    [0.5, 5, 0.6, 0.6, 0.9, 0.6]
                )
                with col_num:
                    st.markdown(
                        f"<div style='padding-top:.5rem;opacity:.6'>"
                        f"{'↳ ' if is_sub else ''}{num}{suffix}</div>",
                        unsafe_allow_html=True,
                    )
                with col_name:
                    # Clé indexée par id : survit aux réordonnancements (cf. en-tête du module)
                    new_name = st.text_input(
                        "Nom", value=folder.name, key=f"org_{ns}_fname_{folder.id}",
                        label_visibility="collapsed",
                    )
                    if new_name != folder.name:
                        folder.name = new_name
                with col_up:
                    if st.button("↑", key=f"org_{ns}_fup_{folder.id}", use_container_width=True):
                        action = ("folder_move", folder.id, -1)
                with col_dn:
                    if st.button("↓", key=f"org_{ns}_fdn_{folder.id}", use_container_width=True):
                        action = ("folder_move", folder.id, 1)
                with col_sub:
                    if not is_sub:
                        if st.button("＋ sous", key=f"org_{ns}_fadd_{folder.id}",
                                     use_container_width=True,
                                     help="Ajouter un sous-chapitre"):
                            action = ("folder_add", folder.id)
                    else:
                        if st.button("⤴ niv.1", key=f"org_{ns}_fpromote_{folder.id}",
                                     use_container_width=True,
                                     help="Remonter au niveau 1"):
                            action = ("folder_promote", folder.id)
                with col_del:
                    if st.button("🗑", key=f"org_{ns}_fdel_{folder.id}",
                                 use_container_width=True,
                                 help="Supprimer (les histoires remontent d'un niveau)"):
                        action = ("folder_del", folder.id)

        if st.button("➕ Ajouter un chapitre", key=f"org_{ns}_fadd_top"):
            action = ("folder_add", None)

    return action


def _apply_action(state: OrgState, action: Tuple) -> None:
    """Applique une action de la barre d'outils / du gestionnaire de chapitres."""
    op = action[0]

    if op == "assign":
        assign(state, state.selected, action[1])
    elif op == "move":
        move_items(state, state.selected, action[1], to_edge=action[2])
    elif op == "clear_selection":
        state.selected = set()
    elif op == "split_count":
        split_by_count(state, action[1])
    elif op == "split_meta":
        if split_by_meta(state, action[1], action[2]) == 0:
            st.warning("Aucune information disponible pour ce découpage.")
    elif op == "flatten":
        state.folders = []
        for item in state.items:
            if not item.is_dropped:
                item.folder = ROOT
    elif op == "sort":
        sort_items(state, key=lambda i: i.title.lower(), reverse=action[1])
    elif op == "folder_add":
        parent = action[1]
        name = f"Sous-chapitre {len(state.children_of(parent)) + 1}" if parent \
            else f"Chapitre {len(state.children_of(None)) + 1}"
        add_folder(state, name, parent)
    elif op == "folder_del":
        delete_folder(state, action[1])
    elif op == "folder_move":
        move_folder(state, action[1], action[2])
    elif op == "folder_promote":
        folder = state.folder_by_id(action[1])
        if folder:
            folder.parent = None

    normalize(state)
    state.rev += 1  # nouvelle clé de tableau : cf. en-tête du module


def _commit_pending_edits(state: OrgState, editor_key: str,
                          to_id: Dict[str, Optional[str]]) -> None:
    """
    Reporte dans le modèle les cellules éditées au run précédent.

    On lit l'état du widget **avant de le ré-instancier** : les modifications
    sont donc appliquées, et la barre d'outils comme le gestionnaire de chapitres
    travaillent déjà sur des données à jour — le tableau n'est rendu qu'ensuite.
    C'est ce qui permet de se passer entièrement de `st.rerun()` ici.

    Les positions de `edited_rows` se réfèrent aux lignes affichées au run
    précédent, mémorisées dans `state.visible_ids`.
    """
    if not editor_key:  # premier run : aucun tableau n'a encore été rendu
        return
    widget_state = st.session_state.get(editor_key)
    if not isinstance(widget_state, dict):
        return
    edits = widget_state.get("edited_rows") or {}
    if not edits:
        return

    by_id = {item.id: item for item in state.items}
    structural = False

    for pos, changes in edits.items():
        try:
            item = by_id.get(state.visible_ids[int(pos)])
        except (ValueError, IndexError):
            continue
        if item is None:
            continue

        if COL_TITLE in changes:
            title = str(changes[COL_TITLE]).strip()
            if title:
                item.title = title

        if COL_FOLDER in changes:
            target = to_id.get(str(changes[COL_FOLDER]), item.folder)
            if target != item.folder:
                assign(state, {item.id}, target)
                structural = True

        if COL_SEL in changes:
            if changes[COL_SEL]:
                state.selected.add(item.id)
            else:
                state.selected.discard(item.id)

    if structural:
        normalize(state)
        state.rev += 1  # nouvelle clé de tableau : les éditions ne se rejouent pas


def render_organizer(
    ns: str,
    *,
    height: int = 520,
    autosplit: Optional[List[Tuple[str, str, str]]] = None,
    item_noun: str = "histoire",
) -> OrgState:
    """
    Affiche l'organiseur et retourne l'état à jour.

    Args:
        ns: espace de noms (une instance par source : "rss", "files", "zip", "pack").
        height: hauteur du tableau en pixels (défilement interne).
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

    # 1. Éditions de cellules du run précédent, avant toute autre chose : la
    #    barre d'outils et le gestionnaire de chapitres verront des données à jour.
    options, to_id, to_label = _folder_options(state)
    _commit_pending_edits(state, state.editor_key, to_id)

    # ── Filtres (hors tableau : changer le filtre change la clé du tableau) ───
    col_search, col_scope, col_stats = st.columns([3, 2, 2])
    with col_search:
        query = st.text_input(
            "Filtrer", key=f"org_{ns}_q", placeholder="🔎 Filtrer par titre…",
            label_visibility="collapsed",
        ).strip().lower()
    with col_scope:
        scope = st.selectbox(
            "Dossier affiché", options=["Tous les dossiers"] + options,
            key=f"org_{ns}_scope", label_visibility="collapsed",
        )
    with col_stats:
        n_kept = len(state.kept)
        n_drop = len(state.items) - n_kept
        st.markdown(
            f"<div style='padding-top:.45rem;text-align:right;opacity:.75'>"
            f"<b>{n_kept}</b> {item_noun}(s) · <b>{len(state.folders)}</b> chapitre(s)"
            + (f" · {n_drop} écarté(s)" if n_drop else "")
            + "</div>",
            unsafe_allow_html=True,
        )

    # 2. Actions groupées, puis 3. chapitres : toutes deux s'appliquent avant le
    #    rendu du tableau, réservé ici pour rester affiché au-dessus des chapitres.
    action = _render_toolbar(state, ns, options, to_id, autosplit or [])
    if action:
        _apply_action(state, action)
        options, to_id, to_label = _folder_options(state)

    table_slot = st.container()

    folder_action = _render_folders(state, ns)
    if folder_action:
        _apply_action(state, folder_action)
        options, to_id, to_label = _folder_options(state)

    # 4. Tableau, rendu en dernier avec l'état définitif de ce run
    with table_slot:
        visible = state.items
        if scope in to_id:
            visible = [i for i in visible if i.folder == to_id[scope]]
        if query:
            visible = [i for i in visible if query in i.title.lower()]
        state.visible_ids = [i.id for i in visible]
        # La clé exacte est mémorisée : c'est elle qu'on relira au run suivant
        # pour récupérer les cellules éditées (rev + filtres ⇒ jamais de report
        # d'une édition sur la mauvaise ligne).
        state.editor_key = f"org_{ns}_editor_{state.rev}_{scope}_{query}" if visible else ""

        if not visible:
            st.info("Aucune ligne ne correspond au filtre.")
        else:
            rank = {item.id: n for n, item in enumerate(state.kept, 1)}
            frame = pd.DataFrame(
                {
                    COL_SEL: [i.id in state.selected for i in visible],
                    # Texte plutôt que nombre : les items écartés n'ont pas de position
                    COL_POS: [str(rank[i.id]) if i.id in rank else "—" for i in visible],
                    COL_TITLE: [i.title for i in visible],
                    COL_INFO: [_duration_str(i.duration) for i in visible],
                    COL_FOLDER: [to_label.get(i.folder, ROOT_LABEL) for i in visible],
                }
            )
            st.data_editor(
                frame,
                key=state.editor_key,
                hide_index=True,
                use_container_width=True,
                height=height,
                num_rows="fixed",
                disabled=[COL_POS, COL_INFO],
                column_config={
                    COL_SEL: st.column_config.CheckboxColumn(
                        COL_SEL, width="small", help="Cocher pour les actions groupées"),
                    COL_POS: st.column_config.TextColumn(
                        COL_POS, width="small", help="Position dans le pack"),
                    COL_TITLE: st.column_config.TextColumn(
                        COL_TITLE, width="large",
                        help="Modifiable : c'est le titre annoncé par la voix"),
                    COL_INFO: st.column_config.TextColumn(COL_INFO, width="small"),
                    COL_FOLDER: st.column_config.SelectboxColumn(
                        COL_FOLDER, width="medium", options=options, required=True,
                        help="Chapitre ou sous-chapitre de destination"),
                },
            )

    return state

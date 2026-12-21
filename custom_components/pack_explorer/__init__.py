"""
Explorateur de pack — composant Streamlit bidirectionnel.

Contrairement à `components.html` (sens unique, utilisé pour le gestionnaire
Lunii), ce composant **renvoie son état à Python** : c'est ce qui permet le
glisser-déposer, la sélection multiple et le renommage côté navigateur, puis la
récupération de la structure obtenue.

Aucune dépendance ni étape de build : `declare_component(path=...)` sert
simplement le dossier, et `index.html` implémente à la main le protocole
postMessage de Streamlit.

Conventions de données (identiques au modèle de `ui/organizer.py`) :
- un dossier : ``{"id", "name", "parent"}`` — ``parent`` vaut ``None`` au 1er niveau ;
- une histoire : ``{"id", "title", "folder", "duration"}`` — ``folder`` vaut
  ``None`` à la racine, ``"__dropped__"`` si l'élément est écarté ;
- **l'ordre des listes porte l'ordre du pack**, comme dans `OrgState`.

La profondeur d'imbrication est libre (le générateur la gère jusqu'à 10 niveaux,
cf. `_build_node` dans modules/pack_builder.py).
"""

import os
from typing import Any, Dict, List, Optional

import streamlit.components.v1 as components

_DIR = os.path.dirname(os.path.abspath(__file__))

DROPPED = "__dropped__"

_component = None


def _get_component():
    """Déclare le composant à la première utilisation.

    `declare_component()` n'inscrit le composant au registre — donc ne le rend
    servable en HTTP — **que s'il existe un contexte d'exécution de script**
    (cf. streamlit/components/v1/component_registry.py). Déclarer à l'import
    serait donc fragile : si le module était importé hors de ce contexte, ses
    fichiers ne seraient jamais servis et l'iframe resterait vide. On déclare
    donc au premier rendu, où le contexte est toujours présent.
    """
    global _component
    if _component is None:
        # Le nom doit rester stable : il fait partie de l'URL servie par Streamlit.
        _component = components.declare_component("pack_explorer", path=_DIR)
    return _component


def pack_explorer(
    folders: List[Dict[str, Any]],
    items: List[Dict[str, Any]],
    *,
    signature: str = "",
    height: int = 540,
    item_noun: str = "histoire",
    thumbs: Optional[Dict[str, str]] = None,
    key: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Affiche l'explorateur et retourne la structure éditée par l'utilisateur.

    Args:
        folders: dossiers initiaux (voir conventions ci-dessus).
        items: histoires initiales.
        signature: change quand la source change ; le composant se ré-initialise
            alors sur les nouvelles données. Tant qu'elle est stable, le travail
            en cours de l'utilisateur n'est jamais écrasé par un rerun.
        height: hauteur du cadre, en pixels.
        item_noun: nom des éléments, pour les libellés.
        thumbs: miniatures {id: data URL}, mises à jour à chaque rerun sans
            ré-initialiser le composant.
        key: clé Streamlit du composant.

    Returns:
        ``{"nonce": int, "folders": [...], "items": [...]}`` après une action de
        l'utilisateur, ou ``None`` tant qu'il n'a rien modifié.
    """
    return _get_component()(
        folders=folders,
        items=items,
        signature=signature,
        height=height,
        itemNoun=item_noun,
        thumbs=thumbs or {},
        key=key,
        default=None,
    )

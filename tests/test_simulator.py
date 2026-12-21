"""Simulateur de navigation : Home et fin d'histoire suivent les transitions du pack."""

import os
import shutil
import tempfile
import unittest

from modules.pack_builder import BuildOptions, PackBuilder, TreeNode
from modules.session_manager import get_session_manager, reset_session_manager
from modules.story_generator import load_story_pack
from tests.helpers import fake_tts, make_tone
from ui.organizer import OrgFolder, OrgItem, OrgState, build_children, normalize
from ui.simulator import (get_current_options, get_node_by_uuid, go_home,
                          init_simulator_state, SimulatorState)


class SimulatorHomeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        reset_session_manager()
        cls.src = tempfile.mkdtemp(prefix="spgo_sim_")
        tones = {n: make_tone(os.path.join(cls.src, f"{n}.mp3"), 1.0, f)
                 for n, f in (("a", 500), ("b", 600), ("c", 700))}
        items = [OrgItem(id=n, title=f"Histoire {n.upper()}", payload=n) for n in tones]
        items[0].folder = items[1].folder = "f1"
        state = OrgState(items=items, folders=[OrgFolder(id="f1", name="Chapitre un")])
        normalize(state)
        root = TreeNode(name="Pack", path=cls.src, is_folder=True)
        root.children.extend(build_children(
            state,
            lambda it: TreeNode(name=it.title, path=tones[it.payload], is_folder=False,
                                audio_file=tones[it.payload]),
            lambda f, _h: TreeNode(name=f.name, path="", is_folder=True),
            root=root))
        with fake_tts():
            assert PackBuilder(BuildOptions(title="Pack", normalize_audio=False)).build_from_tree(root)
        out = get_session_manager().session.output_dir
        cls.pack = load_story_pack(os.path.join(out, "story.json"))
        cls.assets = os.path.join(out, "assets")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.src, ignore_errors=True)
        reset_session_manager()

    def _node(self, name):
        return next(n for n in self.pack.stage_nodes if n.name == name)

    def test_home_from_story_goes_where_the_pack_says(self):
        story = self._node("Histoire A")
        state = init_simulator_state(self.pack, self.assets)
        state.current_node_uuid = story.uuid
        state.navigation_path = ["Pack", "Choisis une histoire", "Chapitre un", story.name]
        go_home(state, story)
        parent = get_node_by_uuid(self.pack, state.current_node_uuid)
        self.assertEqual(parent.name, "Choisis une histoire")
        selected = get_current_options(self.pack, parent)[state.current_option_index]
        self.assertEqual(selected.name, "Chapitre un")
        self.assertEqual(state.navigation_path, ["Pack", "Choisis une histoire"])

    def test_home_from_root_level_story_goes_to_the_main_menu(self):
        story = self._node("Histoire C")
        state = init_simulator_state(self.pack, self.assets)
        state.navigation_path = ["Pack", "Choisis une histoire", story.name]
        go_home(state, story)
        parent = get_node_by_uuid(self.pack, state.current_node_uuid)
        self.assertEqual(parent.type, "entrypoint")
        self.assertEqual(state.navigation_path, ["Pack"])

    def test_home_without_transition_goes_to_entrypoint(self):
        entry = next(n for n in self.pack.stage_nodes if n.type == "entrypoint")
        state = init_simulator_state(self.pack, self.assets)
        state.current_node_uuid = "inconnu"
        state.navigation_path = ["a", "b"]
        go_home(state, entry)
        self.assertEqual(state.current_node_uuid, entry.uuid)
        self.assertEqual(state.navigation_path, [entry.name])


if __name__ == "__main__":
    unittest.main()

"""Génération de bout en bout : réglages de l'atelier, sortie propre, conversion Lunii V2."""

import os
import re
import shutil
import tempfile
import unittest
import zipfile

from modules.lunii_converter import LuniiPackConverter, xxtea_decrypt
from modules.pack_builder import BuildOptions, PackBuilder, TreeNode
from modules.session_manager import get_session_manager, reset_session_manager
from modules.story_generator import load_story_pack
from ui.organizer import OrgFolder, OrgItem, OrgState, build_children, normalize
from tests.helpers import TTS_SECONDS, duration, fake_tts, make_png, make_tone

VOICE_SECONDS = 2.5


class PackBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = tempfile.mkdtemp(prefix="spgo_test_")
        s = cls.src
        cls.audio = {n: make_tone(os.path.join(s, f"{n}.mp3"), 1.5, f)
                     for n, f in (("a", 500), ("b", 600), ("c", 700))}
        cls.voice = make_tone(os.path.join(s, "voice.mp3"), VOICE_SECONDS, 250)
        cls.red = make_png(os.path.join(s, "red.png"), (220, 20, 20))
        cls.blue = make_png(os.path.join(s, "blue.png"), (20, 20, 220), (300, 500))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.src, ignore_errors=True)

    def setUp(self):
        reset_session_manager()

    def _state(self, meta=True):
        items = [OrgItem(id=n, title=f"Histoire {n.upper()}", payload=n) for n in ("a", "b", "c")]
        folder = OrgFolder(id="f1", name="Chapitre un")
        items[0].folder = items[1].folder = "f1"
        state = OrgState(items=items, folders=[folder])
        normalize(state)
        if meta:
            folder.meta["image_path"] = self.red
            items[1].meta["voice_path"] = self.voice
            state.root_meta["image_path"] = self.blue
            state.root_meta["voice_path"] = self.voice
        return state

    def _build(self, state, title="Pack test"):
        root = TreeNode(name=title, path=self.src, is_folder=True)
        make_story = lambda it: TreeNode(name=it.title, path=self.audio[it.payload],
                                         is_folder=False, audio_file=self.audio[it.payload])
        make_folder = lambda f, _h: TreeNode(name=f.name, path="", is_folder=True)
        root.children.extend(build_children(state, make_story, make_folder, root=root))
        with fake_tts():
            ok = PackBuilder(BuildOptions(title=title, normalize_audio=False)).build_from_tree(root)
        self.assertTrue(ok)
        out = get_session_manager().session.output_dir
        return load_story_pack(os.path.join(out, "story.json")), out

    def _asset(self, out, rel):
        return os.path.join(out, rel) if rel.startswith("assets") else os.path.join(out, "assets", rel)

    def test_workspace_choices_reach_the_pack(self):
        pack, out = self._build(self._state())
        nodes = {n.name: n for n in pack.stage_nodes}
        entry = next(n for n in pack.stage_nodes if n.type == "entrypoint")
        chapter = nodes["Chapitre un"]
        story_b = nodes["Histoire B"]
        story_c = nodes["Histoire C"]

        # voix choisies : durée de l'enregistrement ; voix générée : durée du TTS simulé
        self.assertAlmostEqual(duration(self._asset(out, entry.audio)), VOICE_SECONDS, delta=0.6)
        self.assertAlmostEqual(duration(self._asset(out, story_b.audio)), VOICE_SECONDS, delta=0.6)
        self.assertLess(duration(self._asset(out, story_c.audio)), VOICE_SECONDS - 1)
        self.assertLess(duration(self._asset(out, chapter.audio)), VOICE_SECONDS - 1)

        from PIL import Image
        def center(rel):
            with Image.open(self._asset(out, rel)) as im:
                self.assertEqual(im.size, (320, 240))
                return im.convert("RGB").getpixel((160, 120))
        self.assertEqual(center(chapter.image), (220, 20, 20))     # image du chapitre
        self.assertEqual(center(entry.image), (20, 20, 220))       # couverture (portrait, bandes noires)
        with Image.open(self._asset(out, entry.image)) as im:
            self.assertEqual(im.convert("RGB").getpixel((5, 120)), (0, 0, 0))

    def test_without_choices_everything_is_generated(self):
        pack, out = self._build(self._state(meta=False))
        for n in pack.stage_nodes:
            if n.audio:
                self.assertTrue(os.path.exists(self._asset(out, n.audio)), n.name)
            if n.image:
                self.assertTrue(os.path.exists(self._asset(out, n.image)), n.name)

    def test_clear_output_leaves_no_stale_assets_in_zip(self):
        self._build(self._state(), title="Premier")
        sm = get_session_manager()
        sm.clear_output()
        pack, out = self._build(self._state(meta=False), title="Second")
        used = set()
        for n in pack.stage_nodes:
            for rel in (n.image, n.audio, n.story_audio):
                if rel:
                    used.add(os.path.basename(rel))
        on_disk = set(os.listdir(os.path.join(out, "assets")))
        self.assertEqual(on_disk - used, set(), "assets du pack précédent restés dans la sortie")

    def test_v2_conversion_is_well_formed(self):
        pack, out = self._build(self._state())
        zip_path = get_session_manager().get_output_zip_path()
        lunii = LuniiPackConverter(zip_path=zip_path, version="V2").convert()
        self.assertTrue(lunii and os.path.exists(lunii))
        with zipfile.ZipFile(lunii) as z:
            names = [n.replace("\\", "/") for n in z.namelist()]
            refs = {m.group(1) for n in names if (m := re.search(r"\.content/([0-9A-F]{8})/", n))}
            self.assertEqual(len(refs), 1)
            ref = refs.pop()
            base = next(n for n in names if n.endswith(f"{ref}/ni")).rsplit("ni", 1)[0]
            for f in ("ni", "li", "ri", "si", "md"):
                self.assertIn(base + f, names)
            ni = z.read(base + "ni")
            self.assertEqual(ni[24], 1)            # marqueur d'usine des V2
            ri = xxtea_decrypt(z.read(base + "ri")[:512])
            entries = re.findall(rb"[0-9A-Z]{3}\\[0-9A-Z]{8}", ri)
            self.assertTrue(entries, "ri illisible après déchiffrement")
            rf = [n for n in names if n.startswith(base + "rf/") and not n.endswith("/")]
            sf = [n for n in names if n.startswith(base + "sf/") and not n.endswith("/")]
            self.assertEqual(len(rf), len(entries))
            si = xxtea_decrypt(z.read(base + "si")[:512])
            self.assertEqual(len(sf), len(re.findall(rb"[0-9A-Z]{3}\\[0-9A-Z]{8}", si)))


if __name__ == "__main__":
    unittest.main()

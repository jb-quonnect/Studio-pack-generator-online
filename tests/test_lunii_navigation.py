"""Navigation du pack converti au format Lunii, lue dans les fichiers ni/li.

On rejoue ce que fait le firmware : une transition (position, nombre, index)
désigne une entrée de la liste li ; un nœud en lecture automatique suit sa
transition OK en fin d'audio.
"""

import os
import shutil
import struct
import tempfile
import unittest
import zipfile
from unittest import mock

import modules.lunii_converter as lc
from modules.pack_builder import BuildOptions, PackBuilder, TreeNode
from modules.session_manager import get_session_manager, reset_session_manager
from ui.organizer import OrgFolder, OrgItem, OrgState, build_children, normalize
from tests.helpers import fake_tts, make_tone


def _first_block(data: bytes) -> bytes:
    n = min(512, len(data))
    return lc.xxtea_decrypt(data[:n])[:n] + data[n:]


def parse_ni(ni: bytes):
    count = struct.unpack_from("<i", ni, 12)[0]
    nodes = []
    for k in range(count):
        v = struct.unpack_from("<8i6h", ni, 512 + 44 * k)
        nodes.append(dict(image=v[0], audio=v[1], ok=v[2:5], home=v[5:8],
                          wheel=v[8], ok_on=v[9], home_on=v[10], pause=v[11], auto=v[12]))
    return ni[24], nodes


class LuniiNavigationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = tempfile.mkdtemp(prefix="spgo_nav_")
        cls.audio = {n: make_tone(os.path.join(cls.src, f"{n}.mp3"), 1.0, 400 + 50 * i)
                     for i, n in enumerate("abcd")}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.src, ignore_errors=True)

    def setUp(self):
        reset_session_manager()

    def _studio_zip(self):
        """Racine : histoire D, chapitre « Un » (A, B), chapitre vide, histoire C."""
        items = [OrgItem(id=n, title=f"Histoire {n.upper()}", payload=n) for n in "dabc"]
        items[1].folder = items[2].folder = "f1"
        state = OrgState(items=items, folders=[OrgFolder(id="f1", name="Un"),
                                               OrgFolder(id="f2", name="Vide")])
        normalize(state)
        root = TreeNode(name="Navigation", path=self.src, is_folder=True)
        make_story = lambda it: TreeNode(name=it.title, path=self.audio[it.payload],
                                         is_folder=False, audio_file=self.audio[it.payload])
        make_folder = lambda f, _h: TreeNode(name=f.name, path="", is_folder=True)
        root.children.extend(build_children(state, make_story, make_folder, root=root))
        with fake_tts():
            self.assertTrue(PackBuilder(BuildOptions(title="Navigation", normalize_audio=False)).build_from_tree(root))
        return get_session_manager().get_output_zip_path()

    def _convert(self, zip_path):
        captured = {}
        orig = lc.generate_ni

        def spy(sn, an, ia, aa, ln, v=1):
            captured["names"] = [n.get("name", "") for n in sn]
            return orig(sn, an, ia, aa, ln, v)

        out = os.path.join(tempfile.mkdtemp(prefix="spgo_nav_out_"), "lunii.zip")
        self.addCleanup(shutil.rmtree, os.path.dirname(out), True)
        with mock.patch.object(lc, "generate_ni", spy):
            conv = lc.LuniiPackConverter(zip_path, version="V2")
            res = conv.convert(out)
        return conv, res, captured.get("names", [])

    def _read(self, lunii_zip):
        with zipfile.ZipFile(lunii_zip) as z:
            base = next(n for n in z.namelist() if n.endswith("/ni"))[:-2]
            ni, li, ri = z.read(base + "ni"), _first_block(z.read(base + "li")), z.read(base + "ri")
            bt = z.read(base + "bt")
        lin = [struct.unpack_from("<I", li, 4 * k)[0] for k in range(len(li) // 4)]
        return ni, lin, ri, bt

    def test_navigation_graph(self):
        conv, res, names = self._convert(self._studio_zip())
        self.assertTrue(res, conv.last_error)
        ni, lin, ri, bt = self._read(res)
        factory, nodes = parse_ni(ni)
        self.assertEqual(factory, 1)
        self.assertNotIn("Vide", names, "un chapitre vide bloquerait la molette")

        def target(tr):
            pos, cnt, idx = tr
            self.assertGreaterEqual(pos, 0)
            self.assertTrue(0 <= idx < cnt, f"optionIndex {idx} hors de [0, {cnt})")
            return lin[pos + idx]

        for i, nd in enumerate(nodes):
            if nd["auto"]:
                # règle d'or : fin d'audio = transition OK, elle doit exister
                self.assertGreaterEqual(nd["ok"][0], 0, f"nœud {i} ({names[i]}) autoplay sans OK")
            for tr in (nd["ok"], nd["home"]):
                if tr[0] >= 0:
                    target(tr)

        # Démarrage : entrée → menu « Choisis… » (autoplay) → premier élément de la
        # racine, dans l'ordre affiché par l'explorateur : chapitres, puis histoires.
        menu = target(nodes[0]["ok"])
        first = target(nodes[menu]["ok"])
        self.assertEqual(names[first], "Un")
        # Le chapitre « Un » s'ouvre sur sa première histoire
        chapter = names.index("Un")
        self.assertEqual(names[target(nodes[chapter]["ok"])], "Histoire A")

        # Fin de lecture : retour sur le titre de l'histoire jouée, dans sa liste
        for title in ("Histoire A", "Histoire B", "Histoire C", "Histoire D"):
            title_node = names.index(title)
            playback = target(nodes[title_node]["ok"])
            self.assertTrue(nodes[playback]["auto"] and nodes[playback]["pause"], title)
            self.assertEqual(names[target(nodes[playback]["ok"])], title)
            self.assertEqual(names[target(nodes[playback]["home"])], title)

        # bt = XXTEA(min(64, taille) octets du ri), sans rembourrage
        self.assertEqual(len(bt), min(64, len(ri)))

    def test_missing_story_audio_fails_instead_of_silence(self):
        src = self._studio_zip()
        broken = os.path.join(tempfile.mkdtemp(prefix="spgo_nav_b_"), "broken.zip")
        self.addCleanup(shutil.rmtree, os.path.dirname(broken), True)
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(broken, "w") as zout:
            import json
            story = json.loads(zin.read("story.json"))
            victim = next(n["storyAudio"] for n in story["stageNodes"] if n.get("storyAudio"))
            for item in zin.infolist():
                if not item.filename.endswith(os.path.basename(victim)):
                    zout.writestr(item, zin.read(item.filename))
        conv, res, _ = self._convert(broken)
        self.assertFalse(res)
        self.assertTrue(conv.last_error)

    def test_blank_mp3_is_lunii_format(self):
        data = lc.blank_mp3()
        self.assertNotEqual(data[:3], b"ID3")
        i = data.index(b"\xff")
        h = data[i:i + 4]
        self.assertEqual((h[1] >> 3) & 3, 3)          # MPEG-1
        self.assertEqual((h[2] >> 2) & 3, 0)          # 44 100 Hz
        self.assertEqual(h[3] >> 6, 3)                # mono
        self.assertEqual(h[2] >> 4, 5)                # 64 kbps


if __name__ == "__main__":
    unittest.main()

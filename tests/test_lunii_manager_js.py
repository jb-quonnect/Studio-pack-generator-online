"""Gestionnaire Lunii côté navigateur (static/lunii_manager.js), exécuté par Node.

Données synthétiques uniquement : série fictive 12345678901234, aucun octet
d'un vrai appareil (dépôt public). Le test est ignoré si Node n'est pas installé.
"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile

from modules.lunii_converter import LuniiPackConverter, generate_bt_v2, xxtea_decrypt, xxtea_encrypt
from modules.pack_builder import BuildOptions, PackBuilder, TreeNode
from modules.session_manager import get_session_manager, reset_session_manager
from tests.helpers import ROOT, fake_tts, make_tone

NODE = shutil.which("node")
SERIAL = "12345678901234"
UUID = bytes.fromhex("0123456789abcdef0123456789abcdef")


def inv32(b: bytes) -> bytes:
    return b"".join(b[i:i + 4][::-1] for i in range(0, len(b), 4))


def make_md(version: int, tail: bytes) -> bytes:
    md = bytearray(128)
    md[0:2] = version.to_bytes(2, "little")
    md[0x1A:0x1A + 14] = SERIAL.encode()
    md[0x40:0x60] = tail
    return bytes(md)


@unittest.skipUnless(NODE, "Node.js absent")
class LuniiManagerJsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="spgo_js_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.tail = bytes(range(0x80, 0xA0))  # 32 octets arbitraires

    def run_js(self, spec: dict) -> dict:
        spec_path = os.path.join(self.tmp, "spec.json")
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f)
        res = subprocess.run(
            [NODE, os.path.join(ROOT, "tests", "lunii_manager_runner.mjs"),
             os.path.join(ROOT, "static", "lunii_manager.js"), spec_path],
            capture_output=True, text=True, encoding="utf-8", timeout=300)
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def write(self, name: str, data: bytes) -> str:
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_v3_keys_from_md(self):
        out = self.run_js({"md": {
            "v6": self.write("md6", make_md(6, self.tail)),
            "v7": self.write("md7", make_md(7, self.tail)),
            "v8": self.write("md8", make_md(8, self.tail)),
            "bad": self.write("mdx", bytes(128)),
        }})
        # v6 : vecteur publié dans docs/LUNII-FORMAT.md §3
        self.assertEqual(out["keys"]["v6"]["key"], "34333231383736353231303900003433")
        self.assertEqual(out["keys"]["v6"]["iv"], "00000000000000003433323138373635")
        self.assertEqual(out["keys"]["v6"]["bt"], self.tail.hex())
        # v7 : clé et IV dans le .md, bt dérivé de la série
        self.assertEqual(out["keys"]["v7"]["key"], inv32(self.tail[:16]).hex())
        self.assertEqual(out["keys"]["v7"]["iv"], inv32(self.tail[16:]).hex())
        self.assertEqual(bytes.fromhex(out["keys"]["v7"]["bt"]),
                         SERIAL.encode() + bytes(10) + SERIAL[:8].encode())
        self.assertIn("v8", out["errors"])
        self.assertIn("bad", out["errors"])

    def test_bt_v2_matches_python_without_padding(self):
        cases = [os.urandom(36), os.urandom(60), os.urandom(252)]
        out = self.run_js({"bt": [{"ri": ri.hex(), "uuid": UUID.hex()} for ri in cases]})
        for ri, bt in zip(cases, out["bt"]):
            self.assertEqual(bytes.fromhex(bt), generate_bt_v2(ri, UUID))
            self.assertEqual(len(bytes.fromhex(bt)), min(64, len(ri)))

    def test_xxtea_round_trip(self):
        block = os.urandom(512)
        self.assertEqual(xxtea_decrypt(xxtea_encrypt(block)), block)

    def test_v2_pack_converted_for_v3(self):
        reset_session_manager()
        src = os.path.join(self.tmp, "src")
        os.makedirs(src)
        root = TreeNode(name="JS", path=src, is_folder=True)
        for i, n in enumerate(("Une", "Deux")):
            a = make_tone(os.path.join(src, f"{i}.mp3"), 1.0, 400 + 100 * i)
            root.children.append(TreeNode(name=n, path=a, is_folder=False, audio_file=a))
        with fake_tts():
            self.assertTrue(PackBuilder(BuildOptions(title="JS", normalize_audio=False)).build_from_tree(root))
        lunii = LuniiPackConverter(get_session_manager().get_output_zip_path()).convert(
            os.path.join(self.tmp, "lunii.zip"))
        self.assertTrue(lunii)
        v2dir = os.path.join(self.tmp, "v2")
        with zipfile.ZipFile(lunii) as z:
            z.extractall(v2dir)
        ref = os.listdir(os.path.join(v2dir, ".content"))[0]
        pack = os.path.join(v2dir, ".content", ref)
        v3dir = os.path.join(self.tmp, "v3")

        md7 = self.write("md7", make_md(7, self.tail))
        key, iv = inv32(self.tail[:16]).hex(), inv32(self.tail[16:]).hex()
        out = self.run_js({"convert": {"src": pack, "md": md7, "dst": v3dir}})
        self.assertEqual(out["form"], "v2")
        self.assertNotIn("md", out["converted"])

        with open(os.path.join(v3dir, "ni"), "rb") as f:
            self.assertEqual(f.read()[24], 0, "marqueur d'usine : 0 obligatoire sur V3")
        ciphered = [r for r in out["converted"] if r in ("li", "ri", "si") or r[:3] in ("rf/", "sf/")]
        self.assertTrue(any(r.startswith("sf/") for r in ciphered))
        spec = {"decrypt": [{"file": os.path.join(v3dir, r), "key": key, "iv": iv,
                             "dst": os.path.join(self.tmp, f"dec_{i}")} for i, r in enumerate(ciphered)]}
        self.run_js(spec)
        for i, rel in enumerate(ciphered):
            with open(os.path.join(pack, rel), "rb") as f:
                v2 = f.read()
            n = min(512, len(v2))
            plain = xxtea_decrypt(v2[:n])[:n] + v2[n:]
            with open(os.path.join(v3dir, rel), "rb") as f:
                v3 = f.read()
            self.assertEqual(len(v3), len(v2) + (-len(v2) % 16 if len(v2) < 512 else 0), rel)
            with open(os.path.join(self.tmp, f"dec_{i}"), "rb") as f:
                dec = f.read()
            self.assertEqual(dec[:len(plain)], plain, rel)


if __name__ == "__main__":
    unittest.main()

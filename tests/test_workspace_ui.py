"""Panneau de l'atelier : titre, image, voix, miniatures (sans navigateur).

Le composant explorateur ne s'exécute pas dans AppTest (il renvoie None) : la
sélection est donc posée directement dans l'état de l'organiseur, comme le
ferait `_apply_payload`.
"""

import os
import unittest

from streamlit.testing.v1 import AppTest


def _app():
    import streamlit as st
    from ui.organizer import OrgFolder, OrgItem, init_state
    from ui.workspace import render_workspace
    init_state("t", [OrgItem(id="i1", title="Le loup", folder="f1"),
                     OrgItem(id="i2", title="La chèvre")],
               [OrgFolder(id="f1", name="Animaux")], signature="sig")
    render_workspace("t", pack_title="Mon pack")


def _state(at):
    return at.session_state["org_state_t"]


class WorkspacePanelTest(unittest.TestCase):
    def setUp(self):
        self.at = AppTest.from_function(_app, default_timeout=600)
        self.at.run()
        self.assertFalse(self.at.exception)

    def select(self, *ids):
        _state(self.at).selected = set(ids)
        self.at.run()
        self.assertFalse(self.at.exception, [e.value for e in self.at.exception])

    def test_no_selection_shows_pack_home(self):
        self.assertTrue(any("Accueil du pack" in m.value for m in self.at.markdown))

    def test_multi_selection_has_no_editor(self):
        self.select("i1", "i2")
        self.assertEqual(len(self.at.text_input), 0)
        self.assertTrue(any("2 éléments" in m.value for m in self.at.markdown))

    def test_title_edit_updates_item_and_resyncs_explorer(self):
        self.select("i1")
        rev = _state(self.at).sync_rev
        self.at.text_input(key="ws_t_i1_title").set_value("Le grand loup").run()
        st_ = _state(self.at)
        self.assertEqual(next(i for i in st_.items if i.id == "i1").title, "Le grand loup")
        self.assertEqual(st_.sync_rev, rev + 1)

    def test_rename_in_explorer_is_not_reverted_by_the_field(self):
        self.select("i1")
        item = next(i for i in _state(self.at).items if i.id == "i1")
        item.title = "Renommé dans l'explorateur"      # comme un retour du composant
        rev = _state(self.at).sync_rev
        self.at.run()
        self.assertEqual(item.title, "Renommé dans l'explorateur")
        self.assertEqual(self.at.text_input(key="ws_t_i1_title").value, "Renommé dans l'explorateur")
        self.assertEqual(_state(self.at).sync_rev, rev)

    def test_folder_title_edit(self):
        self.select("f1")
        self.at.text_input(key="ws_t_f1_title").set_value("Bêtes").run()
        self.assertEqual(_state(self.at).folders[0].name, "Bêtes")

    def test_image_editor_sets_image_and_thumbnail(self):
        self.select("f1")
        self.at.button(key="ws_t_f1_img_change").click().run()
        self.at.button(key="img_t_f1_apply_text").click().run()
        self.assertFalse(self.at.exception, [e.value for e in self.at.exception])
        meta = _state(self.at).folders[0].meta
        self.assertTrue(os.path.exists(meta["image_path"]))
        from ui.workspace import thumbnails
        self.assertTrue(thumbnails(_state(self.at), None)["f1"].startswith("data:image/jpeg;base64,"))
        # « Annuler » revient à l'image automatique
        self.at.button(key="ws_t_f1_img_reset").click().run()
        self.assertNotIn("image_path", _state(self.at).folders[0].meta)

    def test_root_image_goes_to_root_meta(self):
        self.at.button(key="ws_t___root___img_change").click().run()
        self.at.button(key="img_t___root___apply_text").click().run()
        self.assertTrue(os.path.exists(_state(self.at).root_meta["image_path"]))

    def test_own_voice_without_recording_keeps_generated_voice(self):
        self.select("i2")
        self.at.radio(key="ws_t_i2_voice").set_value("own").run()
        self.assertFalse(self.at.exception)
        self.assertNotIn("voice_path", next(i for i in _state(self.at).items if i.id == "i2").meta)
        self.assertTrue(any("voix générée est utilisée" in c.value for c in self.at.caption))

    def test_back_to_generated_voice_drops_recording(self):
        self.select("i2")
        item = next(i for i in _state(self.at).items if i.id == "i2")
        item.meta["voice_path"] = __file__        # un fichier existant suffit ici
        self.at.run()
        self.assertEqual(self.at.radio(key="ws_t_i2_voice").value, "own")
        self.at.radio(key="ws_t_i2_voice").set_value("tts").run()
        self.assertNotIn("voice_path", item.meta)


if __name__ == "__main__":
    unittest.main()

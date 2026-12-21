"""Dossier de travail : un par visiteur, sortie vidée, purge des sessions abandonnées."""

import os
import tempfile
import time
import unittest

from streamlit.testing.v1 import AppTest

from modules.session_manager import SessionManager, purge_stale_sessions


class SessionManagerTest(unittest.TestCase):
    def test_two_managers_have_separate_folders(self):
        a, b = SessionManager(), SessionManager()
        self.assertNotEqual(a.session.temp_dir, b.session.temp_dir)
        a.cleanup_session(); b.cleanup_session()

    def test_clear_output_removes_previous_pack(self):
        m = SessionManager()
        stale = os.path.join(m.session.assets_dir, "old.mp3")
        with open(stale, "wb") as f:
            f.write(b"x")
        with open(os.path.join(m.session.output_dir, "story.json"), "w") as f:
            f.write("{}")
        m.clear_output()
        self.assertTrue(os.path.isdir(m.session.assets_dir))
        self.assertEqual(os.listdir(m.session.assets_dir), [])
        self.assertEqual(os.listdir(m.session.output_dir), ["assets"])
        m.cleanup_session()

    def test_purge_only_removes_old_session_folders(self):
        old = tempfile.mkdtemp(prefix="spg_")
        fresh = tempfile.mkdtemp(prefix="spg_")
        other = tempfile.mkdtemp(prefix="other_")
        past = time.time() - 7 * 3600
        os.utime(old, (past, past))
        os.utime(other, (past, past))
        purge_stale_sessions()
        self.assertFalse(os.path.exists(old))
        self.assertTrue(os.path.exists(fresh))
        self.assertTrue(os.path.exists(other))
        os.rmdir(fresh); os.rmdir(other)

    def test_folder_recreated_if_purged(self):
        m = SessionManager()
        first = m.session.temp_dir
        import shutil
        shutil.rmtree(first)
        self.assertTrue(os.path.isdir(m.session.output_dir))
        m.cleanup_session()


def _app():
    import streamlit as st
    from modules.session_manager import get_session_manager
    st.session_state["dir"] = get_session_manager().session.temp_dir
    st.session_state["same"] = get_session_manager() is get_session_manager()


class PerVisitorTest(unittest.TestCase):
    def test_each_streamlit_session_gets_its_own_folder(self):
        a = AppTest.from_function(_app, default_timeout=120); a.run()
        b = AppTest.from_function(_app, default_timeout=120); b.run()
        self.assertFalse(a.exception or b.exception)
        self.assertTrue(a.session_state["same"])
        self.assertNotEqual(a.session_state["dir"], b.session_state["dir"])
        first = a.session_state["dir"]
        a.run()   # stable d'un rerun à l'autre
        self.assertEqual(first, a.session_state["dir"])


if __name__ == "__main__":
    unittest.main()

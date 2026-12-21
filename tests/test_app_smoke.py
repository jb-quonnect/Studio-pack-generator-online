"""L'application démarre et ses trois vues s'affichent sans exception."""

import unittest

from streamlit.testing.v1 import AppTest

from tests.helpers import ROOT


class AppSmokeTest(unittest.TestCase):
    def _run(self, view=None):
        at = AppTest.from_file(f"{ROOT}/app.py", default_timeout=600)
        if view:
            at.session_state["view"] = view
        at.run()
        self.assertFalse(at.exception, [e.value for e in at.exception])
        return at

    def test_home(self):
        self._run()

    def test_create_view(self):
        at = self._run("create")
        self.assertTrue(at.tabs or at.radio or at.button)

    def test_lunii_view(self):
        self._run("lunii")


if __name__ == "__main__":
    unittest.main()

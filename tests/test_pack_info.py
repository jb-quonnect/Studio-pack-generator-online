"""Titre/description du pack préremplis depuis la source, sans erreur de widget."""
import unittest
from streamlit.testing.v1 import AppTest


class PackInfoTest(unittest.TestCase):
    def test_source_change_realigns_fields_without_error(self):
        at = AppTest.from_file("app.py", default_timeout=60)
        at.run()
        at.button[0].click().run()   # « Commencer »
        self.assertFalse(at.exception, at.exception)
        # Le titre change de source dans un rerun où tous les onglets sont rendus.
        at.session_state["pack_title"] = "Podcast X"
        at.session_state["pack_description"] = "Desc X"
        at.session_state["pack_info_sig"] = "autre"
        at.run()
        self.assertFalse(at.exception, at.exception)
        titles = [t.value for t in at.text_input if t.label == "Titre du pack"]
        self.assertTrue(titles and all(v == "Podcast X" for v in titles), titles)

    def test_rss_feed_loaded_prefills_title_and_description(self):
        from modules.rss_handler import RssFeed, RssEpisode
        at = AppTest.from_file("app.py", default_timeout=60)
        at.run()
        at.button[0].click().run()
        feed = RssFeed(title="Mon Podcast", description="<p>Une <b>belle</b> histoire &amp; plus</p>",
                       link="http://x/feed",
                       episodes=[RssEpisode(title="Ep 1", url="http://x/1.mp3", guid="g1")])
        at.session_state["rss_feed"] = feed
        at.run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["pack_title"], "Mon Podcast")
        self.assertEqual(at.session_state["pack_description"], "Une belle histoire & plus")
        titles = [t.value for t in at.text_input if t.label == "Titre du pack"]
        self.assertTrue(titles and all(v == "Mon Podcast" for v in titles), titles)
        # Un nouveau rerun ne réécrase pas une modification de l'utilisateur
        for t in at.text_input:
            if t.label == "Titre du pack" and t.key == "rss_title_input":
                t.set_value("Mon titre")
        at.run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["pack_title"], "Mon titre")


if __name__ == "__main__":
    unittest.main()

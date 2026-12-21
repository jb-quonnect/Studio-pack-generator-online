"""Noms : titres nettoyés sans perte, fichiers d'épisodes RSS sans collision."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

from modules.rss_handler import RssEpisode, download_episode_audio, download_episode_image
from modules.utils import clean_name


class CleanNameTest(unittest.TestCase):
    def test_titles_are_kept_whole(self):
        for title in ("Dr. Seuss raconte", "3 petits cochons", "Questions/Réponses",
                      "Épisode 3", "2001 l'odyssée"):
            self.assertEqual(clean_name(title), title)

    def test_order_numbers_and_extensions_are_removed(self):
        self.assertEqual(clean_name("01 - Intro"), "Intro")
        self.assertEqual(clean_name("01-Intro"), "Intro")
        self.assertEqual(clean_name("12_Le loup"), "Le loup")
        self.assertEqual(clean_name("1. Début"), "Début")
        self.assertEqual(clean_name("01 Titre.mp3"), "Titre")
        self.assertEqual(clean_name("Le_loup_et_l_agneau.wav"), "Le loup et l agneau")


class RssFilenamesTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="spgo_rss_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    @staticmethod
    def _response(content=b"x"):
        r = mock.Mock()
        r.raise_for_status = lambda: None
        r.headers = {"content-length": str(len(content))}
        r.iter_content = lambda chunk_size=0: [content]
        r.content = content
        return r

    def test_same_title_gets_distinct_files_and_matching_images(self):
        eps = [RssEpisode(title="Bonus", url=f"http://x/{i}.mp3", image_url=f"http://x/{i}.jpg")
               for i in (1, 2)]
        with mock.patch("modules.rss_handler.requests.get", return_value=self._response()):
            for ep in eps:
                self.assertTrue(download_episode_audio(ep, self.dir))
                self.assertTrue(download_episode_image(ep, self.dir))
        self.assertNotEqual(eps[0].audio_path, eps[1].audio_path)
        for ep in eps:
            stem = os.path.splitext(os.path.basename(ep.audio_path))[0]
            self.assertEqual(os.path.basename(ep.image_path), f"{stem}.item.jpg")
        self.assertEqual(len(os.listdir(self.dir)), 4)


if __name__ == "__main__":
    unittest.main()

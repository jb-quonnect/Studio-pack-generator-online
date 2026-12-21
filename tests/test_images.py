"""Images de titre et images importées."""

import io
import unittest

from PIL import Image

from modules.image_processor import fit_image, gray_levels, load_font, render_text_image, to_lunii_preview


def text_bbox(img, bg=(0, 0, 0)):
    mask = Image.eval(img.convert("RGB"), lambda v: v).convert("RGB")
    diff = Image.new("RGB", img.size, bg)
    from PIL import ImageChops
    return ImageChops.difference(mask, diff).getbbox()


class TitleImageTest(unittest.TestCase):
    def test_font_is_never_the_10px_default(self):
        self.assertEqual(load_font(40).size, 40)

    def test_long_title_stays_inside_margins(self):
        img = render_text_image("Choses à savoir - Histoire : les grandes découvertes de "
                                "l'Antiquité à nos jours, épisodes 1 à 25 " * 3)
        left, top, right, bottom = text_bbox(img)
        self.assertGreaterEqual(left, 10); self.assertGreaterEqual(top, 10)
        self.assertLessEqual(right, 310); self.assertLessEqual(bottom, 230)

    def test_overlong_word_is_split(self):
        left, _, right, _ = text_bbox(render_text_image("A" * 80, max_font_size=40))
        self.assertGreaterEqual(left, 10); self.assertLessEqual(right, 310)

    def test_short_title_is_big(self):
        _, top, _, bottom = text_bbox(render_text_image("Loup"))
        self.assertGreater(bottom - top, 25)

    def test_empty_title(self):
        self.assertIsNone(text_bbox(render_text_image("   ")))

    def test_gray_levels(self):
        self.assertEqual(gray_levels("#000000"), 0)
        self.assertEqual(gray_levels("#FFFFFF"), 15)
        self.assertLess(abs(gray_levels("#DC2626") - gray_levels("#16A34A")), 6)

    def test_lunii_preview_has_16_levels(self):
        grad = Image.linear_gradient("L").resize((320, 240)).convert("RGB")
        colors = to_lunii_preview(grad).getcolors(1000)
        self.assertLessEqual(len(colors), 16)


class ImportedImageTest(unittest.TestCase):
    def test_fit_and_fill(self):
        wide = Image.new("RGB", (800, 200), (255, 255, 255))
        fit = fit_image(wide, "fit")
        self.assertEqual(fit.size, (320, 240))
        self.assertEqual(fit.getpixel((160, 5)), (0, 0, 0))        # bandes noires
        fill = fit_image(wide, "fill")
        self.assertEqual(fill.getpixel((160, 5)), (255, 255, 255))  # recadrée, pas de bande

    def test_exif_orientation_applied(self):
        img = Image.new("RGB", (400, 200), (255, 255, 255))
        exif = Image.Exif(); exif[0x0112] = 6       # rotation de 90°
        buf = io.BytesIO(); img.save(buf, "JPEG", exif=exif); buf.seek(0)
        out = fit_image(Image.open(buf), "fit")
        # Une fois tournée, l'image est en portrait : bandes noires à gauche et à droite
        self.assertEqual(out.getpixel((5, 120)), (0, 0, 0))
        self.assertGreater(sum(out.getpixel((160, 120))), 600)

    def test_transparency_becomes_black(self):
        img = Image.new("RGBA", (320, 240), (255, 0, 0, 0))
        self.assertEqual(fit_image(img, "fit").getpixel((160, 120)), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()

"""What becomes of a picture someone uploads for a label."""
from io import BytesIO

from django.test import SimpleTestCase
from PIL import Image

from app.domain.label_pictures import PictureRejected
from app.infrastructure.label_picture_file import LabelPictureFile


def file_of(image, kind="PNG", **options):
    out = BytesIO()
    image.save(out, kind, **options)
    return out.getvalue()


class LabelPictureFileTests(SimpleTestCase):
    def copy(self, data):
        return Image.open(BytesIO(LabelPictureFile.small_copy(data)))

    def assertColor(self, picture, at, color):
        for got, wanted in zip(picture.convert("RGB").getpixel(at), color):
            self.assertAlmostEqual(got, wanted, delta=12)

    def test_every_copy_has_the_same_size_and_format(self):
        for kind in ("PNG", "JPEG", "WEBP"):
            for size in ((1200, 800), (50, 50), (900, 60), (40, 700)):
                with self.subTest(kind=kind, size=size):
                    copy = self.copy(file_of(Image.new("RGB", size, "teal"), kind))
                    self.assertEqual((copy.size, copy.format, copy.mode), (LabelPictureFile.SIZE, "WEBP", "RGB"))

    def test_a_see_through_logo_stands_on_a_backdrop_it_can_be_seen_on(self):
        for ink, backdrop in (("black", LabelPictureFile.LIGHT), ("white", LabelPictureFile.DARK)):
            with self.subTest(ink=ink):
                logo = Image.new("RGBA", (200, 200))
                logo.paste(ink, (60, 60, 140, 140))
                copy = self.copy(file_of(logo))
                self.assertColor(copy, (3, 3), backdrop)
                self.assertColor(copy, (192, 128), (0, 0, 0) if ink == "black" else (255, 255, 255))

    def test_a_square_logo_is_kept_whole_on_its_own_color(self):
        logo = Image.new("RGB", (300, 300), (200, 30, 30))
        logo.paste("white", (100, 0, 200, 300))
        copy = self.copy(file_of(logo))
        self.assertColor(copy, (3, 128), (200, 30, 30))
        self.assertColor(copy, (192, 18), (255, 255, 255))

    def test_nothing_else_in_the_file_is_kept(self):
        exif = Image.Exif()
        exif[0x010E] = "taken at home"
        data = file_of(Image.new("RGB", (600, 400), "teal"), "JPEG", exif=exif)
        self.assertIn(b"taken at home", data)
        self.assertNotIn(b"taken at home", LabelPictureFile.small_copy(data))

    def test_what_is_not_a_picture_we_take_is_refused(self):
        png = file_of(Image.new("RGB", (60, 40)))
        for name, data in {
            "nothing": b"", "text": b"hello", "svg": b"<svg xmlns='http://www.w3.org/2000/svg'><script/></svg>",
            "gif": file_of(Image.new("RGB", (60, 40)), "GIF"), "cut short": png[:40],
            "see-through": file_of(Image.new("RGBA", (60, 40))),
            "too many pixels": file_of(Image.new("1", (5000, 5000))),
        }.items():
            with self.subTest(name=name), self.assertRaises(PictureRejected):
                LabelPictureFile.small_copy(data)

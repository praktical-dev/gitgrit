"""An uploaded picture made into the small one labels show."""
from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageOps, ImageStat

from app.domain.label_pictures import FORMATS, PictureRejected, check_dimensions


class LabelPictureFile:
    """Every copy has one size and no transparency, so a label can show it as
    it shows the library's. A picture of about that shape fills it. A logo is
    kept whole, on a backdrop it can be seen on."""

    SIZE = (384, 256)
    # Labels trim a little off the sides.
    LOGO_BOX = (308, 224)
    LIGHT, DARK = (244, 246, 250), (17, 21, 33)
    CONTENT_TYPE = "image/webp"

    @classmethod
    def small_copy(cls, data: bytes) -> bytes:
        """``data`` as WebP; ``PictureRejected`` when it is no picture we take."""
        picture = cls._opened(data)
        transparent = picture.getchannel("A").getextrema()[0] < 255
        if not transparent and 1.2 <= picture.width / picture.height <= 2:
            small = ImageOps.fit(picture, cls.SIZE).convert("RGB")
        else:
            small = cls._on_backdrop(picture, transparent)
        out = BytesIO()
        small.save(out, "WEBP", quality=85)
        return out.getvalue()

    @staticmethod
    def _opened(data: bytes) -> Image.Image:
        try:
            with Image.open(BytesIO(data), formats=FORMATS) as opened:
                check_dimensions(*opened.size)
                # A phone's photo says which way is up beside the picture.
                return ImageOps.exif_transpose(opened).convert("RGBA")
        except PictureRejected:
            raise
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            raise PictureRejected("That isn't a PNG, JPG or WebP picture we can read.") from None

    @classmethod
    def _on_backdrop(cls, picture: Image.Image, transparent: bool) -> Image.Image:
        if transparent:
            box = picture.getchannel("A").getbbox()
            if box is None:
                raise PictureRejected("That picture is empty.")
            picture = picture.crop(box)
            brightness = ImageStat.Stat(picture.convert("L"), mask=picture.getchannel("A")).mean[0]
            backdrop = cls.LIGHT if brightness < 128 else cls.DARK
        else:
            backdrop = picture.getpixel((0, 0))[:3]
        picture = ImageOps.contain(picture, cls.LOGO_BOX)
        canvas = Image.new("RGB", cls.SIZE, backdrop)
        canvas.paste(picture, ((cls.SIZE[0] - picture.width) // 2, (cls.SIZE[1] - picture.height) // 2), picture)
        return canvas

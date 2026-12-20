"""Short-lived local extraction worker. Input and output stay in memory."""
import io
import sys
from pathlib import Path
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 16000000


def recognize(image):
    import tesserocr
    if image.width * image.height > 16000000:
        raise ValueError()
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2300, 3000))
    return tesserocr.image_to_text(image, lang="nep+eng", path=str(Path(__file__).resolve().parents[1] / "tessdata"))


def extract(data):
    if not data.startswith(b"%PDF-"):
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as image:
            return recognize(image)
    import pypdfium2 as pdf
    doc = pdf.PdfDocument(data)
    if len(doc) > 6:
        raise ValueError()
    pages = []
    for page in doc:
        layer = page.get_textpage()
        value = layer.get_text_bounded().strip()
        if len(value) < 16 or "\ufffd" in value:
            size = max(page.get_size())
            bitmap = page.render(scale=min(3, 2300 / size))
            value = recognize(bitmap.to_pil())
        pages.append(value)
    return "\n\n".join(pages)


if __name__ == "__main__":
    sys.stdout.buffer.write(extract(sys.stdin.buffer.read()).encode("utf8")[:100000])

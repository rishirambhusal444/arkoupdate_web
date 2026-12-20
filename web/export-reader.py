"""Produce a single-file offline reader and a POSIX-friendly static hosting zip."""
from base64 import b64encode
from json import dumps, loads
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
dist = root / "dist"
out = root.parent / "outputs"
out.mkdir(exist_ok=True)


def text(name):
    return (dist / name).read_text(encoding="utf-8")


def asset(name, mime):
    return f"data:{mime};base64," + b64encode((dist / name).read_bytes()).decode("ascii")


with ZipFile(out / "Arko-Web-Portal.zip", "w", compression=ZIP_DEFLATED) as archive:
    for path in sorted(dist.rglob("*")):
        if path.is_file():
            archive.write(path, path.relative_to(dist).as_posix())

page = text("index.html")
for tag in page.splitlines():
    if 'rel="preload"' in tag:
        page = page.replace(tag, "")
css = text("reader.css")
for font in (dist / "fonts").glob("*.ttf"):
    path = font.relative_to(dist).as_posix()
    css = css.replace("url(" + path + ")", "url(" + asset(path, "font/ttf") + ")")
for licence in (dist / "fonts").glob("*LICENSE.txt"):
    css += "\n/*\n" + licence.read_text(encoding="utf-8") + "\n*/"
data = {name: loads(text(name)) for name in ["stories.json", "media/credits.json", "reader-feed.json", "notices.json","office-links.json","areas.json", "reader-config.json"]}
pictures = {s["id"]: asset("media/" + s["id"] + ".jpg", "image/jpeg") for s in data["stories.json"]}
page = page.replace('<script defer src="editor-fields.js"></script>', '')
page = page.replace('<script defer src="verification.js"></script>', '')
page = page.replace('<script defer src="news-dates.js"></script>', '')
page = page.replace('<script defer src="poster-render.js"></script>', '')
script = text("poster-render.js") + "\n" + text("news-dates.js") + "\n" + text("verification.js") + "\n" + text("editor-fields.js") + "\n" + text("reader.js")
before = script.index("  const json=async file=>")
after = script.index("  let officePromise;", before)
script = script[:before] + "  const json=async file=>edition[file];\n" + script[after:]
script = script.replace("'media/'+s.id+'.jpg'", "pictures[s.id]")
script = script.replace("const link=new URL(href(s),location.href).href", "const link=s.references[0]?.url || ''")
script = "const edition=" + dumps(data) + ", pictures=" + dumps(pictures) + ";\n" + script
script = script.replace("</script", r"<\/script")
page = page.replace('href="mark.svg"', 'href="' + asset('mark.svg', 'image/svg+xml') + '"')
page = page.replace('<link rel="stylesheet" href="reader.css">', "<style>" + css + "</style>")
page = page.replace('<script defer src="reader.js"></script>', "")
page = page.replace("</body>", "<script>" + script + "</script></body>")
page = page.replace('src="mark.svg"', 'src="' + asset('mark.svg', 'image/svg+xml') + '"')
(out / "Arko-Offline.html").write_text(page, encoding="utf-8")

from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import shutil
base=Path(__file__).resolve().parent
root=base.parent
dist=root/'web/dist'
public=base/'php/public'
for f in dist.rglob('*'):
    if f.is_file() and f.name not in ('notices.json','notice-sources.json'):
        target=public/f.relative_to(dist)
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,target)
p=public/'reader.js'
s=p.read_text('utf8').replace("await json('notices.json')","await json('notices.php')")
s=s.replace('href="#notice/${encodeURIComponent(n.id)}"', 'href="${url(n.url)}" target="_blank" rel="noopener noreferrer"')
s=s.replace("""'href="#notice/'+encodeURIComponent(s.id)+'"'""","""'href="'+url(s.url)+'" target="_blank" rel="noopener noreferrer"'""")
assert '#notice/' not in s
p.write_text(s,'utf8')
with ZipFile(root/'outputs/Arko-Notice-Collector.zip','w',ZIP_DEFLATED) as z:
    for f in [*base.glob('*.py'),*base.glob('*.md'),*base.glob('*.txt'),*base.glob('*.ps1'),base/'php/sources.json',base/'directory/municipalities.json',base/'directory/build_links.py',base/'directory/government-offices.json',*public.rglob('*')]:
        if f.is_file() and f.suffix not in ('.sqlite','.db','.env'):
            z.write(f,f.relative_to(base))


snapshot=base/'state/notices.json'
if snapshot.exists():
    with ZipFile(root/'outputs/Arko-PHP-JSON.zip','w',ZIP_DEFLATED) as z:
        z.write(snapshot,'notices.json')
        z.write(base/'php/sources.json','sources.json')
        for f in public.rglob('*'):
            if f.is_file() and f.suffix in ('.html','.css','.js','.json','.svg','.ttf','.jpg','.txt','.php'):
                z.write(f,f.relative_to(base/'php'))

"""Create a public directory, independent of the collector allowlist."""
import json
from pathlib import Path
from urllib.parse import urlsplit
base=Path(__file__).resolve().parent
sites=[]
for line in """Election Commission|निर्वाचन आयोग|election.gov.np/
National Examinations Board (NEB)|राष्ट्रिय परीक्षा बोर्ड|neb.gov.np/
Department of Passports|राहदानी विभाग|nepalpassport.gov.np/
Foreign Affairs|परराष्ट्र मन्त्रालय|mofa.gov.np/category/information/
Education and Sports|शिक्षा तथा खेलकुद मन्त्रालय|www.moest.gov.np/category/1710
Home Affairs|गृह मन्त्रालय|moha.gov.np/page/notice
Public Service Commission (PSC)|लोक सेवा आयोग|psc.gov.np/
Nepal Police|नेपाल प्रहरी|www.nepalpolice.gov.np/ne/notices/
National ID and Civil Registration|राष्ट्रिय परिचयपत्र तथा पञ्जीकरण विभाग|donidcr.gov.np/category/notices
Immigration|अध्यागमन विभाग|immigration.gov.np/news-notices
Transport Management (DOTM)|यातायात व्यवस्था विभाग|dotm.gov.np/category/publication/""".splitlines():
    name,ne,url=line.split('|')
    sites.append([name,ne,'Central','','','https://'+url,0 if url.count("/") == 1 else 1])
sites.extend([
 ['Education Development Division','शिक्षा विकास महाशाखा','Province','Gandaki','','https://edd.gandaki.gov.np/category/notifications',1],
 ['Internal Affairs and Law','आन्तरिक मामिला तथा कानून मन्त्रालय','Province','Bagmati','','https://moial.bagamati.gov.np/',0],
 ['District Administration Office','जिल्ला प्रशासन कार्यालय अर्घाखाँची','District','Lumbini','Arghakhanchi','https://daoarghakhanchi.moha.gov.np/page/notice',1]])
for row in json.loads((base/'municipalities.json').read_text('utf8')):
    host=urlsplit(row['url']).hostname
    path={'kathmandu.gov.np':'np/contents/notices','pokharamun.gov.np':'category/news-notice/'}.get(host,'')
    sites.append([row['office'],row['district_ne'],'Local',row['province'],row['district'],row['url']+path,
                  1 if path else 0 if row['status']=='Source checked' else -1])
assert sum(s[2]=='Local' for s in sites)==753
def key(row):
    return urlsplit(row[5]).hostname.removeprefix("www.")
seen={key(s) for s in sites}
for row in json.loads((base/'government-offices.json').read_text('utf8')):
    if key(row) not in seen:
        sites.append(row)
        seen.add(key(row))
assert all(key(s).endswith('.gov.np') for s in sites)
assert len({s[4] for s in sites if key(s).startswith("dao") and ".moha." in key(s)})==77
(base.parents[1]/'web/dist/office-links.json').write_text(json.dumps(sites,ensure_ascii=False,separators=(',',':')),'utf8')

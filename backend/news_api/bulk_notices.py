"""Validate collector exports before queuing or publishing eligible official notices."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

def cutoff():
    return (datetime.now(timezone(timedelta(hours=5, minutes=45))).date()-timedelta(days=6)).isoformat()


def can_publish(user, level):
    return user.verified and (user.role == "senior_editor" or
                              (user.role == "editor" and level != "Federal"))

def mount_bulk(app, db, identity, Bulletin):
    def importer(user=Depends(identity)):
        if not user.verified or user.role not in ('editor','senior_editor'):
            raise HTTPException(403,'Notice import permission required')
        return user

    @app.post('/newsroom/import-notices/{mode}')
    async def upload(mode: Literal['preview','submit','publish'], request: Request, user=Depends(importer), s=Depends(db)):
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>8_000_000:
                raise HTTPException(413,'Maximum upload size is 8 MB')
            raw.extend(chunk)
        try:
            rows=json.loads(raw.decode('utf-8-sig'))
        except (ValueError,RecursionError):
            raise HTTPException(422,'Choose a valid JSON export')
        if not isinstance(rows,list) or not 1<=len(rows)<=5000:
            raise HTTPException(422,'Choose an export with 1 to 5,000 notices')
        config=Path(__file__).resolve().parents[2]/'collector/php/sources.json'
        if not config.is_file():
            raise HTTPException(503,'Collector source directory unavailable')
        sites=json.loads(config.read_text('utf8'))
        today=datetime.now(timezone(timedelta(hours=5, minutes=45))).date()
        pending={}
        expired=0
        for index,row in enumerate(rows,1):
            try:
                key,title,url,day,topic=(row[k] for k in ('source','title','url','date','topic'))
                site=sites[key]
                published=datetime.strptime(day,'%Y-%m-%d').date()
                if (day!=published.isoformat() or published>today or not isinstance(title,str)
                    or not title.strip() or len(title.encode())>2000 or len(url)>1200
                    or not url.startswith('/'.join(site['url'].split('/')[:3])+site['prefix'])
                    or not re.fullmatch(r'https://[a-z0-9.-]+/[a-zA-Z0-9/_.%-]+',url)
                    or '..' in url or re.search(r'%(?![89a-fA-F][0-9a-fA-F])',url)
                    or topic not in (site['topic'],'Jobs','Services','Emergency','Education','Sports','Welfare','Budget','Elections','Procurement')):
                    raise ValueError
            except (KeyError,TypeError,ValueError):
                raise HTTPException(422,f'Invalid notice or unsupported source at row {index}')
            if (today-published).days>6:
                expired+=1
                continue
            data=dict(site,source=key,title=title,ne=title,date=day,dateLabel=day,url=url,
                      topic=topic,body='',bodyNe='',deadline='',official=True,collector=True)
            data.pop('prefix',None)
            pending.setdefault(url.rstrip('/'),data)
        keys=list(pending)
        for start in range(0,len(keys),500):
            query=select(Bulletin.source_key).where(Bulletin.source_key.in_(keys[start:start+500]))
            for key in s.scalars(query):
                pending.pop(key,None)
        counts=dict(count=len(pending),expired=expired,duplicates=len(rows)-expired-len(pending))
        eligible = sum(can_publish(user, data["level"]) for data in pending.values())
        if mode=='preview':
            return dict(counts,items=list(pending.values()), eligible=eligible)
        counts["published"] = eligible if mode == "publish" else 0
        counts["pending"] = len(pending) - counts["published"]
        for key, data in pending.items():
            direct = mode == "publish" and can_publish(user, data["level"])
            s.add(Bulletin(author=user.id, data=data, source_key=key,
                           status="published" if direct else "pending",
                           reviewer=user.id if direct else None))
        try:
            s.commit()
        except IntegrityError:
            s.rollback()
            raise HTTPException(409,'Another upload changed the queue. Preview again.')
        return counts

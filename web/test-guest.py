from pathlib import Path
import os
import shutil
import subprocess
import tempfile

# Run after export-reader.py. All local data belongs to a disposable browser profile.
root = Path(__file__).resolve().parents[1]
browser = (os.getenv('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
           or r'C:\Program Files\Google\Chrome\Application\chrome.exe')
s=(root / 'outputs/Arko-Offline.html').read_text('utf8')
s=s.replace('</body>',"""<script>addEventListener('load',async()=>{try{
for(let i=0;i<100&&!loaded;i++)await new Promise(r=>setTimeout(r,20));
function check(ok,m){if(!ok)throw Error(m)}
const settings=()=>{profile();$('[data-do=settings]').click()};
const apply=()=>$('[data-do=choose]').click();
const visit=r=>{history.replaceState({},'','#'+r);draw()};
check(loaded,'startup');
check(!$('.newsTools')&&!$('.localPage .switch'),'clean feed');
check(headerDates(new Date('2026-12-18T18:15:00Z')).includes('शनिबार, ४ पुस २०८३'),'Nepal midnight');
check(!!$('.bothDates').offsetWidth===(innerWidth>910),'responsive dates');
const toggle=$('.tabs button:last-child');
check(toggle.dataset.do==='theme'&&toggle.getBoundingClientRect().right<=innerWidth,'rightmost toggle');
toggle.click();check(dark&&!panel.open&&read('dark',false),'theme on');
$('.tabs .mode').click();check(!dark&&!panel.open,'theme off');
check(!$('#head [data-do=saved],#head [data-do=place],#mobile [data-do=search]'),'clean navigation');
const openProfile=()=>Array.from(document.querySelectorAll('[data-do=profile]')).find(el=>el.offsetWidth).click();
openProfile();check(!$('#panel [data-do=theme],#panel [data-do=refresh],#panel [data-do=place],#panel .palette'),'profile');$('#panel [data-do=settings]').click();
check(panel.open&&$('[data-choice=district]').value===district,'area from profile');panel.close();
const sports=news.find(s=>s.category==='Sports');
requestRole();
check([...$('#applyAccess select').options].map(o=>o.value).join(',')==='contributor,reporter,editor,senior_editor','application roles');
panel.close();
if(!sessionStorage.stage){
check(romanMatch('भ','bha')&&romanMatch('र','r')&&romanMatch('भर्ना','bharna')&&romanMatch('भर्ना','bhar')&&romanMatch('नगरपालिका','nagarpalika')&&romanMatch('पुस्तक','pustak'),'phonetic keys');
check(related('भर्ना खुल्यो','bharna')&&related('school admission','भर्ना')&&related('भर्ना','admission')&&related('पालिका','palika'),'Roman Nepali search');
const sampleStory={...sports,ne:null,id:'sample',title:'भर्ना खुल्यो',district,scope:'international'};
news.push(sampleStory);
const mockNotice={...notices[0],community:true,level:'District',district,attachment:true,id:'demo-attachment',title:'भर्ना खुल्यो',ne:'भर्ना खुल्यो',url:''};
notices.push(mockNotice);
search('bharna');check($('#results a[href="#story/sample"]')&&noticeItems('bharna').includes(mockNotice),'shared search');
check($('#results').textContent.includes('bharna → भर्ना'),'phonetic suggestion');
check(noticeRow(mockNotice).includes('demo-attachment')&&noticeDetail('demo-attachment').includes('/notice-files/demo-attachment'),'community file');
check(!localItems().includes(sampleStory),'scope');
panel.close();notices.pop();news.pop();
const sampleHTML=storyBody({images:[{url:'https://example.org/a.jpg',after:1,alt:'first photo'},{url:'https://example.org/b.jpg',after:2,alt:'second photo'}]},'first line\\n\\nnext line');
check(sampleHTML.indexOf('first photo')>0&&sampleHTML.indexOf('first photo')<sampleHTML.indexOf('next line')&&sampleHTML.indexOf('second photo')>sampleHTML.indexOf('next line'),'photo order');

localStorage.clear();
learn(sports,5);check(!learning()&&!read('scores',null),'consent');
settings();check(!$('#learning').checked,'default');
$('#panel [data-do=accent][data-id=teal]').click();
check($('#panel [data-id=teal]').getAttribute('aria-pressed')==='true','choose theme');
check(panel.scrollWidth<=panel.clientWidth+1,'dialog width');
$('[name=topic][value=sports]').click();$('#learning').click();$('[data-choice=language]').value='ne';apply();
check(document.documentElement.dataset.accent==='teal','saved theme');check(ne&&learning()&&selectedTopics().includes('sports')&&sort==='personal','save');
check(ordered()[0].category==='Sports','sort');
const home=$('#homeQuery');
check(home.offsetWidth>90&&home.form.querySelector('button').offsetWidth>=36,'header search');
check(document.documentElement.scrollWidth<=innerWidth,'horizontal overflow');
if(narrow.matches){
 const feed=$('#main'),cards=feed.querySelectorAll('.snapStory');
 check(cards.length>1&&feed.clientHeight>100&&feed.scrollHeight>feed.clientHeight,'mobile feed');
 const fixed=['.pinnedHeader','.navline','#ticker','#mobile'].map(sel=>$(sel).getBoundingClientRect().top);
 feed.scrollTop=feed.clientHeight;
 check(Math.abs(cards[1].getBoundingClientRect().top-feed.getBoundingClientRect().top)<2,'second swipe card');
 check(['.pinnedHeader','.navline','#ticker','#mobile'].every((sel,i)=>$(sel).getBoundingClientRect().top===fixed[i]),'fixed navigation');
 feed.scrollTop=0;
}else{
window.scrollTo(0,400);
check(scrollY>100&&Math.abs($('.pinnedHeader').getBoundingClientRect().top)<1&&$('.navline').getBoundingClientRect().top<0,'sticky header');
window.scrollTo(0,0);
}
home.value='क्रिकेट';home.form.querySelector('button').click();
check(panel.open&&$('#query').value===home.value&&$('#results a'),'submit from header');
check(topicScores().sports===3,'count submit once');
$('#query').form.requestSubmit();check(topicScores().sports===3,'duplicate submit');panel.close();
store('scores',{});
visit('local');check(!$('#main [data-do=place]'),'local header');check(localItems().every(s=>s.district===district),'area');
search();$('#query').value='क्रिकेट';results();check($('#results a'),'Nepali search');panel.close();
visit('notices');
await loadOfficeLinks();
check(!$('#noticeMatches .officeLink')&&!$('#noticeMatches .notice'),'published only');
check(officeLinks.filter(x=>x[2]==='Local').length===753,'all local levels');
check(relatedOffices('phungling').includes('phunglingmun.gov.np'),'directory fallback');
check(relatedOffices('vote').includes('election.gov.np'),'election');
notices.push({...mockNotice,title:'Education notice',ne:'शिक्षा',topic:'Education',district:district});
const q=$('#noticeSearch');q.value='education';q.dispatchEvent(new Event('input',{bubbles:true}));
check(!topicScores().education,'typing');
q.form.requestSubmit();
check(topicScores().education===3,'search');
const n=$('#noticeMatches .notice');check(n,'notice');n.addEventListener('click',e=>e.preventDefault());n.click();
check(topicScores().education===4,'open '+JSON.stringify(topicScores()));
visit('story/'+sports.id);
await new Promise(r=>setTimeout(r,5300));check(topicScores().sports===2,'read '+JSON.stringify(topicScores()));
let requested=[];
downloadPoster=story=>requested.push(story.id);
$('[data-do=like]').click();$('[data-do=save]').click();
check(saved.includes(sports.id)&&requested.join()===sports.id&&!panel.open,'one click save and download');
let payload;
Object.defineProperty(navigator,'share',{configurable:true,value:async data=>{payload=data}});
$('[data-do=share]').click();
check(payload?.url&&!payload.files&&!payload.text&&!panel.open,'link share');
$('[data-do=save]').click();
check(saved.filter(id=>id===sports.id).length===1&&requested.length===2,'retry without duplicate');
check(topicScores().sports===11,'likes saves '+JSON.stringify(topicScores()));
sessionStorage.stage='reload';location.reload();return
}
check(document.documentElement.dataset.accent==='teal','saved theme');check(ne&&learning()&&topicScores().sports===11&&sort==='personal','reload');
settings();$('#learning').click();apply();learn(sports,5);
check(!learning()&&topicScores().sports===11,'pause');
settings();$('[data-do=resetLearning]').click();
check(topicScores().sports===0&&selectedTopics().includes('sports')&&saved.includes(sports.id)&&likes.includes(sports.id),'clear');
check(!localStorage.getItem('arko.seen'),'history');
panel.close();openProfile();
const mobile=$('#mobile').offsetWidth>0;
const profileSaved=$('#panel a[href="#saved"]');
check(Boolean(profileSaved.offsetWidth)!==mobile,'one visible saved link');
if(mobile)panel.close();
const savedLink=mobile?$('#mobile a[href="#saved"]'):profileSaved;
check(savedLink.offsetWidth>0&&(mobile||savedLink.textContent.includes('(1)')),'saved link');savedLink.click();
await new Promise(r=>setTimeout(r,100));
check(!panel.open&&route()==='saved'&&$('#main [data-do=save]'),'saved navigation');
$('#main [data-do=save]').click();
check(!saved.includes(sports.id)&&!downloading.size,'remove from saved');
document.body.innerText='GUEST_PASS';
}catch(e){document.body.innerText='FAILED '+e+' '+e.stack}})</script></body>""")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    page = Path(folder) / 'guesttest.html'
    page.write_text(s, 'utf8')
    for width in [390, 1366]:
        result = subprocess.run([
            browser, '--headless', '--disable-gpu', '--no-first-run',
            '--disable-background-networking', '--no-default-browser-check',
            f'--user-data-dir={folder}/profile{width}', f'--window-size={width},840',
            '--virtual-time-budget=15000', '--dump-dom', page.as_uri()
        ], capture_output=True, timeout=60, check=True)
        if b'>GUEST_PASS</body>' not in result.stdout:
            raise AssertionError(result.stdout[-450:].decode('utf8','replace'))
        print('Guest reader passed at width',width)

'use strict';
const icons = {
 search:'<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
 bookmark:'<path class="fill" d="M6 3h12a1 1 0 0 1 1 1v18l-7-5-7 5V4a1 1 0 0 1 1-1Z"/>',
 heart:'<path class="fill" d="M20 5c-2-2-6-2-8 1-2-3-6-3-8-1-5 5 0 10 8 16 8-6 13-11 8-16z"/>',
 moon:'<path d="M21 13A9 9 0 0 1 11 3 9.4 9.4 0 1 0 21 13Z"/>',
 sun:'<circle cx="12" cy="12" r="4"/><path d="M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4"/>',
 globe:'<circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4" ry="9.5"/><path d="M3 12h18"/>',
 pin:'<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.6"/>',
 down:'<path d="m6 9 6 6 6-6"/>',close:'<path d="m6 6 12 12M6 18 18 6"/>',
 home:'<path d="M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-8H9v8H4a1 1 0 0 1-1-1z"/>',
 bolt:'<path d="M14 2 4 14h7l-1 8L20 10h-7Z"/>',
 layers:'<path d="M2 7 12 2l10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
 share:'<circle cx="6" cy="12" r="3"/><circle cx="18" cy="5" r="3"/><circle cx="18" cy="19" r="3"/><path d="m9 10.5 6-4m-6 7 6 4"/>'
};
const svg = key => `<svg viewBox="0 0 24 24" aria-hidden="true">${icons[key]}</svg>`;
const $ = s => document.querySelector(s);
const panel = $('#panel'), main = $('#main');
const esc = x => String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const url = v => {try {let u = new URL(v);return u.protocol==='https:'?esc(u.href):''}catch{return ''}};
const read=(k,d)=>{try{return JSON.parse(localStorage.getItem('arko.'+k))??d}catch{return d}};
const store=(k,v)=>{try{localStorage.setItem('arko.'+k,JSON.stringify(v))}catch{toast('Device storage unavailable')}};
let ne=read('ne',false),dark=read('dark',false),district=read('district','Kathmandu'),size=read('size',0);
let saved=read('saved',[]),likes=read('likes',[]),news=[],credits={},slide=0,loaded=false;
const t=(en,np)=>ne?np:en;
const local = x => esc(ne&&Object.hasOwn(npNames,x)?npNames[x]:x);
const copy = s => ne && s.ne ? s.ne : s;
const date = (d,long=false) => new Date(d).toLocaleDateString(ne?'ne-NP':'en-GB',{month:long?'long':'short',day:'numeric',year:'numeric',...(long?{weekday:'long'}:{}),timeZone:'Asia/Kathmandu'});
const route=()=>{try{return decodeURIComponent(location.hash.slice(1))||'all'}catch{return 'all'}};
const href=s=>'#story/'+encodeURIComponent(s.id);
const find=id=>news.find(s=>s.id===id);
const label={all:()=>t('All news','सबै समाचार'),breaking:()=>t('Breaking','ब्रेकिङ'),local:()=>t('Local news','स्थानीय समाचार'),saved:()=>t('Saved','सङ्ग्रह'),liked:()=>t('Liked','मन परेका')};
const titleFor=k=>Object.hasOwn(label,k)?label[k]():local(k);
const nameBtn=(k,icon='')=>`<a class="${k===route()?'current ': ''}${k==='breaking'?'break':''}" href="#${k}" ${k===route()?'aria-current="page"':''}>${icon?svg(icon):''}${titleFor(k)}</a>`;
const button=(key,icon,label,cls='icon')=>`<button class="${cls}" data-do="${key}" aria-label="${label}" title="${label}">${svg(icon)}</button>`;
const mark=(s,like=false)=>{
 const active=(like?likes:saved).includes(s.id);
 const name=like?(active?t('Unlike','हटाउनुहोस्'):t('Like','मन पर्‍यो')):route()==='saved'?t('Remove from saved','सङ्ग्रहबाट हटाउनुहोस्'):active?t('Download image again','तस्बिर फेरि डाउनलोड गर्नुहोस्'):t('Save story and download image','समाचार सुरक्षित गरी तस्बिर डाउनलोड गर्नुहोस्');
 return `<button class="icon ${active?'selected':''}" data-do="${like?'like':'save'}" data-id="${esc(s.id)}" ${like?`aria-pressed="${active}"`:''} title="${name}" aria-label="${name}">${svg(like?'heart':'bookmark')}</button>`;
};
const brand=`<a href="#all" class="brand" aria-label="Arko Update"><img src="mark.svg" alt="">Arko<b>Update</b></a>`;
// BS 2080–2100 month lengths from nepali_datetime, bundled for offline use.
function headerDates(now=new Date()){
 const nepali=nepaliDate(now);
 return '<span lang="en">'+dateFormat.format(now)+'</span>'+(nepali?'<strong lang="ne">'+nepali+'</strong>':'');
}
setInterval(()=>{
 const box=$('.bothDates');
 if(box&&box.innerHTML!==headerDates())box.innerHTML=headerDates();
},60000);
function drawHeader(){
 document.documentElement.lang=ne?'ne':'en';
 document.documentElement.classList.toggle('dark',dark);
 document.documentElement.dataset.accent=read('accent','red');
 $('meta[name=theme-color]').content=dark?'#101721':'#ffffff';
 const draft=$('#homeQuery')?.value||'';
 $('#head').innerHTML=`<div class="pinnedHeader"><div class="mast shell"><div class="row">${brand}<div class="date bothDates">${headerDates()}</div></div>
 <div class="controls">${searchForm('homeQuery',t('Search news and notices','समाचार, सूचना खोज्नुहोस्'),draft)}</div></div></div>
 <div class="navline"><nav class="shell tabs" aria-label="${t('Sections','खण्डहरू')}">${nameBtn('all')}${nameBtn('local')}${nameBtn('notices')}
 <button class="profile" data-do="profile">${svg('profile')}${t('Profile','प्रोफाइल')}</button>
 <button class="mode" data-do="theme" aria-label="${t('Dark mode','अँध्यारो मोड')}" aria-pressed="${dark}"><span>${svg(dark?'sun':'moon')}</span></button></nav></div>
 ${['all','local','notices'].includes(route())?'<div id="ticker" class="shell"></div>':''}`;
 ticker();
 const tabs=$('.tabs'), current=$('.current');
 if(current)tabs.scrollLeft=Math.max(0,current.offsetLeft-tabs.offsetLeft-50);
 $('#mobile').innerHTML=`<a href="#all" class="${route()==='all'?'selected':''}">${svg('home')}${t('Home','गृह')}</a><a href="#saved" class="${['saved','liked'].includes(route())?'selected':''}">${svg('bookmark')}${label.saved()}</a><button data-do="profile">${svg('profile')}${t('Profile','प्रोफाइल')}</button>`;
 $('#footer').innerHTML=`<div class="shell foot">${brand}<span>${t('Nepal • English & Nepali','नेपाल • अङ्ग्रेजी र नेपाली')}</span><button data-do="credits">${t('Sources & photo credits','स्रोत र तस्बिर श्रेय')}</button></div>`;
}
const imageUrl=path=>/^\/story-images\/[0-9a-f-]{36}$/.test(path)?path:url(path);
function storyBody(s,body){
 const lines=body.split(/\n+/).map(line=>line.trim()).filter(Boolean);
 const photos=new Map();
 (s.images||[]).forEach((im,i)=>{
  const pos=im.after??(i?lines.length:0),src=imageUrl(im.url);
  if(!pos||!src)return;
  photos.set(pos,(photos.get(pos)||'')+`<figure><img loading="lazy" src="${src}" alt="${esc(im.alt)}"><figcaption>${esc(im.caption)}</figcaption></figure>`);
 });
 return lines.map((line,i)=>`<p>${esc(line)}</p>${photos.get(i+1)||''}`).join('');
}
const picture=(s,high=false)=>`<div class="picture"><img ${high?'fetchpriority="high"':'loading="lazy"'} src="${s.builtin?'media/'+s.id+'.jpg':imageUrl(s.images?.[0]?.url)||'mark.svg'}" alt="${esc(credits[s.id+'.jpg']?.alt||s.images?.[0]?.alt||'')}"></div>`;
const meta=s=>`<div class="meta">${svg('pin')}${local(s.district||s.scope)}<i></i>${route()==='local'&&near&&isFinite(distance(s))?'≈ '+distance(s).toFixed(1)+' '+t('km','कि.मि.'):date(s.date)}</div>`;
const category=s=>`<div class="overline">${s.scope?local(s.scope)+' · ':''}${local(s.category)}</div>`;
const brief=s=>`<a class="brief" href="${href(s)}"><div>${category(s)}<h3>${esc(copy(s).title)}</h3>${meta(s)}</div>${picture(s)}</a>`;
const tile=s=>`<article class="tile">${mark(s)}<a href="${href(s)}">${picture(s)}${category(s)}<h3>${esc(copy(s).title)}</h3>${meta(s)}</a></article>`;
const grid=list=>`<div class="grid">${list.map(tile).join('')}</div>`;

let countOpens=false,opens={},openedStory='';
function countStory(story){
 const id=story?.id||'';
 if(!countOpens||id===openedStory)return;
 openedStory=id;
 if(!id)return;
 const key='arko.open.'+id;
 try{if(sessionStorage.getItem(key))return;sessionStorage.setItem(key,'1')}catch{}
 fetch('/story-opens/'+encodeURIComponent(id),{method:'POST',headers:{'X-Arko-Reader':'1'},credentials:'omit',keepalive:true})
  .then(r=>{if(!r.ok)throw Error();opens[id]=(opens[id]||0)+1})
  .catch(()=>{try{sessionStorage.removeItem(key)}catch{}});
}
function mostRead(){
 const list=ordered().filter(s=>opens[s.id]>0).sort((a,b)=>opens[b.id]-opens[a.id]).slice(0,5);
 if(!list.length)return '';
 return `<section class="popular"><h2>${t('Most read · Last 7 days','सात दिनमा धेरै पढिएका')}</h2>${list.map((s,i)=>`<a href="${href(s)}"><b>${i+1}</b><strong>${esc(copy(s).title)}</strong><small>${opens[s.id]} ${t('opens','पटक खोलिएको')}</small></a>`).join('')}</section>`;
}
const leadItems=()=>ordered().slice(0,4);
const narrow=matchMedia('(max-width:660px)');
narrow.addEventListener('change',()=>{if(loaded)draw()});
function swipeFeed(list){
 return list.map((s,i)=>`<article class="snapStory">${picture(s,i===0)}
 <div class="storyText">${meta(s)}<h2><a href="${href(s)}">${esc(copy(s).title)}</a></h2><p>${esc(copy(s).summary)}</p>
 <div class="row"><a class="primary" href="${href(s)}">${t('Read story','पूरा पढ्नुहोस्')} ›</a>
 ${mark(s,true)}${mark(s)}<button class="icon" data-do="share" data-id="${esc(s.id)}" aria-label="${t('Share','सेयर')}">${svg('share')}</button></div></div></article>`).join('');
}
function home(){
 if(narrow.matches&&news.length)return swipeFeed(ordered());
 const first=leadItems(),s=first[slide]||first[0];
 const rest=ordered().filter(item=>item!==s);
 const side=rest.slice(0,4),tail=rest.slice(4);
 return `<section class="lead ${!side.length?'solo':''}"><article class="hero">${picture(s,true)}<div class="heroTop"><span class="tag">${local(s.category)}</span>${mark(s)}</div>
 <div class="heroText">${meta(s)}<h1><a href="${href(s)}">${esc(copy(s).title)}</a></h1><p>${esc(copy(s).summary)}</p>
 <div class="bar"><a class="readMore" href="${href(s)}">${t('Read story','पूरा पढ्नुहोस्')} →</a>
 <div class="slider">${first.map((n,i)=>`<button class="${i===slide?'active':''}" aria-label="${esc(copy(n).title)}" aria-pressed="${i===slide}" data-do="slide" data-index="${i}"></button>`).join('')}</div></div></div></article>
 ${side.length?`<section class="rail"><h2>${svg('layers')}${t('More to read','थप समाचार')}</h2>${side.map(brief).join('')}</section>`:''}</section>
 <div id="popular">${mostRead()}</div>
 ${tail.length?`<section class="more">${grid(tail)}</section>`:''}`;
}
function recommend(list){
 const score=s=>interestRank(s)*3+(s.district===district?2:0);
 return [...list].sort((a,b)=>score(b)-score(a));
}
function empty(h,p){
 return `<section class="empty">${svg('layers')}<h2>${h}</h2><p>${p}</p><a class="primary" href="#all">${label.all()}</a></section>`;
}
function listing(key){
 let list=news.filter(s=>key==='local'?s.district===district:key==='breaking'?s.breaking_until*1000>Date.now():s.category===key);
 if(['saved','liked'].includes(key))list=(key==='saved'?saved:likes).map(find).filter(Boolean);
 const sub=['saved','liked'].includes(key)?`<div class="seg"><button data-do="saved" class="${key==='saved'?'selected':''}">${label.saved()}</button><button data-do="liked" class="${key==='liked'?'selected':''}">${label.liked()}</button></div>`:'';
 return `<div class="secTitle listing"><h1>${titleFor(key)}</h1>${sub}</div>`+(list.length?grid(list):key==='breaking'?empty(t('No active breaking stories','अहिले ब्रेकिङ समाचार छैन'),t('Only time-limited alerts marked by an editor appear here.','सम्पादकले तोकेको अवधिभित्रका सूचना मात्र यहाँ देखिन्छन्।')):key==='local'?empty(t('No stories for this district yet','यो जिल्लामा हाल समाचार छैन'),t('Choose a different district to keep reading.','अर्को जिल्ला छान्नुहोस्।')):empty(t('Your list is empty','सूची खाली छ'),t('Bookmark or like a story to keep it here on this device.','समाचार सुरक्षित वा मन पराएपछि यहाँ देखिन्छ।')));
}
const external=(link,title)=>url(link)?`<a target="_blank" rel="noopener noreferrer" href="${url(link)}">${esc(title)}</a>`:esc(title);
const creditLine=c=>c?`${t('Illustrative photo','साङ्केतिक तस्बिर')} · ${external(c.url,c.author)} · ${external(c.licenseUrl,c.license)}`:'';
function details(s){
 if(!s)return empty(t('Story unavailable','समाचार उपलब्ध छैन'),'');
 const item=copy(s);

 const rec=recommend(news.filter(n=>n!==s)).sort((a,b)=>+(b.category===s.category)-+(a.category===s.category)).slice(0,3);
 return `<article class="detail"><div class="progress"></div><div class="articleTools"><button data-do="back">${svg('home')} ${t('Back to news','फर्कनुहोस्')}</button><div class="tools">
 <button class="icon" data-do="font" aria-label="${t('Text size','अक्षरको आकार')}">Aa</button>
 ${mark(s,true)}${mark(s)}${button('share','share',t('Share','साझा गर्नुहोस्'))}</div></div>
 ${category(s)}<h1>${esc(item.title)}</h1><p class="intro">${esc(item.summary)}</p>${meta(s)}
 ${s.builtin||(s.images?.length&&!s.images[0].after)?`<figure>${picture(s,true)}<figcaption>${s.builtin?creditLine(credits[s.id+'.jpg']):esc(s.images[0].caption)}</figcaption></figure>`:''}
 <div class="prose" style="--size:${[1.18,1.36,1.58][size]}rem">${storyBody(s,item.body)}
 <section class="refs"><h3>${t('Sources','स्रोत')}</h3>${esc(s.source||'')}${s.references.map(r=>external(r.url,r.title)).join('')}${s.place?.coordinateSource?external(s.place.coordinateSource,t('Map reference','स्थान स्रोत')):''}</section></div></article>
 <section class="more"><div class="secTitle"><h2>${t('Keep reading','थप पढ्नुहोस्')}</h2></div>${grid(rec)}</section>`;
}
let timer;
function toast(v){clearTimeout(timer);$('#toast').textContent=v;timer=setTimeout(()=>$('#toast').textContent='',2400)}
function progress(){
 const el=$('.progress'),article=$('.detail');
 if(el)el.style.width=Math.min(100,100*scrollY/Math.max(1,article.offsetTop+article.offsetHeight-innerHeight))+'%';
}
function draw(){
 if(!loaded)return;
 watchArticle();
 const r=route(),story=r.startsWith('story/');
 if(r==='local'&&near&&!waiting&&!geoError&&!origin)return locate();
 document.body.classList.toggle('swipeFeed',narrow.matches&&['all','local'].includes(r));
 drawHeader();
 const s=story?find(r.slice(6)):null;
 countStory(s);
 document.title=(s?copy(s).title+' | ':'')+'Arko Update';
 main.innerHTML=r.startsWith('notice/')?noticeDetail(r.slice(7)):story?details(s):r==='all'?home():r==='local'?localPage():r==='notices'?noticePage():listing(r);
 progress();
}
function show(title,content){
 panel.innerHTML=`<div class="secTitle"><h2 id="dialogTitle">${title}</h2>${button('close','close',t('Close','बन्द'))}</div>${content}`;
 panel.setAttribute('aria-labelledby','dialogTitle');panel.showModal();panel.scrollTop=0;
}
const officeTopics={
 'election.gov.np':'vote election मतदाता',
 'neb.gov.np':'education exams see grade 12 शिक्षा परीक्षा',
 'nepalpassport.gov.np':'passport राहदानी',
 'psc.gov.np':'jobs vacancy exam results loksewa परीक्षा नतिजा',
 'nepalpolice.gov.np':'police प्रहरी recruitment jobs',
 'moest.gov.np':'education scholarship study',
 'edd.gandaki.gov.np':'education scholarship',
 'dotm.gov.np':'transport licence driving सवारी',
 'donidcr.gov.np':'identity civil registration परिचयपत्र दर्ता',
 'immigration.gov.np':'visa travel भिसा',
 'mofa.gov.np':'mofa foreign travel विदेश',
 'moha.gov.np':'moha home ministry गृह'
};
const normalizeQuery=x=>String(x||'').normalize().toLowerCase().replace(/[०-९]/g,x=>'०१२३४५६७८९'.indexOf(x)).replace(/ragakhachi/g,'arghakhanchi').replace(/लोक\s+सेवा/g,'लोकसेवा').replace(/काठमाण्डौ|काठमाडौँ|काठमाडौं/g,'kathmandu');
const queryTerms=x=>normalizeQuery(x).split(/[\s,，]+/).filter(w=>!['','in','the','of','for','notice','notices','सूचना','को','मा','सम्बन्धी'].includes(w));
const districtAliases=new Map();
function officeHost(href){return new URL(href).hostname.replace(/^www\./,'')}
function officeText(row){
 const [name,np,level,province,area,href]=row,host=officeHost(href);
 return normalizeQuery([name,np,level,province,area,host,officeTopics[host],level==='Local'?'municipality municipal local palika पालिका':level==='District'?'district administration जिल्ला कार्यालय '+(host.startsWith('dao')?'dao':''):level==='Central'?'central federal संघीय':''].join(' '));
}
function officeHit(row,words){
 return words.every(w=>related(officeTextCache.get(row),w));
}
const officeTextCache=new Map();
function relatedOffices(query){
 if(!query.trim()||!officeLinks)return '';
 const words=queryTerms(query).filter(w=>!['government','govt','सरकारी'].includes(w));
 const prefs=interestList().concat(selectedTopics());
 
 const hits=[];
 for(const row of officeLinks){

  const text=officeTextCache.get(row);
  const interest=prefs.some(term=>queryTerms(term).length&&officeHit(row,queryTerms(term)));
  if(words.length&&!officeHit(row,words))continue;

  const score=Number(interest)*3+Number(row[4]===district)*5+Number(row[3]===areaProvince[district])*2+
    words.filter(w=>text.includes(w)).length*6+Number(row[6]===1);
  hits.push({row,score});
 }
 if(!hits.length)return '';
 const title=t('Official websites','सरकारी वेबसाइटहरू');
 const links=hits.sort((a,b)=>b.score-a.score).map(({row:[name,np,level,province,area,href,kind]})=>{
  const label=kind===1?t('Notice page','सूचना पृष्ठ'):kind===0?t('Homepage','गृहपृष्ठ'):t('Website · unverified','वेबसाइट · अपुष्ट');
  return '<a class="officeLink" target="_blank" rel="noopener noreferrer" href="'+url(href)+'"><strong>'+esc(ne&&level!=='Local'?np:name)+' ↗</strong><small>'+[area&&local(area),esc(officeHost(href)),label].filter(Boolean).join(' · ')+'</small></a>';
 });
 return '<aside class="relatedOffices"><h3>'+title+' ('+hits.length+')</h3>'+links.slice(0,8).join('')+
 (links.length>8?'<details><summary>'+t('Show more websites','थप वेबसाइटहरू')+' ('+(links.length-8)+')</summary>'+links.slice(8).join('')+'</details>':'')+'</aside>';
}
function noticeScore(n,terms){
 const headline=normalizeQuery(n.title+' '+n.ne);
 const literal=terms.filter(w=>hasWord(headline,w)).length;
 const home=n.district===district;
 const town=home&&municipality&&n.municipality===municipality;
 const wardHit=town&&ward&&ward===n.ward;
 return literal*30+interestRank(n)*8+(wardHit?7:town?5:home?3:n.province===areaProvince[district]?1:0);
}

const topicGroups=[
 ['bharna','bharnaa','bharnā','भर्ना','admission','admissions','enrolment','enrollment','enroll'],
 ['international','world','antarastriya','antarashtriya','अन्तर्राष्ट्रिय','अन्तराष्ट्रिय','विश्व'],
 ['national','rastriya','rashtriya','राष्ट्रिय'],
 ['bidesh','videsh','विदेश','abroad'],

 ['pariksha', 'parikshya', 'parikchya','exam','exams','examination','परीक्षा'],
 ['natija','result','results','नतिजा','परीक्षाफल'],
 ['transport','licence','license','driving','यातायात','सवारी','लाइसेन्स'],
 ['ward','वडा'],
 ['police','प्रहरी'],
 ['welfare','allowance','भत्ता'],
 ['swasthya','health','hospital','स्वास्थ्य','अस्पताल'],
 ['agriculture','farmer','farmers','कृषि','किसान'],
 ['budget','बजेट'],
 ['teacher','teachers','शिक्षक'],
 ['chhatrabritti', 'chatrabriti', 'chhatravritti','scholarship','scholarships','छात्रवृत्ति','छात्रबृति','छात्रवृति'],

 ['nirbachan', 'nirvachan', 'chunab', 'chunav','vote','votes','voting','voter','voters','election','elections','electoral','ballot','मतदान','मतदाता','निर्वाचन','चुनाव'],
 ['shiksha', 'siksha', 'sikshya', 'shikshya','education','educational','study','teacher','teachers','शिक्षक','schools','school','scholarship','scholarships','university','universities','शिक्षा','विद्यालय','छात्रवृत्ति','छात्रबृति','विद्यार्थी'],
 ['jagir', 'rojgar','job','jobs','vacancy','vacancies','hiring','recruitment','employment','रोजगार','जागिर','भर्ना','दरखास्त','रिक्त','पदपूर्ति','आवश्यकता'],
 ['tender','procurement','bid','bids','बोलपत्र','खरिद'],
 ['psc','loksewa','लोकसेवा','लोक सेवा','public service commission'],
 ['sports','sport','cricket','football','खेलकुद','क्रिकेट'],
 ['passport','passports','राहदानी'],
 ['sthaniya','local','स्थानीय'],['government','govt','सरकारी','सरकार'],
 ['business','economy','व्यवसाय','अर्थतन्त्र'],['science','विज्ञान'],['environment','वातावरण'],
 ['culture','संस्कृति'],['travel','tourism','यात्रा','पर्यटन']
];
const interestList=()=>String(read('interests','')).split(/[,，]+/).map(x=>x.trim().toLowerCase()).filter(Boolean);
const topicText=x=>[x.title,x.ne?.title||x.ne,x.category,x.topic,x.summary,x.ne?.summary].join(' ').toLowerCase();
function hasWord(text,w){
 return /^[a-z]+$/.test(w)?new RegExp('\\b'+w+'\\b').test(text):text.includes(w);
}
// Secondary word keys help Roman searches match Nepali words outside the topic list.
const letters=Object.fromEntries([...'कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह'].map((c,i)=>[c,'k kh g gh ng ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h'.split(' ')[i]]));
const vowels={'ा':'a','ि':'i','ी':'i','ु':'u','ू':'u','े':'e','ै':'ai','ो':'o','ौ':'au','ृ':'ri','ं':'n','ँ':'n','अ':'a','आ':'a','इ':'i','ई':'i','उ':'u','ऊ':'u','ए':'e','ऐ':'ai','ओ':'o','औ':'au'};
const soundKey=w=>w.replace(/aa/g,'a').replace(/ee/g,'i').replace(/oo/g,'u').replace(/sh/g,'s').replace(/[vw]/g,'b').replace(/a$/,'');
function romanWord(word){
 let out='';
 for(let i=0;i<word.length;i++){
  const c=word[i],next=word[i+1];
  out+=letters[c]?letters[c]+(letters[next]?'a':''):vowels[c]||'';
 }
 return soundKey(out);
}
const romanCache=new Map();
// Match actual Nepali words. Retain spelling in the original text and never rewrite input.
function romanIndex(text){
 if(!romanCache.has(text)){
  if(romanCache.size>=600)romanCache.delete(romanCache.keys().next().value);
  const keys=new Map();
  for(const word of new Set(text.match(/[अ-ह][\u0900-\u0963]*/gu)||[])){
   const k=romanWord(word);
   if(k)keys.set(k,word);
  }
  romanCache.set(text,keys);
 }
 return romanCache.get(text);
}
function soundHit(keys,w){
 const key=soundKey(w);
 if(!key)return '';
 if(keys.has(key))return keys.get(key);
 for(const [k,word] of keys){
  if(k.startsWith(key)||key.length>=5&&k.replace(/a/g,'')===key.replace(/a/g,''))return word;
 }
 return '';
}
function romanMatch(text,w){
 return /^[a-z]+$/.test(w)&&/[अ-ह]/.test(text)&&!!soundHit(romanIndex(text),w);
}
function related(text,w){
 const group=topicGroups.find(g=>g.includes(w));
 if(group&&group.some(word=>hasWord(text,word)))return true;
 if(!group&&text.includes(w))return true;
 return romanMatch(text,w);
}
function soundHint(words,items){
 const w=words.at(-1);
 if(!w||!/^[a-z]+$/.test(w))return '';
 const found=new Set();
 for(const item of items){
  const hit=soundHit(romanIndex([item.ne?.title||item.ne,item.title,item.bodyNe,item.ne?.body,item.body].join(' ')),w);
  if(hit)found.add(hit);
  if(found.size===3)break;
 }
 return found.size?`<p class="hint" lang="ne">${esc(w)} → ${esc([...found].join(' · '))}</p>`:'';
}
const topics=[
 ['education','Education','शिक्षा'],['jobs','Jobs','रोजगारी'],['health','Health','स्वास्थ्य'],
 ['agriculture','Agriculture','कृषि'],['sports','Sports','खेलकुद'],['local','Local news','स्थानीय समाचार'],
 ['government','Government notices','सरकारी सूचना'],['vote','Elections','निर्वाचन'],
 ['business','Business','व्यवसाय'],['science','Science','विज्ञान'],['environment','Environment','वातावरण'],
 ['culture','Culture','संस्कृति'],['travel','Travel','यात्रा']
];
const learning=()=>read('learning',false)===true;
const selectedTopics=()=>{
 const list=read('topics',[]);
 return topics.map(([id])=>id).filter(id=>Array.isArray(list)&&list.includes(id));
};
function topicScores(){
 const data=read('scores',{});
 return Object.fromEntries(topics.map(([id])=>[id,Number.isFinite(data[id])?Math.min(50,Math.max(0,data[id])):0]));
}
function matchesTopic(id,x,text){
 if(id==='local')return x.scope==='local'||['Ward','Municipality','District'].includes(x.level)||related(text,'local');
 if(id==='government')return !x.community&&(!!x.level||related(text,id));
 return related(text,id);
}
function learn(x,points){
 if(!x||!learning())return;
 const text=normalizeQuery(topicText(x)),scores=topicScores();
 let changed=false;
 for(const [id] of topics){
  if(!matchesTopic(id,x,text))continue;
  scores[id]=Math.min(50,scores[id]+points);
  changed=true;
 }
 if(changed)store('scores',scores);
}
function interestRank(x){
 const text=normalizeQuery(topicText(x));
 const fullText=text+' '+normalizeQuery(x.office);
 const manual=interestList().some(term=>{const words=queryTerms(term);return words.length&&words.every(w=>related(fullText,w))});
 const selected=selectedTopics(),scores=learning()?topicScores():{};
 let rank=manual?1:0,bonus=0;
 for(const [id] of topics){
  if((selected.includes(id)||scores[id])&&matchesTopic(id,x,text)){
   if(selected.includes(id))rank=1;
   bonus=Math.max(bonus,scores[id]||0);
  }
 }
 return rank+0.85*bonus/(bonus+4);
}
function hasPreferences(){
 return interestList().length||selectedTopics().length||(learning()&&Object.values(topicScores()).some(Boolean));
}
try{localStorage.removeItem('arko.seen')}catch{}
let readTimer,activeArticle,articleCounted=false;
function watchArticle(){
 const article=route().startsWith('story/')?find(route().slice(6)):null;
 if(article!==activeArticle){clearTimeout(readTimer);activeArticle=article;articleCounted=false;readTimer=null}
 if(document.hidden||!learning()){clearTimeout(readTimer);readTimer=null;return}
 if(article&&!articleCounted&&!readTimer)readTimer=setTimeout(()=>{
  if(!document.hidden&&route()==='story/'+article.id&&learning()){learn(article,2);articleCounted=true}
 },5000);
}
document.addEventListener('visibilitychange',watchArticle);
function learnSearch(field){
 if(!field||!learning()||!field.value.trim()||field.dataset.counted)return;
 learn({title:field.value},3);field.dataset.counted='yes';
}
document.addEventListener('input',e=>{
 if(e.target.matches('#query,#noticeSearch'))delete e.target.dataset.counted;
});
function interestSettings(){
 const selected=selectedTopics();
 return `<fieldset class="topicBox"><legend>${t('My interests','मेरो रुचि')}</legend>
 <p class="hint">${t('Choose topics to prioritize in For You, local news and notices. No sign-in needed.','तपाईंका लागि, स्थानीय समाचार र सूचना पाटीमा प्राथमिकता दिन विषय छान्नुहोस्। लगइन आवश्यक छैन।')}</p>
 <div class="topicChips">${topics.map(([id,en,np])=>`<label><input type="checkbox" name="topic" value="${id}" ${selected.includes(id)?'checked':''}><span>${t(en,np)}</span></label>`).join('')}</div>
 <label>${t('Other topics, separated by commas','थप रुचि, अल्पविरामले छुट्याउनुहोस्')}<input class="field" id="interests" value="${esc(read('interests',''))}" placeholder="${t('Scholarships, cricket','छात्रवृत्ति, क्रिकेट')}"></label>
 <label class="learnChoice"><input type="checkbox" id="learning" ${learning()?'checked':''}>${t('Learn from my activity','मेरो गतिविधिबाट रुचि सिक्नुहोस्')}</label>
 <p class="hint">${t('Use searches, reading, notice opens, likes and saves to adjust topic scores in this browser. Turn off to pause learning and ignore scores.','खोज, पढाइ, खोलेका सूचना, लाइक र सङ्ग्रहका आधारमा यस ब्राउजरमा विषयको अङ्क राखिन्छ। बन्द गर्दा सिकाइ रोकिन्छ र अङ्क प्रयोग हुँदैन।')}</p>
 <button type="button" data-do="resetLearning" ${Object.values(topicScores()).some(Boolean)?'':'disabled'}>${t('Clear learned interests','सिकेका रुचि मेटाउनुहोस्')}</button>
 </fieldset>`;
}
function matchTerms(words,text,notice=false){
 return words.every(w=>{
  if(['government','govt','सरकारी'].includes(w))return notice||/government|minister|सरकार|मन्त्रालय/.test(text);
  return related(text,w);
 });
}
function results(){
 const q=queryTerms($('#query').value).filter(w=>!['news','at','समाचार'].includes(w));
 const places=new Set(news.map(s=>s.district));
 const requested=[...places].filter(d=>[d,npNames[d],...(d==='Kathmandu'?['काठमाण्डौ','काठमाडौँ']:[])].some(alias=>alias&&q.includes(alias.toLowerCase())));
 const hits=news.filter(s=>{
  if(requested.length&&!requested.includes(s.district))return false;
  const source=[s.scope,s.place?.municipality,s.ward,districtAliases.get(s.district),s.title,s.summary,s.body,s.district,npNames[s.district],s.category,npNames[s.category],s.ne?.title,s.ne?.summary,s.ne?.body,s.district==='Kathmandu'?'काठमाण्डौ काठमाडौँ':''].join(' ').toLowerCase();
  return matchTerms(q,normalizeQuery(source));
 });
 if(q.length){
  const personalize=hasPreferences();
  const score=s=>{
   const headline=normalizeQuery([s.title,s.ne?.title].join(' '));
   return q.filter(w=>related(headline,w)).length*4+(personalize?interestRank(s):0);
  };
  hits.sort((a,b)=>score(b)-score(a)||latestFirst(a,b));
 }
 const noticesFound=q.length?noticeItems($('#query').value):[];
 $('#results').innerHTML=soundHint(q,[...noticesFound,...hits])+(noticesFound.length?'<h3>'+label.notices()+'</h3>'+noticesFound.map(noticeRow).join('')+'<h3>'+t('News','समाचार')+'</h3>':'')+(hits.length?hits.map(brief).join(''):`<p>${t('No matching stories. Try a district or a shorter phrase.','समाचार भेटिएन। जिल्लाको नाम वा छोटो शब्द खोज्नुहोस्।')}</p>`)+(q.length?relatedOffices($('#query').value):'');
}
function searchForm(id,placeholder,value=''){
 const label=id==='noticeSearch'?t('Search notices','सूचना खोज्नुहोस्'):t('Search news and notices','समाचार र सूचना खोज्नुहोस्');
 return `<form role="search" class="searchForm" aria-label="${label}">
 <input type="search" id="${id}" value="${esc(value)}" aria-label="${label}" placeholder="${esc(placeholder)}" autocomplete="off" enterkeyhint="search">
 <button type="submit" aria-label="${label}">${svg('search')}</button></form>`;
}
function search(value=''){
 show(t('Search news and notices','समाचार र सूचना खोज्नुहोस्'),`${searchForm('query',t('Try bharna, admission or a district…','भर्ना, bharna वा जिल्ला खोज्नुहोस्…'),value)}<div id="results" aria-live="polite"></div>`);
 const field=$('#query');
 field.addEventListener('input',results);results();
 if(value){learnSearch(field);panel.querySelector('[data-do=close]').focus({preventScroll:true})}
 else field.focus();
}
document.addEventListener('submit',e=>{
 if(!e.target.matches('.searchForm'))return;
 e.preventDefault();
 const field=e.target.querySelector('input');
 if(field.id==='homeQuery'){
  const value=field.value.trim();
  if(!value){field.focus();return}
  search(value);return;
 }
 learnSearch(field);
 if(field.id==='query'){results();panel.scrollTop=0}
 else{noticeQuery=field.value;slideNo=0;ticker();refreshNoticeMatches()}
 field.blur();
});

Object.assign(icons,{
 profile:'<circle cx="12" cy="7" r="4"/><path d="M4 21a8 8 0 0 1 16 0Z"/>',
 filter:'<path d="M3 7h6m4 0h8M3 17h9m4 0h5"/><circle cx="11" cy="7" r="2"/><circle cx="14" cy="17" r="2"/>',
 office:'<path d="M2 8l10-5 10 5H2Zm2 11h16M2 22h20M6 8v11M10 8v11M14 8v11M18 8v11"/>',
 pause:'<path d="M8 5v14M16 5v14" stroke-width="3"/>',play:'<path d="M6 4l13 8L6 20Z"/>'
});
Object.assign(npNames,{Health:'स्वास्थ्य',Agriculture:'कृषि',Other:'अन्य',national:'राष्ट्रिय',international:'अन्तर्राष्ट्रिय',local:'स्थानीय',Pokhara:'पोखरा',Gandaki:'गण्डकी',Bagmati:'बागमती',Koshi:'कोशी',Lumbini:'लुम्बिनी',Kirtipur:'कीर्तिपुर',Ward:'वडा',Municipality:'नगरपालिका',Province:'प्रदेश',Federal:'संघ',Services:'सेवा',Community:'समुदाय',Procurement:'खरिद',Jobs:'रोजगारी',Education:'शिक्षा'});
label.all=()=>t('News','समाचार');
label.local=()=>t('Local','स्थानीय');
label.notices=()=>t('Notice Board','सूचना पाटी');
let areaProvince={},areaTowns={};
Object.assign(npNames,{District:'जिल्ला',Arghakhanchi:'अर्घाखाँची',Sandhikharka:'सन्धिखर्क',Shitaganga:'शितगंगा',Bhumikasthan:'भूमिकास्थान',Chhatradev:'छत्रदेव',Malarani:'मालारानी',Panini:'पाणिनी'});
let notices=[],sort=hasPreferences()||learning()?'personal':'top',near=read('near',false),origin=null,waiting=false,geoError=false,radius=read('radius',5);
let municipality=read('municipality',district==='Kaski'?'Pokhara':district==='Kathmandu'?'Kathmandu':''),ward=read('ward','');
let noticeQuery='',slideNo=0,paused=matchMedia('(prefers-reduced-motion: reduce)').matches;
const isBreaking=s=>s.breaking_until*1000>Date.now();
const latestFirst=(a,b)=>Date.parse(b.date)-Date.parse(a.date);
const ranked=()=>[...news].sort((a,b)=>Number(isBreaking(b))-Number(isBreaking(a))||(b.importance||1)-(a.importance||1)||latestFirst(a,b));
const ordered=()=>{
 const list=ranked().filter(s=>s.scope!=='local'||s.district.toLowerCase()===district.toLowerCase()||(near&&distance(s)<=radius));
 return sort==='personal'?recommend(list):list;
};
const choose=(key,title,entries,value)=>`<select data-choice="${key}" aria-label="${esc(title)}">${entries.map(([k,v])=>`<option value="${esc(k)}" ${k===value?'selected':''}>${esc(v)}</option>`).join('')}</select>`;
const selector=(key,title,values,selected)=>choose(key,title,[['',title],...values.map(v=>[v,ne&&npNames[v]||v])],selected);
const headlineList=()=>{
 const list=route()==='notices'?noticeItems().filter(n=>n.date):
   route()==='local'?localItems().filter(s=>s.scope!=='national'):
   ranked().filter(s=>s.scope!=='local');
 const alerts=list.filter(isBreaking);
 return alerts.length?alerts:list.slice(1).concat(list.slice(0,1));
};
function ticker(){
 const lane=$('#ticker');if(!lane)return;
 const list=headlineList(),s=list[slideNo%list.length];if(!s){lane.innerHTML='';slideNo=0;return}
 const hot=isBreaking(s);
 const target=s.level?'href="#notice/'+encodeURIComponent(s.id)+'"':'href="'+href(s)+'"';
 lane.innerHTML=`<a class="tickerLink" ${target} data-notice-id="${s.level?esc(s.id):''}">
 <span class="tickerMedia">${s.level?svg('office'):picture(s)}${hot?'<span class="flag hot">'+t('Breaking','ब्रेकिङ')+'</span>':''}</span>
 <strong>${esc(s.level?(ne?s.ne:s.title):copy(s).title)}</strong></a>`;
 lane.querySelector('.tickerLink').animate?.([{transform:'translateX(25px)',opacity:.4},{transform:'translateX(0)',opacity:1}],{duration:paused?0:350});
}
let wasHot='';
setInterval(()=>{
 if(!loaded||document.hidden||panel.open||!news.length)return;
 const hot=[...news,...notices].filter(isBreaking).map(s=>s.id).join();
 if(wasHot!==hot){wasHot=hot;slideNo=0;ticker();if(route()==='breaking')draw();return}
 if(paused||$('#ticker:focus-within')||$('#ticker:hover'))return;
 slideNo=(slideNo+1)%Math.max(1,headlineList().length);ticker();
},10000);
let swipeX=null;
document.addEventListener('pointerdown',e=>{swipeX=e.target.closest('#ticker')?e.clientX:null});
document.addEventListener('pointerup',e=>{
 if(swipeX==null||Math.abs(swipeX-e.clientX)<40)return;
 const n=headlineList().length;if(!n)return;
 slideNo=(slideNo+n+(swipeX>e.clientX?1:-1))%n;swipeX=null;ticker();
});
function distance(s){
 const p=s.place;if(!origin||p?.lat==null||p.lon==null)return Infinity;
 const rad=Math.PI/180,delta=(p.lat-origin.latitude)*rad/2,dx=(p.lon-origin.longitude)*rad/2;
 return 12742*Math.asin(Math.min(1,Math.sqrt(Math.sin(delta)**2+Math.cos(origin.latitude*rad)*Math.cos(p.lat*rad)*Math.sin(dx)**2)));
}
let locationRequest=0;
function locate(){
 const request=++locationRequest;
 near=true;waiting=true;geoError=false;draw();
 function fail(){if(request!==locationRequest)return;waiting=false;geoError=true;origin=null;draw()}
 if(!navigator.geolocation)return fail();
 navigator.geolocation.getCurrentPosition(pos=>{if(request!==locationRequest)return;origin=pos.coords;waiting=false;draw()},fail,{enableHighAccuracy:false,timeout:12000,maximumAge:150000});
}
const inLocal=s=>!s.scope||s.scope==='local';
const localItems=()=>near?news.filter(s=>inLocal(s)&&distance(s)<=radius).sort((a,b)=>distance(a)-distance(b)):(hasPreferences()?recommend(ranked()):ranked()).filter(s=>inLocal(s)&&s.district.toLowerCase()===district.toLowerCase()&&(!s.place?.municipality||!municipality||municipality.toLowerCase()===s.place.municipality.toLowerCase())&&(!ward||!s.ward||ward===s.ward));
function localPage(){
 const list=localItems();
 const noLocation=near&&!origin;
 if(narrow.matches&&!noLocation&&list.length)return swipeFeed(list);
 return `<section class="localPage">
 ${noLocation?`<p class="hint">${waiting?t('Finding your location…','स्थान खोजिँदैछ…'):t('Location unavailable. Choose your area in Profile → News area.','स्थान उपलब्ध छैन। प्रोफाइल → समाचार क्षेत्रबाट आफ्नो क्षेत्र छान्नुहोस्।')}</p>`:''}
 ${noLocation?'':list.length?grid(list):empty(t('No matching local stories','स्थानीय समाचार भेटिएन'),near?t('Adjust the radius in Profile → News area.','प्रोफाइल → समाचार क्षेत्रबाट दायरा बढाउनुहोस्।'):t('Choose a different district or ward.','अर्को जिल्ला वा वडा छान्नुहोस्।'))}</section>`;
}
function noticeItems(query=noticeQuery){
 const terms=queryTerms(query);
 const today=new Date(Date.now()+20700000).toISOString().slice(0,10);
 const matching=notices.filter(n=>{
  const sameArea=n.level==='Federal'||(n.level==='Province'?n.province===areaProvince[district]:
   n.level==='District'?n.district===district:n.district===district&&(!municipality||n.municipality===municipality)&&(n.level!=='Ward'||!ward||n.ward===ward));
  if(!terms.length)return sameArea;
  if(n.community&&terms.some(w=>['government','govt','सरकारी'].includes(w)))return false;
   if(terms.some(w=>['government','govt','सरकारी'].includes(w))&&terms.some(w=>['education','शिक्षा'].includes(w))&&!/education|शिक्षा|examination board|curriculum/i.test(n.office))return false;
  const tags=['body','bodyNe','title','ne','office','level','district','municipality','ward','province','topic','date','dateLabel'].map(k=>n[k]);
  const keywords={Jobs:'job vacancy hiring employment रोजगार जागिर',Procurement:'bid tender contract बोलपत्र',Education:'study education शिक्षा'};
  const text=normalizeQuery([districtAliases.get(n.district),n.community?'':new URL(n.url).hostname,...tags,...tags.map(v=>npNames[v]),keywords[n.topic],!n.deadline?'unspecified अनिर्दिष्ट':n.deadline>=today?'active सक्रिय':'expired म्याद सकियो'].join(' '));
  return terms.every(q=>/^\d{1,2}$/.test(q)?q===n.ward:matchTerms([q],text,true));
  }).sort((a,b)=>noticeScore(b,terms)-noticeScore(a,terms)||String(b.date).localeCompare(String(a.date)));
 return matching;
}
function noticeDetail(id){
 const n=notices.find(x=>x.id===id);
 if(!n)return noticePage();
 const title=ne?n.ne:n.title;
 document.title=title+' | Arko Update';
 return `<article class="bulletin">
 <a href="#notices">‹ ${label.notices()}</a>
 <header><strong>${n.community?local("Community"):esc(n.office)}</strong><small>${[local(n.level),local(n.topic),n.date?(ne?esc(n.dateLabel):date(n.date)):''].filter(Boolean).join(' · ')}</small></header>
 <h1>${esc(title)}</h1>
 <p>${esc(ne?n.bodyNe:n.body)}</p>
 ${n.deadline?'<strong>'+t('Due ','म्याद ')+date(n.deadline)+'</strong>':''}
 ${n.community?(n.attachment?`<footer><a href="/notice-files/${encodeURIComponent(n.id)}" download>${t('Download attachment','फाइल डाउनलोड गर्नुहोस्')} ↓</a></footer>`:''):`<footer><a target="_blank" rel="noopener noreferrer" href="${url(n.url)}">${t('Open original','मूल सूचना हेर्नुहोस्')} ↗</a> ${esc(new URL(n.url).hostname)}</footer>`}
 </article>`;
}
let loadOfficeLinks,officeLinks;
function noticeArea(n){
 if(n.level==='Federal'&&!n.district)return t('Nepal','नेपाल');
 return [...new Set([n.ward&&t('Ward ','वडा ')+esc(n.ward),local(n.municipality||''),local(n.district||''),local(n.province||'')].filter(Boolean))].join(' · ');
}

function noticeRow(n){return `<a class="notice" href="#notice/${encodeURIComponent(n.id)}" data-notice-id="${esc(n.id)}"><span>${svg(n.level==='Ward'||n.level==='Province'?'office':'layers')}</span><div><small>${local(n.level)} · ${n.community?local("Community"):esc(n.office)}</small>
 <h3>${esc(ne?n.ne:n.title)}</h3><small class="noticeTags">${local(n.topic)} · ${noticeArea(n)}</small><strong>${n.deadline?t('Due ','म्याद ')+date(n.deadline):n.date?(ne?esc(n.dateLabel):date(n.date)):t('Office directory','कार्यालय विवरण')}</strong></div><b>${n.official?'↗':'›'}</b></a>`}
function submitNotice(){
 const categories=['Education','Jobs','Health','Agriculture','Community','Services','Procurement','Other'];
 show(t('Submit a notice','सूचना पठाउनुहोस्'),`<form class="locationForm" id="communityForm">
 <small>${svg('pin')} ${local(district)} · ${t('District from Settings','सेटिङमा छानिएको जिल्ला')}</small>
 <label>${t('Topic','विषय')}<input class="field" name="title" minlength="3" maxlength="240" placeholder="${t('Notice headline','सूचनाको शीर्षक')}" required></label>
 <label>${t('Body or summary','विवरण वा सारांश')}<textarea class="field" name="body" rows="3" minlength="10" maxlength="20000" required></textarea></label>
 <label>${t('Attachment (optional)','फाइल (ऐच्छिक)')}<input type="file" class="field" name="attachment" accept="application/pdf,image/jpeg,image/png"></label>
 <small>${t('PDF, JPG or PNG · Up to 5 MB','PDF, JPG वा PNG · बढीमा ५ MB')}</small>
 <label>${t('Category','श्रेणी')}<select name="category" required><option value="">${t('Choose a category','श्रेणी छान्नुहोस्')}</option>${categories.map(c=>`<option value="${c}">${local(c)}</option>`).join('')}</select></label>
 <small>${t('An editor reviews your notice and file before they become public.','सम्पादकले समीक्षा गरेपछि मात्र सूचना र फाइल सार्वजनिक हुन्छन्।')}</small>
 ${agreementField(t)}
 <span role="alert" hidden></span>
 <button type="submit" class="primary">${t('Send for review','समीक्षाका लागि पठाउनुहोस्')}</button></form>`);
 const form=$('#communityForm'),warn=form.querySelector('[role=alert]'),button=form.querySelector('[type=submit]');
 bindAgreement(form,'notice',t);
 form.onsubmit=async e=>{
  e.preventDefault();
  const data=new FormData(form),file=data.get('attachment');
  warn.hidden=true;button.disabled=true;
  try{
   if(!file?.name)data.delete('attachment');
   else if(file.size>5242880)throw 413;
   data.set('district',district);
   const response=await fetch('/reader-auth/notices',{method:'POST',headers:{'X-Arko-Reader':'1'},body:data,mode:'same-origin',redirect:'error'});
   if(!response.ok)throw response.status;
   if(form.isConnected)panel.close();
   toast(t('Notice sent for editor review','सूचना समीक्षाका लागि पठाइयो'));
  }catch(err){
   warn.hidden=false;
   if(err===412)form.resetAgreement();
   warn.textContent=err===412?t('Terms changed. Please read and agree again.','सर्तहरू फेरिए। फेरि पढेर सहमति दिनुहोस्।'):err===413?t('Choose a file up to 5 MB.','५ MB सम्मको फाइल छान्नुहोस्।'):
    err===401?t('Sign in again.','फेरि लगइन गर्नुहोस्।'):
    err===409?t('This notice has already been submitted.','यो सूचना पठाइसकिएको छ।'):
    err===422?t('Check the fields and file format.','विवरण र फाइलको प्रकार जाँच्नुहोस्।'):
    t('Could not send the notice. Try again.','सूचना पठाउन सकिएन। फेरि प्रयास गर्नुहोस्।');
  }finally{button.disabled=false}
 };
}
function noticePage(){
 const matching=noticeItems();
 const links=relatedOffices(noticeQuery);
 return `<section class="board" aria-label="${label.notices()}">
 ${searchForm('noticeSearch',t('Search notices, places or offices','सूचना, ठाउँ वा कार्यालय खोज्नुहोस्'),noticeQuery)}
 <div id="noticeMatches"  aria-live="polite">
 ${soundHint(queryTerms(noticeQuery),matching)}${matching.map(noticeRow).join('')|| (links?'':`<p class="hint">${noticeQuery.trim()?t('No matching notices or offices.','मिल्दो सूचना वा कार्यालय छैन।'):t('No published notices for your area yet. Search for an office above.','तपाईंको क्षेत्रमा हाल प्रकाशित सूचना छैन। माथि कार्यालय खोज्नुहोस्।')}</p>`)}${links}</div></section>`;
}
document.addEventListener('input',e=>{
 if(e.target.id!=='noticeSearch')return;
 noticeQuery=e.target.value;slideNo=0;ticker();refreshNoticeMatches();
});
function refreshNoticeMatches(){
 const temp=document.createElement('template');temp.innerHTML=noticePage();
 $('#noticeMatches').replaceWith(temp.content.querySelector('#noticeMatches'));
}
function place(settings=false){
 const districts=[...new Set([...Object.keys(areaProvince),...[...news,...notices].map(s=>s.district).filter(Boolean)])].sort();
 const towns=d=>[...new Set([...(areaTowns[d]||[]),...[...news,...notices].filter(s=>s.district===d).map(s=>s.place?.municipality||s.municipality).filter(Boolean)])];
 show(settings?t('Settings','सेटिङहरू'):t('News area','समाचार क्षेत्र'),`<div class="locationForm">
 ${settings?`<div class="palette"><strong>${t('Color theme','रङ थिम')}</strong><div class="swatches">
 ${[['red',t('Red','रातो')],['blue',t('Blue','नीलो')],['teal',t('Teal','हरियो')],['purple',t('Purple','बैजनी')]].map(([v,label])=>`<button data-do="accent" data-id="${v}" aria-pressed="${read('accent','red')===v}">${label}</button>`).join('')}</div></div>${interestSettings()}<label>${t('Language','भाषा')}${choose('language',t('Language','भाषा'),[['ne','नेपाली'],['en','English']],ne?'ne':'en')}</label>`:''}
 <label>${t('Show local news by','स्थानीय समाचारको आधार')}${choose('mode',t('Local news','स्थानीय समाचार'),[['town',t('My hometown','मेरो घर')],['near',t('Distance from me','मबाट दूरी')]],near?'near':'town')}</label>
 <label>${t('Near me radius','नजिकको दूरी')}${choose('km','Radius',[1,2,5,10,25].map(x=>[x,x+' km']),radius)}</label>
 <p class="hint">${t('Distance mode uses your location on this device and shows mapped stories nearest first. Notices use your home area below.','दूरीका लागि यही उपकरणको स्थान प्रयोग हुन्छ। नजिकका समाचार पहिले देखिन्छन्। सूचनाका लागि तलको क्षेत्र प्रयोग हुन्छ।')}</p>
 <label>${t('District','जिल्ला')}<input type="search" class="field" id="findDistrict" placeholder="${t('Find district','जिल्ला खोज्नुहोस्')}">${choose('district','District',districts.map(d=>[d,ne&&npNames[d]||d]),district)}</label>
 <label>${t('Municipality','नगरपालिका')}<span id="towns"></span></label>
 <label>${t('Ward (optional)','वडा (ऐच्छिक)')}<input class="field" id="ward" type="number" min="1" max="99" value="${esc(ward)}"></label>
 <button class="primary" data-do="choose">${settings?t('Save settings','सेटिङ सुरक्षित गर्नुहोस्'):t('Save news area','क्षेत्र सुरक्षित गर्नुहोस्')}</button></div>`);
 const field=$('[data-choice=district]');
 function setTown(first){
  const options=towns(field.value);
  $('#towns').innerHTML=selector('town',t('Whole district','पूरै जिल्ला'),options,first?municipality:field.value==='Arghakhanchi'?'':options[0]||'');
  if(!first)$('#ward').value='';
 }
 $('#findDistrict').oninput=e=>{
  const q=e.target.value.toLowerCase().trim().replace('ragakhachi','arghakhanchi');
  const matches=districts.filter(d=>(d+' '+(npNames[d]||'')).toLowerCase().includes(q));
  field.replaceChildren(...matches.map(d=>new Option(ne&&npNames[d]||d,d)));
  panel.querySelector('[data-do=choose]').disabled=!matches.length;setTown(false);
 };
 field.onchange=()=>setTown(false);setTown(true);
}
let signups=true,accountsEnabled=false,readerEmail='',accountBusy=false;
async function readerRequest(action,data){
 const response=await fetch('/reader-auth/'+action,{
  method:action==='me'?'GET':'POST',cache:'no-store',mode:'same-origin',redirect:'error',
  headers:{'X-Arko-Reader':'1',...(data instanceof FormData?{}:{'Content-Type':'application/json'})},
  body:data instanceof FormData?data:data?JSON.stringify(data):undefined
 });
 if(!response.ok)throw response.status;
 const result=await response.json();
 if(result.control===true){location.assign('/control/#signed-in');return true}
 if(action==='apply'||action==='editor-application'){application=result;return}
 staffRole=result.role||'';readerName=result.username||'';application=result.application||null;
 readerEmail=result.email||'';
}
const roleNames={contributor:['Contributor','योगदानकर्ता'],reporter:['Reporter','संवाददाता'],editor:['Editor','सम्पादक'],senior_editor:['Senior editor','वरिष्ठ सम्पादक'],admin:['Admin','प्रशासक']};
let staffRole='',readerName='',application=null,accepting=false;
function membership(){
 const role=staffRole==='super_admin'?t('Super Admin','सुपर एडमिन'):staffRole?t(...roleNames[staffRole]):t('Reader','पाठक');
 return `<div class="memberCard"><b aria-hidden="true">${esc(readerName.slice(0,1).toUpperCase())}</b><div><strong>${esc(readerName)}</strong><small>${esc(readerEmail)}</small></div><span>${role}</span></div>
 <button class="primary" data-do="controlRoom">${svg('layers')} ${staffRole?t('Go to Control Room','नियन्त्रण कक्षमा जानुहोस्'):t('Request a newsroom role','न्यूजरूम भूमिकाका लागि आवेदन दिनुहोस्')}</button>
 <div class="memberActions"><button data-do="readerPassword">${t("Change password","पासवर्ड परिवर्तन")}</button><button data-do="readerLogout">${t('Sign out','लगआउट गर्नुहोस्')}</button></div>`;
}
function requestRole(){
 show(t('Apply for a role','भूमिकाका लागि आवेदन'),`<form class="locationForm" id="applyAccess" method="dialog">
 <label>${t('Role','भूमिका')}<select name="role">${applicationRoles.map(id=>`<option value="${id}">${t(...roleNames[id])}</option>`).join('')}</select></label>
 <div class="applicationFields"></div>
 <span role="alert" hidden></span>
 <button class="primary" type="submit">${t('Send application','आवेदन पठाउनुहोस्')}</button></form>`);
 const form=$('#applyAccess');
 configureRoleForm(form,t);
 form.onsubmit=e=>{
  e.preventDefault();
  changeReader('apply',new FormData(form),form);
 };
}


let googleEnabled=false,googleLibrary,googleGeneration=0;
function loadGoogle(){
 if(!googleLibrary)googleLibrary=new Promise((resolve,reject)=>{
  const script=document.createElement('script');
  script.src='https://accounts.google.com/gsi/client';
  script.async=true;script.referrerPolicy='no-referrer-when-downgrade';
  script.onload=()=>window.google?.accounts?.id?resolve(window.google.accounts.id):reject(503);
  script.onerror=()=>reject(503);
  document.head.append(script);
 }).catch(err=>{googleLibrary=null;throw err});
 return googleLibrary;
}
async function googlePost(action,data){
 const response=await fetch('/reader-auth/google/'+action,{method:'POST',mode:'same-origin',redirect:'error',
  cache:'no-store',headers:{'X-Arko-Reader':'1','Content-Type':'application/json'},body:JSON.stringify(data)});
 if(!response.ok)throw response.status;
 return response.json();
}
function googleMessage(status){
 if(status===409)return t('Username or account already in use.','यो नाम वा खाता प्रयोगमा छ।');
 if(status===403)return t('Access or registration is disabled.','प्रवेश वा दर्ता बन्द छ।');
 if(status===422)return t('Check your username or password.','प्रयोगकर्ता नाम वा पासवर्ड जाँच्नुहोस्।');
 if(status===401)return t('Start again with a verified Gmail account.','प्रमाणित Gmail खाताबाट फेरि प्रयास गर्नुहोस्।');
 return t('Google sign-in unavailable. Try password sign-in.','Google लगइन उपलब्ध छैन। पासवर्डबाट प्रयास गर्नुहोस्।');
}
function googleResult(result){
 if(result.control){location.assign('/control/#signed-in');return}
 if(result.next){
  const link=result.next==='link';
  show(link?t('Link Google account','Google खाता जोड्नुहोस्'):t('Choose a username','प्रयोगकर्ता नाम छान्नुहोस्'),`<form class="locationForm" id="googleFinish" method="dialog">
   <strong>${esc(result.email)}</strong>
   ${link?`<p class="hint">${t('An Arko account already exists. Confirm your Arko password once to link it. Never enter your Google password here.','खाता जोड्न एकपटक आफ्नो Arko पासवर्ड राख्नुहोस्। यहाँ Google को पासवर्ड नराख्नुहोस्।')}</p>
   <label>${t('Arko password','Arko पासवर्ड')}<input name="password" class="field" type="password" autocomplete="current-password" maxlength="256" required></label>`:
   `<label>${t('Username','प्रयोगकर्ता नाम')}<input name="username" class="field" autocomplete="username" minlength="3" maxlength="32" required></label>
   <small>${t('Use 3–32 letters, numbers, dots, underscores or hyphens.','३–३२ अक्षर, अङ्क, थोप्लो, अन्डरस्कोर वा हाइफन प्रयोग गर्नुहोस्।')}</small>`}
   <span role="alert" hidden></span>
   <button class="primary" type="submit">${link?t('Link and sign in','जोडेर लगइन गर्नुहोस्'):t('Create account','खाता खोल्नुहोस्')}</button>
   <button type="button" data-do="profile">${t('Back to Profile','प्रोफाइलमा फर्कनुहोस्')}</button></form>`);
  const form=$('#googleFinish');
  form.onsubmit=async e=>{
   e.preventDefault();
   const submit=form.querySelector('[type=submit]'),msg=form.querySelector('[role=alert]');
   if(submit.disabled)return;
   submit.disabled=true;
   const data=Object.fromEntries(new FormData(form));
   if(link)form.elements.password.value='';
   try{googleResult(await googlePost('finish',data))}
   catch(status){msg.hidden=false;msg.textContent=googleMessage(status);submit.disabled=status===401}
  };
  return;
 }
 readerEmail=result.email;readerName=result.username;application=result.application||null;
 if(route()==='notices')draw();
 if(panel.open)profile();
 toast(t('Signed in','लगइन भयो'));
}
async function renderGoogle(){
 const host=$('#googleButton');
 if(!host)return;
 // The local OAuth client uses localhost. Keep IP-based reading and bookmarks available.
 if(location.origin==='http://127.0.0.1:8031'){
  const link=document.createElement('a');
  link.href='http://localhost:8031/#login';
  link.className='primary';
  link.textContent=t('Open localhost for Google sign-in','Google ?????? ???? localhost ??????????');
  host.replaceChildren(link);
  return;
 }
 const generation=++googleGeneration;
 const active=()=>host.isConnected&&panel.open&&generation===googleGeneration;
 try{
  const sdk=await loadGoogle();
  if(!active())return;
  const config=await googlePost('start');
  if(!active())return;
  sdk.initialize({client_id:config.client_id,nonce:config.nonce,auto_select:false,
   callback:async ({credential})=>{
    if(!active()||!credential)return;
    try{googleResult(await googlePost('verify',{credential}))}
    catch(status){if(active()){host.textContent=googleMessage(status);host.role='alert'}}
   }});
  host.replaceChildren();
  sdk.renderButton(host,{type:'standard',theme:'outline',size:'large',shape:'pill',text:'continue_with',
   width:Math.min(400,Math.max(200,host.clientWidth-4))});
 }catch(status){if(active())host.textContent=googleMessage(status)}
}


function accountLinks(){
 const reader=googleEnabled?t('Sign in with password','पासवर्डबाट लगइन'):t('Sign in','लगइन गर्नुहोस्');
 return `<div class="loginChoices">
 ${readerEmail?membership():
 `${googleEnabled?'<div id="googleButton" aria-live="polite">Google…</div>':''}${googleEnabled&&!signups?'':`<button class="${googleEnabled?'':'primary'}" data-do="readerLogin" ${accountsEnabled?'':'disabled'}>${reader}</button>`}`}
 ${!accountsEnabled?`<small class="hint">${t('This edition is for guest reading. Sign in on the connected web app.','यो संस्करणमा पाहुनाका रूपमा पढ्न सकिन्छ। लगइन गर्न सर्भरमा जोडिएको वेब एप खोल्नुहोस्।')}</small>`:''}
 </div>`;
}
function readerForm(register=false){
 if(!accountsEnabled||accountBusy)return;
 const title=register?t('Create reader account','नयाँ खाता खोल्नुहोस्'):t('Sign in','लगइन गर्नुहोस्');
 show(title,`<form class="locationForm" id="readerAccess" method="dialog">
 ${register?`<label>${t('Username','प्रयोगकर्ता नाम')}<input class="field" name="username" autocomplete="username" minlength="3" maxlength="32" pattern="[a-zA-Z0-9][a-zA-Z0-9._\\x2d]{2,31}" required></label>`:''}
 <label>${register?'Gmail':t('Username or email','प्रयोगकर्ता नाम वा इमेल')}<input class="field" name="email" type="${register?'email':'text'}" autocomplete="${register?'email':'username'}" maxlength="254" required></label>
 <label>${t('Password','पासवर्ड')}<input class="field" type="password" name="password" autocomplete="${register?'new-password':'current-password'}" minlength="${register?12:1}" maxlength="256"  required></label>
 ${register?`<small>${t('Use at least 12 characters.','कम्तीमा १२ अक्षर राख्नुहोस्।')}</small>`:''}
 <small class="hint">${!register?t('Your account determines your access.','तपाईंको खाताअनुसार पहुँच दिइनेछ।'):t('Saved stories and interests stay in this browser.','सङ्ग्रह र रुचिहरू यही ब्राउजरमा रहन्छन्।')}</small>
 <span role="alert" hidden></span>
 <button class="primary" type="submit">${register?t('Email me a code','इमेलमा कोड पठाउनुहोस्'):t('Sign in','लगइन गर्नुहोस्')}</button>
 ${register?'':`<button type="button" data-do="forgot">${t('Forgot password?','पासवर्ड बिर्सनुभयो?')}</button>`}
 <button type="button" ${!signups&&!register?'disabled hidden':''} data-do="${register?'readerLogin':'readerRegister'}">${register?t('Already registered? Sign in','पहिले नै खाता छ? लगइन गर्नुहोस्'):t('Create reader account','नयाँ खाता खोल्नुहोस्')}</button>
 <button type="button" data-do="close">${t('Continue as guest','पाहुनाका रूपमा पढ्नुहोस्')}</button></form>`);
 const form=$('#readerAccess');
 form.onsubmit=e=>{
  e.preventDefault();
  if(accountBusy)return;
  const data=Object.fromEntries(new FormData(form));
  form.elements.password.value='';
  if(register){
   panel.close();
   verifyEmail({registration:data,translate:t,complete:account=>{
    readerEmail=account.email;readerName=account.username;application=null;
    if(route()==='notices')draw();
    profile();toast(t('Email verified. Account created.','इमेल प्रमाणित भयो। खाता खुल्यो।'));
   }});
  }else changeReader('login',data,form);
 };
 (register?form.elements.username:form.elements.email).focus();
}
async function changeReader(action,data,form){
 if(accountBusy||!accountsEnabled)return;
 accountBusy=true;
 const area=form||panel.querySelector('.loginChoices');
 area.querySelectorAll('button').forEach(b=>b.disabled=true);
 try{
  if(await readerRequest(action,data))return;
  if(route()==='notices')draw();
  if(action==='logout')window.google?.accounts?.id?.disableAutoSelect();
  if(panel.open&&area.isConnected)profile();
  toast((action==='apply'||action==='editor-application')?t('Application sent','आवेदन पठाइयो'):readerEmail?t('Signed in','लगइन भयो'):t('Signed out','लगआउट भयो'));
 }catch(err){
  if(err===412)form?.resetAgreement?.();
  const message=err===412?t('Terms changed. Please read and agree again.','सर्तहरू फेरिए। फेरि पढेर सहमति दिनुहोस्।'):err===413?t('Each document must be 5 MB or smaller.','प्रत्येक फाइल बढीमा ५ MB हुनुपर्छ।'):
   err===422&&action==='apply'?t('Check the four fields and document formats.','चारवटै विवरण र फाइलको प्रकार जाँच्नुहोस्।'):
   err===401&&(action==='apply'||action==='editor-application')?t('Sign in again.','फेरि लगइन गर्नुहोस्।'):
   err===401?t('Try your full email and password.','पूरा इमेल र पासवर्ड प्रयोग गर्नुहोस्।'):
   err===403?t('Access is pending approval or registration is closed.','अनुमोदन बाँकी छ वा दर्ता बन्द छ।'):
   err===409&&(action==='apply'||action==='editor-application')?t('An application is pending.','आवेदन समीक्षामा छ।'):
   err===409?t('Username or Gmail already registered.','प्रयोगकर्ता नाम वा Gmail दर्ता भइसकेको छ।'):

   err===422&&action==='register'?t('Use a Gmail address and a 3–32 character username with letters, numbers, dots, underscores or hyphens.','Gmail र ३–३२ अक्षरको प्रयोगकर्ता नाम राख्नुहोस्।'):
   err===422?t('Check your email and password.','इमेल र पासवर्ड जाँच्नुहोस्।'):
   t('Could not reach the account service. Try again.','खाता सेवामा सम्पर्क भएन। फेरि प्रयास गर्नुहोस्।');
  if(form&&panel.open&&form.isConnected){const alert=form.querySelector('[role=alert]');alert.textContent=message;alert.hidden=false}
  else toast(message);
 }finally{
  accountBusy=false;
  area.querySelectorAll('button').forEach(b=>b.disabled=false);
 }
}


function profile(){
 show(t('Profile','प्रोफाइल'),`<div class="locationForm">${accountLinks()}<div class="profileLinks">
 <a class="desktopSaved" href="#saved">${svg('bookmark')}<strong>${label.saved()} (${saved.length})</strong><span aria-hidden="true">›</span></a>
 <button data-do="settings"><svg viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.8"><path d="M3 7h5m4 0h9M3 17h10m4 0h4"/><circle cx="10" cy="7" r="2"/><circle cx="15" cy="17" r="2"/></svg><strong>${t('Settings','सेटिङहरू')}</strong><span aria-hidden="true">›</span></button>
 </div>
 <button data-do="credits">${t('Sources & credits','स्रोत र श्रेय')}</button></div>`);
 renderGoogle();
}
function photoCredits(){
 show(t('Sources & photo credits','स्रोत र तस्बिर श्रेय'),`<p>${t('Open a story for its source links. Photos illustrate the subject.','स्रोत हेर्न समाचार खोल्नुहोस्। तस्बिरहरू साङ्केतिक हुन्।')}</p>`+news.filter(s=>s.builtin).map(s=>`<div class="credit"><b>${esc(copy(s).title)}</b><br>${creditLine(credits[s.id+'.jpg'])}</div>`).join(''));
}
function toggleMark(id,like){
   const list=like?likes:saved,name=like?'likes':'saved',i=list.indexOf(id);
   if(i>=0)list.splice(i,1);else{list.unshift(id);learn(find(id),like?4:5)}store(name,list);
   toast(like?(i>=0?t('Like removed','हटाइयो'):t('Liked','मन पराइयो')):(i>=0?t('Removed from saved','सङ्ग्रहबाट हटाइयो'):t('Saved on this device','सुरक्षित गरियो')));
   if(['saved','liked'].includes(route()))draw();
   else{
    for(const el of document.querySelectorAll(like?'[data-do=like]':'[data-do=save]')){
     if(el.dataset.id===id)el.outerHTML=mark(find(id),like);
    }
    drawHeader();
   }
}
const downloading=new Set();
async function downloadPoster(s){
 if(downloading.has(s.id))return;
 downloading.add(s.id);
 toast(t('Saved · Preparing image…','सुरक्षित भयो · तस्बिर तयार हुँदैछ…'));
 try{
  const canvas=document.createElement('canvas'),item=copy(s);
  const im=s.images?.[0],src=s.builtin?'media/'+s.id+'.jpg':imageUrl(im?.url)?im.url:'';
  let photo=null;
  if(src){
   photo=new Image();photo.crossOrigin='anonymous';photo.referrerPolicy='no-referrer';photo.src=src;
   try{await photo.decode()}catch{photo=null}
  }
  await Promise.all([document.fonts.load('850 74px Nepali'),document.fonts.load('800 60px Manrope')]);
  const by=s.builtin?credits[s.id+'.jpg']?.author:im?.caption;
  const data={headline:item.title,summary:item.summary||'',location:ne?npNames[s.district]||s.district||'':s.district||'',
   date:ne&&nepaliDate(new Date(s.date))?.split(', ')[1]||date(s.date),credit:photo&&by?'Photo · '+by+(s.builtin?' / Unsplash':''):'',
   size:74,lift:24,zoom:100,x:42,y:5};
  let error=renderPoster(canvas,photo,data,false);
  if(error){data.summary='';error=renderPoster(canvas,photo,data,false)}
  while(error&&data.size>34){data.size-=8;error=renderPoster(canvas,photo,data,false)}
  if(error)throw Error(error);
  const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
  if(!blob)throw Error();

  const a=document.createElement('a');
  a.download='Arko-'+s.id+'.png';a.href=URL.createObjectURL(blob);
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  toast(src&&!photo?t('Saved · Download started without photo','सुरक्षित भयो · फोटो बिना डाउनलोड हुँदैछ'):t('Saved · Image download started','सुरक्षित भयो · तस्बिर डाउनलोड हुँदैछ'));
 }catch{toast(t('Bookmarked. Image unavailable. Tap Save to retry.','सुरक्षित भयो। तस्बिरका लागि फेरि थिच्नुहोस्।'))}
 finally{downloading.delete(s.id)}
}
async function share(id){
 const s=find(id||route().slice(6));if(!s)return;
 const link=new URL(href(s),location.href).href,title=copy(s).title;
 try{
  if(navigator.share)await navigator.share({title,url:link});
  else{await navigator.clipboard.writeText(link);toast(t('Link copied','लिङ्क प्रतिलिपि गरियो'))}
 }catch(e){if(e.name!=='AbortError'){show(t('Share this story','साझा गर्नुहोस्'),`<input class="field" readonly value="${esc(link)}">`);panel.querySelector('input').select()}}
}
function go(r){if(r===route()){draw();scrollTo(0,0)}else location.hash=r}
let returnTo='all',lastPage=route(),lastY=0,positions={};
history.scrollRestoration='manual';
addEventListener('hashchange',()=>{
 if(panel.open)panel.close();
 positions[lastPage]=lastY;
 if(!lastPage.startsWith('story/'))returnTo=lastPage;
 lastPage=route();draw();scrollTo(0,positions[lastPage]||0);main.focus({preventScroll:true});
});
addEventListener('scroll',()=>{lastY=scrollY;progress()},{passive:true});
document.addEventListener('click',e=>{
 const link=e.target.closest('a');
 if(link?.closest('#results'))learnSearch($('#query'));
 if(link?.closest('#noticeMatches'))learnSearch($('#noticeSearch'));
 if(link?.dataset.noticeId)learn(notices.find(n=>String(n.id)===link.dataset.noticeId),1);
 if(link&&panel.open&&!link.classList.contains('officeLink'))panel.close();
 if(link?.getAttribute('href')===location.hash)scrollTo(0,0);
 const el=e.target.closest('[data-do]');if(!el)return;
 const {do:k,id,index}=el.dataset;
 switch(k){
 case 'accent':
  panel.querySelectorAll('[data-do=accent]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.id===id)));
  break;
 case 'theme': dark=!dark;store('dark',dark);drawHeader();$('.tabs .mode').focus({preventScroll:true});break;

 case 'save':
   if(route()==='saved'){toggleMark(id,false);break}
   if(!saved.includes(id))toggleMark(id,false);
   downloadPoster(find(id));
   break;
 case 'like':toggleMark(id,true);break;
 case 'saved':case 'liked':go(k);break;
 case 'font':size=(size+1)%3;store('size',size);$('.prose').style.setProperty('--size',[1.18,1.36,1.58][size]+'rem');progress();break;
 case 'share':share(id);break;
 case 'search':search();break;

 case 'settings':place(true);break;
 case 'place':place();break;
 case 'resetLearning':{
   store('scores',{});clearTimeout(readTimer);readTimer=null;articleCounted=true;
   el.disabled=true;el.textContent=t('Learned interests cleared','सिकेका रुचि मेटाइयो');
   slide=0;draw();break}
 case 'choose':{
   if(!$('#ward').reportValidity())return;
   const settings=$('#interests'),oldArea=[near,radius,district,municipality,ward].join('|');
   radius=Number($('[data-choice=km]').value);store('radius',radius);
   noticeQuery='';district=$('[data-choice=district]').value;municipality=$('[data-choice=town]').value;ward=$('#ward').value?String(Number($('#ward').value)):'';
   store('district',district);store('municipality',municipality);store('ward',ward);
   if(settings){
    store('accent',panel.querySelector('[data-do=accent][aria-pressed=true]').dataset.id);
    ne=$('[data-choice=language]').value==='ne';store('ne',ne);
    store('interests',settings.value.trim());
    store('topics',Array.from(panel.querySelectorAll('[name=topic]:checked'),el=>el.value));
    store('learning',$('#learning').checked);
    sort=hasPreferences()||learning()?'personal':'top';slide=0;slideNo=0;
   }
   near=$('[data-choice=mode]').value==='near';store('near',near);
   if(settings&&oldArea===[near,radius,district,municipality,ward].join('|')){
    panel.close();draw();toast(t('Settings saved','सेटिङ सुरक्षित गरियो'));break
   }
   locationRequest++;origin=null;waiting=false;geoError=false;panel.close();
   go(near?'local':route()==='notices'?'notices':'local');break}
 case 'controlRoom':
  if(staffRole){location.assign('/control/#resume');break}
  if(accepting&&application?.status!=='pending'){requestRole();break}
  show(t('Control Room','नियन्त्रण कक्ष'),`<div class="loginChoices">
   <strong>${t('Reader','पाठक')} · ${esc(readerName)}</strong>
   ${application?`<p>${t(...roleNames[application.role])} · ${application.status==='pending'?t('Awaiting review','समीक्षामा'):t('Declined','अस्वीकृत')} ${esc(application.note)}</p>`:''}
   ${application?.status==='pending'?'':accepting?`<button class="primary" data-do="applyRole">${t('Apply for a role','भूमिकाका लागि आवेदन')}</button>`:`<p>${t('Applications are closed.','आवेदन बन्द छ।')}</p>`}
   <p>${t('Super Admin approval unlocks tools for your role.','सुपर एडमिनको स्वीकृतिपछि भूमिकाअनुसार काम गर्न सक्नुहुन्छ।')}</p></div>`);
  break;
 case 'submitNotice':if(readerEmail)submitNotice();else profile();break;
 case 'applyRole':requestRole();break;
 case 'readerPassword':case 'forgot':{
   panel.close();
   verifyEmail({email:k==='readerPassword'?readerEmail:'',translate:t,complete:()=>{
    readerName=readerEmail='';application=null;if(route()==='notices')draw();readerForm();
    toast(t('Password updated. Sign in again.','पासवर्ड परिवर्तन भयो। फेरि लगइन गर्नुहोस्।'));
   }});break}
 case 'readerLogin':readerForm();break;
 case 'readerRegister':readerForm(true);break;
 case 'readerLogout':changeReader('logout');break;
 case 'profile':profile();
  if(accountsEnabled&&readerEmail&&!accountBusy){const current=panel.querySelector('.loginChoices');readerRequest('me').then(()=>{if(current?.isConnected&&panel.open&&!accountBusy){current.outerHTML=accountLinks();renderGoogle()}}).catch(()=>{})}
  break;
 case 'pause':paused=!paused;ticker();break;
 case 'credits':photoCredits();break;
 case 'close':panel.close();break;
 case 'back':go(returnTo);break;
 case 'slide':slide=Number(index);draw();break;

 case 'retry':location.reload();break;
 }
});
panel.addEventListener('click',e=>{if(e.target===panel&&e.clientX!==0){const r=panel.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)panel.close()}});
document.addEventListener('keydown',e=>{
 if(e.key==='/'&&!document.querySelector('.verifyEmail[open]')&&!e.target.matches('input,textarea,select')&&!panel.open&&loaded&&!e.ctrlKey&&!e.metaKey){e.preventDefault();$('#homeQuery').focus()}
});
let start;
main.addEventListener('touchstart',e=>{start=e.target.closest('.hero')?e.touches[0]:null},{passive:true});
main.addEventListener('touchend',e=>{
 if(!start)return;
 const dx=e.changedTouches[0].clientX-start.clientX,dy=e.changedTouches[0].clientY-start.clientY;start=null;
 if(Math.abs(dx)>70&&Math.abs(dx)>Math.abs(dy)*1.5){if(dx>0)location.hash=href(leadItems()[slide]);else search()}
},{passive:true});
document.addEventListener('error',e=>{if(e.target.tagName==='IMG'&&!e.target.src.endsWith('mark.svg'))e.target.src='mark.svg'},true);
async function init(){
 try{
  const json=async file=>{const r=await fetch(file,{cache:'no-cache'});if(!r.ok)throw Error(file);return r.json()};
  let officePromise;
  loadOfficeLinks=()=>officePromise??=json('office-links.json').then(rows=>{
   for(const row of rows){
    officeTextCache.set(row,officeText(row));
    if(row[2]==='Local')districtAliases.set(row[4],row[1]);
   }
   officeLinks=rows;return rows;
  }).catch(err=>{officePromise=null;throw err});
  const [pack,photos]=await Promise.all([json('stories.json'),json('media/credits.json')]);
  credits=photos;
  const areas=await json('areas.json');areaProvince=areas.provinces;areaTowns=areas.towns;
  notices=await json('notices.json');
  const config=await json('reader-config.json').catch(()=>null);
  countOpens=config?.story_opens===true;
  accepting=config?.applications===true;
  signups=config?.password_signup!==false&&config?.readers!==false&&config?.usernames===true;
  accountsEnabled=config?.editor_docs===true&&config?.usernames===true&&config?.reader_auth===true&&window.isSecureContext;
  googleEnabled=accountsEnabled&&config?.google===true;
  if(accountsEnabled)await readerRequest('me').catch(()=>{});
  news=pack.map(s=>({...s,builtin:true}));
  const signup=route()==='register',openLogin=signup||route()==='login';
  if(openLogin)history.replaceState(null,'',location.pathname+location.search+'#all');
  loaded=true;draw();
  if(countOpens)json('/story-opens').then(data=>{
   opens=data;const box=$('#popular');if(box)box.innerHTML=mostRead();
  }).catch(()=>{});
  if(signup&&accountsEnabled&&signups&&!readerEmail)readerForm(true);else if(openLogin)profile();
  loadOfficeLinks().then(()=>{
   if($('#noticeMatches'))refreshNoticeMatches();
   if($('#query'))results();
  }).catch(()=>{});
  try{
   const remote=await json('reader-feed.json');
   if(Array.isArray(remote)&&remote.length){
    const extra=remote.filter(s=>s.status==='published'&&!s.is_demo&&!find(s.id)).map(s=>({...s,builtin:false,date:new Date(s.published_at*1000).toISOString()}));
    if(extra.length){news=extra.concat(news);draw()}
   }
  }catch{/* A static edition works independently of the newsroom. */}
 }catch(err){console.error(err);main.innerHTML='<div class="empty"><h2>Unable to open this edition</h2><p>Check your connection and try again.</p><button class="primary" data-do="retry">Retry</button></div>'}
}
init();

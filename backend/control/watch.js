'use strict';
const watchPath='/newsroom/notices/watch';
let watchTimer, watchState, watchUser, watchSeq=0;
function startInbox(){
 clearTimeout(watchTimer);
 watchSeq++;
 if(watchUser!==identity){watchUser=identity;watchState=null}
 if(!identity||['admin','super_admin'].includes(identity.role))return;
 paintBadge();
 if(page!=='inbox')watchTimer=setTimeout(refreshInbox,500);
}
function inboxLayout(){
 return `<article class="inbox"><h1>Notice inbox</h1>
 <p>Track government listings. The first check records existing links. Later checks flag links appearing for the first time, including older items an office adds back.</p>
 <div class="actions"><button id="scanAll" class="primary">Check all websites</button>
 ${identity.role.endsWith('editor')?'<button id="scheduleWatch" class="outline" disabled>Automatic checks</button>':''}
 <button id="notifyWatch" class="outline">Browser alerts</button></div>
 <p id="watchStatus" role="status">Loading websites…</p>
 <input type="search" id="watchSearch" aria-label="Search notices and offices" placeholder="Search notices, offices or websites">
 <div id="watchResults"></div></article>`;
}
function storageKey(k){return 'arko.watch.'+identity.email+'.'+k}
function pref(k){try{return localStorage.getItem(storageKey(k))||''}catch{return ''}}
function rememberWatch(k,v){localStorage.setItem(storageKey(k),v)}
function unseen(){
 const seen=new Set(JSON.parse(pref('seen')||'[]'));
 return (watchState?.sites||[]).flatMap(s=>s.alerts.filter(n=>!seen.has(n.url)).map(n=>({...n,site:s}))).sort((a,b)=>b.detected-a.detected);
}
function paintBadge(){
 const tab=get('[data-action="inbox"]');
 if(tab)tab.textContent='Notice inbox'+(unseen().length?' ('+unseen().length+')':'');
}
function displayTime(t){return new Date(t*1000).toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Kathmandu'})}
function watchRow(n,s,fresh){
 return `<div class="watchRow"><div>${fresh?`<small>${esc(s.office)} · Detected ${displayTime(n.detected)}</small>`:''}
 <a target="_blank" rel="noopener noreferrer" href="${esc(n.url)}">${esc(n.title)} ↗</a></div>
 <button class="outline" data-draft-link="${esc(n.url)}" data-site="${esc(s.key)}">Prepare draft</button>
 ${fresh?`<button data-dismiss="${esc(n.url)}">Mark read</button>`:''}</div>`;
}
function paintInbox(){
 paintBadge();
 if(!watchState||!get('#watchResults'))return;
 const {sites,busy,enabled}=watchState, q=get('#watchSearch').value.trim().toLowerCase();
 const matches=(s,n)=>[s.office,s.url,n?.title,n?.url].join(' ').toLowerCase().includes(q);
 const alerts=unseen().filter(n=>matches(n.site,n));
 const expanded=new Set([...view.querySelectorAll('details[open]')].map(el=>el.dataset.office));
 get('#scanAll').disabled=busy;
 const schedule=get('#scheduleWatch');
 if(schedule){schedule.disabled=false;schedule.textContent=enabled?'Pause automatic checks':'Check every 30 minutes'}
 get('#notifyWatch').textContent=pref('notify')==='yes'?'Mute browser alerts':'Enable browser alerts';
 get('#watchStatus').textContent=(busy?'Checking websites… ': 'Checks run at most once per 15 minutes. ')+(enabled?'Automatic checks on while server runs. ':'Automatic checks off. ')+'Browser alerts require an open, signed-in tab.';
 get('#watchResults').innerHTML=`<h2>Unread · ${alerts.length}</h2>`+
 (alerts.map(n=>watchRow(n,n.site,true)).join('')||'<p>No unread links match this view.</p>')+
 `<h2>Government websites</h2><p>Expand a website to see links missing from the board. Some websites show only highlighted items. Times are in Nepal time.</p>`+
 sites.map(s=>{
  const rows=s.latest.filter(n=>matches(s,n));
  if(!matches(s)&&!rows.length)return '';
  const count=unseen().filter(n=>n.site===s).length;
  return `<details data-office="${esc(s.key)}" ${expanded.has(s.key)||q?'open':''}>
  <summary>${esc(s.office)} ${count?`<b>${count} unread</b>`:''}
  <small>${s.failed?'Check failed · ':''}${s.success?'Last success '+displayTime(s.success):'No successful check yet'} · ${rows.length} links</small></summary>
  <a target="_blank" rel="noopener noreferrer" href="${esc(s.url)}">Open official website ↗</a>
  ${rows.map(n=>watchRow(n,s,false)).join('')}</details>`;
 }).join('');
}
async function refreshInbox(){
 if(!identity||['admin','super_admin'].includes(identity.role))return;
 clearTimeout(watchTimer);
 const seq=++watchSeq;
 try{
  const data=await api(watchPath);
  if(seq!==watchSeq)return;
  watchState=data;paintInbox();
  const fresh=unseen().filter(n=>n.detected>Number(pref('last')||0));
  if(fresh.length&&pref('notify')==='yes'&&window.Notification?.permission==='granted'){
   const note=new Notification('Arko Update · '+fresh.length+' new links',{body:fresh[0].site.office,tag:'arko-watch'});
   note.onclick=()=>window.focus();
   rememberWatch('last',String(fresh[0].detected));
  }
 }catch(err){if(get('#watchStatus'))get('#watchStatus').textContent=err.message}
 finally{if(seq===watchSeq)watchTimer=setTimeout(refreshInbox,watchState?.busy?3000:60000)}
}
document.addEventListener('input',e=>{if(e.target.id==='watchSearch')paintInbox()});
document.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(!b||page!=='inbox'||!b.closest('.inbox'))return;
 run(async()=>{
  if(b.id==='notifyWatch'){
   if(pref('notify')==='yes')rememberWatch('notify','');
   else{
    if(!window.Notification||await Notification.requestPermission()!=='granted')throw Error('Browser notifications unavailable. The inbox badge still works.');
    rememberWatch('last',String(Math.floor(Date.now()/1000)));rememberWatch('notify','yes');
   }
   paintInbox();
  }else if(b.id==='scheduleWatch'||b.id==='scanAll'){
   await api(watchPath+(b.id==='scanAll'?'/check':'/schedule?enabled='+!watchState.enabled),'POST');
   await refreshInbox();
  }else if(b.dataset.dismiss){
   const seen=JSON.parse(pref('seen')||'[]');
   rememberWatch('seen',JSON.stringify([...seen,b.dataset.dismiss].slice(-2500)));paintInbox();
  }else if(b.dataset.draftLink){
   const site=watchState.sites.find(s=>s.key===b.dataset.site);
   const row=[...site.alerts,...site.latest].find(n=>n.url===b.dataset.draftLink);
   await openPage('notices','official');
   const fields=get('#noticeImport').elements;
   fields.source.value=site.key;
   fields.source.dispatchEvent(new Event('change',{bubbles:true}));
   fields.url.value=row.url;fields.title.value=row.title;
   message('Link and headline copied. Verify the office, coverage and topic, then import the original text or file.');
  }
 });
});

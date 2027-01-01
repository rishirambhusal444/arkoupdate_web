'use strict';
let checkTimer;
const get = sel => document.querySelector(sel);
const view=get('#view'), statusBox=get('#status');
let identity=null, page='login', records=[], pending=false;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const names={bulk:'Import notices',posters:'Poster editor',terms:'Role agreements',local:'Local',national:'National',international:'International',ne:'Nepali',en:'English',applications:'Role applications',apply:'Apply for a role',reader:'Reader',admin:'Admin',settings:'Sign-up settings',permissions:'Roles & permissions',super_admin:'Super Admin',senior_editor:'Senior editor',editor:'Editor',contributor:'Contributor',reporter:'Reporter',
 login:'Sign in', register:'Apply as a reporter', users:'Team access',newUser:'Reader sign-up',mine:'My stories',write:'New story',queue:'News review queue',noticeQueue:'Notice review queue',publishedMine:'Published by me',returnedMine:'Returned / declined by me',overview:'Overview',operations:'Backups & releases',inbox:'Notice inbox',notices:'Notice desk'};
const btn=(action,name=names[action],cls='',id='')=>`<button type="button" data-action="${action}" data-id="${esc(id)}" class="${cls}">${esc(name)}</button>`;
const input=(name,label,value='',type='text',extra='required')=>`<label>${label}<input name="${name}" type="${type}" value="${esc(value)}" ${extra}></label>`;
const area=(name,label,value='',opts='required')=>`<label>${label}<textarea name="${name}" ${opts}>${esc(value)}</textarea></label>`;
const select=(name,label,options,value)=>`<label>${label}<select name="${name}">${options.map(k=>`<option value="${esc(k)}" ${k===value?'selected':''}>${esc(names[k]||k)}</option>`).join('')}</select></label>`;
const check=(name,label,value)=>`<label class="check"><input type="checkbox" name="${name}" ${value?'checked':''}>${label}</label>`;
const submit=(text,action='',cls='primary')=>`<button class="${cls}" type="submit" value="${action}">${text}</button>`;
const group=(...content)=>`<div class="pair">${content.join('')}</div>`;
const actions=(...content)=>`<div class="actions">${content.join('')}</div>`;
const heading=(title,detail='')=>`<h1>${esc(title)}</h1><p>${esc(detail)}</p>`;
const profile=u=>input('display_name','Full name',u.display_name,'text','required minlength="2"')+group(input('district','District (optional)',u.district,'text','minlength="2"'),input('organization','Organization (optional)',u.organization,'text',''));
const credentials=login=>input('email','Email','','email','required autocomplete="username"')+input('password','Password'+(login?'':' · 12 characters minimum'),'','password',login?'required autocomplete="current-password"':'required minlength="12" autocomplete="new-password"');
function message(text='',error=false){
 statusBox.textContent=text;statusBox.className=error?'err':'';
 if(text)statusBox.scrollIntoView({block:'nearest'});
}
async function api(path,method='GET',data){
 const headers={'Content-Type':'application/json'};
 if(identity)headers.Authorization='Bearer '+identity.token;
 if(data instanceof FormData)delete headers['Content-Type'];
 const res=await fetch(path,{method,headers,cache:'no-store',body:data instanceof FormData?data:JSON.stringify(data)});
 const result=await res.json();
 if(!res.ok){
  if(res.status===401&&identity){identity=null;records=[];await openPage('login')}
  const detail=result.detail;
  throw Error(Array.isArray(detail)?detail.map(d=>d.loc.slice(1).join(' ')+' · '+d.msg).join(' / '):detail||'Service unavailable');
 }
 return result;
}
const isManager=role=>['super_admin','admin'].includes(role);
const rights={
 reader:'Read news and notices. Save stories and choose interests on this device.',
 contributor:'Create stories and notices, then submit them for independent editorial review.',
 reporter:'Create local news and notices, then submit them for independent editorial review.',
 editor:'Review news and notices. Publish local stories and non-federal notices. Return or decline submissions with feedback. Cannot review own work.',
 senior_editor:'Review news and notices. Publish local, national and international stories and federal notices. Return or decline submissions with feedback. Cannot review own work.',
 admin:'View staff accounts and suspend or reactivate editorial staff. News and notice decisions belong to editors.',
 super_admin:'Review role applications, manage accounts and agreements, and control sign-up settings. News and notice decisions belong to editors.'
};
function permissions(){
 return heading('Roles & permissions','One login opens the tools assigned to each account.')+`<div class="rights">${Object.entries(rights).map(([role,description])=>`<article><h2>${names[role]}</h2><p>${description}</p></article>`).join('')}</div>`;
}
function roleAgreements(){
 const choice=records.find(r=>r.role===selectedAgreement)||records[0];
 return `<form id="roleTerms">
 ${heading('Role agreements','Edit the wording applicants accept. Earlier applications keep the version they accepted.')}
 ${select('role','Role',applicationRoles,choice.role)}
 <small>Current version · ${esc(choice.version)}</small>
 <input type="hidden" name="version" value="${esc(choice.version)}">
 ${area('en','Agreement text · English',choice.en,'required minlength="10" maxlength="6000" rows="8"')}
 ${area('ne','सम्झौताका सर्तहरू · नेपाली',choice.ne,'required minlength="10" maxlength="6000" rows="8" lang="ne"')}
 <p>Check that both versions have the same meaning. Saving applies to new submissions immediately.</p>
 ${actions(submit('Save new version'),btn('previewTerms','Preview','outline'))}</form>`;
}
let selectedAgreement='contributor';
function settings(){
 return `<form id="settings">${heading('Sign-up settings','Only Super Admin can change these settings. Existing accounts keep their access.')}
 ${check('readers','Allow new reader accounts',records.readers)}
 ${check('applications','Accept role applications for review',records.applications)}
 <p>New readers cannot publish. Only Super Admin can grant a new role after reviewing identity details.</p>
 ${actions(submit('Save settings'))}</form>`;
}
function account(u={}){
 if(!u.id)return `<article>${heading('Reader sign-up','Readers enter their own username, Gmail and password, then verify the email code. Never ask for a password or code.')}
 <a href="/#register" target="_blank" rel="noopener">Open reader registration ↗</a></article>`;
 const editable=identity.role==='super_admin'&&u.role!=='reader';
 return `<form id="user" data-id="${esc(u.id)}" data-role="${esc(u.role)}" data-verified="${u.verified}">
 ${heading('Manage account',u.username+' · '+u.email)}
 <strong>${names[u.role]}</strong><p>${rights[u.role]}</p>
 ${editable?profile(u)+check('verified','Verified',u.verified):''}
 ${check('active','Active',u.active)}
 <p>Clear Active to suspend access. Role changes require a reviewed application.</p>
 ${actions(submit('Save account'),btn('users','Cancel'))}</form>`;
}
function applications(){
 return `<div class="reviewTitle"><h1>Role applications</h1><span>${records.length} pending</span></div>`+
 (records.length?`<div class="roleReview"><aside><input id="appSearch" type="search" aria-label="Search applicants" placeholder="Search applicants"><div id="appQueue"></div></aside><section id="appDetail" aria-live="polite"></section></div>`:'<p class="blank">No applications awaiting review.</p>');
}
function setupApplications(){
 const field=get('#appSearch'),queue=get('#appQueue'),detail=get('#appDetail');
 let selected=null;
 const name=r=>r.display_name||r.username||r.email;
 const badge=r=>`<span class="appBadge">${esc(name(r).trim().split(/\s+/).slice(0,2).map(v=>v[0]).join('').toUpperCase())}</span>`;
 const when=r=>new Date(r.created*1000).toLocaleString('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'});
 function refresh(){
  const q=field.value.trim().toLowerCase();
  const rows=records.filter(r=>[name(r),r.username,r.email,names[r.role]].join(' ').toLowerCase().includes(q));
  const current=rows.find(r=>r===selected)||rows[0];
  queue.innerHTML=rows.map(r=>`<button type="button" aria-pressed="${r===current}" data-app="${esc(r.id)}">${badge(r)}<span><strong>${esc(name(r))}</strong><small>${esc(names[r.role])} · ${when(r)}</small></span><span>›</span></button>`).join('')||'<p>No matching applicants.</p>';
  if(selected!==current)selectApplicant(current);
 }
 function selectApplicant(r){
  selected=r;
  for(const b of queue.querySelectorAll('[data-app]'))b.setAttribute('aria-pressed',String(b.dataset.app===r?.id));
  if(!r){detail.replaceChildren();return}
  detail.innerHTML=`<div class="appIdentity">${badge(r)}<div><h2>${esc(name(r))}</h2><small>${esc(r.email)}</small></div><b>${esc(names[r.current_role])} → ${esc(names[r.role])}</b></div>
  <div class="privateReview">${r.documents?'Loading application…':'Documents missing. Ask for a new application when declining.'}</div>
  <form data-application="${esc(r.id)}">
   ${r.documents?check('checked','I verified the applicant’s identity.',false):''}
   <label>Note to applicant<textarea name="note" rows="2" maxlength="500" placeholder="Reason for declining (required if declined)"></textarea></label>
   ${actions(submit('Decline','rejected','outline'),r.documents?submit('Approve as '+esc(names[r.role]),'approved'):'')}
  </form>`;
  if(!r.documents)return;
  const box=detail.querySelector('.privateReview'),form=detail.querySelector('form');
  const approve=form.querySelector('[value=approved]'),verified=form.elements.checked;
  approve.disabled=verified.disabled=true;
  verified.onchange=()=>{approve.disabled=!verified.checked};
  api('/admin/applications/'+encodeURIComponent(r.id)+'/evidence/details').then(item=>{
   if(!box.isConnected)return;
   box.innerHTML=`<dl><dt>Address</dt><dd>${esc(item.address)}</dd><dt>Purpose</dt><dd>${esc(item.purpose)}</dd></dl>
   <div class="appDoc"><strong>Citizenship document</strong>${btn('photo','View privately','outline',r.id)}</div>
   <div class="appDoc"><strong>Role agreement</strong><small>${item.accepted_at?'✓ Accepted · '+esc(item.terms_version):'Signed document'}</small>${btn('agreement',item.accepted_at?'View terms':'View copy','outline',r.id)}</div>`;
   verified.disabled=false;
  }).catch(()=>{if(box.isConnected)box.textContent='Private details unavailable. Refresh to try again.'});
 }
 field.oninput=refresh;
 queue.onclick=e=>{
  const b=e.target.closest('[data-app]');
  if(!b||pending)return;
  const r=records.find(a=>a.id===b.dataset.app);
  if(r!==selected)selectApplicant(r);
  if(matchMedia('(max-width:760px)').matches)detail.scrollIntoView({block:'start'});
 };
 refresh();
}
async function viewEvidence(id,action){
 const response=await fetch('/admin/applications/'+encodeURIComponent(id)+'/evidence/'+action,{headers:{Authorization:'Bearer '+identity.token},cache:'no-store'});
 if(!response.ok)throw Error('Document unavailable.');
 const blob=await response.blob(),popup=document.createElement('dialog');
 popup.className='documentPreview';
 popup.innerHTML='<div class="appIdentity"><h2></h2><button type="button" class="outline">Close</button></div>';
 popup.querySelector('h2').textContent=action==='photo'?'Citizenship document':'Role agreement';
 let url;
 if(blob.type==='application/json'){
  const info=JSON.parse(await blob.text()),text=document.createElement('p');
  text.textContent=[info.version+' · '+new Date(info.accepted_at*1000).toLocaleString(),...info.text].join('\n\n');
  popup.append(text);
 }else{
  if(!['image/jpeg','image/png','application/pdf'].includes(blob.type))throw Error('Unsupported file.');
  const preview=document.createElement(blob.type==='application/pdf'?'iframe':'img');
  preview.title='Private document';url=URL.createObjectURL(blob);preview.src=url;
  popup.append(preview);
 }
 document.body.append(popup);
 popup.querySelector('button').onclick=()=>popup.close();
 popup.onclose=()=>{popup.remove();if(url)URL.revokeObjectURL(url)};
 popup.showModal();
}
function apply(){
 const prev=records;
 const summary=prev?`<article><strong>${names[prev.role]} · ${esc(prev.status)}</strong><p>${esc(prev.note)}</p></article>`:'';
 if(prev?.status==='pending')return heading('Role application','Your current access stays the same during review.')+summary;
 return summary+`<form id="applyRole">${heading('Apply for a role','Only Super Admin reviews your application.')}
 ${select('role','Requested role',applicationRoles.filter(k=>k!==identity.role))}
 <div class="applicationFields"></div>
 ${submit('Send application')}</form>`;
}

function users(){
 const pending=records.filter(u=>u.role!=='reader'&&u.active&&!u.verified);
 return heading('Team access',records.length+' accounts   ·   '+pending.length+' pending verification   ·   '+records.filter(u=>!u.active).length+' suspended')+
 group(input('filter','Find people','','search','placeholder="Name, email, district or role"'),select('status','Account status',['All','Pending','Active','Suspended']))+
 [...records].sort((a,b)=>Number(a.verified)-Number(b.verified)).map(u=>{
  const status=!u.active?'Suspended':(u.role==='reader'||u.verified)?'Active':'Pending';
  return `<article data-status="${status}" class="user"><div><h3>${esc(u.display_name||u.username)}</h3><p>${esc([u.display_name&&u.username,u.email,u.district,u.organization].filter(Boolean).join(' · '))}</p></div>
   <span>${names[u.role]}</span><b>${status}</b>${(u.role==='super_admin'||u.email===identity.email||(u.role==='admin'&&identity.role!=='super_admin'))?'<small>Protected</small>':btn('editUser','Manage','outline',u.id)}</article>`;
 }).join('');
}
function myStories(){
 return heading('My stories','Only published articles appear in the reader.')+(records.map(s=>
  `<article><div class="overline">${esc([{draft:'Draft',submitted:'Awaiting editor review',returned:'Changes requested',rejected:'Declined',published:'Published'}[s.status]||s.status,s.scope,s.district,s.event_time].filter(Boolean).join(" · "))}</div><h2>${esc(s.title)}</h2>
  <p>${esc(s.summary)}</p>
  ${s.status==='submitted'?'<p class="reviewStatus">Your story is in the News review queue. An editor will check its facts, sources and presentation before publishing or requesting changes.</p>':''}
  ${s.review_note?`<blockquote><strong>Editor feedback</strong><br>${esc(s.review_note)}</blockquote>`:''}
  ${s.status==='returned'?'<p>Update the story using the feedback, then send it for review again.</p>':''}
  ${identity.role.includes('editor')?btn('posters','Edit poster','outline',s.id):''}
  ${['draft','returned'].includes(s.status)?actions(btn('editStory','Edit draft','outline',s.id),btn('submitStory','Send for review','primary',s.id)):'' }
  </article>`).join('')||'<p class="blank">Start a new story to create your first draft.</p>');
}
const paragraphs=body=>body.split(/\n+/).map(x=>x.trim()).filter(Boolean);
function photoRow(im,body){
 const pos=im.after??0;
 return `<div class="photoRow" data-url="${esc(im.url)}">
 <img src="${esc(im.url.startsWith('/story-images/')?'/mark.svg':im.url)}" alt="${esc(im.alt)}">
 <div><select aria-label="Photo position">${positions(body,pos)}</select>
 <input aria-label="Caption and credit" maxlength="500" placeholder="Caption and credit" value="${esc(im.caption)}">
 <input aria-label="Image description" maxlength="500" placeholder="Describe this image" value="${esc(im.alt)}"></div>
 <button type="button" data-remove aria-label="Remove photo">×</button></div>`;
}
function positions(body,pos){
 const count=paragraphs(body).length;
 return '<option value="0">Cover</option>'+Array.from({length:count},(_,i)=>`<option value="${i+1}" ${pos===i+1?'selected':''}>After paragraph ${i+1}</option>`).join('')+(pos>count?'<option value="" selected>Choose placement</option>':'');
}
function write(s={}){
 const place=s.place||{},scope=s.scope||'local',body=s.body||'';
 return `<form id="draft" class="storyComposer" data-id="${esc(s.id)}">
 <section>${heading(s.id?'Edit story':'Write a story',s.review_note||'Creation time is saved automatically. Include event details in the story.')}
 ${input('title','Headline',s.title,'text','required minlength="5" maxlength="200"')}
 ${area('summary','Summary',s.summary,'required minlength="10" maxlength="600" rows="2"')}
 ${area('body','Full story',body,'required minlength="20" maxlength="30000" rows="8"')}
 <small>Start a new line for each paragraph.</small>
 <h2>Story photos</h2><p>Choose a cover or place photos between paragraphs. Up to 8 photos.</p>
 <div class="photos">${(s.images||[]).map((im,i)=>photoRow({...im,after:im.after??(i?paragraphs(body).length:0)},body)).join('')}</div>
 <div class="actions"><label class="outline upload">+ Add photos<input type="file" accept="image/png,image/jpeg,image/webp" multiple></label>
 <button type="button" data-link class="outline">Add photo link</button></div></section>
 <aside><h2>Distribution</h2>
 ${select('scope','Suggested coverage',['local','national','international'],scope)}
 <p>Editors confirm where your story appears.</p>
 ${group(input('category','Category',s.category,'text','required minlength="2" maxlength="60"'),select('language','Language',['ne','en'],s.language||'ne'))}
 <div class="localFields" ${scope==='local'?'':'hidden'}>
 ${input('district','District',s.district,'text',scope==='local'?'required minlength="2"':'')}
 ${group(input('municipality','Municipality',place.municipality,'text',''),input('ward','Ward',s.ward,'text',''))}
 <h2>Story location</h2>
 <p>Optional. Only share a public event location. Readers can see the approximate location.</p>
 <button type="button" class="outline" data-gps>${place.lat!=null?'Remove location':'Use current location'}</button>
 <p role="status" data-geo>${place.lat!=null?'Event location attached.':''}</p></div>
 <h2>Sources</h2>
 ${input('source','Source or attribution',s.source,'text','required minlength="5" maxlength="2000"')}
 ${area('references','Source links (optional)',(s.references||[]).map(x=>x.url+' | '+x.title).join('\n'),'rows="2" placeholder="One HTTPS link per line"')}
 <div class="actions">${submit('Save draft')}${btn('mine','Cancel')}</div>
 <p>Send the saved draft for review from My stories.</p></aside></form>`;
}
async function compressedPhoto(file){
 if(file.size>12*1024*1024||!['image/jpeg','image/png','image/webp'].includes(file.type))throw Error('Use a JPG, PNG or WebP up to 12 MB.');
 const bitmap=await createImageBitmap(file);
 const canvas=document.createElement('canvas'),scale=Math.min(1,1600/Math.max(bitmap.width,bitmap.height));
 canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
 const ctx=canvas.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);
 ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);bitmap.close();
 const data=canvas.toDataURL('image/jpeg',.82);
 if(data.length>2000000)throw Error('Choose a smaller photo.');
 return data;
}
async function showPrivatePhotos(){
 for(const img of view.querySelectorAll('[data-url^="/story-images/"] img')){
  const path=img.parentElement.dataset.url;
  if(!/^\/story-images\/[0-9a-f-]{36}$/.test(path))continue;
  try{
   const r=await fetch(path,{headers:{Authorization:'Bearer '+identity.token},cache:'no-store'});
   if(!r.ok)throw Error();
   const blob=await r.blob();
   if(!img.isConnected)continue;
   const url=URL.createObjectURL(blob);
   img.onload=img.onerror=()=>URL.revokeObjectURL(url);img.src=url;
  }catch{img.alt='Photo unavailable'}
 }
}
function setupComposer(form,story){
 const f=form.elements,photos=form.querySelector('.photos'),file=form.querySelector('[type=file]');
 const gps=form.querySelector('[data-gps]'),status=form.querySelector('[data-geo]');
 form.point=story?.place?.lat!=null?{lat:story.place.lat,lon:story.place.lon}:null;
 function resetPoint(){
  form.point=null;gps.textContent='Use current location';status.textContent='';
 }
 f.scope.onchange=()=>{
  const local=f.scope.value==='local';
  form.querySelector('.localFields').hidden=!local;
  f.district.required=local;
  for(const el of [f.district,f.ward,f.municipality])el.disabled=!local;
  if(!local)resetPoint();
 };
 f.scope.onchange();
 const districts=document.createElement('datalist');
 districts.id='storyDistricts';form.append(districts);f.district.setAttribute('list',districts.id);
 fetch('/areas.json').then(r=>r.json()).then(areas=>{
  const choices=Object.keys(areas.provinces).sort();
  for(const district of choices)districts.append(new Option(district,district));
  f.district.onchange=()=>{
   const match=choices.find(d=>d.toLowerCase()===f.district.value.trim().toLowerCase());
   if(match)f.district.value=match;
  };
 }).catch(()=>{});
 gps.onclick=()=>{
  if(form.point)return resetPoint();
  const fail=()=>{status.textContent='Location unavailable. You can still save by district.';gps.disabled=false};
  if(!navigator.geolocation)return fail();
  gps.disabled=true;status.textContent='Locating…';
  navigator.geolocation.getCurrentPosition(({coords})=>{
   gps.disabled=false;
   if(!form.isConnected||f.scope.value!=='local')return;
   form.point={lat:+coords.latitude.toFixed(3),lon:+coords.longitude.toFixed(3)};
   status.textContent='Approximate location attached. Confirm your district before saving.';
   gps.textContent='Remove location';
  },fail,{timeout:12000,maximumAge:30000});
 };
 function add(url){
  if(photos.children.length>=8)throw Error('Up to 8 photos per story.');
  const after=photos.children.length?paragraphs(f.body.value).length:0;
  photos.insertAdjacentHTML('beforeend',photoRow({url,after},f.body.value));
 }
 photos.onclick=e=>{if(e.target.matches('[data-remove]'))e.target.closest('.photoRow').remove()};
 f.body.oninput=()=>photos.querySelectorAll('select').forEach(el=>{
  const pos=el.value===''?Infinity:Number(el.value);el.innerHTML=positions(f.body.value,pos);
 });
 file.onchange=async()=>{
  const files=[...file.files];file.disabled=form.querySelector('[type=submit]').disabled=true;
  try{
   if(photos.children.length+files.length>8)throw Error('Up to 8 photos per story.');
   for(const item of files)add(await compressedPhoto(item));
  }catch(e){message(e.message,true)}
  finally{file.value='';file.disabled=form.querySelector('[type=submit]').disabled=false}
 };
 form.querySelector('[data-link]').onclick=()=>{
  const raw=prompt('HTTPS photo link');
  if(!raw)return;
  try{
   const url=new URL(raw);
   if(url.protocol!=='https:'||url.username||url.password)throw Error('Enter a public HTTPS photo URL.');
   add(url.href);
  }catch(e){message(e.message,true)}
 };
}
function collectPhotos(form){
 const images=Array.from(form.querySelectorAll('.photoRow'),row=>{
  const [caption,alt]=row.querySelectorAll('input'),position=row.querySelector('select').value;
  if(position==='')throw Error('Choose the paragraph for every photo.');
  return {url:row.dataset.url,caption:caption.value,alt:alt.value,after:Number(position)};
 });
 if(images.filter(im=>!im.after).length>1)throw Error('Choose just one cover. Place other photos after a paragraph.');
 return images;
}
function reviewBody(s){
 const lines=paragraphs(s.body);
 const photos=n=>s.images.filter((im,i)=>(im.after??(i?lines.length:0))===n).map(im=>
  `<figure data-url="${esc(im.url)}"><img class="reviewPhoto" src="${esc(im.url.startsWith('/')?'/mark.svg':im.url)}" alt="${esc(im.alt)}"><figcaption>${esc(im.caption)}</figcaption></figure>`).join('');
 return photos(0)+lines.map((text,i)=>`<div class="copy">${esc(text)}</div>`+photos(i+1)).join('');
}
function review(){
 return heading('Review queue',records.length+' awaiting review')+(records.map(s=>
  `<article class="review"><div class="overline">${esc([s.author,s.scope,s.district,s.place?.municipality,s.ward&&'Ward '+s.ward,s.category,s.event_time].filter(Boolean).join(' · '))}</div>
   <h2>${esc(s.title)}</h2><strong>${esc(s.summary)}</strong>${reviewBody(s)}
   <p>Source · ${esc(s.source)}</p>${s.place?.lat!=null?`<p>Location · ${esc(s.place.lat)}, ${esc(s.place.lon)}</p>`:''}
   ${s.references.filter(x=>x.url.startsWith('https://')).map(x=>`<p><a target="_blank" rel="noreferrer" href="${esc(x.url)}">${esc(x.title||x.caption||x.alt)} ↗ ${esc(new URL(x.url).hostname)}</a></p>`).join('')}
   ${btn('posters','Edit poster','outline',s.id)}
   ${s.own?'<p>Another editor must review your story.</p>':`<form data-review="${s.id}">
   ${area('reason','Review note · required for every decision','','required minlength="5" maxlength="2000"')}
   ${group(select('importance','Importance · 5 highest',[1,2,3,4,5],1),select('breaking_hours','Breaking hours · 0 off',[0,1,2,3,6,12,24],0))}
   ${actions(submit('Return for changes','return','outline'),submit('Reject','reject','outline'),s.scope==='local'?submit('Publish locally','local'):'',identity.role==='senior_editor'?submit('Publish nationally','national')+submit('Publish internationally','international'):'')}</form>`}</article>`
 ).join('')||'<p class="blank">All caught up. New submissions will appear here.</p>');
}

function reviewWorkbench(kind='news'){
 const notice=kind==='notice', title=notice?'Notice review queue':'News review queue';
 return `<div class="workHeader">${heading(title,'Review submissions, verify sources, then publish or return with feedback.')}</div>
 <div class="roomPills" aria-label="Editorial decisions">${btn(notice?'noticeQueue':'queue',`Pending ${records.length}`,'on')}${btn('returnedMine','Returned / declined by me')}${btn('publishedMine','Published by me')}</div>
 <div class="reviewWorkbench"><aside class="reviewList"><strong>Submitted ${notice?'notices':'news'} (${records.length})</strong>
 <input id="reviewSearch" type="search" placeholder="Search headline, district or contributor" aria-label="Search review queue">
 <div id="reviewCards"></div></aside><section id="reviewDetail" aria-live="polite"></section></div>`;
}
function setupReviewWorkbench(kind='news'){
 const notice=kind==='notice',list=get('#reviewCards'),detail=get('#reviewDetail'),search=get('#reviewSearch');
 let selected=records[0]?.id;
 const time=v=>v?new Date(v*1000).toLocaleString():'';
 function draw(){
  const q=search.value.trim().toLowerCase(),rows=records.filter(r=>
   [r.title,r.district,r.author,r.office].join(' ').toLowerCase().includes(q));
  if(!rows.some(r=>r.id===selected))selected=rows[0]?.id;
  list.innerHTML=rows.map(r=>`<button type="button" data-review-id="${esc(r.id)}" aria-pressed="${r.id===selected}">
   <b>${esc(r.title)}</b><small>${esc([r.author||r.office,r.district,r.date||r.event_time].filter(Boolean).join(' · '))}</small>
   <em>${r.own?'Own submission':r.canReview===false?'Senior editor needed':'Awaiting review'}</em></button>`).join('')||'<p>No matching submissions.</p>';
  const r=records.find(x=>x.id===selected);
  if(!r){detail.innerHTML='<p class="blank">All caught up. New submissions will appear here.</p>';return}
  detail.innerHTML=`<div class="reviewDetailHead"><span class="typePill">${notice?'Notice':'News'}</span><h2>${esc(r.title)}</h2>
   <p>${esc([r.author||r.office,r.district,r.date||r.event_time].filter(Boolean).join(' · '))}</p></div>
   ${notice?`<p>${esc(r.body||'')}</p>${r.url?`<p><a target="_blank" rel="noopener noreferrer" href="${esc(r.url)}">Verify official source ↗</a></p>`:''}
   ${r.attachment?btn('noticeFile','Download attachment','outline',r.id):''}`:
   `<strong>${esc(r.summary)}</strong>${reviewBody(r)}<p>Source · ${esc(r.source)}</p>
   ${(r.references||[]).filter(x=>x.url?.startsWith('https://')).map(x=>`<p><a target="_blank" rel="noopener noreferrer" href="${esc(x.url)}">${esc(x.title||x.url)} ↗</a></p>`).join('')}`}
   <p class="reviewMeta">${notice?'Official notice or contributor submission':'Check the story, location, photo credits and sources'} before publishing.</p>
   ${r.own||r.canReview===false?'<p>An independent eligible editor must review this item.</p>':
   `<form data-${notice?'bulletin':'review'}="${esc(r.id)}">
   ${area(notice?'note':'reason','Feedback to contributor (required when returning or declining)','',(notice?'':'required minlength="5" ')+'rows="3" maxlength="2000" placeholder="Explain what must change or why this was declined"')}
   ${notice?'':group(select('importance','Importance · 5 highest',[1,2,3,4,5],1),select('breaking_hours','Breaking hours · 0 off',[0,1,2,3,6,12,24],0))}
   ${actions((notice||r.scope==='local'||identity.role==='senior_editor')?submit('Publish',notice?'publish':r.scope==='local'?'local':r.scope==='international'?'international':'national'):'',submit('Return for changes','return','outline'),submit('Decline with feedback','reject','outline'))}</form>`}`;
 }
 search.oninput=draw;list.onclick=e=>{const b=e.target.closest('[data-review-id]');if(b){selected=b.dataset.reviewId;draw()}};draw();
}
function decisionList(mode){
 const published=mode==='publishedMine';
 const news=records.news.filter(x=>published?x.decision==='publish':['return','reject'].includes(x.decision));
 const notices=records.notices.filter(x=>published?x.status==='published':['returned','rejected'].includes(x.status));
 return heading(published?'Published by me':'Returned / declined by me',published?'Items you approved for publication.':'Items you returned for revision or declined with feedback.')+
 `<div class="roomPills" aria-label="Editorial decisions">${btn('queue','Pending news')}${btn('noticeQueue','Pending notices')}${btn('returnedMine','Returned / declined',published?'':'on')}${btn('publishedMine','Published',published?'on':'')}</div>`+
 [...news.map(x=>({type:'News',...x})),...notices.map(x=>({type:'Notice',...x}))]
 .map(x=>`<article class="decisionCard"><small>${esc(x.type)} · ${esc(x.district||x.office||'')} · ${esc(x.status)}</small><h2>${esc(x.title)}</h2>
 ${x.review_note?`<blockquote>${esc(x.review_note)}</blockquote>`:''}</article>`).join('')||'<p class="blank">No items here yet.</p>';
}
function adminOverview(){
 const {applications,users}=records;
 return heading('Admin overview','People, permissions and system management.')+
 `<p class="adminRule">Admins manage people and settings. Editors handle news and notices.</p>
 <div class="adminStats">${[['Active users',users.filter(x=>x.active).length,'users'],
 ['Pending role applications',applications.length,identity.role==='super_admin'?'applications':'permissions'],['Roles & permissions',Object.keys(rights).length,'permissions'],
 ['Account settings','View',identity.role==='super_admin'?'settings':'users']].map(([label,count,link])=>
 `<button type="button" data-action="${link}"><span>${esc(label)}</span><strong>${count}</strong></button>`).join('')}</div>
 <div class="adminGrid"><section><h2>Access requests</h2><p>${applications.length} pending role applications</p>
 ${applications.slice(0,5).map(a=>`<div class="adminTeamRow"><strong>${esc(a.display_name||a.username||a.email)}</strong><span>${esc(names[a.role])}</span>${btn('applications','Review application','outline')}</div>`).join('')}
 ${identity.role==='super_admin'?actions(btn('applications','Review all applications','primary')):'<p>Super Admin reviews role applications.</p>'}</section>
 <section><h2>System management</h2><p>Check backup readiness and source releases.</p>
 ${actions(btn('operations','Backups & releases','outline'),identity.role==='super_admin'?btn('settings','Sign-up settings','outline'):'')}</section></div>
 <section class="adminTeam"><h2>Team access</h2><p>Manage roles and account status.</p>${actions(btn('users','Manage team','outline'))}
 ${users.slice(0,5).map(u=>`<div class="adminTeamRow"><strong>${esc(u.display_name||u.username)}</strong><span>${esc(names[u.role])}</span><span>${u.active?'Active':'Suspended'}</span></div>`).join('')}</section>`;
}
function operations(){
 return heading('Backups & releases','Track code releases separately from private newsroom data.')+
 `<div class="adminGrid"><section><h2>Database backups</h2><p>Backup storage and automated restore checks are not connected to this Control Room yet.</p>
 <p>Use independent storage for database exports and uploaded files. Never put private account or citizenship data in a public repository.</p></section>
 <section><h2>Source and product releases</h2>
 <p><a href="https://github.com/rishirambhusal444/arkoupdate_web" target="_blank" rel="noopener noreferrer">Web source repository ↗</a></p>
 <p><a href="https://github.com/rishirambhusal444/arko_update_app" target="_blank" rel="noopener noreferrer">Android source repository ↗</a></p>
 <p><a href="https://github.com/arkotech-solution/arkoupdate/releases" target="_blank" rel="noopener noreferrer">Published APK releases ↗</a></p>
 <small>These links show repository history. They are not database backups.</small></section></div>`;
}

async function openPage(next,id){
 clearInterval(checkTimer);
 if(next==='login'||next==='register'){location.replace('/#login');return}
 page=next;
 const role=identity?.role, tabs=isManager(role)?['overview',...(role==='super_admin'?['applications']:[]),'users',...(role==='super_admin'?['terms','settings','newUser']:[]),'permissions','operations']:['mine','write'];
 if(['editor','senior_editor'].includes(role))tabs.push('queue','noticeQueue','publishedMine','returnedMine');
 if(!isManager(role))tabs.push('inbox','notices');
 if(['editor','senior_editor'].includes(role))tabs.push('posters','bulk');
 const menu=get('#roomMenu');if(menu){menu.setAttribute('aria-expanded','false');get('.controlSidebar').classList.remove('open')}
 get('#nav').innerHTML=identity?tabs.map(k=>btn(k,names[k],page===k?'on':'')).join('')+btn('refresh','Refresh'):'';
 get('#session').innerHTML=identity?`<details class="accountMenu"><summary>Profile</summary>
 <div><strong>${names[role]}</strong><span>${esc(identity.username)}</span><small>${esc(identity.email)}</small>
 ${role==='super_admin'?'':btn('apply','Role application','outline')}
 <a href="/#all">Back to news</a>
 ${btn('changePassword','Change password','outline')}
 ${btn('logout','Sign out','outline')}</div></details>`:'';
 startInbox();
 if(next==='bulk' && tabs.includes('bulk')){
  view.innerHTML=heading('Import notices','Choose a desktop JSON export. An independent editor must approve notices before publication.')+
   '<article><label>Notice file <input id="bulkFile" type="file" accept=".json,application/json"></label><button id="bulkPreview">Preview notices</button> <button id="bulkSubmit" class="primary" hidden>Send for review</button><p id="bulkSummary" role="status"></p><div id="bulkList"></div></article>';
  const file=get('#bulkFile'),preview=get('#bulkPreview'),send=get('#bulkSubmit'),summary=get('#bulkSummary'),list=get('#bulkList');
  let rows;
  file.onchange=()=>{rows=null;send.hidden=true;summary.textContent='';list.replaceChildren()};
  async function upload(commit){
   file.disabled=preview.disabled=send.disabled=true;
   try{
    if(!commit){
     file.onchange();
     if(!file.files.length||file.files[0].size>8000000)throw Error('Choose a JSON file up to 8 MB.');
     rows=JSON.parse(await file.files[0].text());
    }
    const data=await api('/newsroom/import-notices/'+(commit?'submit':'preview'),'POST',rows);
    summary.textContent=data.count+(commit?' sent for review':' ready')+' · '+data.duplicates+' duplicates · '+data.expired+' expired';
    send.hidden=commit||!data.count;
    list.innerHTML=commit?'':data.items.map(n=>'<p><strong>'+esc(n.title)+'</strong><br>'+esc(n.office)+' · '+esc(n.date)+'</p>').join('');
    if(commit){rows=null;file.value=''}
   }catch(err){summary.textContent=err.message;send.hidden=true}
   finally{file.disabled=preview.disabled=send.disabled=false}
  }
  preview.onclick=()=>upload(false);
  send.onclick=()=>upload(true);
  return;
 }
 if(next==='posters')return openPosterEditor(id);
 if(next==='overview'){
  view.innerHTML='<p>Loading…</p>';
  records={users:await api('/admin/users'),applications:role==='super_admin'?await api('/admin/applications'):[]};
  view.innerHTML=adminOverview();return;
 }
 if(next==='operations'){view.innerHTML=operations();return}
 if(next==='noticeQueue'){
  view.innerHTML='<p>Loading…</p>';records=await api('/newsroom/notices/review-queue');
  view.innerHTML=reviewWorkbench('notice');setupReviewWorkbench('notice');return;
 }
 if(next==='queue'){
  view.innerHTML='<p>Loading…</p>';records=await api('/editorial/queue');
  view.innerHTML=reviewWorkbench('news');setupReviewWorkbench('news');return;
 }
 if(next==='publishedMine'||next==='returnedMine'){
  view.innerHTML='<p>Loading…</p>';
  records={news:await api('/editorial/my-decisions'),notices:await api('/newsroom/notices/my-decisions')};
  view.innerHTML=decisionList(next);return;
 }
 if(next==='inbox'){
  view.innerHTML=inboxLayout();
  await refreshInbox();
  return;
 }
 if(next==='notices'){
  view.innerHTML='<p>Loading…</p>';
  view.innerHTML=noticeDesk(await api('/newsroom/notices'));
  return;
 }
 const path={terms:'/admin/role-agreements',applications:'/admin/applications',apply:'/auth/application',mine:'/contributions',queue:'/editorial/queue',users:'/admin/users',settings:'/admin/settings'}[next];
 if(path){
  view.innerHTML='<p>Loading…</p>';
  records=await api(path);
 }
 const record=Array.isArray(records)&&records.find(r=>r.id===id);
 view.innerHTML=({terms:roleAgreements,applications,apply,users,permissions,settings,newUser:()=>account(),editUser:()=>account(record),
  mine:myStories,queue:review,write:()=>write(),editStory:()=>write(record)})[next]();
 if(get('#appSearch'))setupApplications();
 if(get('#draft'))setupComposer(get('#draft'),record);
 showPrivatePhotos();
 if(get('#applyRole'))configureRoleForm(get('#applyRole'));
 scrollTo(0,0);
}
async function run(task){
 if(pending)return;
 pending=true;message();document.body.setAttribute('aria-busy','true');
 try{await task()}catch(err){message(err.message,true)}
 finally{pending=false;document.body.removeAttribute('aria-busy')}
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-action]');if(!b)return;
 run(async()=>{
  const {action,id}=b.dataset;
  if(action==='previewTerms'){
   const form=get('#roleTerms'),popup=document.createElement('dialog');
   popup.className='termsModal';
   popup.innerHTML=`<h2>${esc(names[form.elements.role.value])}</h2><strong>English</strong>
    <p>${esc(form.elements.en.value)}</p><strong>नेपाली</strong><p lang="ne">${esc(form.elements.ne.value)}</p>
    <div><button type="button" class="primary">Close preview</button></div>`;
   document.body.append(popup);
   popup.querySelector('button').onclick=()=>popup.close();
   popup.onclose=()=>popup.remove();popup.showModal();
  }else if(action==='noticeFile'){
   const r=await fetch('/newsroom/notices/'+encodeURIComponent(id)+'/attachment',{headers:{Authorization:'Bearer '+identity.token},cache:'no-store'});
   if(!r.ok)throw Error('Attachment unavailable');
   const blob=await r.blob(),link=document.createElement('a');
   link.href=URL.createObjectURL(blob);link.download='notice.'+({'image/jpeg':'jpg','image/png':'png','application/pdf':'pdf','application/json':'json'}[blob.type]||'bin');
   link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }else if(action==='photo'||action==='agreement'){
   await viewEvidence(id,action);
  }else if(action==='changePassword'){
   get('.accountMenu').open=false;
   verifyEmail({email:identity.email,complete:()=>{identity=null;records=[];location.replace('/#login')}});
  }else if(action==='logout'){
   try{await api('/auth/logout','POST')}finally{identity=null;records=[];await openPage('login')}
  }else if(action==='submitStory'){
   await api('/contributions/'+id+'/submit','POST');await openPage('mine');message('Submitted for editor review.')
  }else if(action==='refresh')await openPage(({editUser:'users',newUser:'users',write:'mine',editStory:'mine'})[page]||page);
  else await openPage(action,id);
 });
});
document.addEventListener('input',()=>{
 if(page!=='users'||!get('[name=filter]'))return;
 const q=get('[name=filter]').value.toLowerCase(),status=get('[name=status]').value;
 for(const el of document.querySelectorAll('.user'))el.hidden=!(el.textContent.toLowerCase().includes(q)&&(status==='All'||status===el.dataset.status));
});
function links(value){
 return value.split('\n').filter(v=>v.trim()).map(line=>{
  const [url,label]=line.split('|').map(v=>v.trim());
  if(!url.startsWith('https://'))throw Error('Use HTTPS for each link.');
  return {url,title:label||new URL(url).hostname};
 });
}
view.addEventListener('submit',e=>{
 e.preventDefault();
 const form=e.target,action=e.submitter?.value;
 run(async()=>{
  const d=Object.fromEntries(new FormData(form)),id=form.dataset.id;
  if(form.id==='roleTerms'){
   const {role,...data}=d;
   const saved=await api('/admin/role-agreements/'+role,'PUT',data);
   selectedAgreement=role;
   await openPage('terms');message(saved.version===data.version?'No changes.':'Agreement saved · '+saved.version);
  }else if(form.id==='noticeImport'){
   if(action==='extract'){
    const file=d.document;
    if(file.size>5*1024*1024)throw Error('Maximum file size is 5 MB.');
    let encoded='';
    if(file.size){
     encoded=await new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(reader.result.split(',')[1]);reader.onerror=()=>reject(Error('File unreadable'));
      reader.readAsDataURL(file);
     });
    }
    const draft=await api('/newsroom/notices/extract','POST',{text:d.text,file:encoded});
    form.elements.title.value=draft.title;
    form.elements.body.value=draft.body;
    form.elements.title.focus();
    message('Text extracted. Verify names, amounts, dates and location against the original.');
    return;
   }
   delete d.document;delete d.text;
   await api('/newsroom/notices','POST',d);
   await openPage('notices');message('Submitted for independent review.');
  }else if(form.dataset.bulletin){
   if(['return','reject'].includes(action)&&d.note.trim().length<5)throw Error('Explain the decision to the contributor.');
   await api('/newsroom/notices/'+form.dataset.bulletin+'/decision','POST',{action,note:d.note||''});
   await openPage(page==='noticeQueue'?'noticeQueue':'notices');message('Decision saved.');
  }else if(form.dataset.reviseNotice){
   await api('/newsroom/notices/'+form.dataset.reviseNotice+'/resubmit','PUT',{title:d.title,body:d.body});
   await openPage('notices');message('Notice revised and sent for review.');
  }else if(form.dataset.application){
   if(!['approved','rejected'].includes(action))return;
   if(action==='approved'&&!d.checked)throw Error('Verify the applicant before approval.');
   if(action==='rejected'&&!d.note.trim())throw Error('Explain why the application was declined.');
   await api('/admin/applications/'+form.dataset.application,'POST',{decision:action,checked:!!d.checked,note:d.note});
   await openPage('applications');message(action==='approved'?'Role granted. The applicant must sign in again.':'Application declined.');
  }else if(form.id==='settings'){
   await api('/admin/settings','PUT',{readers:!!d.readers,applications:!!d.applications});
   await openPage('settings');message('Settings saved.');
  }else if(form.id==='applyRole'){
   try{await api('/auth/application','POST',new FormData(form))}
   catch(e){if(e.message.includes('Agreement updated'))form.resetAgreement();throw e}
   await openPage('apply');message('Application submitted.');
  }else if(form.id==='user'){
   d.role=form.dataset.role;
   d.verified=form.elements.verified?!!d.verified:form.dataset.verified==='true';d.active=!!d.active;
   await api('/admin/users/'+id,'PATCH',d);await openPage('users');message('Account saved.');
  }else if(form.id==='draft'){
   const {municipality,...rest}=d;
   const place=d.scope==='local'?{...form.point,municipality}:null;
   await api('/contributions'+(id?'/'+id:''),id?'PUT':'POST',{...rest,place,images:collectPhotos(form),references:links(d.references)});
   await openPage('mine');message('Draft saved. Send it for review when ready.');
  }else if(form.dataset.review&&action){
   if(action==='return'&&d.reason.trim().length<5)throw Error('Explain the requested changes to the reporter.');
   const publish=['local','national','international'].includes(action);
   await api('/editorial/'+form.dataset.review+'/decision','POST',{reason:d.reason,action:publish?'publish':action,
    scope:publish?action:'local',importance:+d.importance,breaking_hours:publish?+d.breaking_hours:0});
   await openPage('queue');message(publish?'Story published.':'Decision recorded and sent to the writer.');
  }
 });
});
async function startControl(){
 if(['#signed-in','#resume',''].includes(location.hash)){
  const claim=location.hash==='#signed-in';
  history.replaceState(null,'',location.pathname);
  try{
   const result=await fetch(claim?'/auth/claim':'/reader-auth/control',{method:'POST',headers:{'X-Arko-Reader':'1'},cache:'no-store'});
   if(!result.ok)throw Error();
   identity=await result.json();
  }catch{await openPage('login');message('Sign-in expired. Please sign in again.',true);return}
  await run(()=>openPage(isManager(identity.role)?'overview':identity.role.includes('editor')?'queue':'mine'));
 }else await openPage('login');
}
startControl();

get('#roomMenu')?.addEventListener('click',()=>{
 const side=get('.controlSidebar'),open=side.classList.toggle('open');
 get('#roomMenu').setAttribute('aria-expanded',String(open));
});

function noticeDesk({sources,items}){
 const source=sources[0];
 return heading('Notice desk','Open an official listing. Copy a public notice or choose its downloaded file, then check the extracted text before submitting.')+
 `<form id="noticeImport">
 <label>Office and coverage<select name="source">${sources.map(n=>`<option data-url="${esc(n.url)}" value="${esc(n.id)}">${esc(n.office)} · ${esc(n.level)} · ${esc(n.topic)}</option>`).join('')}</select></label>
 <section id="sourceTools"><button type="button" id="checkNow">Check for unlisted notices</button>
<label class="check"><input type="checkbox" id="autoCheck">Update links every 30 minutes while this desk is open</label>
<p id="checkStatus"></p><div id="foundLinks"></div></section>
<a id="original" href="${esc(source.url)}" target="_blank" rel="noopener noreferrer">Open official page ↗</a>
 ${input('url','Exact link to the new notice','','url')}
 ${area('text','Paste public text','','')}
 <label>Or choose a file · PDF up to 6 pages, PNG or JPG · 5 MB<input type="file" name="document" accept="application/pdf,image/png,image/jpeg"></label>
 <button type="submit" value="extract" formnovalidate>Extract text</button>
 <h2>Reader preview</h2>
 ${input('title','Headline')}
 ${area('body','Notice text or summary')}
 ${input('ne','Nepali headline (optional)','','text','')}
 ${area('bodyNe','Nepali text (optional)','','')}
 ${group(input('date','Published (AD)','','date'),input('deadline','Deadline (AD, optional)','','date',''))}
 ${submit('Send for review','send')}</form>
 <h2>Submissions</h2>
 ${items.map(n=>`<article>
 <small>${esc(({pending:'Awaiting notice review',returned:'Changes requested',rejected:'Declined',published:'Published'})[n.status]||n.status)} · ${esc(n.office)} · ${esc(n.level)} · ${esc(n.date)} · Deadline ${esc(n.deadline||'unspecified')}</small>
 <h3>${esc(n.title)}</h3><p>${esc(n.body).replaceAll('\n','<br>')}</p>
 ${n.ne!==n.title?'<h3>'+esc(n.ne)+'</h3>':''}${n.bodyNe!==n.body?'<p>'+esc(n.bodyNe)+'</p>':''}
 ${n.community?`<p>Community submission · ${esc(n.district)} · ${esc(n.topic)}</p>
 ${n.attachment&&n.canReview?btn('noticeFile','Download attachment','outline',n.id):n.status==='published'&&n.attachment?`<a href="/notice-files/${encodeURIComponent(n.id)}" download>Download attachment</a>`:''}`:`<a href="${esc(n.url)}" target="_blank" rel="noopener noreferrer">Verify original ↗</a>`}
 ${n.canReview?`<p>${btn('noticeQueue','Review in Notice review queue','outline')}</p>`:''}
 ${n.status==='pending'&&n.own?'<p class="reviewStatus">Your notice is waiting for an independent editor to check it.</p>':''}
 ${['returned','rejected'].includes(n.status)&&n.own?`<blockquote>Editor feedback · ${esc(n.review_note)}</blockquote>
 ${n.status==='returned'?`
 <form data-revise-notice="${esc(n.id)}">${input('title','Revised headline',n.title)}${area('body','Revised notice text',n.body)}${submit('Resubmit for review')}</form>`:''}`:''}
 </article>`).join('')||'<p>No submissions yet.</p>'}`;
}
view.addEventListener('change',e=>{
 if(page==='notices'&&e.target.name==='source'){
  clearInterval(checkTimer);
  get('#autoCheck').checked=false;
  get('#sourceTools').hidden=!['argha-passport','ktm-assembly-20'].includes(e.target.value);
  get('#foundLinks').replaceChildren();
  get('#checkStatus').textContent='';
  get('#original').href=e.target.selectedOptions[0].dataset.url;
  e.target.form.elements.url.value='';
 }
});

async function checkIndex(){
 const form=get('#noticeImport');
 if(!form)return;
 const key=form.elements.source.value, status=get('#checkStatus');
 status.textContent='Checking official notice list…';
 try{
  const rows=await api('/newsroom/notices/check?source='+encodeURIComponent(key));
  if(!form.isConnected||key!==form.elements.source.value)return;
  status.textContent=rows.length+' links missing from this edition · Includes older notices · 15-minute cache';
  get('#foundLinks').innerHTML=rows.map(n=>`<article><a href="${esc(n.url)}" target="_blank" rel="noopener noreferrer">${esc(n.context||n.title)} ↗</a>
  <button type="button" data-read="${esc(n.url)}" data-scan="${n.readable}" data-heading="${esc(n.title)}">${n.readable?'Read scan':'Use link and title'}</button></article>`).join('');
 }catch(err){status.textContent=err.message}
}
view.addEventListener('click',e=>{
 if(e.target.id==='checkNow')run(checkIndex);
 const button=e.target.closest('[data-read]');
 if(!button)return;
 run(async()=>{
  const form=get('#noticeImport'), fields=form.elements, key=fields.source.value;
  if(['url','title','text','body','ne','bodyNe','date','deadline','document'].some(k=>fields[k].value)){
   if(!confirm('Replace the current notice draft with this selection?'))return;
  }
  const link=button.dataset.read;
  let data, note='Open the original to check the office and import the attachment manually.';
  if(button.dataset.scan==='true'){
   get('#checkStatus').textContent='Reading the official scan…';
   try{
    data=await api('/newsroom/notices/check?'+new URLSearchParams({source:key,link}));
    note='Unverified OCR · Source date '+data.dateLabel+' BS · Check the scan and enter dates in AD.';
   }catch(err){note=err.message}
  }
  if(!form.isConnected||key!==fields.source.value)return;
  for(const k of ['text','ne','bodyNe','date','deadline','document'])fields[k].value='';
  fields.url.value=link;
  fields.title.value=button.dataset.heading;
  fields.body.value=data?.body||'';
  get('#checkStatus').textContent=note;
  fields.body.focus();
  message(note);
 });
});
view.addEventListener('change',e=>{

 if(e.target.id!=='autoCheck')return;
 clearInterval(checkTimer);
 if(e.target.checked){
  run(checkIndex);
  checkTimer=setInterval(()=>{if(page==='notices'&&get('#autoCheck')?.checked)run(checkIndex)},1800000);
 }
});
 
view.addEventListener('change',e=>{
 if(!e.target.matches('#roleTerms select[name=role]'))return;
 const form=e.target.form;
 if([form.elements.en,form.elements.ne].some(x=>x.value!==x.defaultValue)&&!confirm('Discard unsaved changes for this role?')){
  e.target.value=selectedAgreement;return;
 }
 selectedAgreement=e.target.value;view.innerHTML=roleAgreements();
});

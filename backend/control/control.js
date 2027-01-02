'use strict';
let checkTimer;
const get = sel => document.querySelector(sel);
const view=get('#view'), statusBox=get('#status');
let identity=null, page='login', records=[], pending=false;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const names={bulk:'Import notices',posters:'Poster editor',terms:'Role agreements',local:'Local',national:'National',international:'International',ne:'Nepali',en:'English',applications:'Role applications',apply:'Apply for a role',reader:'Reader',admin:'Admin',super_admin:'Super Admin',senior_editor:'Senior editor',editor:'Editor',contributor:'Contributor',reporter:'Reporter',
 login:'Sign in', register:'Apply as a reporter', users:'Team access',mine:'My stories',write:'New story',queue:'News review queue',noticeQueue:'Notice review queue',publishedMine:'Published by me',returnedMine:'Returned / declined by me',overview:'Overview',operations:'Backups & releases',inbox:'Notice inbox',notices:'Notice desk'};
const btn=(action,name=names[action],cls='',id='')=>`<button type="button" data-action="${action}" data-id="${esc(id)}" class="${cls}">${esc(name)}</button>`;
const input=(name,label,value='',type='text',extra='required')=>`<label>${label}<input name="${name}" type="${type}" value="${esc(value)}" ${extra}></label>`;
const area=(name,label,value='',opts='required')=>`<label>${label}<textarea name="${name}" ${opts}>${esc(value)}</textarea></label>`;
const select=(name,label,options,value)=>`<label>${label}<select name="${name}">${options.map(k=>`<option value="${esc(k)}" ${k===value?'selected':''}>${esc(names[k]||k)}</option>`).join('')}</select></label>`;
const check=(name,label,value)=>`<label class="check"><input type="checkbox" name="${name}" ${value?'checked':''}>${label}</label>`;
const submit=(text,action='',cls='primary')=>`<button class="${cls}" type="submit" value="${action}">${text}</button>`;
const group=(...content)=>`<div class="pair">${content.join('')}</div>`;
const actions=(...content)=>`<div class="actions">${content.join('')}</div>`;
const heading=(title,detail='')=>`<h1>${esc(title)}</h1><p>${esc(detail)}</p>`;
function profile(u){
 const needsName=['reporter','contributor'].includes(u.role);
 return input('display_name',needsName?'Full name (required for verification)':'Full name (optional)',u.display_name,'text','maxlength="120"')+
  group(input('district','District (optional)',u.district,'text','maxlength="100"'),input('organization','Organization (optional)',u.organization,'text','maxlength="160"'));
}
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
 editor:'Review news and notices. Publish local stories and non-federal notices. Return or decline submissions with feedback. Publish your own stories and notices within this coverage.',
 senior_editor:'Review news and notices. Publish local, national and international stories and federal notices. Return or decline submissions with feedback. Publish your own stories and notices within this coverage.',
 admin:'View staff accounts and suspend or reactivate editorial staff. News and notice decisions belong to editors.',
 super_admin:'Review role applications and manage accounts and agreements.'
};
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
function account(u){
 if(!u||!canManage(u))throw Error('This account is unavailable for editing.');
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
function setupApplications(requestId){
 const field=get('#appSearch'),queue=get('#appQueue'),detail=get('#appDetail');
 let selected=null;
 const name=r=>r.display_name||r.username||r.email;
 const badge=r=>`<span class="appBadge">${esc(name(r).trim().split(/\s+/).slice(0,2).map(v=>v[0]).join('').toUpperCase())}</span>`;
 const when=r=>new Date(r.created*1000).toLocaleString('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'});
 function refresh(){
  const q=field.value.trim().toLowerCase();
  const rows=records.filter(r=>[name(r),r.username,r.email,names[r.role]].join(' ').toLowerCase().includes(q));
  const current=rows.find(r=>r===selected)||rows.find(r=>r.id===requestId)||rows[0];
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

const accountStatus=u=>!u.active?'Suspended':(u.role==='reader'||u.verified)?'Active':'Pending';
const canManage=u=>u.email!==identity.email&&u.role!=='super_admin'&&
 (identity.role==='super_admin'||(identity.role==='admin'&&!['reader','admin'].includes(u.role)));
function users(statusFilter='All'){
 return heading('Team access',records.length+' accounts')+
 group(input('filter','Find people','','search','placeholder="Name, email, district or role"'),select('status','Account status',['All','Pending','Active','Suspended'],statusFilter))+
 [...records].sort((a,b)=>Number(a.verified)-Number(b.verified)).map(u=>{
  const status=accountStatus(u);
  return `<article data-status="${status}" class="user"><div><h3>${esc(u.display_name||u.username)}</h3><p>${esc([u.display_name&&u.username,u.email,u.district,u.organization].filter(Boolean).join(' · '))}</p></div>
   <span>${names[u.role]}</span><b>${status}</b>${canManage(u)?btn('editUser','Manage','outline',u.id):'<small>Protected</small>'}</article>`;
 }).join('')+'<p id="noAccounts" hidden>No accounts match these filters.</p>';
}
function eventArea(point,notice=false){
 const label=point?[point.municipality,point.district,point.province].filter(Boolean):[];
 return `<div class="eventArea">
  <strong>Event location</strong>
  <p>Use your current location at the event. ${notice?'Only the area is published.':'Readers can see the approximate event point.'}</p>
  <div class="actions"><button type="button" class="outline" data-gps>${point?'Update location':'Use current location'}</button>
  <button type="button" data-remove-point ${point?'':'hidden'}>Remove</button></div>
  <p role="status" data-geo>${esc([...new Set(label)].join(' · '))}</p>
  <small>Area boundaries by <a href="https://localboundries.oknp.org/" target="_blank" rel="noopener noreferrer">Open Knowledge Nepal</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a></small>
 </div>`;
}
function setupLocation(form,point){
 const gps=form.querySelector('[data-gps]'),remove=form.querySelector('[data-remove-point]'),status=form.querySelector('[data-geo]');
 let version=0;
 function setPoint(value,text=''){
  form.point=value?{lat:value.lat,lon:value.lon}:null;
  gps.disabled=false;
  remove.hidden=!value;
  gps.textContent=value?'Update location':'Use current location';
  status.textContent=value?[...new Set([value.municipality,value.district,value.province].filter(Boolean))].join(' · '):text;
 }
 function clear(){version++;setPoint(null)}
 remove.onclick=clear;
 setPoint(point);
 gps.onclick=()=>{
  clear();
  const attempt=version;
  function fail(error){
   if(form.isConnected&&version===attempt)setPoint(null,error||'Location unavailable. Allow location access and try again.');
  }
  if(!navigator.geolocation)return fail('Location requires HTTPS and a device with location services.');
  gps.disabled=true;status.textContent='Finding your area…';
  navigator.geolocation.getCurrentPosition(async({coords})=>{
   if(!form.isConnected||version!==attempt)return;
   try{
    const area=await api('/newsroom/location','POST',{lat:+coords.latitude.toFixed(3),lon:+coords.longitude.toFixed(3)});
    if(form.isConnected&&version===attempt)setPoint(area);
   }catch(e){fail(e.message)}
  },()=>fail(),{timeout:20000,maximumAge:0,enableHighAccuracy:true});
 };
 return clear;
}
const editorialRole=()=>['editor','senior_editor'].includes(identity?.role);
const mayPostStory=scope=>identity?.role==='senior_editor'||(identity?.role==='editor'&&scope==='local');
const mayPostNotice=level=>identity?.role==='senior_editor'||(identity?.role==='editor'&&level&&level!=='Federal');
function savedStoryActions(s){
 const editable=['draft','returned'].includes(s.status);
 const direct=mayPostStory(s.scope);
 const edit=editable?btn('editStory','Edit draft','outline',s.id):'';
 if(editable&&s.scope==='local'&&s.place?.lat==null)return actions(edit,'<small>Add the event location before sending.</small>');
 if(!editable&&!(s.status==='submitted'&&direct))return '';
 return actions(edit,direct?btn('publishStory','Publish now','primary',s.id):btn('submitStory','Send for review','primary',s.id));
}
function myStories(){
 return heading('My stories','Only published articles appear in the reader.')+(records.map(s=>
  `<article><div class="overline">${esc([{draft:'Draft',submitted:'Awaiting editor review',returned:'Changes requested',rejected:'Declined',published:'Published'}[s.status]||s.status,s.scope,s.district,s.event_time].filter(Boolean).join(" · "))}</div><h2>${esc(s.title)}</h2>
  <p>${esc(s.summary)}</p>
  ${s.status==='submitted'&&!mayPostStory(s.scope)?'<p class="reviewStatus">This story is waiting for an editor.</p>':''}
  ${s.review_note?`<blockquote><strong>Editor feedback</strong><br>${esc(s.review_note)}</blockquote>`:''}
  ${s.status==='returned'?'<p>Update the story using the feedback, then send it for review again.</p>':''}
  ${identity.role.includes('editor')?btn('posters','Edit poster','outline',s.id):''}
  ${savedStoryActions(s)}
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
 <p data-distribution></p>
 ${group(input('category','Category',s.category,'text','required minlength="2" maxlength="60"'),select('language','Language',['ne','en'],s.language||'ne'))}
 <div class="localFields" ${scope==='local'?'':'hidden'}>
 ${eventArea(place.lat!=null?{...place,district:s.district}:null)}</div>
 <h2>Sources</h2>
 ${input('source','Source or attribution',s.source,'text','required minlength="5" maxlength="2000"')}
 ${area('references','Source links (optional)',(s.references||[]).map(x=>x.url+' | '+x.title).join('\n'),'rows="2" placeholder="One HTTPS link per line"')}
 <div class="actions">${submit('Save draft','draft','outline')}${btn('mine','Cancel')}</div>
 <button type="submit" class="primary fullAction" value="submit" data-dispatch>Send for review</button></aside></form>`;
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
 const resetPoint=setupLocation(form,story?.place?.lat!=null?{...story.place,district:story.district}:null);
 const dispatch=form.querySelector('[data-dispatch]');
 f.scope.onchange=()=>{
  const local=f.scope.value==='local',direct=mayPostStory(f.scope.value);
  form.querySelector('.localFields').hidden=!local;
  if(!local)resetPoint();
  dispatch.textContent=direct?'Publish now':'Send for review';
  dispatch.value=direct?'publish':'submit';
  form.querySelector('[data-distribution]').textContent=(direct?'Publishing makes your story public immediately.':
   (!local?'A senior editor must approve this story.':'An editor must approve this story.'))+(local?' You can save a draft before adding GPS.':'');
 };
 f.scope.onchange();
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
  const files=[...file.files];dispatch.disabled=file.disabled=form.querySelector('[type=submit]').disabled=true;
  try{
   if(photos.children.length+files.length>8)throw Error('Up to 8 photos per story.');
   for(const item of files)add(await compressedPhoto(item));
  }catch(e){message(e.message,true)}
  finally{file.value='';dispatch.disabled=file.disabled=form.querySelector('[type=submit]').disabled=false}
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
function reviewWorkbench(kind){
 const notice=kind==='notice';
 return `<h1>${notice?names.noticeQueue:names.queue}</h1>
 <div class="roomPills" aria-label="Editorial decisions"><span class="on">Pending ${records.length}</span>${btn('returnedMine','Returned / declined')}${btn('publishedMine','Published by me')}</div>
 ${records.length?`<div class="reviewWorkbench${records.length===1?' single':''}">
 <aside class="reviewList" ${records.length===1?'hidden':''}>
 <input id="reviewSearch" type="search" placeholder="Search submissions" aria-label="Search headline, district, office or author">
 <div id="reviewCards"></div></aside><section id="reviewDetail" aria-live="polite"></section></div>`:
 `<p class="blank">No ${notice?'notices':'stories'} are waiting for review.</p>`}`;
}
function publicationScopes(story){
 const options=[];
 if(story.scope==='local'&&story.district?.trim())options.push('local');
 if(identity.role==='senior_editor')options.push('national','international');
 return options;
}
function reviewActions(r,notice){
 if(r.own)return (notice?mayPostNotice(r.level):mayPostStory(r.scope))?
  '<div class="ownPublication"><p>Your submission · Publishing makes it public immediately.</p>'+btn(notice?'publishNotice':'publishStory','Publish now','primary fullAction',r.id)+'</div>':
  '<p class="reviewStatus">This submission needs a senior editor.</p>';
 if(r.canReview===false)return '<p class="reviewStatus">Only a senior editor can review this notice.</p>';
 const scopes=notice?[]:publicationScopes(r),canPublish=notice||scopes.length>0;
 const coverage=scopes.length>1?select('scope','Publish to',scopes,r.scope):
  `<input name="scope" type="hidden" value="${scopes[0]||'local'}">`;
 return `<form class="decisionForm" data-${notice?'bulletin':'review'}="${esc(r.id)}">
 <h3>Review decision</h3>
 ${!canPublish?'<p class="reviewStatus">A senior editor must publish this story. You can return it for changes or decline it.</p>':''}
 ${notice||!canPublish?'':`<div class="publicationFields">${coverage}
 ${select('importance','Priority · 5 highest',[1,2,3,4,5],r.importance||1)}
 <label>Mark as breaking<select name="breaking_hours"><option value="0">Off</option>${[1,2,3,6,12,24].map(h=>`<option value="${h}">${h} hour${h===1?'':'s'}</option>`).join('')}</select></label></div>`}
 ${area(notice?'note':'reason',notice?'Feedback for returns and declines':'Review note (required)','',
  (notice?'':'required ')+'rows="2" maxlength="2000" placeholder="'+(notice?'Explain the changes needed or the reason for declining':'What did you verify, or what should the writer change?')+'"')}
 <small>${notice?'Feedback is required when returning or declining a notice.':'The writer sees this note if you return or decline the story.'} Use at least 5 characters.</small>
 <div class="decisionActions">${submit('Return for changes','return','outline')}${submit('Decline','reject','outline')}
 ${canPublish?submit('Approve and publish','publish'):''}</div></form>`;
}
function setupReviewWorkbench(kind){
 if(!records.length)return;
 const notice=kind==='notice',list=get('#reviewCards'),detail=get('#reviewDetail'),search=get('#reviewSearch');
 const byline=r=>[notice?r.office:r.author,notice?r.municipality:'',r.district,r.date||r.event_time].filter(Boolean).join(' · ');
 const state=r=>r.own?'Own submission':r.canReview===false||(!notice&&!publicationScopes(r).length)?'Senior editor needed':'Awaiting review';
 let selected=records.find(r=>state(r)==='Awaiting review')?.id||records[0].id;
 function draw(){
  const q=search.value.trim().toLowerCase(),rows=records.filter(r=>
   [r.title,r.district,r.author,r.office,r.category,r.scope].join(' ').toLowerCase().includes(q));
  if(!rows.some(r=>r.id===selected))selected=rows[0]?.id;
  list.innerHTML=rows.map(r=>`<button type="button" data-review-id="${esc(r.id)}" aria-pressed="${r.id===selected}">
   <b>${esc(r.title)}</b><small>${esc(byline(r))}</small><em>${state(r)}</em></button>`).join('')||'<p>No matching submissions.</p>';
  const r=rows.find(x=>x.id===selected);
  if(!r){detail.replaceChildren();delete detail.dataset.current;return}
  if(detail.dataset.current===r.id)return;
  detail.dataset.current=r.id;
  const meta=notice?[r.level,r.topic,r.deadline&&'Deadline '+r.deadline]:[names[r.scope],r.category,r.place?.municipality,r.ward&&'Ward '+r.ward];
  detail.innerHTML=`<div class="reviewDetailHead"><span class="typePill">${esc(meta.filter(Boolean).join(' · ')||(notice?'Notice':'News'))}</span>
   <h2>${esc(r.title)}</h2><p>${esc(byline(r))}</p></div>
   ${notice?`<div class="copy">${esc(r.body||'')}</div>${r.url?.startsWith('https://')?`<p><a target="_blank" rel="noopener noreferrer" href="${esc(r.url)}">Verify official source ↗</a></p>`:''}
   ${r.attachment?btn('noticeFile','Download attachment','outline',r.id):''}`:
   `<div class="reviewSummary">${esc(r.summary)}</div>${reviewBody(r)}<p>Source · ${esc(r.source)}</p>
   ${(r.references||[]).filter(x=>x.url?.startsWith('https://')).map(x=>`<p><a target="_blank" rel="noopener noreferrer" href="${esc(x.url)}">${esc(x.title||x.url)} ↗</a></p>`).join('')}
   ${btn('posters','Open poster editor ›','reviewPoster',r.id)}`}
   ${reviewActions(r,notice)}`;
  if(!notice)showPrivatePhotos();
 }
 search.oninput=draw;
 list.onclick=e=>{
  const b=e.target.closest('[data-review-id]');
  if(!b||pending)return;
  selected=b.dataset.reviewId;draw();
  if(matchMedia('(max-width:900px)').matches)detail.scrollIntoView({block:'start'});
 };
 draw();
}
async function submitDecision(form,action,data){
 if(!['publish','return','reject'].includes(action))return;
 const notice=!!form.dataset.bulletin,publish=action==='publish';
 const id=form.dataset.bulletin||form.dataset.review;
 const field=form.elements[notice?'note':'reason'],note=field.value.trim();
 if((!publish||!notice)&&note.length<5){
  field.setCustomValidity(publish?'Add a review note of at least 5 characters.':'Explain your decision in at least 5 characters.');
  field.reportValidity();
  field.setCustomValidity('');
  return;
 }
 const payload=notice?{action,note}:{action,reason:note};
 if(!notice&&publish)Object.assign(payload,{scope:data.scope,importance:+data.importance,breaking_hours:+data.breaking_hours});
 const route=notice?'/newsroom/notices/':'/editorial/';
 await api(route+encodeURIComponent(id)+'/decision','POST',payload);
 await openPage(notice?'noticeQueue':'queue');
 message((notice?'Notice':'Story')+({publish:' published.',return:' returned with feedback.',reject:' declined with feedback.'})[action]);
}
function decisionList(mode){
 const published=mode==='publishedMine';
 const news=records.news.filter(x=>published?x.decision==='publish':['return','reject'].includes(x.decision));
 const notices=records.notices.filter(x=>published?x.status==='published':['returned','rejected'].includes(x.status));
 const results=[...news.map(x=>({type:'News',...x,status:{publish:'published',return:'returned',reject:'declined'}[x.decision]})),...notices.map(x=>({type:'Notice',...x}))];
 return heading(published?'Published by me':'Returned / declined by me',published?'Items you approved for publication.':'Items you returned for revision or declined with feedback.')+
 `<div class="roomPills" aria-label="Editorial decisions">${btn('queue','Pending news')}${btn('noticeQueue','Pending notices')}${btn('returnedMine','Returned / declined',published?'':'on')}${btn('publishedMine','Published',published?'on':'')}</div>`+
 (results
 .map(x=>`<article class="decisionCard"><small>${esc(x.type)} · ${esc(x.district||x.office||'')} · ${esc(x.status)}</small><h2>${esc(x.title)}</h2>
 ${x.review_note?`<blockquote>${esc(x.review_note)}</blockquote>`:''}</article>`).join('')||'<p class="blank">No items here yet.</p>');
}
function adminOverview(){
 const {applications,users}=records,owner=identity.role==='super_admin';
 const counts={Active:0,Pending:0,Suspended:0};
 for(const user of users)counts[accountStatus(user)]++;
 const cards=[['Active accounts',counts.Active,'users','Active'],['Awaiting verification',counts.Pending,'users','Pending'],['Suspended',counts.Suspended,'users','Suspended']];
 if(owner)cards.push(['Role applications',applications.length,'applications','']);
 return `<h1>Admin overview</h1>
 <div class="adminStats">${cards.map(([label,count,link,filter])=>`
  <button type="button" data-action="${link}" data-id="${filter}"><span>${label}</span><strong>${count}</strong></button>`).join('')}</div>
 ${owner?`<section class="overviewGroup"><div class="groupHeading"><h2>Role applications</h2>${btn('applications','View all ›')}</div>
 ${applications.slice(0,5).map(a=>`<div class="adminTeamRow"><strong>${esc(a.display_name||a.username||a.email)}</strong><span>${esc(names[a.role])}</span>${btn('applications','Review ›','',a.id)}</div>`).join('')||'<p>No requests are waiting for review.</p>'}</section>`:''}
 <section class="overviewGroup"><div class="groupHeading"><h2>Team access</h2>${btn('users','All accounts ›')}</div>
 ${[...users].sort((a,b)=>Number(accountStatus(b)==='Pending')-Number(accountStatus(a)==='Pending')).slice(0,5).map(u=>`
 <div class="adminTeamRow" data-status="${accountStatus(u)}">
 <div><strong>${esc(u.display_name||u.username)}</strong><small>${esc(names[u.role])}</small></div>
 <span>${accountStatus(u)}</span>${canManage(u)?btn('editUser','Manage ›','',u.id):'<small>Protected</small>'}</div>`).join('')}</section>`;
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
 const role=identity?.role, tabs=isManager(role)?['overview',...(role==='super_admin'?['applications']:[]),'users',...(role==='super_admin'?['terms']:[]),'operations']:['mine','write'];
 if(['editor','senior_editor'].includes(role))tabs.push('queue','noticeQueue','publishedMine','returnedMine');
 if(!isManager(role))tabs.push('inbox','notices');
 if(['editor','senior_editor'].includes(role))tabs.push('posters','bulk');
 const menu=get('#roomMenu');if(menu){menu.setAttribute('aria-expanded','false');get('.controlSidebar').classList.remove('open')}
 const active=({editUser:'users',editStory:'mine'})[page]||page;
 get('#nav').innerHTML=identity?tabs.map(k=>btn(k,names[k],active===k?'on':'')).join('')+btn('refresh','Refresh'):'';
 get('#nav .on')?.setAttribute('aria-current','page');
 scrollTo(0,0);
 get('#session').innerHTML=identity?`<details class="accountMenu"><summary>Profile</summary>
 <div><strong>${names[role]}</strong><span>${esc(identity.username)}</span><small>${esc(identity.email)}</small>
 ${role==='super_admin'?'':btn('apply','Role application','outline')}
 <a href="/#all">Back to news</a>
 ${btn('changePassword','Change password','outline')}
 ${btn('logout','Sign out','outline')}</div></details>`:'';
 startInbox();
 if(next==='bulk' && tabs.includes('bulk')){
  view.innerHTML=heading('Import notices','Preview a collector export. Eligible notices publish to the issuing office’s area. Federal notices need senior approval.')+
   '<article><label>Notice file <input id="bulkFile" type="file" accept=".json,application/json"></label><button id="bulkPreview">Preview notices</button> <button id="bulkSubmit" class="primary" hidden>Publish eligible notices</button><p id="bulkSummary" role="status"></p><div id="bulkList"></div></article>';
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
    const data=await api('/newsroom/import-notices/'+(commit?'publish':'preview'),'POST',rows);
    const totals=commit?data.published+' published · '+data.pending+' sent for review':
     data.eligible+' ready to publish · '+(data.count-data.eligible)+' need senior review';
    summary.textContent=totals+' · '+data.duplicates+' duplicates · '+data.expired+' expired';
    send.textContent=!data.eligible?'Send for senior review':data.eligible===data.count?'Publish all '+data.count+' notices':'Publish '+data.eligible+' and queue the rest';
    send.hidden=commit||!data.count;
    list.innerHTML=commit?'':data.items.map(n=>'<p><strong>'+esc(n.title)+'</strong><br>'+esc(n.office)+' · '+esc(n.date)+' · '+(mayPostNotice(n.level)?'Publish':'Senior review')+'</p>').join('');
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
  const [users,applications]=await Promise.all([api('/admin/users'),role==='super_admin'?api('/admin/applications'):[]]);
  records={users,applications};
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
  setupLocation(get('#localNotice'),null);
  get('#noticeModes').onclick=e=>{
   if(e.target.dataset.mode)showNoticeMode(e.target.dataset.mode);
  };
  showNoticeMode(id==='official'?'official':'local');
  setOfficialAction();
  return;
 }
 const path={terms:'/admin/role-agreements',applications:'/admin/applications',apply:'/auth/application',mine:'/contributions',users:'/admin/users'}[next];
 if(path){
  view.innerHTML='<p>Loading…</p>';
  records=await api(path);
 }
 const items=next==='editUser'?records.users||records:records;
 const record=Array.isArray(items)&&items.find(r=>r.id===id);
 view.innerHTML=({terms:roleAgreements,applications,apply,users:()=>users(id),editUser:()=>account(record),
  mine:myStories,write:()=>write(),editStory:()=>write(record)})[next]();
 if(next==='users')filterUsers();
 if(get('#appSearch'))setupApplications(id);
 if(get('#draft'))setupComposer(get('#draft'),record);
 showPrivatePhotos();
 if(get('#applyRole'))configureRoleForm(get('#applyRole'));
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
  }else if(action==='publishStory'||action==='publishNotice'){
   const notice=action==='publishNotice';
   await api((notice?'/newsroom/notices/':'/contributions/')+encodeURIComponent(id)+'/publish','POST');
   await openPage(page);
   message(notice?'Notice published.':'Story published.');
  }else if(action==='submitStory'){
   await api('/contributions/'+id+'/submit','POST');await openPage('mine');message('Submitted for editor review.')
  }else if(action==='refresh')await openPage(({editUser:'users',write:'mine',editStory:'mine'})[page]||page);
  else await openPage(action,id);
 });
});
function filterUsers(){
 if(page!=='users'||!get('[name=filter]'))return;
 const q=get('[name=filter]').value.trim().toLowerCase(),status=get('[name=status]').value;
 for(const el of document.querySelectorAll('.user'))el.hidden=!(el.textContent.toLowerCase().includes(q)&&(status==='All'||status===el.dataset.status));
 get('#noAccounts').hidden=!!get('.user:not([hidden])');
}
document.addEventListener('input',filterUsers);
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
  }else if(form.id==='localNotice'){
   if(!form.point)throw Error('Use current location at the event before submitting.');
   const file=d.attachment;
   if(file.size>5*1024*1024)throw Error('Maximum attachment size is 5 MB.');
   const attachment=file.size?await new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(reader.result.split(',')[1]);
    reader.onerror=()=>reject(Error('Cannot read attachment.'));
    reader.readAsDataURL(file);
   }):'';
   const result=await api('/newsroom/notices/local?action='+(action||'submit'),'POST',{...d,place:form.point,attachment});
   await openPage('notices');message(result.status==='published'?'Notice published.':'Notice sent for review.');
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
   const result=await api('/newsroom/notices?action='+(action||'submit'),'POST',d);
   await openPage('notices','official');message(result.status==='published'?'Notice published.':'Notice sent for review.');
  }else if(form.dataset.bulletin||form.dataset.review){
   await submitDecision(form,action,d);
  }else if(form.dataset.reviseNotice){
   await api('/newsroom/notices/'+form.dataset.reviseNotice+'/resubmit','PUT',{title:d.title,body:d.body});
   await openPage('notices');message('Notice revised and sent for review.');
  }else if(form.dataset.application){
   if(!['approved','rejected'].includes(action))return;
   if(action==='approved'&&!d.checked)throw Error('Verify the applicant before approval.');
   if(action==='rejected'&&!d.note.trim())throw Error('Explain why the application was declined.');
   await api('/admin/applications/'+form.dataset.application,'POST',{decision:action,checked:!!d.checked,note:d.note});
   await openPage('applications');message(action==='approved'?'Role granted. The applicant must sign in again.':'Application declined.');
  }else if(form.id==='applyRole'){
   try{await api('/auth/application','POST',new FormData(form))}
   catch(e){if(e.message.includes('Agreement updated'))form.resetAgreement();throw e}
   await openPage('apply');message('Application submitted.');
  }else if(form.id==='user'){
   d.role=form.dataset.role;
   d.verified=form.elements.verified?!!d.verified:form.dataset.verified==='true';d.active=!!d.active;
   if(d.verified&&['reporter','contributor'].includes(d.role)&&form.elements.display_name&&!d.display_name.trim())throw Error('Enter a name to verify this account.');
   await api('/admin/users/'+id,'PATCH',d);await openPage('users');message('Account saved.');
  }else if(form.id==='draft'){
   const mode=action||'draft',place=d.scope==='local'?form.point:null;
   if(mode!=='draft'&&d.scope==='local'&&!place)throw Error('Use current location at the event or save a private draft.');
   const item=await api('/contributions'+(id?'/'+id:'')+'?action='+mode,id?'PUT':'POST',
    {...d,place,images:collectPhotos(form),references:links(d.references)});
   await openPage('mine');
   message(item.status==='published'?'Story published.':item.status==='submitted'?'Story sent for review.':'Draft saved.');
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

function showNoticeMode(mode){
 get('#localNotice').hidden=mode!=='local';
 get('#noticeImport').hidden=mode!=='official';
 for(const button of get('#noticeModes').querySelectorAll('button')){
  button.classList.toggle('on',button.dataset.mode===mode);
  button.setAttribute('aria-pressed',String(button.dataset.mode===mode));
 }
}
function setOfficialAction(){
 const selected=get('#noticeImport').elements.source.selectedOptions[0];
 const direct=mayPostNotice(selected.dataset.level);
 const button=get('#officialSubmit');
 button.textContent=direct?'Publish notice':selected.dataset.level==='Federal'?'Send for senior review':'Send for review';
 button.value=direct?'publish':'submit';
}
function noticeDesk({sources,items}){
 const source=sources[0];
 const direct=editorialRole();
 return `<h1>Notice desk</h1>
 <div class="roomPills" id="noticeModes"><button type="button" data-mode="local">Local notice</button><button type="button" data-mode="official">Official notice</button></div>
 <form id="localNotice">
 <h2>Local notice</h2>
 ${input('title','Headline','','text','required minlength="3" maxlength="240"')}
 ${area('body','Notice or summary','','required minlength="10" maxlength="20000" rows="5"')}
 ${select('topic','Category',['Community','Education','Jobs','Health','Agriculture','Services','Procurement','Other'],'Community')}
 <label>Attachment (optional) · PDF, JPG or PNG up to 5 MB<input name="attachment" type="file" accept="application/pdf,image/png,image/jpeg"></label>
 ${eventArea(null,true)}
 <p>${direct?'Publish directly to the area shown above.':'An editor must approve your notice before it becomes public.'}</p>
 ${submit(direct?'Publish notice':'Send for review',direct?'publish':'submit','primary fullAction')}</form>
 <form id="noticeImport" hidden>
 <h2>Official notice</h2><p>Coverage comes from the issuing office. Check the text and dates against the original.</p>
 <label>Office and coverage<select name="source">${sources.map(n=>`<option data-level="${esc(n.level)}" data-url="${esc(n.url)}" value="${esc(n.id)}">${esc(n.office)} · ${esc(n.level)} · ${esc(n.topic)}</option>`).join('')}</select></label>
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
 <button type="submit" id="officialSubmit" value="submit" class="primary fullAction">Send for review</button></form>
 <h2>Submissions</h2>
 ${items.map(n=>`<article>
 <small>${esc(({pending:'Awaiting notice review',returned:'Changes requested',rejected:'Declined',published:'Published'})[n.status]||n.status)} · ${esc(n.office)} · ${esc(n.level)} · ${esc(n.date)} · Deadline ${esc(n.deadline||'unspecified')}</small>
 <h3>${esc(n.title)}</h3><p>${esc(n.body).replaceAll('\n','<br>')}</p>
 ${n.ne!==n.title?'<h3>'+esc(n.ne)+'</h3>':''}${n.bodyNe!==n.body?'<p>'+esc(n.bodyNe)+'</p>':''}
 ${n.community?`<p>Community submission · ${esc(n.district)} · ${esc(n.topic)}</p>
 ${n.attachment&&n.canReview?btn('noticeFile','Download attachment','outline',n.id):n.status==='published'&&n.attachment?`<a href="/notice-files/${encodeURIComponent(n.id)}" download>Download attachment</a>`:''}`:`<a href="${esc(n.url)}" target="_blank" rel="noopener noreferrer">Verify original ↗</a>`}
 ${n.canReview?`<p>${btn('noticeQueue','Review in Notice review queue','outline')}</p>`:''}
 ${n.status==='pending'&&n.own?(mayPostNotice(n.level)?btn('publishNotice','Publish now','primary',n.id):'<p class="reviewStatus">Waiting for editorial review.</p>'):''}
 ${['returned','rejected'].includes(n.status)&&n.own?`<blockquote>Editor feedback · ${esc(n.review_note)}</blockquote>
 ${n.status==='returned'?`
 <form data-revise-notice="${esc(n.id)}">${input('title','Revised headline',n.title)}${area('body','Revised notice text',n.body)}${submit('Resubmit for review')}</form>`:''}`:''}
 </article>`).join('')||'<p>No submissions yet.</p>'}`;
}
view.addEventListener('change',e=>{
 if(page==='notices'&&e.target.name==='source'){
  setOfficialAction();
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

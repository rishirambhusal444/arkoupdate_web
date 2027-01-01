async function openPosterEditor(storyId){
 view.innerHTML='<p>Loading poster editor…</p>';
 const [live,examples,credits]=await Promise.all([api('/posters'),api('/stories.json'),api('/media/credits.json')]);
 const choices=[...live,...examples.map(s=>({...s,builtin:true,status:'published',images:[{url:'/media/'+s.id+'.jpg',caption:credits[s.id+'.jpg']?.author+' / Unsplash'}]}))];
 const option=(v,label)=>`<option value="${esc(v)}">${esc(label)}</option>`;
 const range=(key,label,min,max)=>`<label>${label} <output></output><input type="range" name="${key}" min="${min}" max="${max}"></label>`;
 view.innerHTML=`<div id="posterEditor">
 ${heading('Poster editor','Your saved posters are private. Changes here do not edit or publish the article.')}
 <div class="posterSources">
 <label>Story<select id="posterStory">${choices.map(s=>option(s.id,(s.status==='published'?'':s.status+' · ')+(s.ne?.title||s.title))).join('')}</select></label>
 <label>Format<select id="posterLayout"><option value="portrait">Story · 1080 × 1920</option><option value="landscape">Link preview · 1200 × 630</option></select></label>
 </div><div class="posterBody">
 <section class="posterPreview"><canvas aria-label="Live poster preview"></canvas><p role="status"></p></section>
 <section class="posterFields">
 <fieldset><label>Photo<select name="photo"></select></label>
 <div class="posterHeadline"><label for="posterHeadline">Poster headline</label>
 <div class="posterTextTools" aria-label="Selected headline text formatting">
 <button type="button" id="posterBold" title="Bold selected text" aria-pressed="false"><b>B</b></button>
 <span class="posterSwatches" aria-label="Text color presets">
 <button type="button" data-poster-color="#ffffff" title="White text" aria-label="White text" style="--swatch:#ffffff"></button>
 <button type="button" data-poster-color="#ffcb61" title="Yellow text" aria-label="Yellow text" style="--swatch:#ffcb61"></button>
 <button type="button" data-poster-color="#e83950" title="Red text" aria-label="Red text" style="--swatch:#e83950"></button>
 <button type="button" data-poster-color="#66b8ff" title="Blue text" aria-label="Blue text" style="--swatch:#66b8ff"></button></span>
 <label>Custom color <input id="posterColor" type="color" value="#ffcb61" aria-label="Custom selected text color"></label>
 <label>Highlight <input id="posterHighlight" type="color" value="#ffcb61" aria-label="Selected text highlight color"></label>
 <button type="button" id="posterHighlightToggle" aria-pressed="false">Off</button>
 <button type="button" id="posterUndo" title="Undo text formatting">Undo</button></div>
 <textarea id="posterHeadline" name="headline" maxlength="200" rows="2"></textarea>
 <div class="posterSelection"><span id="posterSelected">Select words to format</span><button type="button" id="posterClearStyle">Reset selected text</button></div></div>
 <div class="pair">${range('size','Headline size',28,115)}${range('lift','Raise text',0,780)}</div>
 <label>Summary (optional)<textarea name="summary" rows="3" maxlength="600"></textarea></label>
 <div class="pair"><label>Location<input name="location" maxlength="120"></label><label>Date<input name="date" maxlength="64"></label></div>
 <details><summary>Photo crop & credit</summary>
 ${range('zoom','Zoom',100,220)}<div class="pair">
 ${range('x','Horizontal crop',0,100)}${range('y','Vertical crop',0,100)}</div>
 <label>Photo credit<input name="credit" maxlength="200"></label></details>
 <div class="actions"><button class="primary" id="posterOptions" aria-expanded="false" aria-controls="saveChoices">Save ▾</button>
 <button id="posterReset">Reset</button></div>
 <div id="saveChoices" hidden>
 <button class="outline" id="posterSave">Save to my account</button>
 <button class="outline" id="posterDownload">Download PNG</button>
 <button id="posterSaved" hidden>Download last saved PNG</button></div>
 </fieldset></section></div></div>`;
 const root=get('#posterEditor'),canvas=root.querySelector('canvas'),story=get('#posterStory'),layout=get('#posterLayout');
 const fields=root.querySelector('fieldset'),notice=root.querySelector('[role=status]');
 const controls=[...fields.querySelectorAll('[name]')],inputFor=name=>fields.querySelector('[name="'+name+'"]');
 const options=get('#posterOptions'),menu=get('#saveChoices');
 function toggleOptions(open){
  menu.hidden=!open;options.setAttribute('aria-expanded',String(open));
 }
 options.onclick=()=>toggleOptions(menu.hidden);
 menu.onkeydown=e=>{if(e.key==='Escape'){toggleOptions(false);options.focus()}};
 const save=get('#posterSave'),download=get('#posterDownload'),saved=get('#posterSaved');
 let active,format,source,image,defaults,dirty=false,revision=0,available=false,styles=[],history=[],selection=null,previousHeadline='';
 if(choices.some(s=>s.id===storyId))story.value=storyId;
 const path=()=>'/posters/'+encodeURIComponent(active.id)+'/'+format;
 const state=()=>({...Object.fromEntries(controls.map(el=>[el.name,el.type==='range'||el.name==='photo'?Number(el.value):el.value])),styles});
 const headline=inputFor('headline'),selected=get('#posterSelected');
 const bold=get('#posterBold'),color=get('#posterColor'),highlight=get('#posterHighlight'),highlightToggle=get('#posterHighlightToggle'),undo=get('#posterUndo'),clearStyle=get('#posterClearStyle');
 function selectionStatus(){
  const a=headline.selectionStart,b=headline.selectionEnd;
  if(b>a)selection={start:a,end:b};
  selected.textContent=selection&&selection.end<=headline.value.length?'Selected: '+headline.value.slice(selection.start,selection.end):'Select words to format';
  const enabled=!!selection&&selection.end<=headline.value.length;
  for(const button of [bold,highlightToggle,clearStyle])button.disabled=!enabled;
  undo.disabled=!history.length;
 }
 function applyStyle(change){
  if(!selection||selection.end>headline.value.length)return;
  history.push(structuredClone(styles));
  const {start,end}=selection,next=[];
  for(const style of styles){
   if(style.end<=start||style.start>=end){next.push(style);continue}
   if(style.start<start)next.push({...style,end:start});
   if(style.end>end)next.push({...style,start:end});
  }
  const old=styles.find(s=>s.start<=start&&s.end>=end)||{};
  const updated={...old,...change,start,end};
  if(updated.color||updated.highlight||updated.bold)next.push(updated);
  styles=next.sort((a,b)=>a.start-b.start);
  dirty=true;draw();selectionStatus();
 }
 headline.addEventListener('select',selectionStatus);
 headline.addEventListener('keyup',selectionStatus);
 headline.addEventListener('mouseup',selectionStatus);
 bold.onclick=()=>{const old=styles.find(s=>selection&&s.start<=selection.start&&s.end>=selection.end);applyStyle({bold:!old?.bold});bold.setAttribute('aria-pressed',String(!old?.bold))};
 color.oninput=()=>applyStyle({color:color.value});
 for(const swatch of root.querySelectorAll('[data-poster-color]'))swatch.onclick=()=>{color.value=swatch.dataset.posterColor;applyStyle({color:color.value})};
 highlight.oninput=()=>applyStyle({highlight:highlight.value});
 highlightToggle.onclick=()=>{const old=styles.find(s=>selection&&s.start<=selection.start&&s.end>=selection.end);const on=!old?.highlight;applyStyle({highlight:on?highlight.value:null});highlightToggle.textContent=on?'On':'Off';highlightToggle.setAttribute('aria-pressed',String(on))};
 clearStyle.onclick=()=>applyStyle({color:null,highlight:null,bold:false});
 undo.onclick=()=>{if(history.length){styles=history.pop();dirty=true;draw();selectionStatus()}};
 selectionStatus();
 function status(text,error=false){
  notice.textContent=text;notice.classList.toggle('problem',error);
 }
 function draw(){
  const data=state();
  for(const el of controls)if(el.type==='range')el.previousElementSibling.textContent=el.value;
  const error=renderPoster(canvas,image,data,format==='landscape');
  save.disabled=download.disabled=!available||!!error;
  status(!available?'Photo unavailable. Select another photo or use the plain background.':error|| (dirty?'Unsaved changes':saved.hidden?'Live preview':'Saved poster loaded'),save.disabled);
 }
 async function loadPhoto(){
  const ticket=++revision;
  const index=state().photo;
  image=null;available=index===-1;
  draw();
  if(available)return;
  status('Loading photo…');
  try{
   const src=source[index].url,photo=new Image();
   if(/^\/story-images\/[0-9a-f-]{36}$/.test(src)){
    const response=await fetch(src,{headers:{Authorization:'Bearer '+identity.token},cache:'no-store',redirect:'error'});
    if(!response.ok)throw Error();
    const url=URL.createObjectURL(await response.blob());
    try{photo.src=url;await photo.decode()}finally{URL.revokeObjectURL(url)}
   }else{
    photo.crossOrigin='anonymous';photo.referrerPolicy='no-referrer';photo.src=src;await photo.decode();
   }
   if(ticket!==revision)return;
   image=photo;available=true;
  }catch{if(ticket!==revision)return}
  draw();
 }
 async function restore(data){
  for(const el of controls)el.value=data[el.name];
  styles=Array.isArray(data.styles)?data.styles:[];history=[];selection=null;previousHeadline=headline.value;selectionStatus();
  if(!inputFor('photo').value)inputFor('photo').value=-1;
  await loadPhoto();
 }
 function setBusy(b){story.disabled=layout.disabled=fields.disabled=b}
 async function load(){
  if(dirty&&!confirm('Discard unsaved poster changes?')){story.value=active.id;layout.value=format;return}
  toggleOptions(false);setBusy(true);dirty=false;++revision;
  active=choices.find(s=>s.id===story.value);format=layout.value;
  const wide=format==='landscape',copy=active.ne||active;
  root.classList.toggle('landscape',wide);
  source=active.images||[];
  inputFor('photo').innerHTML=source.map((im,i)=>option(i,'Photo '+(i+1)+(im.caption?' · '+im.caption:''))).join('')+option(-1,'Plain background');
  const date=active.published_at?new Date(active.published_at*1000):active.date?new Date(active.date):null;
  const dateLabel=date?(nepaliDate(date)?.split(', ')[1]||date.toLocaleDateString('en-GB',{timeZone:'Asia/Kathmandu'})):active.event_time?.slice(0,10)||'';
  defaults={headline:copy.title,summary:wide?'':copy.summary,location:npNames[active.district]||active.district||'',date:dateLabel,photo:source.length?0:-1,styles:[],
   credit:source[0]?.caption?'Photo · '+source[0].caption.slice(0,190):'',size:wide?56:74,lift:wide?12:24,zoom:100,x:wide?50:42,y:5};
  inputFor('lift').max=wide?300:780;
  const [data]=await Promise.all([api(path()),document.fonts.load('850 64px Nepali'),document.fonts.load('800 60px Manrope')]);
  if(!root.isConnected)return;
  saved.hidden=!data.settings;
  setBusy(false);
  await restore(data.settings||defaults);
 }
 const change=()=>run(load);
 story.onchange=layout.onchange=change;
 for(const el of controls)el.oninput=()=>{
  dirty=true;
  if(el===headline){
   const current=headline.value,old=previousHeadline;
   let prefix=0,suffix=0;
   while(prefix<Math.min(old.length,current.length)&&old[prefix]===current[prefix])prefix++;
   while(suffix<Math.min(old.length-prefix,current.length-prefix)&&old[old.length-1-suffix]===current[current.length-1-suffix])suffix++;
   const oldEnd=old.length-suffix,delta=current.length-old.length;
   styles=styles.flatMap(s=>{
    if(s.end<=prefix)return [s];
    if(s.start>=oldEnd)return [{...s,start:s.start+delta,end:s.end+delta}];
    const parts=[];
    if(s.start<prefix)parts.push({...s,end:prefix});
    if(s.end>oldEnd)parts.push({...s,start:current.length-suffix,end:s.end+delta});
    return parts;
   });
   previousHeadline=current;selection=null;history=[];selectionStatus();
  }
  if(el.name==='photo'){
   const caption=source[el.value]?.caption;
   inputFor('credit').value=caption?'Photo · '+caption.slice(0,190):'';
   loadPhoto();
  }else draw();
 };
 function png(){return new Promise((resolve,reject)=>canvas.toBlob(blob=>blob?resolve(blob):reject(Error('Could not create PNG.')),'image/png'))}
 function sendFile(blob){
  const url=URL.createObjectURL(blob),link=document.createElement('a');
  link.href=url;link.download='Arko-'+active.id+'-'+format+'.png';link.click();toggleOptions(false);
  setTimeout(()=>URL.revokeObjectURL(url),30000);
 }
 save.onclick=()=>run(async()=>{
  setBusy(true);status('Saving…');
  try{
   const data=new FormData();
   data.append('settings',JSON.stringify(state()));data.append('image',await png(),'poster.png');
   await api(path(),'PUT',data);
   dirty=false;saved.hidden=false;toggleOptions(false);status('Poster saved to your account.');
  }catch(e){status(e.message,true)}finally{setBusy(false)}
 });
 download.onclick=()=>run(async()=>sendFile(await png()));
 saved.onclick=()=>run(async()=>{
  const response=await fetch(path()+'/png',{headers:{Authorization:'Bearer '+identity.token},cache:'no-store'});
  if(!response.ok)throw Error('Saved image unavailable.');
  sendFile(await response.blob());
 });
 get('#posterReset').onclick=()=>{dirty=true;restore(defaults)};
 await load();
}


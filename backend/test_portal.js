// Loaded only by the disposable local account lab.
(() => {
 let openLogin=location.hash==='#login';
 const accounts=LAB_LOGINS;
 const labels={testreader:'Reader',testeditor:'Editor',testadmin:'Super Admin'};
 document.addEventListener('DOMContentLoaded',()=>{
  const panel=document.querySelector('#panel');
  new MutationObserver(()=>{
   if(openLogin&&panel.querySelector('[data-do=readerLogin]')){
    openLogin=false;
    panel.querySelector('[data-do=readerLogin]').click();
    return;
   }
   const form=panel.querySelector('#readerAccess');
   if(!form||form.dataset.lab)return;
   form.dataset.lab='1';
   const box=document.createElement('div');
   box.style.cssText='padding:14px;border-radius:14px;background:var(--soft);display:grid;gap:8px';
   box.textContent='Local test only · Use dummy details';
   if(!form.elements.username){
    for(const [name,password] of Object.entries(accounts)){
     const button=document.createElement('button');
     button.type='button';button.textContent=labels[name]+' · '+name+'@example.test';
     button.style.cssText='text-align:left;color:var(--red);font-weight:700;padding:6px 0';
     button.onclick=()=>{ form.elements.email.value=name+'@example.test';form.elements.password.value=password;form.querySelector('[type=submit]').focus() };
     box.append(button);
    }
    const note=document.createElement('small');
    note.textContent='Choose a role to fill the initial login. After a reset, type the new password. Test codes appear here in the verification dialog.';
    box.append(note);
   }
   form.prepend(box);
  }).observe(panel,{childList:true,subtree:true});
 });
})();

const applicationRoles=['contributor','reporter','editor','senior_editor'];

function agreementField(t=en=>en){
 return `<div class="agreementBox">
 <button type="button" class="readTerms">${t('Read agreement','सम्झौता पढ्नुहोस्')} <span aria-hidden="true">↗</span></button>
 <label><input type="checkbox" name="accepted" value="yes" required> ${t('I have read and agree to the terms.','मैले सम्झौता पढेको छु र यसका सर्तहरूमा सहमत छु।')}</label>
 <input type="hidden" name="terms_version"><input type="hidden" name="terms_language">
 <small role="alert" hidden></small></div>`;
}
function bindAgreement(form,kind,t=en=>en){
 const check=form.elements.accepted,read=form.querySelector('.readTerms'),error=form.querySelector('.agreementBox small');
 const language=t('en','ne');
 function reset(){check.checked=false;form.elements.terms_version.value='';form.elements.terms_language.value=''}
 reset();
 form.resetAgreement=reset;
 form.elements.role?.addEventListener('change',reset);
 async function openTerms(){
  if(read.disabled)return;
  read.disabled=true;error.hidden=true;
  try{
   const role=form.elements.role?.value;
   const res=await fetch('/agreements/'+kind+'/'+language+(role?'?role='+encodeURIComponent(role):''),{cache:'no-store'});
   if(!res.ok)throw Error();
   const terms=await res.json();
   if(role!==form.elements.role?.value||!form.isConnected||form.closest('dialog:not([open])'))return;
   const popup=document.createElement('dialog');
   popup.className='termsModal';popup.lang=language;popup.setAttribute('aria-labelledby','termsTitle');
   popup.innerHTML=`<small>ARKO UPDATE · ${t('Version','संस्करण')} ${esc(terms.version)}</small><h2 id="termsTitle">${esc(terms.text[0])}</h2>
   ${terms.text.slice(1).map(line=>`<p>${esc(line)}</p>`).join('')}
   <div><button type="button" class="cancelTerms">${t('Back','फर्कनुहोस्')}</button><button type="button" class="primary acceptTerms">${t('I agree','म सहमत छु')}</button></div>`;
   document.body.append(popup);
   popup.querySelector('.cancelTerms').onclick=()=>popup.close();
   popup.querySelector('.acceptTerms').onclick=()=>{
    form.elements.terms_version.value=terms.version;form.elements.terms_language.value=language;
    check.checked=true;popup.close();
   };
   popup.onclose=()=>{popup.remove();check.focus()};
   popup.showModal();
  }catch{
   error.hidden=false;error.textContent=t('Could not load the agreement. Please try again.','सम्झौता खोल्न सकिएन। फेरि प्रयास गर्नुहोस्।');
  }finally{read.disabled=false}
 }
 read.onclick=openTerms;
 check.onchange=()=>{if(check.checked){reset();openTerms()}else reset()};
}
function editorFields(t=en=>en){
 return `<label>${t('Address','ठेगाना')}<input class="field" name="address" minlength="3" maxlength="240" required></label>
 <label>${t('Citizenship document','नागरिकताको प्रतिलिपि')}<input class="field" type="file" name="photo" accept="image/jpeg,image/png,application/pdf" required></label>
 <label>${t('Purpose','उद्देश्य')}<textarea class="field" name="purpose" rows="2" minlength="3" maxlength="1000" required></textarea></label>
 <small>${t('JPG, PNG or PDF up to 5 MB. Only Super Admin reviews your document.','JPG, PNG वा PDF बढीमा ५ MB। सुपर एडमिनले मात्र कागजात जाँच्नुहुनेछ।')}</small>
 ${agreementField(t)}`;
}
function configureRoleForm(form,translate=en=>en){
 form.querySelector('.applicationFields').innerHTML=editorFields(translate);
 bindAgreement(form,'role',translate);
 form.addEventListener('change',e=>{
  if(e.target.type!=='file')return;
  const large=e.target.files[0]?.size>5*1024*1024;
  e.target.setCustomValidity(large?translate('Maximum file size is 5 MB','प्रति फाइल ५ MB सम्म मात्र'):'');
  if(large)e.target.reportValidity();
 });
}

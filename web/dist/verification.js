// Shared by reader and newsroom. Pending credentials live only for this dialog.
async function verifyEmail({registration,email='',translate=(en)=>en,complete}={}){
 const t=translate,signup=!!registration,known=!!email;
 const modal=document.createElement('dialog');
 modal.className='verifyEmail';modal.setAttribute('aria-labelledby','verifyTitle');
 document.body.append(modal);
 const title=signup?t('Verify your email','इमेल प्रमाणीकरण'):known?t('Change password','पासवर्ड परिवर्तन'):t('Forgot password','पासवर्ड बिर्सनुभयो?');
 modal.innerHTML=`<div class="secTitle"><h2 id="verifyTitle">${title}</h2><button type="button" aria-label="${t('Close','बन्द')}" class="dismiss">×</button></div>
 <form class="locationForm" method="dialog">
 <label class="address">${t('Account email','खाताको इमेल')}<input type="email" name="email" class="field" autocomplete="email" required maxlength="254"></label>
 <div class="verifyFields" hidden>
 <small>${signup?t('Enter the six-digit code sent to your Gmail.','Gmail मा आएको ६ अङ्कको कोड राख्नुहोस्।'):t('If this account exists, check your email for the six-digit code.','यो खाता छ भने इमेलमा आएको ६ अङ्कको कोड राख्नुहोस्।')} ${t('It expires in 10 minutes.','कोड १० मिनेटसम्म मान्य हुन्छ।')}</small>
 <label>${t('Verification code','प्रमाणीकरण कोड')}<input class="field" name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9०-९]{6}" maxlength="6" required disabled></label>
 ${signup?'':`<label>${t('New password','नयाँ पासवर्ड')}<input class="field" type="password" name="password" autocomplete="new-password" minlength="12" maxlength="256" required disabled></label><small>${t('At least 12 characters. All sessions will be signed out.','कम्तीमा १२ अक्षर। सबै उपकरणबाट लगआउट हुनेछ।')}</small>`}
 </div>
 <span role="alert" hidden></span>
 <button class="primary" type="submit">${t('Email me a code','इमेलमा कोड पठाउनुहोस्')}</button>
 <button type="button" class="resend" hidden></button></form>`;
 const form=modal.querySelector('form'),field=form.elements.email,code=form.elements.code,
 primary=form.querySelector('.primary'),resend=form.querySelector('.resend'),alert=form.querySelector('[role=alert]');
 field.value=registration?.email||email;field.readOnly=known||signup;
 let verifiedStep=false,busy=false,until=0,interval;
 const cleanup=()=>{clearInterval(interval);registration=null;form.reset();modal.remove()};
 modal.querySelector('.dismiss').onclick=()=>modal.close();
 modal.addEventListener('close',cleanup,{once:true});
 modal.showModal();
 const countdown=()=>{
  const left=Math.max(0,Math.ceil((until-Date.now())/1000));
  resend.disabled=busy||left>0;
  resend.textContent=t('Resend code','कोड फेरि पठाउनुहोस्')+(left?' ('+left+'s)':'');
  if(!left)clearInterval(interval);
 };
 async function submit(send){
  if(busy)return;
  busy=true;primary.disabled=resend.disabled=true;alert.hidden=true;
  const address=field.value.trim();
  try{
   const action=send?'otp':signup?'register':'password';
   const digits=code.value.replace(/[०-९]/g,c=>'०१२३४५६७८९'.indexOf(c));
   const data=send?{...registration,email:address,purpose:signup?'register':'password'}:
    signup?{...registration,code:digits}:{email:address,code:digits,password:form.elements.password.value};
   const response=await fetch('/reader-auth/'+action,{method:'POST',mode:'same-origin',redirect:'error',cache:'no-store',
     headers:{'X-Arko-Reader':'1','Content-Type':'application/json'},body:JSON.stringify(data)});
   if(response.status===503&&['127.0.0.1','localhost','[::1]'].includes(location.hostname)){
    const result=await response.json().catch(()=>({}));
    if(result.detail==='Email delivery is not configured')throw 'sender';
   }
   if(!response.ok)throw response.status;
   if(!modal.open)return;
   if(!send){
    const result=await response.json();
    modal.close();
    if(complete)complete(result);
    else location.replace('/#login');
    return;
   }
   verifiedStep=true;
   form.querySelector('.address').hidden=true;
   form.querySelector('.verifyFields').hidden=false;
   code.disabled=false;code.value='';
   if(!signup)form.elements.password.disabled=false;
   primary.textContent=signup?t('Verify and create account','प्रमाणित गरी खाता खोल्नुहोस्'):t('Verify and set password','प्रमाणित गरी पासवर्ड बदल्नुहोस्');
   resend.hidden=false;until=Date.now()+60000;
   clearInterval(interval);interval=setInterval(countdown,1000);code.focus();
  }catch(status){
   alert.textContent=status==='sender'?t('No code sent. Run Setup-Arko-Email.cmd on the laptop to connect a Gmail sender, then try again.','कोड पठाइएन। ल्यापटपमा Setup-Arko-Email.cmd चलाएर पठाउने Gmail खाता जोड्नुहोस् र फेरि प्रयास गर्नुहोस्।'):
    status===400?t('Invalid or expired code. Try again or request a new code.','कोड मिलेन वा म्याद सकियो। फेरि प्रयास गर्नुहोस्।'):
    status===409?t('Username or Gmail already registered.','प्रयोगकर्ता नाम वा Gmail दर्ता भइसकेको छ।'):
    status===403?t('Registration is closed.','दर्ता बन्द छ।'):
    status===422?t('Check your username, Gmail and password.','प्रयोगकर्ता नाम, Gmail र पासवर्ड जाँच्नुहोस्।'):
    status===429?t('Too many requests. Wait before retrying.','केही समयपछि फेरि प्रयास गर्नुहोस्।'):
    t('Email service unavailable. Contact the administrator.','इमेल सेवा उपलब्ध छैन। प्रशासकलाई सम्पर्क गर्नुहोस्।');
   alert.hidden=false;
   if(!send){code.value='';code.focus()}
  }finally{busy=false;primary.disabled=false;countdown()}
 }
 form.onsubmit=e=>{e.preventDefault();submit(!verifiedStep)};
 resend.onclick=()=>submit(true);
 if(signup)await submit(true);else if(!known)field.focus();
}


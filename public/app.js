const offline=!!document.querySelector('meta[name="offline"]')
let localKey=''
if(offline){
 localKey=location.hash.slice(1)||sessionStorage.getItem('portalKey')||''
 sessionStorage.setItem('portalKey',localKey)
 window.history.replaceState(null,'','/')
}
async function accessToken(){return offline?localKey:firebaseAuth.currentUser.getIdToken()}
const $=s=>document.querySelector(s), main=$('article'), dialog=$('dialog')
const paths=[
'M3 11 12 3l9 8M5 10v11h5v-7h4v7h5V10',
'M4 21v-7h3v7zM11 21V9h3v12zM18 21V3h3v18z',
'M10 18h4m-4 3h4M9 16c0-4-4-4-4-9a7 7 0 0114 0c0 5-4 5-4 9z',
'M3 4h18v13H8l-5 4zM8 10h.2m4 0h.2m4 0h.2',
'M5 2h10l5 5v15H5zM14 2v6h6M8 12h8M8 16h5',
'M5 12h14m-6-6 6 6-6 6',
'M4 17h16l-2-4V9a6 6 0 00-12 0v4zM10 20q2 3 4 0M12 2v1',
'M12 16V3m-6 6 6-6 6 6M3 16v5h18v-5',
'M3 12a9 9 0 1018 0 9 9 0 10-18 0M8 12l3 3 6-7',
'M12 3v13m-6-6 6 6 6-6M3 16v5h18v-5']
const icon=(n,w=23)=>'<svg aria-hidden="true" width="'+w+'" height="'+w+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[n]+'"/></svg>'
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const list=a=>a.map(esc).join(', ')||'None detected'
const btn=(label,action,cls='')=>'<button type="button" class="'+cls+'" onclick="'+action+'">'+label+'</button>'
const nav=['Home','Resume Analysis','Improvement Suggestions','Interview Preparation']
const tabs=['Overview','Skill Gap','Suggestions','Interview Questions']
let data,historyData,mode=0,files={},draft='',busy=false,selected=-1
async function api(path,options,params={}){
 const response=await fetch('/api/portal?route='+encodeURIComponent(path)+'&'+new URLSearchParams(params),{...options,headers:{'X-Portal':'student',...(offline?{'X-Local-Session':localSession}:{}),'Authorization':'Bearer '+await accessToken(),'Content-Type':'application/json'}})
 const result=await response.json()
 if(offline&&path!=='logout'){
  if(response.status===401&&localSession){location.reload();throw Error('Session expired.')}
  if(response.ok)armLock()
 }
 if(response.status===401&&!offline){await signout();throw Error('Sign in again.')}
 if(!response.ok)throw Error(typeof result.detail==='string'?result.detail:'Please check both documents.')
 return result
}
function shell(active,step=false){
 $('nav').innerHTML=nav.map((s,i)=>btn(icon(i)+s,'go('+i+')',i===active?'on':'')).join('')+(student?.admin?btn(icon(1)+'Admin panel','adminPanel()',active===4?'on':''):'')
 $('#steps').innerHTML=step?'<div class="steps">① Upload & Input ─── ② Analyse ─── ③ View Report</div>':''
 window.scrollTo(0,0)
}
function go(i){
 if(busy)return
 if(!i)home()
 else if(i===1||!data) upload(i===1?0:i)
 else report(i)
}
function home(){
 shell(0)
 main.innerHTML='<div class="hero"><div><h1>AI-powered resume analysis <span>&amp; job matching</span></h1><p>Choose a target role or add a job description and get a compatibility score, skill gaps, improvement suggestions, and interview questions.</p><div class="row wrap">'+btn('Start Analysis','upload()','primary')+btn(icon(4)+' View Sample Report','sample()','outline')+btn('Saved reports','historyView()')+'</div></div><img src="art.svg" alt=""></div><div class="features">'+['ATS-style<br>Compatibility Score','Skill Gap<br>Analysis','Resume<br>Improvement Tips','Interview<br>Questions'].map((s,i)=>'<div class="tile"><i>'+icon([4,1,8,3][i])+'</i><span>'+s+'</span></div>').join('')+'</div>'
}
async function sample(){
 if(busy)return
 busy=true
 main.innerHTML='<div class="loading center"><h2>Preparing a sample report…</h2><progress></progress></div>'
 try{data=await api('sample');report(0)}catch(e){if(student){home();popup('<p>'+esc(e.message)+'</p>')}}finally{busy=false}
}

for(const event of ['dragover','drop'])window.addEventListener(event,e=>{
 if(e.dataTransfer?.types.includes('Files'))e.preventDefault()
})
function drop(id){
 const f=files[id],resume=id==='resume',label=resume?'resume':'job description'
 if(f)return `<div class="selectedFile"><i>${icon(8)}</i><strong>${esc(f.name)}</strong><small>${Math.ceil(f.size/1024)} KB · Ready for analysis</small><button type="button" class="outline" aria-label="Remove ${label}" onclick="choose('${id}',null)">Remove</button></div>`
 return `<label class="drop" ondragover="event.preventDefault();this.classList.add('drag')" ondragleave="this.classList.remove('drag')" ondrop="this.classList.remove('drag');choose('${id}',event.dataTransfer.files)">${icon(7,34)}Drag & drop your ${label} here<br>or <b>browse</b><input hidden type="file" id="${id}" accept="${resume?'.pdf,.docx':'.pdf,.docx,.txt'}" onchange="choose(this.id,this.files)"></label>`
}
function choose(id,selection){
 if(selection===null){delete files[id];upload(target);return}
 if(files[id]||busy||!selection.length)return
 if(selection.length!==1){$('#error').textContent='Please select only one file at a time.';return}
 const f=selection[0]
 if(f.size>10485760||!f.size||!(id==='resume'?/\.(pdf|docx)$/i:/\.(pdf|docx|txt)$/i).test(f.name)){
  upload(target);$('#error').textContent='Choose a non-empty supported file up to 10 MB.';return
 }
 files[id]=f
 
 upload(target)
}
let target=0
function upload(next=0){
 target=next;shell(1,true)
 main.innerHTML='<h2>Analyse Your Resume</h2><p>Upload your resume and choose a target role or provide a job description to '+(next?'generate your '+tabs[next].toLowerCase():'get a detailed analysis')+'.</p><div class="grid"><div class="card"><h3>Upload Resume *</h3>PDF or DOCX (Max 10 MB)'+drop('resume')+'</div><div class="card"><h3>Job target *</h3><div class="tabs small">'+['Paste JD','Upload file','Target role'].map((s,i)=>btn(s,'mode='+i+';upload(target)',i===mode?'on':'')).join('')+'</div>'+(mode===2?roleForm():mode?drop('description')+'<small>PDF, DOCX or TXT · Max 10 MB</small>':'<textarea aria-label="Job description" placeholder="Start with the job title, then add required skills, preferred skills and responsibilities…" oninput="draft=this.value">'+esc(draft)+'</textarea>')+'</div></div><div class="center"><p id="error" role="alert"></p>'+btn('✦ Analyse Resume','run()','primary')+'<p><small>Reports and extracted text are saved '+(offline?'on this computer':'to your student account')+'. Delete them from the bell.</small></p></div>'
 if(mode===2){
  $('#roleTitle').value=roleTitle
  const frame=$('#reference iframe')
  if(frame)frame.srcdoc=reference.suggestions
 }
}
async function run(){
 if(!files.resume)return $('#error').textContent='Upload a resume first.'
 if(mode===2&&!roleDraft.trim())return $('#error').textContent='Generate a description for your target role first.'
 if(mode!==2&&!(mode?files.description:draft.trim()))return $('#error').textContent='Add a job description or select Target role.'
 busy=true
 main.innerHTML='<div class="loading center"><img src="art.svg" alt=""><h2>Analysing Your Resume…</h2><p>Extracting information, matching skills, and generating insights.</p><div class="card row wrap between">'+['Extracting Resume Details','Processing Job Description','Matching & Analysis','Generating Report'].map(s=>'<small>'+s+'</small>').join('')+'</div><br><progress></progress></div>'
 try{
 main.querySelector('p').textContent=offline?'Ollama is scoring your resume on this computer. Interview questions are prepared when you open them.':'Reviewing your resume and preparing your interview questions…'
 const [resume,job]=await Promise.all([extract(files.resume),mode===2?roleDraft:mode?extract(files.description):draft])
 const body=JSON.stringify({resume,job})
 const result=await api('analyse',{method:'POST',body})
 data=result;busy=false;report(target)
 }catch(e){if(!student)return;upload(target);$('#error').textContent=e.message}
 finally{busy=false}
}
function overview(){
 const d=data
 return (d.summary?'<div class="hint"><h3>AI assessment</h3>'+esc(d.summary)+'</div>':'')+'<div class="grid"><div class="card"><h3>Key Findings</h3><p>✓ Matched skills · '+list(d.matched)+'</p><p>Missing requirements · '+list(d.missing.filter(s=>!d.preferred.includes(s)))+'</p><p>Related skills · '+list(d.partial)+'</p><p>Missing preferred skills · '+list(d.missing.filter(s=>d.preferred.includes(s)))+'</p></div><div class="card green"><h3>Next Steps</h3>'+['Review improvement suggestions','Prepare for the interview','Update your resume and re-analyse'].map((s,i)=>btn(s,['report(2)','report(3)','upload()'][i])).join('')+'</div></div><div class="card"><h3>Score breakdown</h3>'+Object.entries(d.metrics).map(([k,v])=>'<div class="row between">'+esc(k)+'<b>'+(v===null?'Not assessed':v+'%')+'</b></div>'+(d.reasons?'<p>'+esc(d.reasons[k])+'</p>':'')).join('')+'<small>'+(d.scoring?'AI estimates the overall fit from the evidence for the role. Individual ratings explain the assessment and are not averaged. Submitting the same extracted text retrieves this saved report.':'This saved score was calculated using the previous weighted matching method.')+'</small></div>'+[['Resume',d.sections],['Job description',d.job]].map(([title,o])=>'<details class="screen card"><summary>'+title+' · extracted sections</summary>'+Object.entries(o).map(([k,v])=>'<b>'+esc(k)+'</b><pre>'+esc(v)+'</pre>').join('')+'</details>').join('')
}
function gap(){
 const d=data
 return '<div class="card"><h3>Skills Comparison</h3><p>Required · '+list(d.required.filter(s=>!d.preferred.includes(s)))+'</p><p>Preferred · '+list(d.preferred)+'</p><div class="cols">'+[d.matched,d.partial,d.missing].map((a,i)=>'<div class="'+['green','amber','red'][i]+'"><b>'+['Matched','Partial','Missing'][i]+' ('+a.length+')</b>'+a.map(s=>'<p>'+['✓ ','~ ','− '][i]+esc(s)+(d.preferred.includes(s)?' (preferred)':'')+'</p>').join('')+'</div>').join('')+'</div><br><p>Other resume skills · '+list(d.own.filter(s=>!d.matched.includes(s)))+'</p><small>Partial matches indicate related tools or techniques. Verify proficiency separately.</small><h3>Skills needing stronger evidence</h3>'+esc(d.tips['Skill evidence']||'Review project descriptions.')+'</div>'
}
function tips(){
 return '<div class="card"><h3>Resume Improvement Suggestions</h3>'+Object.entries(data.tips).map(([k,v])=>'<b>'+esc(k)+'</b><p>'+esc(v)+'</p>').join('')+'</div>'
}
function answerMarkup(text){
 return '<b>Sample answer</b><p>'+esc(text)+'</p><small>Check the details against your experience and practise in your own words.</small>'
}
async function showAnswer(button,i,n){
 const current=data,item=Object.values(current.questions)[i][n]
 const resume=current.sections?.Resume||Object.values(current.sections||{}).join(' ')
 button.disabled=true;button.textContent='Preparing your answer…'
 try{
  const {answer}=await api('answer',{method:'POST',body:JSON.stringify({resume,role:current.role,question:item[0],...(offline?{missing:current.missing,job:current.date==='Sample report'?'':current.job?.Description}: {})})})
  item[2]=answer
  if(current===data)document.querySelectorAll('[data-answer="'+i+'-'+n+'"]').forEach(el=>el.innerHTML=answerMarkup(answer))
 }catch(e){button.disabled=false;button.textContent=e.message+' Retry'}
}
function questions(idx=-1,printMode=false){
 let groups=Object.entries(data.questions)
 return '<div class="card">'+groups.map(([k,items],i)=>idx<0||idx===i?'<details open><summary>'+esc(k)+' Questions ('+items.length+')</summary>'+items.map(([q,h,a],n)=>'<div class="question"><b>'+(n+1)+'. '+esc(q)+'</b><div class="hint"><b>What the interviewer expects</b><br>'+esc(h)+'</div><div class="answer" data-answer="'+i+'-'+n+'">'+(a?answerMarkup(a):btn('Show sample answer','showAnswer(this,'+i+','+n+')','outline'))+'</div></div>').join('')+'</details>':'').join('')+'</div>'
}
async function loadPractice(printAfter=false){
 if(busy)return
 const d=data
 busy=true
 const previous=main.innerHTML
 main.innerHTML='<div class="loading center"><h2>Preparing 20 interview questions…</h2><p>Ollama is using your saved resume and role. Your score is already available.</p><progress></progress></div>'
 try{
  d.questions=await api('interview',{method:'POST',body:JSON.stringify({sample:d.date==='Sample report',resume:d.sections.Resume,job:d.job.Description})})
  d.pendingInterview=false
  report(3)
  if(printAfter)window.print()
 }catch(e){
  main.innerHTML=previous
  popup('<p>'+esc(e.message)+'</p>')
 }finally{busy=false}
}
function exportReport(){
 if(offline&&data.pendingInterview)return loadPractice(true)
 window.print()
}
function report(tab,idx=-1){
 if(tab===3&&offline&&data.pendingInterview)return loadPractice()
 shell(tab<2?1:tab)
 const d=data
 const score='<div class="row wrap"><div class="ring" style="--n:'+d.score+'%"><div>'+d.score+'/100</div></div><div><h3>Compatibility Score</h3><b class="green">'+(d.score>=80?'Strong match':d.score>=60?'Good match':'Needs improvement')+'</b></div><div class="metrics center">'+['Skills','Projects','Education','Experience'].map(k=>'<small>'+k+' Match<strong>'+(d.metrics[k]===null?'—':d.metrics[k]+'%')+'</strong></small>').join('')+'</div></div><small>Estimated compatibility only. Commercial ATS results may differ. · '+(d.scoring?'AI semantic similarity':d.ai?'Legacy automated score · AI feedback':'Legacy automated score')+'</small>'
 main.innerHTML='<div class="row between wrap d-flex justify-content-between flex-wrap"><div><h2>'+['Resume Analysis – '+esc(d.role),'Skill Gap Analysis & Improvements','Improvement Suggestions','Expected Interview Questions'][tab]+'</h2><p>'+(d.reused?'Same resume and job · Saved report from ':'')+esc(displayDate(d.date))+(offline?' · '+esc(d.model):'')+'</p></div>'+btn(icon(9)+' Export PDF','exportReport()','outline')+'</div><div class="screen">'+(!tab?score:'')+'<div class="tabs">'+tabs.map((s,i)=>btn(s,'report('+i+')',tab===i?'on':'')).join('')+'</div><br>'+[overview(),'<div class="grid">'+gap()+tips()+'</div>','<div class="hint">Strengths · '+list(d.matched)+'<br>Keywords to review · '+list(d.keywords)+'</div>'+tips(),'<div class="grid prep"><div class="card">'+['All Questions',...Object.keys(d.questions)].map((s,i)=>btn(esc(s)+' ('+(i?d.questions[s].length:20)+')','report(3,'+(i-1)+')',idx===i-1?'on':'')).join('')+'</div>'+questions(idx)+'</div>'][tab]+'</div><div class="print"><h2>Softroniics · '+esc(d.role)+'</h2>'+score+overview()+gap()+tips()+questions()+'</div>'
}
function popup(html){$('dialog section').innerHTML=html;dialog.showModal()}
async function historyView(){
 if(busy)return
 historyData=await api('history')
 popup('<h2>Report history</h2>'+(historyData.rows.map(([id,title,score,date])=>'<div class="row between">'+btn(esc(title)+' · '+score+'%<br>'+esc(displayDate(date)),'openReport('+id+')')+btn('Delete','removeReport('+id+')')+'</div>').join('')||'No saved reports yet.'))
}
async function openReport(id){data=await api('report/'+id);dialog.close();report(0)}
async function removeReport(id){if(confirm('Delete this report and extracted text?')){await api('report/'+id,{method:'DELETE'});data=null;home();historyView()}}
$('#historyBtn').innerHTML=icon(6)
$('#historyBtn').onclick=historyView
function initials(){$('#avatar').textContent=(localStorage.initials||'AK').slice(0,2)}

let student
function displayDate(t){return t==='Sample report'?t:new Date(t).toLocaleString()}
const parsed=new WeakMap()
async function extract(f){
 if(!parsed.has(f))parsed.set(f,parseOnce(f).catch(e=>{parsed.delete(f);throw e}))
 return parsed.get(f)
}
async function parseOnce(f){
 const original=await readLocal(f)
 if(f.size>4000000||/\.txt$/i.test(f.name))return original
 const body=new FormData()
 body.append('file',f)
 try{
  const r=await fetch('/api/portal?route=extract',{method:'POST',body,headers:{'X-Portal':'student',...(offline?{'X-Local-Session':localSession}:{}),Authorization:'Bearer '+await accessToken()}})
  if(r.ok){
   const {text}=await r.json()
   const norm=s=>s.normalize('NFC').trim().replace(/\s+/g,' ')
   if(norm(text)===norm(original))return text
  }
 }catch{}
 return original
}
async function readLocal(f){
 if(!f.size||f.size>10485760)throw Error('Choose a non-empty file up to 10 MB.')
 if(/\.txt$/i.test(f.name))return f.text()
 let text=''
 try{
  const bytes=new Uint8Array(await f.arrayBuffer())
  if(/\.docx$/i.test(f.name)){
   const {unzipSync,strFromU8}=await import('/fflate.mjs')
   const doc=unzipSync(bytes,{filter:e=>e.name==='word/document.xml'&&e.originalSize<12000000})
   const xml=new DOMParser().parseFromString(strFromU8(doc['word/document.xml']),'application/xml')
   text=Array.from(xml.getElementsByTagNameNS('*','p'),p=>p.textContent).join('\n')
  }else{
   const pdf=await import('/pdf.mjs')
   pdf.GlobalWorkerOptions.workerSrc='/pdf.worker.mjs'
   const doc=await pdf.getDocument({data:bytes,isEvalSupported:false}).promise
   try{
    if(doc.numPages>50)throw Error()
    for(let n=1;n<=doc.numPages;n++){
     const page=await doc.getPage(n)
     for(const i of (await page.getTextContent()).items)text+=(i.str||'')+(i.hasEOL?'\n':' ')
     text+='\n'
    }
   }finally{await doc.destroy()}
  }
 }catch{throw Error('Cannot read this document. Use an unlocked PDF of up to 50 pages or a valid DOCX.')}
 if(!text.trim())throw Error('No text detected. Please upload a text-based document.')
 return text
}
const auth=document.querySelector('#auth')


let firebaseAuth,sdk,registering=false,adminRequested=false
function authError(error){
 return ({
  'auth/popup-blocked':'Allow pop-ups for this site and try again.',
  'auth/popup-closed-by-user':'Google sign-in was cancelled.',
  'auth/invalid-email':'Enter a valid email address.',
  'auth/weak-password':'Choose a stronger password with at least 12 characters.',
  'auth/email-already-in-use':'Try logging in instead. Google users can add a password from their profile.',
  'auth/too-many-requests':'Too many attempts. Please wait before trying again.',
  'auth/requires-recent-login':'Sign out and log back in before adding a password.',
  'auth/network-request-failed':'Check your connection and try again.',
  'auth/invalid-credential':'Check your email and password, or try Google.',
  'auth/operation-not-allowed':'This sign-in option is currently unavailable.'
 })[error.code]||'Could not complete this request. Please try again.'
}
function login(view='login'){
 registering=view==='register'
 adminRequested=view==='admin'
 student=null;dialog.close();main.innerHTML='';data=null;files={};draft='';historyData=null
 document.body.className='locked'
 auth.innerHTML=`<div class="welcome"><div class="kicker">SOFTRONIICS · CAREER SERVICES</div>
 <h1>${adminRequested?'Portal <span>statistics.</span>':'Prepare for <span>your next role.</span>'}</h1>
 <p>${adminRequested?'View total registrations and report usage. Student reports stay private.':'Check your resume against a role, find skill gaps and practise personalised interview questions.'}</p></div>
 <div class="card entry onlineEntry"><div class="tabs access">${[['login','Log in'],['register','Register'],['admin','Admin']].map(([v,title])=>btn(title,"login('"+v+"')",view===v?'on':'')).join('')}</div>
 <h2>${adminRequested?'Admin login':registering?'Create your account':'Welcome back'}</h2>
 <form id="credentials">
 <label>Email<input type="email" name="email" autocomplete="username" maxlength="254" required></label>
 <label>Password<input type="password" name="password" autocomplete="${registering?'new':'current'}-password" ${registering?'minlength="12" placeholder="At least 12 characters"':''} required></label>
 ${registering?'<label>Confirm password<input name="confirm" type="password" autocomplete="new-password" minlength="12" required></label><small>Verify your email, then confirm your name to finish registration.</small>':'<button type="button" class="resetLink" id="reset">Forgot password?</button>'}
 <p id="warning" role="status"></p>
 <button type="submit" class="primary">${registering?'Register with email':adminRequested?'Log in as admin':'Log in with email'}</button></form>
 <div class="divider">or</div>
 <button class="outline" id="google">${registering?'Register with Google':'Continue with Google'}</button>
 <small>${adminRequested?'Only authorised accounts can view statistics.':'Already use Google? Sign in with Google to keep your reports.'}</small></div>`
 const form=$('#credentials'),fields=form.elements,warning=$('#warning')
 const run=async action=>{
  const buttons=auth.querySelectorAll('button')
  buttons.forEach(b=>b.disabled=true)
  warning.textContent='Please wait…'
  try{await action()}catch(e){warning.textContent=authError(e)}
  finally{buttons.forEach(b=>b.disabled=false)}
 }
 form.onsubmit=e=>{
  e.preventDefault()
  const email=fields.email.value.trim(),password=fields.password.value
  if(registering&&password!==fields.confirm.value){warning.textContent='Passwords do not match.';return}
  run(async()=>{
   if(registering)await sdk.createUserWithEmailAndPassword(firebaseAuth,email,password)
   else await sdk.signInWithEmailAndPassword(firebaseAuth,email,password)
  })
 }
 $('#google').onclick=()=>run(async()=>{
  const provider=new sdk.GoogleAuthProvider()
  provider.setCustomParameters({prompt:'select_account'})
  await sdk.signInWithPopup(firebaseAuth,provider)
 })
 if($('#reset'))$('#reset').onclick=()=>{
  if(!fields.email.reportValidity())return
  run(async()=>{
   try{await sdk.sendPasswordResetEmail(firebaseAuth,fields.email.value.trim())}
   catch(e){if(e.code!=='auth/user-not-found')throw e}
   warning.textContent='If the account is eligible, check your inbox for the password reset link.'
  })
 }
}
async function verifyScreen(user){
 auth.innerHTML=`<div class="welcome"><h1>Check your <span>inbox.</span></h1></div>
 <div class="entry card"><h2>Verify your email</h2><p>Open the verification link sent to <strong>${esc(user.email)}</strong>, then return here.</p>
 <button class="primary" id="verified">I’ve verified my email</button><p id="warning" role="status"></p>
 <button id="resend" class="outline">Resend verification email</button>${logout}</div>`
 const status=$('#warning'),resend=$('#resend')
 resend.onclick=async()=>{
  resend.disabled=true
  try{await sdk.sendEmailVerification(user);status.textContent='Verification email sent. Check your spam folder too.'}
  catch(e){status.textContent=authError(e)}
  finally{resend.disabled=false}
 }
 $('#verified').onclick=async()=>{
  try{
   await sdk.reload(user)
   if(!user.emailVerified){status.textContent='Email still unverified. Open the link first.';return}
   await user.getIdToken(true)
   await start()
  }catch(e){status.textContent=authError(e)}
 }
 if(registering)await resend.onclick()
}
function addPassword(){
 popup(`<form id="credentials"><h2>Add password login</h2><p>Keep Google login and use the same reports with ${esc(student.email)}.</p>
 <label>New password<input name="password" type="password" autocomplete="new-password" minlength="12" required></label>
 <label>Confirm password<input name="confirm" type="password" autocomplete="new-password" minlength="12" required></label>
 <p id="warning" role="status"></p><button class="primary">Save password</button></form>`)
 const form=dialog.querySelector('form')
 form.onsubmit=async e=>{
  e.preventDefault()
  const fields=form.elements,warning=form.querySelector('#warning')
  if(fields.password.value!==fields.confirm.value){warning.textContent='Passwords do not match.';return}
  try{
   const credential=sdk.EmailAuthProvider.credential(student.email,fields.password.value)
   await sdk.linkWithCredential(firebaseAuth.currentUser,credential)
   form.innerHTML='<p>Password added. Both login methods now open this account.</p>'
  }catch(e){warning.textContent=authError(e)}
 }
}

async function signout(){
 if(!offline)return sdk.signOut(firebaseAuth)
 clearTimeout(idleTimer)
 dialog.close()
 document.body.className='locked'
 main.innerHTML=''
 auth.textContent='Signing out…'
 try{await api('logout',{method:'POST',body:'{}',signal:AbortSignal.timeout(4000)})}
 finally{localSession='';location.reload()}
}
async function bootstrap(){
 try{
  const [response,app,authModule]=await Promise.all([fetch('/api/portal?route=config'),import('https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js'),import('https://www.gstatic.com/firebasejs/11.10.0/firebase-auth.js')])
  if(!response.ok)throw Error()
  sdk=authModule
  firebaseAuth=sdk.getAuth(app.initializeApp(await response.json()))
  let current=null
  sdk.onAuthStateChanged(firebaseAuth,user=>{
   if(current&&current!==user?.uid){location.reload();return}
   current=user?.uid
   if(user&&!user.emailVerified){verifyScreen(user);return}
   if(user){auth.innerHTML='<p role="status">Opening your account…</p>';start()}else login()
  })
 }catch{auth.innerHTML='<div class="entry card">Google sign-in is unavailable. Check your connection or contact the portal administrator.<a href="/">Try again</a></div>'}
}
const logout='<button type="button" class="outline" onclick="signout()">Sign out</button>'
function profile(edit=false){
 const html='<form id="profile"><h2>'+(edit?'Student profile':'Create your account')+'</h2><p>'+esc(student.email||'Student')+'</p><details><summary>How your documents are used</summary><p>Google Gemini analyses document text. Saved reports include the original text and can be deleted from report history.</p></details><label>Full name<input type="text" id="fullName" maxlength="80" required autocomplete="name"></label><p id="message" role="alert"></p><button class="primary">'+(edit?'Save changes':'Create student profile')+'</button><br>'+logout+'</form>'
 if(edit){
  popup(html)
  if(!firebaseAuth.currentUser.providerData.some(p=>p.providerId==='password')){
   $('dialog section').insertAdjacentHTML('beforeend',btn('Add password login','addPassword()','outline'))
  }
 }
 else auth.innerHTML='<div class="welcome"><img src="art.svg" alt=""><h1>Welcome to Softroniics</h1></div><div class="card entry">'+html+'</div>'
 $('#fullName').value=student.name||firebaseAuth.currentUser.displayName||''
 $('#profile').onsubmit=async e=>{
  e.preventDefault()
  try{student=await api('profile',{method:'POST',body:JSON.stringify({name:$('#fullName').value})});dialog.close();await enter()}
  catch(err){if($('#message'))$('#message').textContent=err.message}
 }
}
async function enter(){
 auth.innerHTML='';document.body.className=''
 $('#avatar').textContent=student.name.split(/\s+/).map(s=>s[0]).slice(0,2).join('').toUpperCase()
 $('#avatar').onclick=()=>offline||student.admin?popup('<h2>'+esc(student.name)+'</h2><p>'+esc(student.loginId||student.email||'Statistics only')+'</p>'+logout):profile(true)
 if(student.manager){
  $('#historyBtn').remove()
  $('#avatar').onclick=()=>popup('<h2>Placement manager</h2>'+logout)
  $('header').insertAdjacentHTML('beforeend',btn('Sign out','signout()','localExit'))
  $('.brand div').innerHTML='<strong>Student Management</strong><br>Placement team'
  return registryUI()
 }
 if(offline||student.admin){
  $('header').insertAdjacentHTML('beforeend',btn('Sign out','signout()','localExit'))
  if(student.admin){
   $('#historyBtn').remove()
   $('.brand div').innerHTML='<strong>Administrator</strong><br>'+(offline?'Offline workspace':'Usage statistics')
   return adminPanel()
  }
 }
 if(offline)$('.brand div').innerHTML='<strong>Offline workspace</strong><br>'+esc(student.model)
 home()
}
async function start(){
 try{
  student=await api('me')
  window.history.replaceState(null,'','/')
  if(adminRequested&&!student.admin){
   auth.innerHTML='<div class="welcome"><h1>Admin access <span>required.</span></h1></div><div class="entry card"><h2>Access denied</h2><p>This account is not an administrator.</p>'+logout+'</div>'
   return
  }
  if(student.name)await enter()
  else if(registering||firebaseAuth.currentUser.providerData.some(p=>p.providerId==='password'))profile()
  else { auth.innerHTML='<div class="welcome"><h1>New to <span>Softroniics?</span></h1></div><div class="card entry"><h2>No student profile yet</h2><p>Register this Google account to get started.</p>'+btn('Register','profile()','primary')+logout+'</div>' }
 }catch(e){auth.innerHTML='<div class="entry">Could not load your account. <a href="/">Try again</a></div>'}
}
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
let roleTitle='',roleDraft='',reference=null,looking=false
function roleForm(){
 const sources=reference?.links||[]
 return '<p class="roleNote">No job description? Choose a suggestion or type any job title, then review the draft before scoring.</p><label>Target role<input type="text" maxlength="100" placeholder="Type any role, e.g. Supply Chain Coordinator" id="roleTitle" list="roles" oninput="changeRole(this.value)"></label><datalist id="roles">'+['Data Analyst','Python Developer','Data Scientist','UI/UX Designer','Digital Marketing Executive','Full Stack Developer'].map(t=>'<option>'+t+'</option>').join('')+'</datalist><button type="button" class="customRole" onclick="customRole()">Other · Enter a custom role</button><button type="button" class="outline" id="generate" onclick="getRole()" '+(looking?'disabled':'')+'>'+(looking?'Finding role requirements…':'Generate description')+'</button><div id="reference">'+(reference?'<p class="roleNote">'+(sources.length?'Web sources checked '+esc(reference.date)+'. Posting dates may vary.':offline?'Offline draft · Based on local model knowledge, without live job listings.':'General draft · Recent postings could not be verified.')+'</p>'+sources.map(({title,url})=>'<a class="source" target="_blank" rel="noopener noreferrer" href="'+esc(url).replaceAll('"','&quot;')+'">'+esc(title)+'</a>').join(' ')+(reference.suggestions?'<iframe title="Google Search suggestions" sandbox="allow-popups allow-popups-to-escape-sandbox" referrerpolicy="no-referrer"></iframe>':'')+'<textarea aria-label="Generated job description" oninput="roleDraft=this.value">'+esc(roleDraft)+'</textarea><small>ATS-style estimate for this draft. Edit it to match your goals.</small>':'')+'</div>'
}
function customRole(){
 const field=$('#roleTitle')
 field.removeAttribute('list')
 field.value=''
 changeRole('')
 field.focus()
}
function changeRole(value){
 roleTitle=value;roleDraft='';reference=null;$('#reference').innerHTML=''
}
async function getRole(){
 if(looking||busy)return
 const title=roleTitle.trim()
 if(title.length<2)return $('#error').textContent='Enter a job title first.'
 looking=true;upload(target)
 let reason=''
 try{
  const draft=await api('role',{method:'POST',body:JSON.stringify({title})})
  if(title===roleTitle.trim()){reference=draft;roleDraft=draft.text}
 }catch(e){reason=e.message}
 finally{
  looking=false
  if($('#generate')&&student){upload(target);$('#error').textContent=reason}
 }
}
async function adminPanel(){
 if(busy||!student?.admin)return
 if(student.admin)$('nav').innerHTML=btn(icon(1)+'Usage statistics','adminPanel()','on')
 else shell(4)
 main.innerHTML='<p role="status">Loading usage…</p>'
 const page=main.firstChild
 try{
  const d=await api('admin')
  if(!page.isConnected)return
  main.innerHTML='<div class="kicker">ADMIN PANEL</div><h2>Portal usage</h2><p>Current totals across all accounts. Student details and report contents are private.</p><div class="stats">'+[[d.students,'Registered students'],[d.authors,'Students with reports'],[d.reports,'Saved reports']].map(([n,label])=>'<div class="card"><h1>'+Number(n)+'</h1>'+label+'</div>').join('')+'</div>'+btn('Refresh','adminPanel()','outline')
 }catch(e){if(page.isConnected)page.textContent=e.message}
}

let localSession='',idleTimer
function armLock(){
 clearTimeout(idleTimer)
 if(localSession)idleTimer=setTimeout(signout,30*60*1000)
}
function offlineLogin(view='login',loginId='',notice=''){
 const create=view==='register',admin=view==='adminlogin'
 document.body.className='locked'
 auth.innerHTML=`<div class="welcome"><div class="kicker">SOFTRONIICS · OFFLINE</div>
 <h1>${admin?'Portal <span>statistics.</span>':'Prepare for <span>your next role.</span>'}</h1>
 <p>${admin?'Review student and report totals without viewing individual reports.':'Your offline reports stay on the host computer. Sign out before another student uses it.'}</p></div>
 <div class="card entry"><div class="tabs access">
 ${[['login','Log in'],['register','Register'],['adminlogin','Admin']].map(([v,title])=>btn(title,"offlineLogin('"+v+"')",v===view?'on':'')).join('')}</div>
 <form id="credentials">
 <h2>${create?'Register offline':admin?'Admin login':'Student or manager login'}</h2>
 <small>${admin?'Use the account created with Setup Offline Admin.':'Use your institution’s ID. Only students can self-register.'}</small>
 ${create?'<label>Full name<input name="studentName" maxlength="80" required autocomplete="name"></label>':''}
 <label>${admin?'Admin ID':create?'Student ID':'Student or manager ID'}<input name="loginId" type="text" autocapitalize="none" spellcheck="false" required autocomplete="username" maxlength="254"></label>
 <label>Password<input name="password" type="password" autocomplete="${create?'new':'current'}-password" minlength="12" maxlength="256" required></label>
 ${create?'<label>Confirm password<input name="confirm" type="password" autocomplete="new-password" required></label><small>Use at least 12 characters. Lost passwords cannot be used to recover encrypted reports.</small>':''}
 <p id="warning" role="alert"></p><button type="submit" class="primary">${create?'Create student account':admin?'View statistics':'Log in'}</button>
 </form></div>`
 const form=$('#credentials'),fields=form.elements,warning=$('#warning')
 fields.loginId.value=loginId
 warning.textContent=notice
 form.onsubmit=async e=>{
  e.preventDefault()
  const password=fields.password.value,loginId=fields.loginId.value.trim()
  if(create&&password!==fields.confirm.value){warning.textContent='Passwords do not match.';return}
  const button=form.querySelector('button')
  button.disabled=true
  warning.textContent='Please wait…'
  try{
   const result=await api(view,{method:'POST',body:JSON.stringify({loginId,password,name:fields.studentName?.value})})
   if(!form.isConnected)return
   if(create){offlineLogin('login',loginId,'Account created. Log in to start.');return}
   localSession=result.session
   await start()
  }catch(e){warning.textContent=e.message}
  finally{button.disabled=false}
 }
}

if(offline)offlineLogin();else bootstrap()

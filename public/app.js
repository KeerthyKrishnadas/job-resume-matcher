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
async function api(path,options){
 const response=await fetch('/api/portal?route='+encodeURIComponent(path),{...options,headers:{'X-Portal':'student','Authorization':'Bearer '+await firebaseAuth.currentUser.getIdToken(),'Content-Type':'application/json'}})
 const result=await response.json()
 if(response.status===401){await signout();throw Error('Sign in again.')}
 if(!response.ok)throw Error(typeof result.detail==='string'?result.detail:'Please check both documents.')
 return result
}
function shell(active,step=false){
 $('nav').innerHTML=nav.map((s,i)=>btn(icon(i)+s,'go('+i+')',i===active?'on':'')).join('')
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
 main.innerHTML='<div class="hero"><div><h1>AI-Powered Resume Analysis & Job Matching</h1><p>Analyse your resume against a job description and get a compatibility score, skill gaps, improvement suggestions, and interview questions.</p><div class="row wrap">'+btn('Start Analysis','upload()','primary')+btn(icon(4)+' View Sample Report','sample()','outline')+btn('Saved reports','historyView()')+'</div></div><img src="art.svg" alt=""></div><div class="features">'+['ATS-style<br>Compatibility Score','Skill Gap<br>Analysis','Resume<br>Improvement Tips','Interview<br>Questions'].map((s,i)=>'<div class="tile"><i>'+icon([4,1,8,3][i])+'</i><span>'+s+'</span></div>').join('')+'</div>'
}
async function sample(){
 if(busy)return
 busy=true
 main.innerHTML='<div class="loading center"><h2>Preparing a sample Gemini report…</h2><progress></progress></div>'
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
 main.innerHTML='<h2>Analyse Your Resume</h2><p>Upload your resume and provide a job description to '+(next?'generate your '+tabs[next].toLowerCase():'get a detailed analysis')+'.</p><div class="grid"><div class="card"><h3>Upload Resume *</h3>PDF or DOCX (Max 10 MB)'+drop('resume')+'</div><div class="card"><h3>Job Description *</h3><div class="tabs small">'+['Paste Job Description','Upload File'].map((s,i)=>btn(s,'mode='+i+';upload(target)',i===mode?'on':'')).join('')+'</div>'+(mode?drop('description')+'<small>PDF, DOCX or TXT · Max 10 MB</small>':'<textarea aria-label="Job description" placeholder="Start with the job title, then add required skills, preferred skills and responsibilities…" oninput="draft=this.value">'+esc(draft)+'</textarea>')+'</div></div><div class="center"><p id="error" role="alert"></p>'+btn('✦ Analyse Resume','run()','primary')+'<p><small>Reports and extracted text are saved to your student account. Delete them from the bell.</small></p></div>'
}
async function run(){
 if(!files.resume||!(mode?files.description:draft.trim()))return $('#error').textContent='Add both a resume and a job description.'
 busy=true
 main.innerHTML='<div class="loading center"><img src="art.svg" alt=""><h2>Analysing Your Resume…</h2><p>Extracting information, matching skills, and generating insights.</p><div class="card row wrap between">'+['Extracting Resume Details','Processing Job Description','Matching & Analysis','Generating Report'].map(s=>'<small>'+s+'</small>').join('')+'</div><br><progress></progress></div>'
 try{
 main.querySelector('p').textContent='Gemini is reviewing your resume and preparing your interview questions…'
 const body=JSON.stringify({resume:await extract(files.resume),job:mode?await extract(files.description):draft})
 const [result]=await Promise.all([api('analyse',{method:'POST',body}),new Promise(resolve=>setTimeout(resolve,1600))])
 data=result;report(target)
 }catch(e){if(!student)return;upload(target);$('#error').textContent=e.message}
 finally{busy=false}
}
function overview(){
 const d=data
 return (d.summary?'<div class="hint"><h3>Gemini assessment</h3>'+esc(d.summary)+'</div>':'')+'<div class="grid"><div class="card"><h3>Key Findings</h3><p>✓ Matched skills · '+list(d.matched)+'</p><p>Missing requirements · '+list(d.missing.filter(s=>!d.preferred.includes(s)))+'</p><p>Related skills · '+list(d.partial)+'</p><p>Missing preferred skills · '+list(d.missing.filter(s=>d.preferred.includes(s)))+'</p></div><div class="card green"><h3>Next Steps</h3>'+['Review improvement suggestions','Prepare for the interview','Update your resume and re-analyse'].map((s,i)=>btn(s,['report(2)','report(3)','upload()'][i])).join('')+'</div></div><div class="card"><h3>Score breakdown</h3>'+Object.entries(d.metrics).map(([k,v])=>'<div class="row between">'+esc(k)+'<b>'+(v===null?'Not assessed':v+'%')+'</b></div>'+(d.reasons?'<p>'+esc(d.reasons[k])+'</p>':'')).join('')+'<small>'+(d.scoring?'Gemini estimates the overall fit from the evidence for the role. Individual ratings explain the assessment and are not averaged. Submitting the same extracted text retrieves this saved report.':'This saved score was calculated using the previous weighted matching method.')+'</small></div>'+[['Resume',d.sections],['Job description',d.job]].map(([title,o])=>'<details class="screen card"><summary>'+title+' · extracted sections</summary>'+Object.entries(o).map(([k,v])=>'<b>'+esc(k)+'</b><pre>'+esc(v)+'</pre>').join('')+'</details>').join('')
}
function gap(){
 const d=data
 return '<div class="card"><h3>Skills Comparison</h3><p>Required · '+list(d.required.filter(s=>!d.preferred.includes(s)))+'</p><p>Preferred · '+list(d.preferred)+'</p><div class="cols">'+[d.matched,d.partial,d.missing].map((a,i)=>'<div class="'+['green','amber','red'][i]+'"><b>'+['Matched','Partial','Missing'][i]+' ('+a.length+')</b>'+a.map(s=>'<p>'+['✓ ','~ ','− '][i]+esc(s)+(d.preferred.includes(s)?' (preferred)':'')+'</p>').join('')+'</div>').join('')+'</div><br><p>Other resume skills · '+list(d.own.filter(s=>!d.matched.includes(s)))+'</p><small>Partial matches indicate related tools or techniques. Verify proficiency separately.</small><h3>Skills needing stronger evidence</h3>'+esc(d.tips['Skill evidence']||'Review project descriptions.')+'</div>'
}
function tips(){
 return '<div class="card"><h3>Resume Improvement Suggestions</h3>'+Object.entries(data.tips).map(([k,v])=>'<b>'+esc(k)+'</b><p>'+esc(v)+'</p>').join('')+'</div>'
}
function questions(idx=-1,printMode=false){
 let groups=Object.entries(data.questions)
 return '<div class="card">'+groups.map(([k,items],i)=>idx<0||idx===i?'<details open><summary>'+esc(k)+' Questions ('+items.length+')</summary>'+items.map(([q,h],n)=>'<div class="question"><b>'+(n+1)+'. '+esc(q)+'</b><div class="hint"><b>What the interviewer expects</b><br>'+esc(h)+'</div></div>').join('')+'</details>':'').join('')+'</div>'
}
function report(tab,idx=-1){
 shell(tab<2?1:tab)
 const d=data
 const score='<div class="row wrap"><div class="ring" style="--n:'+d.score+'%"><div>'+d.score+'/100</div></div><div><h3>Compatibility Score</h3><b class="green">'+(d.score>=80?'Strong match':d.score>=60?'Good match':'Needs improvement')+'</b></div><div class="metrics center">'+['Skills','Projects','Education','Experience'].map(k=>'<small>'+k+' Match<strong>'+(d.metrics[k]===null?'—':d.metrics[k]+'%')+'</strong></small>').join('')+'</div></div><small>Estimated compatibility only. Commercial ATS results may differ. · '+(d.scoring?'Gemini semantic similarity':d.ai?'Legacy automated score · Gemini feedback':'Legacy automated score')+'</small>'
 main.innerHTML='<div class="row between wrap d-flex justify-content-between flex-wrap"><div><h2>'+['Resume Analysis – '+esc(d.role),'Skill Gap Analysis & Improvements','Improvement Suggestions','Expected Interview Questions'][tab]+'</h2><p>'+(d.reused?'Same resume and job · Saved report from ':'')+esc(displayDate(d.date))+'</p></div>'+btn(icon(9)+' Export PDF','window.print()','outline')+'</div><div class="screen">'+(!tab?score:'')+'<div class="tabs">'+tabs.map((s,i)=>btn(s,'report('+i+')',tab===i?'on':'')).join('')+'</div><br>'+[overview(),'<div class="grid">'+gap()+tips()+'</div>','<div class="hint">Strengths · '+list(d.matched)+'<br>Keywords to review · '+list(d.keywords)+'</div>'+tips(),'<div class="grid prep"><div class="card">'+['All Questions',...Object.keys(d.questions)].map((s,i)=>btn(esc(s)+' ('+(i?d.questions[s].length:20)+')','report(3,'+(i-1)+')',idx===i-1?'on':'')).join('')+'</div>'+questions(idx)+'</div>'][tab]+'</div><div class="print"><h2>Softroniics · '+esc(d.role)+'</h2>'+score+overview()+gap()+tips()+questions()+'</div>'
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
async function extract(f){
 const original=await readLocal(f)
 if(f.size>4000000||/\.txt$/i.test(f.name))return original
 const body=new FormData()
 body.append('file',f)
 try{
  const r=await fetch('/api/portal?route=extract',{method:'POST',body,headers:{'X-Portal':'student',Authorization:'Bearer '+await firebaseAuth.currentUser.getIdToken()}})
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


let firebaseAuth, sdk
function login(){
 student=null;dialog.close();main.innerHTML='';data=null;files={};draft='';historyData=null;
 document.body.className='locked'
 auth.innerHTML='<div class="welcome"><img src="art.svg" alt=""><h1>Student placement portal</h1><p>Compare your resume with a job description, review skill gaps and practise interview questions.</p></div><div class="card entry"><i>'+icon(4)+'</i><h2>Student login</h2><p>Use your Google account to access your resume reports across devices.</p><button class="outline" id="google">Continue with Google</button><p id="warning" role="alert"></p><hr><small>New student? Sign in with Google and confirm your name to create your profile.</small></div>'
 const button=$('#google')
 button.onclick=async()=>{
  button.disabled=true
  try{
   const provider=new sdk.GoogleAuthProvider()
   provider.setCustomParameters({prompt:'select_account'})
   await sdk.signInWithPopup(firebaseAuth,provider)
  }catch(e){
   if(button.isConnected)$('#warning').textContent=e.code==='auth/popup-blocked'?'Allow pop-ups for this site and try again.':e.code==='auth/unauthorized-domain'?'This domain needs approval in Firebase Authentication.':'Sign-in did not finish. Please try again.'
  }finally{button.disabled=false}
 }
}
async function signout(){await sdk.signOut(firebaseAuth)}
async function bootstrap(){
 try{
  const response=await fetch('/api/portal?route=config')
  if(!response.ok)throw Error()
  const app=await import('https://www.gstatic.com/firebasejs/11.10.0/firebase-app.js')
  sdk=await import('https://www.gstatic.com/firebasejs/11.10.0/firebase-auth.js')
  firebaseAuth=sdk.getAuth(app.initializeApp(await response.json()))
  let current=null
  sdk.onAuthStateChanged(firebaseAuth,user=>{
   if(current&&current!==user?.uid){location.reload();return}
   current=user?.uid
   if(user){auth.innerHTML='';start()}else login()
  })
 }catch{auth.innerHTML='<div class="entry card">Google sign-in is unavailable. Check your connection or contact the portal administrator.<a href="/">Try again</a></div>'}
}
const logout='<button type="button" class="outline" onclick="signout()">Sign out</button>'
function profile(edit=false){
 const html='<form id="profile"><h2>'+(edit?'Student profile':'Create your account')+'</h2><p>'+esc(student.email||'Student')+'</p><details><summary>How your documents are used</summary><p>Google Gemini analyses document text. Saved reports include the original text and can be deleted from report history.</p></details><label>Full name<input type="text" id="fullName" maxlength="80" required autocomplete="name"></label><p id="message" role="alert"></p><button class="primary">'+(edit?'Save changes':'Create student profile')+'</button><br>'+logout+'</form>'
 if(edit)popup(html)
 else auth.innerHTML='<div class="welcome"><img src="art.svg" alt=""><h1>Welcome to Softroniics</h1></div><div class="card entry">'+html+'</div>'
 $('#fullName').value=student.name||firebaseAuth.currentUser.displayName||''
 $('#profile').onsubmit=async e=>{
  e.preventDefault()
  try{student=await api('profile',{method:'POST',body:JSON.stringify({name:$('#fullName').value})});dialog.close();await enter()}
  catch(err){if($('#message'))$('#message').textContent=err.message}
 }
}
async function enter(){
 historyData=await api('history')
 auth.innerHTML='';document.body.className=''
 $('#avatar').textContent=student.name.split(/\s+/).map(s=>s[0]).slice(0,2).join('').toUpperCase()
 $('#avatar').onclick=()=>profile(true)
 home()
}
async function start(){
 try{
  student=await api('me')
  window.history.replaceState(null,'','/')
  if(student.name)await enter()
  else profile()
 }catch(e){if(!auth.innerHTML)auth.innerHTML='<div class="entry">Could not load your account. <a href="/">Try again</a></div>'}
}
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
bootstrap()

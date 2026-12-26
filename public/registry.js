function registryUI(){
 const root=document.querySelector('article')
 root.classList.add('registry')
 const safe=v=>esc(v??'').replaceAll('"','&quot;')
 const personal={student_id:'Student ID',name:'Full name',email:'Email',phone:'Phone number',branch:'Branch'}
 const domain={domain:'Training domain',batch:'Batch',start:'Course start date',expected:'Expected completion date',completed:'Actual completion date',status:'Course status',coordinator:'Placement coordinator',trainer:'Trainer details',category:'Category',eligibility:'Placement eligibility'}
 const choices={status:['Active','On hold','Completed','Withdrawn'],category:['','A','B','C'],eligibility:['Pending','Eligible','Ineligible']}
 const labels=['Dashboard','Student list','Add student']
 let params={},seq=0,timer
 const action=(label,key,cls='outline')=>'<button type="button" class="'+cls+'" data-do="'+key+'">'+label+'</button>'
 const options=(items,value)=>items.map(x=>'<option value="'+safe(x)+'" '+(x===value?'selected':'')+'>'+safe(x||'Unassigned')+'</option>').join('')
 function page(title,active,body,actions=''){
  clearTimeout(timer);seq++
  $('nav').innerHTML=labels.map((label,i)=>action(icon(i)+label,['dashboard','list','add'][i],active===i?'on':'')).join('')
  root.innerHTML='<div class="regHead"><div><small>PLACEMENT TEAM</small><h2>'+safe(title)+'</h2></div><div>'+actions+'</div></div><p id="regError" role="alert"></p>'+body
  window.scrollTo(0,0)
 }
 function error(e){$('#regError').textContent=e.message}
 function table(rows){
  if(!rows.length)return '<div class="regEmpty">No students found. Add a student or adjust the filters.</div>'
  return '<div class="regTable"><table><thead><tr><th>Student</th><th>Branch</th><th>Domain · Batch · Status</th><th>Contact</th></tr></thead><tbody>'+rows.map(r=>
   '<tr data-do="view:'+r.id+'"><td>'+action(safe(r.name),'view:'+r.id,'regLink')+'<br>'+safe(r.student_id)+'</td><td>'+safe(r.branch)+'</td><td>'+r.courses.map(c=>safe(c.domain+' · '+c.batch)+' <span class="regBadge">'+safe(c.status)+'</span>').join('<br>')+'</td><td>'+safe(r.email)+'<br>'+safe(r.phone)+'</td></tr>').join('')+'</tbody></table></div>'
 }
 const add=action('+ Add student','add','primary')
 async function list(dashboard=false,refresh=false){
  if(!refresh)page(dashboard?'Student management':'Student list',dashboard?0:1,'<section id="directory">Loading students…</section>',add)
  const id=++seq
  try{
   const d=await api('registry',{},dashboard?{}:params)
   if(id!==seq)return
   if(dashboard){
    $('#directory').innerHTML='<div class="regStats">'+[['Students',d.total],['Enrolments',d.enrollments],['Eligible enrolments',d.eligible]].map(([l,n])=>'<div class="card">'+l+'<strong>'+n+'</strong></div>').join('')+'</div><div class="regHead"><h3>Student directory</h3>'+action('View all','list')+'</div>'+table(d.rows.slice(0,6))
    return
   }
   if(!refresh){
    $('#directory').innerHTML='<form class="regGrid card" id="filters"><label>Name or ID<input type="search" name="q" placeholder="Search students" value="'+safe(params.q)+'"></label>'+Object.entries(d.options).map(([k,items])=>'<label>'+safe(personal[k]||domain[k])+'<select name="'+k+'"><option value="">All</option>'+options(items,params[k])+'</select></label>').join('')+action('Clear filters','clear')+'</form><section id="matches"></section>'
    const form=$('#filters')
    form.onsubmit=e=>e.preventDefault()
    form.oninput=()=>{clearTimeout(timer);seq++;params=Object.fromEntries(new FormData(form));timer=setTimeout(()=>list(false,true),240)}
   }
   const n=params.offset||0
   $('#matches').innerHTML='<p>'+d.count+' matching student'+(d.count===1?'':'s')+'</p>'+table(d.rows)+(n?action('Previous','prev'):'')+(n+25<d.count?action('Next','next'):'')
  }catch(e){if(id===seq)error(e)}
 }
 function details(fields,obj){
  return '<dl class="regGrid">'+Object.entries(fields).map(([key,label])=>'<div><dt>'+label+'</dt><dd>'+safe(obj[key]||'Not recorded')+'</dd></div>').join('')+'</dl>'
 }
 function history(course){
  return ['Attendance history','Monthly test performance','Technical assessment','Soft-skill assessment','Oral test','Mock interview','Company applications','Interview history','Offer and joining status'].map(label=>{
   const rows=course.assessments.filter(a=>a.kind===label)
   return '<div><dt>'+label+'</dt><dd>'+ (rows.length?rows.map(a=>safe(a.date+' · '+a.score+'/100')).join('<br>'):'No records yet')+'</dd></div>'
  }).join('')
 }
 function profile(r){
  page(r.name,1,'<section class="card"><h3>Personal details</h3>'+details(personal,r)+'<dt>Resume versions</dt><dd>No versions linked yet</dd></section>'+r.courses.map(c=>'<section class="card"><h3>'+safe(c.domain)+'</h3>'+details(domain,c)+'<h4>Progress and placement</h4><dl class="regGrid">'+history(c)+'</dl></section>').join('')+action('Delete student','delete','regDelete'),action('Back to list','list')+action('Edit student','edit','primary'))
  $('[data-do="edit"]').onclick=()=>edit(r)
  $('[data-do="delete"]').onclick=async()=>{
   if(!confirm('Delete '+r.student_id+' and all associated enrolments? This cannot be undone.'))return
   try{await api('registry/'+r.id,{method:'DELETE',body:JSON.stringify({revision:r.revision})});params={};list()}catch(e){error(e);window.scrollTo(0,0)}
  }
 }
 function fields(labels,obj){
  return Object.entries(labels).map(([k,l])=>{
   const type=['start','expected','completed'].includes(k)?'date':k==='email'?'email':k==='phone'?'tel':'text'
   return '<label>'+l+(k==='completed'?' (if completed)':'')+(choices[k]?'<select name="'+k+'">'+options(choices[k],obj[k])+'</select>':'<input name="'+k+'" type="'+type+'" value="'+safe(obj[k])+'" '+(k==='completed'?'':'required')+' maxlength="'+({student_id:48,email:254,phone:25,branch:80,batch:60,trainer:160}[k]||100)+'">')+'</label>'
  }).join('')
 }
 function course(c={}){
  return '<fieldset class="card" data-id="'+(c.id||'')+'"><div class="regHead"><h3>Course details</h3>'+action('Remove domain','remove','regDelete')+'</div><div class="regGrid">'+fields(domain,c)+'</div></fieldset>'
 }
 function edit(r={}){
  page(r.id?'Edit student':'Add student',r.id?1:2,'<form id="studentForm"><section class="card"><h3>Personal details</h3><div class="regGrid">'+fields(personal,r)+'</div></section><div id="courses">'+(r.courses||[{}]).map(course).join('')+'</div>'+action('+ Add domain','domain')+'<hr><button class="primary" type="submit">Save student</button>'+action('Cancel',r.id?'view:'+r.id:'list')+'</form>')
  const form=$('#studentForm')
  form.onsubmit=async e=>{
   e.preventDefault()
   const read=(el,keys)=>Object.fromEntries(Object.keys(keys).map(k=>[k,el.querySelector('[name="'+k+'"]').value.trim()]))
   const courses=Array.from(form.querySelectorAll('fieldset'),el=>{
    const c=read(el,domain)
    if(el.dataset.id)c.id=Number(el.dataset.id)
    if(!c.completed)c.completed=null
    return c
   })
   const button=form.querySelector('[type=submit]')
   button.disabled=true
   try{
    const record=await api(r.id?'registry/'+r.id:'registry',{method:r.id?'PUT':'POST',body:JSON.stringify({...read(form,personal),courses,revision:r.revision})})
    if(form.isConnected)profile(record)
   }catch(e){if(form.isConnected){error(e);window.scrollTo(0,0)}}
   finally{button.disabled=false}
  }
 }
 async function click(e){
  const el=e.target.closest('[data-do]')
  if(!el)return
  const [key,id]=el.dataset.do.split(':')
  if(key==='dashboard')list(true)
  if(key==='list')list()
  if(key==='clear'){params={};list()}
  if(key==='prev'||key==='next'){params.offset=Math.max(0,(params.offset||0)+(key==='prev'?-25:25));list()}
  if(key==='add')edit()
  if(key==='domain')$('#courses').insertAdjacentHTML('beforeend',course())
  if(key==='remove'){
   if($('#courses').children.length===1)return alert('Keep at least one training domain.')
   if(!el.closest('fieldset').dataset.id||confirm('Remove this domain when you save?'))el.closest('fieldset').remove()
  }
  if(key==='view'){
   const ticket=++seq
   try{const r=await api('registry/'+id);if(seq===ticket)profile(r)}catch(err){if(ticket===seq)error(err)}
  }
 }
 root.onclick=click
 $('nav').onclick=click
 list(true)
}

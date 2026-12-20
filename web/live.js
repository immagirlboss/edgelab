const traces={}, policies=['FIFO','Governor']
let selected='gpu', active=null, local=[], upload=null, inputName='Meimei'
const format=n=>n.toLocaleString('en-US',{maximumFractionDigits:3})
const latency=n=>n==null?'—':format(n)+' ms'
const diff=(a,b)=>a&&b!=null?((b/a-1)*100).toFixed(1)+'%':'—'
const sum=(arr,f)=>arr.reduce((n,item)=>n+f(item),0)
function median(values){
  const s=values.filter(Number.isFinite).sort((a,b)=>a-b)
  return s.length?(s[Math.floor((s.length-1)/2)]+s[Math.floor(s.length/2)])/2:null
}
function parseTrace(text,label){
  const data=text.trim().split(/\r?\n/).map(s=>JSON.parse(s))
  const pairs=new Map()
  for(const r of data){
    if(!r.final)continue
    const id=r.pair??1
    if(!policies.includes(r.mode)||r.rows.length!==3||!r.rows.every(row=>
      ['missed','completed','skipped','offered'].every(k=>Number.isInteger(row[k])&&row[k]>=0)
      &&row.offered===row.completed+row.skipped+row.missed
      &&(row.p95_ms===null||Number.isFinite(row.p95_ms)&&row.p95_ms>=0)))throw Error()
    if(!pairs.has(id))pairs.set(id,{})
    if(pairs.get(id)[r.mode])throw Error()
    pairs.get(id)[r.mode]=r
  }
  const trials=[...pairs.values()]
  if(!trials.length||trials.some(p=>!p.FIFO||!p.Governor||p.FIFO.rows.some((r,i)=>r.offered!==p.Governor.rows[i].offered)))throw Error()
  const metrics=policies.map(k=>{
    const rows=trials.map(t=>t[k].rows)
    return {miss:sum(rows,r=>r[0].missed+r[1].missed),done:sum(rows,r=>sum(r,x=>x.completed)),
      skipped:sum(rows,r=>r[2].skipped),archive:sum(rows,r=>r[2].completed),
      p95:[0,1,2].map(i=>median(rows.map(r=>r[i].p95_ms)))}
  })
  return {data,trials,metrics,label,models:trials[0].FIFO.models||['Front','Inspection','Archive']}
}
function drawPlot(){
  const trace=traces[selected],width=$('graph').clientWidth
  if(!trace||!width)return
  const model=$('model').selectedIndex
  const sets=policies.map(k=>trace.trials.map(t=>t[k].rows[model].p95_ms))
  const single=sets[0].length===1
  const max=Math.max(.01,...sets.flat().filter(Number.isFinite))
  const unit=10**Math.floor(Math.log10(max/4))
  const step=[1,1.5,2,2.5,3,4,5,6,8,10].find(n=>4*n*unit>=max)*unit
  const x=i=>40+(width-76)*i/Math.max(1,sets[0].length-1)
  const y=n=>163-144*n/(step*4)
  let svg='<svg role="img" aria-label="FIFO and governor p95 latency in milliseconds" viewBox="0 0 '+width+' 198">'
  if(single){
    sets.forEach(([v],k)=>{
      const top=36+78*k
      svg+='<text x="0" y="'+(top-7)+'">'+policies[k]+' · '+latency(v)+'</text><rect y="'+top+'" rx="4" width="'+(width-3)*(v||0)/max+'" height="20" fill="var(--'+(k?'line':'gray')+')"/>'
    })
  }else{
    for(let j=0;j<=4;j++){
      const h=y(j*step)
      svg+='<path d="M40 '+h+'H'+(width-36)+'" stroke="var(--rule)"/><text x="29" y="'+(h+4)+'" text-anchor="end">'+format(j*step)+'</text>'
    }
    sets[0].forEach((_,i)=>{
      if(i%Math.ceil(sets[0].length*62/(width-50))===0)svg+='<text x="'+x(i)+'" y="187" text-anchor="middle">Trial '+(i+1)+'</text>'
    })
    sets.forEach((values,k)=>{
      const color=k?'var(--line)':'var(--gray)'
      const path=values.map((v,i)=>v==null?'':(values[i-1]==null?'M':'L')+x(i)+' '+y(v)).join(' ')
      svg+='<path d="'+path+'" stroke="'+color+'" stroke-width="2.4" fill="none"/>'
      values.forEach((v,i)=>{
        if(v==null)return
        svg+='<circle cx="'+x(i)+'" cy="'+y(v)+'" r="4" stroke="'+color+'" stroke-width="2" fill="var(--bg)"><title>'+policies[k]+' · '+latency(v)+'</title></circle>'
      })
    })
  }
  $('graph').innerHTML=svg+'</svg>'
  $('chartTitle').textContent=single?'Latency':'Latency by trial'
  document.querySelector('.key').hidden=single
}
function show(key){
  const t=traces[key]
  if(!t)return
  selected=key
  for(const b of $('devices').children)b.setAttribute('aria-pressed',String(b.dataset.key===key))
  const [a,b]=t.metrics,n=t.trials.length
  $('source').textContent=t.label+'  ·  '+n+' paired trial'+(n===1?'':'s')+'  ·  '+t.trials[0].FIFO.backend
  $('summary').innerHTML=[
    ['Front p95 latency',b.p95[0]==null?'—':format(b.p95[0])+' <em>ms</em>',diff(a.p95[0],b.p95[0])+' vs. FIFO'],
    ['Critical misses',format(b.miss),format(a.miss)+' with FIFO'],
    ['On-time completions',format(b.done),format(a.done)+' with FIFO']
  ].map(([title,value,note])=>'<article>'+title+'<strong>'+value+'</strong><span>'+note+'</span></article>').join('')
  $('trade').textContent='The governor skipped '+format(b.skipped)+' archive frames and finished '+format(b.archive)+' on time, compared with '+format(a.archive)+' for FIFO.'
  $('modelRows').replaceChildren()
  Array.from({length:3},(_,i)=>t.models?.[i]??['Front','Inspection','Archive'][i]).forEach((model,i)=>{
    $('model').options[i].textContent=model
    const row=$('modelRows').insertRow()
    for(const text of [model,latency(a.p95[i]),latency(b.p95[i]),diff(a.p95[i],b.p95[i])])row.insertCell().textContent=text
  })
  $('counts').textContent='The governor met '+format(sum(t.trials,p=>p.Governor.rows[0].completed+p.Governor.rows[1].completed))+' critical deadlines across front and inspection workloads.'
  drawPlot()
}
function route(){
  const view=location.hash==='#simulation'?'sim':location.hash==='#benchmark'?'bench':'scheduler'
  for(const [key,id] of [['sim','sim'],['bench','report'],['scheduler','scheduler']]){
    $(id).hidden=view!==key
    $(key+'Link').toggleAttribute('aria-current',view===key)
  }
  if(view==='sim')draw()
  else pause()
  if(view==='bench')drawPlot()
  if(view!=='scheduler')window.stopReplay?.()
  document.title='EdgeLab — '+$(view+'Link').textContent
}
window.onhashchange=route
route()
new ResizeObserver(drawPlot).observe($('graph'))
$('model').onchange=drawPlot
for(const b of $('devices').children)b.onclick=()=>show(b.dataset.key)
function extraTrace(t,name){
  traces.other=t
  const b=$('devices').lastElementChild
  b.hidden=false
  b.textContent=name
  show('other')
}
function saveTrace(data,name){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([data.map(r=>JSON.stringify(r)).join('\n')+'\n']))
  a.download=name+'.ndjson'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
$('download').onclick=()=>saveTrace(traces[selected].data,selected)
$('upload').onclick=()=>$('trace').click()
$('trace').onchange=async()=>{
  try{
    const file=$('trace').files[0]
    if(!file)return
    extraTrace(parseTrace(await file.text(),'Imported recording'),'Imported')
    $('notice').textContent='Loaded '+file.name
  }catch{$('notice').textContent='Choose a complete paired benchmark in NDJSON format.'}
  $('trace').value=''
}
$('change').onclick=()=>$('photo').click()
function pick(file){
  if(upload)URL.revokeObjectURL($('preview').src)
  upload=file
  inputName=file?.name||'Meimei'
  $('filename').textContent=inputName
  $('preview').src=file?URL.createObjectURL(file):'assets/meimei.jpg'
  $('restore').hidden=!file
  $('progress').textContent=$('telemetry').textContent=''
  $('exportLive').hidden=true
}
$('photo').onchange=()=>{
  if($('photo').files.length)pick($('photo').files[0])
  $('photo').value=''
}
$('restore').onclick=()=>pick(null)
$('kind').onchange=()=>{$('budget').hidden=$('kind').value!=='run'}
$('exportLive').onclick=()=>saveTrace(local,'local-run')
function update(r,compare){
  if(compare){
    const [front,inspection,archive]=r.rows
    $('progress').textContent=r.mode+' · '+r.elapsed.toFixed(1)+' s · '+format(front.missed+inspection.missed)+' critical misses · '+archive.skipped+' archive skips'
  }else{
    $('progress').textContent=r.prediction+' · '+r.confidence+'% confidence · '+r.seconds+' s · '+r.fps+' inferences/s · '+r.p95+' ms p95'
  }
  $('telemetry').textContent='Process CPU '+r.cpu+'%  ·  Memory '+r.rss+' MiB'+(compare?'':'  ·  System CPU '+r.host+'%')
}
$('run').onclick=async()=>{
  if(active){active.abort();return}
  active=new AbortController()
  const controls=['budget','kind','change','restore']
  controls.forEach(k=>$(k).disabled=true)
  $('run').textContent='Stop'
  $('progress').textContent='Preparing '+inputName+'…'
  $('telemetry').textContent=''
  $('exportLive').hidden=true
  local=[]
  const compare=$('kind').value==='compare'
  try{
    const response=await fetch('/'+$('kind').value,{method:'POST',headers:{'X-EdgeLab':'1',Budget:$('budget').value},body:upload,signal:active.signal})
    if(!response.ok)throw Error(response.status===409?'Worker busy. Try again shortly.':'Use a JPEG or PNG under 8 MiB and 25 megapixels.')
    const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer=''
    while(true){
      const {value,done}=await reader.read()
      if(done)break
      const lines=(buffer+value).split('\n')
      buffer=lines.pop()
      for(const line of lines){
        const r=JSON.parse(line)
        local.push(r)
        update(r,compare)
      }
    }
    if(compare){
      extraTrace(parseTrace(local.map(r=>JSON.stringify(r)).join('\n'),'Local · '+inputName),'Local')
      window.addReplay(local,inputName)
    }
    $('progress').textContent='Complete · '+$('progress').textContent
  }catch(e){
    $('progress').textContent=e.name==='AbortError'?'Stopped.':e.message
  }finally{
    active=null
    controls.forEach(k=>$(k).disabled=false)
    $('run').textContent='Run locally'
    $('exportLive').hidden=!local.length
  }
}
async function loadReports(){
  if(location.protocol==='file:'){
    $('source').innerHTML='Open <a href="http://127.0.0.1:8765/">the local server</a> for saved results and live inference.'
    $('run').disabled=true
    return
  }
  await Promise.all([['gpu','benchmarks/t4/gpu.ndjson'],['mac','benchmarks/mac/isolated.ndjson']].map(async([key,path])=>{
    const b=document.querySelector('[data-key="'+key+'"]')
    b.disabled=true
    try{
      traces[key]=parseTrace(await (await fetch(path)).text(),'Recorded benchmark')
      b.disabled=false
      if(selected===key)show(key)
    }catch{if(selected===key)$('source').textContent='Could not load recorded trials. Restart the local server.'}
  }))
}
loadReports()

// Static hosts serve the recordings without the Mac inference worker.
if(location.hostname!=='127.0.0.1' && location.protocol!=='file:'){
  $('local').innerHTML='<p>To benchmark a new image, <a href="https://github.com/immagirlboss/edgelab#run-locally">run EdgeLab locally</a>.</p>'
}

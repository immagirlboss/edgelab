'use strict'
;(()=>{
  const names=['Front','Inspection','Archive']
  const fmt=n=>n.toLocaleString('en-US')
  const ms=x=>(1000*x).toFixed(2)+' ms'
  const clamp=(x,max)=>Math.min(max,Math.max(0,x))
  const modes=['FIFO','Governor']
  const saved={}
  let device='mac',mode=1,series,duration,period,now=0,request=0,animation,localName
  function stop(){
    cancelAnimationFrame(animation)
    animation=null
    $('togglePlay').textContent=now>=duration?'Replay':'Play'
  }
  window.stopReplay=stop
  window.addReplay=(records,name)=>{
    saved.local=records
    localName=name
    $('replayDevices').lastElementChild.hidden=false
    device='local'
    load()
  }
  function activate(id,attr,value){
    for(const b of $(id).children)b.setAttribute('aria-pressed',String(b.dataset[attr]===String(value)))
  }
  const promoted=e=>e.end && e.queue.some(id=>id<e.id)
  async function load(){
    const token=++request
    stop()
    const gpu=device==='gpu'
    const key=device==='mac'?$('pressure').value:device
    activate('replayDevices','device',device)
    $('origin').textContent='Loading recorded run…'
    $('session').hidden=true
    try{
      if(!saved[key]){
        const response=await fetch(gpu?'benchmarks/t4/gpu.ndjson': 'benchmarks/replays/replay-'+key+'.ndjson')
        if(!response.ok)throw Error()
        saved[key]=(await response.text()).trim().split('\n').map(s=>JSON.parse(s))
      }
      if(token!==request)return
      const records=saved[key].filter(r=>!gpu||r.pair===+$('pair').value)
      series=modes.map(m=>{
        const samples=records.filter(r=>r.mode===m)
        const events=samples.flatMap(s=>s.events||[])
        return {samples,events,byId:new Map(events.map(e=>[e.id,e]))}
      })
      const first=records[0]
      period=first.period??first.period_ms/1000
      duration=Math.max(...series.map(s=>Math.max(s.samples.at(-1).elapsed,s.events.at(-1)?.end||0,s.events.at(-1)?.at||0)))
      $('origin').textContent=gpu?'Tesla T4 · TensorRT 10.16 · Recorded every 0.5 s · 4× archive burst':
        (device==='mac'?'Mac M2 · Meimei':'Local · '+localName)+' · ONNX Runtime · '+ms(period)+' deadline'
      $('timelineTitle').textContent=gpu?'Critical misses over time':'Execution timeline'
      $('pressureLabel').hidden=device!=='mac'
      $('pair').hidden=!gpu
      $('inspectMode').hidden=gpu
      $('rankJump').hidden=gpu||!series[1].events.some(promoted)
      $('jump').hidden=gpu||!series[1].events.some(e=>e.action==='Skipped')
      $('cursor').max=duration
      $('session').hidden=false
      mode=1
      const skipped=series[1].events.filter(e=>e.action==='Skipped')
      const highlight=series[1].events.find(promoted)||skipped.find(e=>e.queue.length>1)||skipped[0]
      $('rate').value=gpu?'1':'0.25'
      seek(gpu?duration*.55:highlight?.at??duration*.5)
    }catch{
      if(token===request)$('origin').textContent='Replay unavailable. Open the dashboard through the local EdgeLab server.'
    }
  }
  const allocation=(values)=>values.map((v,i)=>'<span class="tone'+i+'" style="width:'+v+'%"></span>').join('')
  function mac(){
    const span=Math.min(duration,period*4)
    const start=clamp(now-span/2,duration-span)
    const pct=t=>100*(t-start)/span
    const picked=series[mode].events.findLast(e=>e.at<=now)||series[mode].events[0]
    $('tracks').innerHTML='<div class="axis"><span>'+start.toFixed(3)+' s</span><span>'+(start+span).toFixed(3)+' s</span></div>'+series.map(({events},k)=>{
      const blocks=events.filter(e=>(e.end??e.at)>=start&&e.at<=start+span).map(e=>{
        const left=Math.max(0,pct(e.begin??e.at))
        const width=Math.min(100,pct(e.end??e.at))-left
        const title=modes[k]+' · '+names[e.stream]+' · '+e.action+' · '+ms(e.at)
        return '<button tabindex="-1" data-track="'+k+'" data-event="'+e.id+'" title="'+title+'" aria-label="'+title+'" class="block tone'+e.stream+(e===picked?' picked':'')+(e.end?'':' marker')+'" style="left:'+left+'%;width:'+Math.max(width,0)+'%"></button>'
      }).join('')
      return '<div class="lane"><b>'+modes[k]+'</b><div class="track">'+blocks+'<div class="needle" style="left:'+pct(now)+'%"></div></div></div>'
    }).join('')+'<div class="palette">'+names.map((n,i)=>'<span><i class="tone'+i+'"></i>'+n+'</span>').join('')+'<span>× &nbsp;Skipped / expired</span></div>'
    const e=picked
    const budget=Math.min(e.deadline,e.next_front)-e.at
    const action=e.end?'Run':e.action==='Skipped'?'Skip':'Expire'
    let why
    if(e.action==='Expired')why='The deadline passed before dispatch.'
    else if(!mode)why='This frame arrived first. FIFO dispatches in arrival order.'
    else if(e.stream===2)why='With a 10% margin, this job needs '+ms(e.estimate*1.1)+'. '+ms(budget)+' remains before '+(e.deadline<e.next_front?'its deadline.':'the next front frame.')
    else if(promoted(e)){
      const older=series[1].byId.get(Math.min(...e.queue))
      why=names[e.stream]+' outranks '+names[older.stream].toLowerCase()+' #'+older.id+', which arrived '+ms(e.release-older.release)+' earlier. FIFO would select the oldest job in this queue.'
    }
    else why=names[e.stream]+' has the highest priority among waiting frames. Ties follow arrival order.'
    $('decision').innerHTML='<section><h2>Queue at dispatch</h2><div class="queue">'+e.queue.map((id,i)=>{
      const job=series[mode].byId.get(id)
      return '<div><small>'+(i+1)+'</small><b>'+names[job.stream]+'</b><span>'+jobName(job.stream)+'</span><small>#'+id+'</small></div>'
    }).join('')+'</div></section><section><h2>'+action+' '+names[e.stream].toLowerCase()+' #'+e.id+'</h2><p>'+why+'</p><p>'+ms(e.at)+' · '+e.action+(e.end?' · '+ms(e.end-e.begin)+' execution':'')+'</p></section>'
    $('allocation').innerHTML='<h2>Inference time by model <small>Full run</small></h2>'+series.map(({events},k)=>{
      const times=names.map((_,i)=>sum(events,e=>e.stream===i&&e.end?e.end-e.begin:0))
      const shares=times.map(v=>100*v/sum(times,x=>x))
      return '<div class="lane"><b>'+modes[k]+'</b><div class="share">'+allocation(shares)+'</div></div><div class="split">'+shares.map((v,i)=>names[i]+' '+v.toFixed(1)+'%').join(' &nbsp; · &nbsp; ')+'</div>'
    }).join('')+resultLine()
  }
  const jobName=i=>series[0].samples[0].models[i]
  const missed=s=>s.rows[0].missed+s.rows[1].missed
  function resultLine(){
    const [a,b]=series.map(s=>s.samples.at(-1))
    return '<p>Across the full run, FIFO missed '+fmt(missed(a))+' critical deadlines. The governor missed '+fmt(missed(b))+' and skipped '+fmt(b.rows[2].skipped)+' archive frames.</p>'
  }
  function gpu(){
    const max=Math.max(1,...series.map(s=>missed(s.samples.at(-1))))
    const x=t=>600*t/duration,y=n=>129-119*n/max
    const steps=series.map(({samples},k)=>{
      let path='M0 129'
      for(const r of samples)path+=' H'+x(r.elapsed)+' V'+y(missed(r))
      return '<path d="'+path+'" fill="none" stroke="var(--'+(k?'line':'gray')+')" stroke-width="2.5" vector-effect="non-scaling-stroke"/>'
    })
    $('tracks').innerHTML='<div class="gpuPlot"><span>'+fmt(max)+'</span><span>0</span><svg viewBox="0 0 600 140" preserveAspectRatio="none"><rect x="200" width="200" height="140" fill="var(--soft)"/>'+steps.join('')+'<path d="M'+x(now)+' 0v140" stroke="currentColor"/></svg></div><div class="key"><span>FIFO</span><span>Governor</span>Shaded · 4× burst</div>'
    const samples=series.map(s=>s.samples.findLast(r=>r.elapsed<=now))
    $('decision').innerHTML='<section class="snap"><h2>Last recorded snapshot</h2><table><thead><tr><th>Metric</th>'+samples.map((s,k)=>'<th>'+modes[k]+' · '+(s?.elapsed??0).toFixed(2)+' s</th>').join('')+'</tr></thead><tbody>'+
      [['Critical misses',missed],['On time',s=>sum(s.rows,r=>r.completed)],['Archive skips',s=>s.rows[2].skipped],['Front p95',s=>latency(s.rows[0].p95_ms)]].map(([label,f])=>'<tr><td>'+label+'</td>'+samples.map(s=>'<td>'+(s?fmt(f(s)):'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table></section>'
    $('allocation').innerHTML=resultLine()+'<p>Switch to Mac M2 to inspect individual jobs and time allocation. The GPU recording contains counters only.</p>'
  }
  function seek(t){
    now=clamp(t,duration)
    $('position').textContent=now.toFixed(3)+' / '+duration.toFixed(2)+' s'
    $('cursor').value=now
    activate('inspectMode','mode',mode)
    if(device==='gpu')gpu()
    else mac()
    if(now>=duration||!animation)stop()
  }
  function step(direction,skip=false){
    stop()
    if(skip)mode=1
    const times=device==='gpu'?[...new Set(series.flatMap(s=>s.samples.map(r=>r.elapsed)))].sort((a,b)=>a-b):
      series[mode].events.filter(e=>!skip||e.action==='Skipped').map(e=>e.at)
    seek(direction<0?times.findLast(t=>t<now)??0:times.find(t=>t>now)??(skip?times[0]:duration))
  }
  $('next').onclick=()=>step(1)
  $('previous').onclick=()=>step(-1)
  $('rankJump').onclick=()=>{
    stop()
    mode=1
    const ranked=series[1].events.filter(promoted)
    seek((ranked.find(e=>e.at>now)||ranked[0]).at)
  }
  $('jump').onclick=()=>step(1,true)
  $('cursor').oninput=e=>{stop();seek(+e.target.value)}
  $('tracks').onclick=ev=>{
    const b=ev.target.closest('[data-event]')
    if(!b)return
    stop()
    mode=+b.dataset.track
    seek(series[mode].byId.get(+b.dataset.event).at)
  }
  $('togglePlay').onclick=()=>{
    if(animation)return stop()
    if(now>=duration)seek(0)
    let last=performance.now()
    $('togglePlay').textContent='Pause'
    function tick(t){
      if(t-last>=40){
        seek(now+(t-last)*+$('rate').value/1000)
        last=t
      }
      if(animation)animation=requestAnimationFrame(tick)
    }
    animation=requestAnimationFrame(tick)
  }
  for(const b of $('replayDevices').children)b.onclick=()=>{device=b.dataset.device;load()}
  for(const b of $('inspectMode').children)b.onclick=()=>{mode=+b.dataset.mode;seek(now)}
  $('pressure').onchange=$('pair').onchange=load
  $('exportReplay').onclick=()=>saveTrace(series.flatMap(s=>s.samples),'replay-'+device)
  load()
})()

const $=id=>document.getElementById(id)
let runs,timer
const total=(rows,key)=>rows.reduce((sum,r)=>sum+r[key],0)
const misses=b=>total(b.rows.slice(0,2),'miss')
function chart(samples){
  let svg='<svg viewBox="0 0 480 158" role="img" aria-label="Stacked compute usage in half-second intervals"><g font-size="12" fill="var(--sub)"><rect x="180" y="0" width="144" height="133" fill="var(--soft)"/><text x="252" y="15" text-anchor="middle">Load window</text>'
  for(let i=0;i<=2;i++){
    const y=132-i*52
    svg+='<path d="M36 '+y+'h432" stroke="var(--rule)"/><text x="0" y="'+(y+4)+'">'+i*50+'%</text>'
  }
  samples.forEach((bin,k)=>{
    let y=132
    bin.busy.forEach((ms,i)=>{
      const h=104*ms/500
      y-=h
      svg+='<rect x="'+(36+k*7.2)+'" y="'+y+'" width="6.4" height="'+h+'" fill="'+jobs[i][4]+'"><title>'+jobs[i][0]+' · '+ms+' ms</title></rect>'
    })
  })
  for(let i=0;i<=3;i++)svg+='<text x="'+(36+i*144)+'" y="152" text-anchor="middle">'+i*10+'s</text>'
  return svg+'</g></svg>'
}
function draw(){
  const n=+$('seek').value,t=n/2
  $('time').textContent=t.toFixed(1)+' / 30 s'
  const [a,b]=runs.map(r=>r[n-1])
  $('panels').innerHTML=[a,b].map((s,i)=>`<section><h2>${i?'Adaptive governor':'FIFO baseline'}<span>${i?'Priority + admission':'Arrival order'}</span></h2>
  <strong>${misses(s)}</strong><article>Critical deadlines missed</article>
  ${chart(runs[i].slice(0,n))}
  <div class="metrics">${[['Mean usage',(100*s.util).toFixed(1)+'%'],['Throughput',(total(s.rows,'done')/t).toFixed(1)+'/s'],['Peak memory',s.peak+' MiB']].map(([l,v])=>'<article><b>'+v+'</b>'+l+'</article>').join('')}</div></section>`).join('')
  $('rows').innerHTML=jobs.map(([name,period,,,color],i)=>'<tr><td><i style="background:'+color+'"></i>'+name+'</td><td>'+period+' ms</td>'+['done','miss','shed','p95'].map(k=>'<td>'+a.rows[i][k]+' → <b>'+b.rows[i][k]+'</b>'+(k==='p95'?' ms':'')+'</td>').join('')+'</tr>').join('')
  $('insight').innerHTML='<b>'+ (misses(a)-misses(b))+' fewer critical misses.</b> The governor prioritizes navigation and detection. It skipped '+b.rows[2].shed+' voice and '+b.rows[3].shed+' analytics jobs. Detection frames lost to expiry changed from '+a.rows[1].miss+' to '+b.rows[1].miss+'.'
}
function pause(){
  clearInterval(timer)
  timer=null
  $('play').textContent=+$('seek').value===60?'▶  Replay':'▶  Play'
}
function start(){
  if(+$('seek').value===60)$('seek').value=1
  draw()
  $('play').textContent='Ⅱ  Pause'
  timer=setInterval(()=>{
    $('seek').stepUp()
    draw()
    if(+$('seek').value===60)pause()
  },500/+$('speed').value)
}
function reset(){
  const m=+$('load').value
  runs=[simulate(m),simulate(m,true)]
  $('seek').value=60
  pause()
  draw()
}
$('play').onclick=()=>timer?pause():start()
$('seek').oninput=()=>{pause();draw()}
$('speed').onchange=()=>{if(timer){pause();start()}}
$('load').onchange=reset
$('save').onclick=()=>{
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([JSON.stringify({simulation:true,multiplier:+$('load').value,binMs:500,workloads:jobs,fifo:runs[0],governor:runs[1]},null,2)],{type:'application/json'}))
  link.download='edge-lab-'+$('load').value+'x.json'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
reset()
$('legend').innerHTML=jobs.map(([name,,,,color])=>'<span><i style="background:'+color+'"></i>'+name+'</span>').join('')

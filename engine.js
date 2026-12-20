// All times in integer virtual milliseconds. One preemptible compute lane.
const jobs = [
  ['Navigation',40,8,32,'#007aff'],
  ['Object detection',50,20,160,'#79b7f4'],
  ['Voice commands',100,10,48,'#86868b'],
  ['Analytics',100,12,96,'#c5c5ca']
]
function simulate(multiplier=3, adaptive=false, costs=jobs.map(j=>j[2]),onTick=null){
  const spare=200-5*costs[0]-4*costs[1]
  const voiceSlots=Math.min(2,Math.floor(spare/(costs[2]*multiplier)))
  const analyticsSlots=Math.min(2,Math.floor((spare-voiceSlots*costs[2]*multiplier)/(costs[3]*multiplier)))
  let queue=[], samples=[], peak=0, handled=0
  const stats=jobs.map(()=>({released:0,done:0,miss:0,shed:0,latency:[]}))
  for(let t=0;t<30000;t++){
    if(t%500===0) samples.push({busy:[0,0,0,0],miss:0,memory:0})
    const bin=samples.at(-1)
    const surge=t>=10000 && t<20000
    // Low-priority sources reduce their sampling rates under contention.
    jobs.forEach(([,period],i)=>{
      if(t%period)return
      stats[i].released++
      if(adaptive && surge && i>=2 && t%200/100 >= (i===2?voiceSlots:analyticsSlots)){
        stats[i].shed++
        return
      }
      queue.push({i,start:t,end:t+period,left:Math.round(costs[i]*(surge && i>=2?multiplier:1))})
    })
    if(adaptive)queue.sort((a,b)=>a.i-b.i)
    const memory=queue.reduce((m,j)=>m+jobs[j.i][3],0)
    peak=Math.max(peak,memory)
    bin.memory=Math.max(bin.memory,memory)
    const current=queue[0]
    if(current){
      bin.busy[current.i]++
      if(onTick)onTick(current.i)
      handled++
      current.left--
    }
    queue=queue.filter(j=>{
      const s=stats[j.i]
      if(!j.left){
        s.done++
        s.latency.push(t+1-j.start)
        return false
      }
      if(j.end===t+1){
        s.miss++
        if(j.i<2) bin.miss++
        return false
      }
      return true
    })
    if(t%500===499){
      bin.rows=stats.map(({latency,...s})=>{
        const sorted=latency.slice().sort((a,b)=>a-b)
        return {...s,p95:sorted[Math.ceil(sorted.length*.95)-1]||0}
      })
      bin.peak=peak
      bin.util=handled/(t+1)
    }
  }
  return samples
}
if(typeof module!=='undefined') module.exports={simulate,jobs}

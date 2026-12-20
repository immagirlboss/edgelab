// Execute actual CPU work in the order dispatched by the virtual scheduler.
const {simulate}=require('../../web/engine')
const {performance}=require('node:perf_hooks')
let seed=17
function random(){
  seed=(Math.imul(seed,1664525)+1013904223)>>>0
  return seed/2**32-.5
}
function layer(inputs,outputs){
  const weights=Float32Array.from({length:inputs*outputs},()=>random()*.15)
  const result=new Float32Array(outputs)
  return input=>{
    for(let j=0;j<outputs;j++){
      let sum=0
      for(let k=0;k<inputs;k++)sum+=weights[j*inputs+k]*input[k]
      result[j]=Math.max(0,sum)
    }
    return result
  }
}
const models=Array.from({length:4},()=>{
  const x=Float32Array.from({length:256},random)
  const hidden=layer(256,256),output=layer(256,32)
  return ()=>{x[0]=random();return output(hidden(x))[0]}
})
let checksum=0
for(let i=0;i<2000;i++)checksum+=models[i%4]()
const results=[]
for(const adaptive of [false,true,true,false]){
  const times=[]
  const start=performance.now()
  simulate(3,adaptive,undefined,i=>{
    const before=performance.now()
    checksum+=models[i]()
    times.push(performance.now()-before)
  })
  const elapsed=performance.now()-start
  times.sort((a,b)=>a-b)
  results.push({scheduler:adaptive?'Governor':'FIFO',forwardPasses:times.length,
    elapsedMs:Math.round(elapsed),p95PassUs:Math.round(times[Math.ceil(times.length*.95)-1]*1000),
    passesPerSecond:Math.round(times.length*1000/elapsed)})
}
console.log(JSON.stringify({cpu:require('node:os').cpus()[0].model,node:process.version,results,checksum},null,2))

const assert=require('node:assert/strict')
const {simulate}=require('../web/engine')
for(const load of [1,2,3,4]){
  const [fifo,gov]=[false,true].map(mode=>simulate(load,mode))
  for(const run of [fifo,gov]){
    assert.equal(run.length,60)
    for(const bin of run)assert.ok(bin.busy.reduce((a,b)=>a+b)<=500)
    const rows=run.at(-1).rows
    assert.deepEqual(rows.map(r=>r.released),[750,600,300,300])
    for(const r of rows)assert.equal(r.done+r.miss+r.shed,r.released)
    if(load===1)assert.ok(rows.every(r=>r.done===r.released))
  }
  assert.ok(gov.at(-1).rows.slice(0,2).every(r=>r.done===r.released))
  assert.ok(fifo.at(-1).rows.every(r=>!r.shed))
  if(load===3){
    assert.deepEqual(fifo.at(-1).rows.map(r=>r.miss),[150,100,0,0])
    assert.deepEqual(gov.at(-1).rows.map(r=>r.shed),[0,0,0,100])
    assert.deepEqual(gov,simulate(3,true))
  }
}
console.log('All scheduling checks passed')

// Validate a built site with the same data loader used by the browser.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {join} from 'node:path'
import {createSource} from '../static/data.js'
import {frame,publicDoc} from '../static/flow.js'

const dir=process.argv[2]
assert.ok(dir,'Pass the generated site directory.')
const urls=[]
const load=async path=>{
  assert.match(path,/^\.\/data\/(library|movies|cases-\d+)\.json$/)
  urls.push(path)
  return JSON.parse(await readFile(join(dir,path),'utf8'))
}
const source=createSource(true,load)
const html=await readFile(join(dir,'index.html'),'utf8')
assert.match(html,/data-replay="static"/)
for(const [,asset] of html.matchAll(/(?:href|src)="([^"]+)"/g)){
  assert.ok(asset.startsWith('./'))
  await readFile(join(dir,asset))
}
const index=await source.listCases()
assert.equal(index.length,15300)
assert.equal(index.filter(x=>x.prefix_only).length,70)
const first=await source.readCase('v26_04839')
assert.equal(frame(first,4).counts.support,68)
assert.equal(frame(first,6).actual.title,'Man of Steel')
assert.equal(publicDoc(first,4).terminal,undefined)
assert.equal((await source.readCase('v26_13536')).turns.length,7)
assert.deepEqual(urls,['./data/library.json'])
let turns=0
for(const row of index){
  const record=await source.readCase(row.id)
  assert.equal(record.id,row.id)
  assert.equal(record.turns.length,row.count)
  assert.equal(record.candidates.length,100)
  assert.ok(record.candidates.every((c,i)=>c.position===i+1&&c.title))
  for(const pick of record.offers){
    assert.equal(record.candidates[Number(pick.id.slice(1))-1].id,pick.id)
  }
  turns+=record.turns.length
}
assert.equal(turns,125868)
assert.equal(urls.filter(url=>url.endsWith('movies.json')).length,1)
assert.equal(urls.filter(url=>url.includes('/cases-')).length,153)
console.log('Verified 15,300 static records, 125,868 messages and the paper examples.')

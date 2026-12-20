import test from 'node:test'
import assert from 'node:assert/strict'
import {frame, publicDoc, evidence} from '../static/flow.js'
import {shortState} from '../static/session.js'
import {timeline, memory} from '../static/memory.js'
import {processPanel} from '../static/process.js'
import {message, analysis, movieInfo, library, caseRows, corpusCounts} from '../static/views.js'
import {preferredLanguage, translate} from '../static/locale.js'

// A small fictional transcript keeps the rendering tests independent of the server.
const movie=(position,title,runtime)=>{
  const number=String(position).padStart(3,'0')
  return {id:'M'+number,work:'M'+number,edition:'E'+number,position,title,runtime,genres:['Drama']}
}
const turns=[
  ['user','REQUEST','Under two hours, please.'],
  ['recommender','REC','Try Quiet Cove.'],
  ['user','REPAIR','We can pause it after all.'],
  ['recommender','REC','What about Late Tide?'],
  ['user','ASK_ITEM','Who is in it?'],
  ['recommender','INFO','No cast list is available.'],
  ['user','ACCEPT','I will watch it.']
].map(([role,act,text])=>({role,act,text}))
const record={
  id:'v26_00001',scene:'date',split:'dev',slot:'duration',value:120,update:'WITHDRAW',
  turns,count:turns.length,terminal:'accepted',outcome:'accepted',prefix_turns:1,
  prefix_requirements:{duration:120},prefix_status:'active',prefix_only:false,
  candidates:[movie(1,'Late Tide',142),movie(2,'Quiet Cove',98),movie(3,'Unknown',null)],
  observed_states:[{turn:1,active:{duration:120}},{turn:3,active:{}},{turn:7,active:{}}],
  offers:[
    {turn:2,id:'M002',work:'M002',edition:'E002',outcome:'reconsidered',response_turn:null},
    {turn:4,id:'M001',work:'M001',edition:'E001',outcome:'ACCEPT',response_turn:7}
  ],
  decisions:[
    {turn:2,actual:{id:'M002'},masked:{id:'M001'},active:{duration:120}},
    {turn:4,actual:{id:'M001'},masked:{id:'M001'},active:{}}
  ],
  questions:[{turn:5,offer:4,field:'actor',answer_turn:6,known:false,verification:false}]
}
const prefix={
  ...record,id:'v26_00002',prefix_only:true,count:1,turns:turns.slice(0,1),
  terminal:'no_calibration',outcome:'no_calibration',
  observed_states:[],offers:[],decisions:[],questions:[]
}

test('the grid annotates edition evidence and follows the recorded picks',()=>{
  const first=frame(record,2)
  assert.deepEqual(first.counts,{support:1,conflict:1,unknown:1,weak:0,idle:0})
  assert.equal(first.actual.title,'Quiet Cove')
  assert.equal(first.masked.title,'Late Tide')
  assert.equal(first.comparison,true)
  assert.match(analysis(record,first),/With condition/)
  const pending=frame(record,3)
  assert.equal(pending.waiting,true)
  assert.equal(pending.comparison,false)
  assert.equal(pending.counts.idle,3)
  assert.deepEqual(pending.reference,{duration:120})
  assert.equal(frame(record,4).actual.title,'Late Tide')
  assert.equal(evidence({runtime:98,runtime_disagreement:true},{slot:'duration',value:120}),'unknown')
})

test('rewinding restores the request and hides later messages and responses',()=>{
  const end=frame(record,7)
  assert.equal(end.done,true)
  assert.equal(timeline(record,7,end).length,7)
  const earlier=frame(record,2)
  assert.equal(earlier.offers.length,1)
  assert.equal(earlier.observed.active.duration,120)
  assert.doesNotMatch(memory(record,2,earlier),/Accepted|Late Tide/)
  assert.deepEqual(timeline(record,2,earlier).map(e=>e.n),[1,2])
  assert.equal(shortState(record,4).rejected.length,0)
})

test('question, answer and choice are displayed only when reached',()=>{
  const question=shortState(record,5)
  assert.equal(question.question.field,'actor')
  assert.equal(question.answer,null)
  assert.doesNotMatch(processPanel(record,5,frame(record,5)),/No cast list|I will watch/)
  assert.equal(shortState(record,6).answer.known,false)
  assert.match(processPanel(record,6,frame(record,6)),/No cast list/)
  assert.equal(shortState(record,6).choice,null)
  assert.equal(shortState(record,7).choice.accepted,true)
})

test('export uses only the visible prefix and local movie references',()=>{
  const atThree=publicDoc(record,3)
  assert.equal(atThree.turns.length,3)
  assert.deepEqual(atThree.offers,[{turn:2,work:'M002',edition:'E002'}])
  for(const field of ['terminal','questions','candidates','decisions'])assert.equal(field in atThree,false)
  const atFour=publicDoc(record,4)
  assert.equal(atFour.offers[0].outcome,'reconsidered')
  assert.equal('outcome' in atFour.offers[1],false)
  assert.equal(publicDoc(record,7).terminal,'accepted')
  assert.equal(publicDoc(record,7).offers[1].outcome,'ACCEPT')
})

test('prefix-only records are selectable and show no recommendations',()=>{
  const list=[prefix,record]
  assert.deepEqual(corpusCounts(list),{complete:1,prefixes:1})
  assert.match(library(list),/All endings/)
  assert.match(caseRows(list,0,record.id),/Prefix only/)
  const f=frame(prefix,1)
  assert.equal(f.done,true)
  assert.equal(f.offers.length,0)
  assert.match(processPanel(prefix,1,f),/No recommendation follows/)
  assert.equal(publicDoc(prefix,1).terminal,'no_calibration')
})

test('turn text and movie names are escaped for display and untouched in JSON',()=>{
  const text='A <small> title & "other"'
  const row={...record,turns:[{...turns[0],text},...turns.slice(1)]}
  assert.match(message(row,1,frame(row,1)),/translate="no">A &lt;small&gt;/)
  assert.match(movieInfo(movie(1,text,100)),/A &lt;small&gt; title &amp; &quot;other&quot;/)
  assert.equal(publicDoc(row,1).turns[0].text,text)
})

test('interface starts in English and preserves the selected language locally',()=>{
  assert.equal(preferredLanguage({getItem:()=>null}),'en')
  assert.equal(preferredLanguage({getItem:()=>{throw Error('Unavailable')}}),'en')
  assert.equal(preferredLanguage({getItem:()=> 'zh'}),'zh')
  assert.equal(translate('Turn 4'),'\u7b2c 4 \u8f6e')
  assert.equal(translate('Ranking'),'\u6392\u5e8f')
  assert.equal(translate('Late Tide'),'Late Tide')
  assert.doesNotMatch(translate('English audio + English subtitles'),/English/)
})

import test from 'node:test'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {DEFAULT,frame,publicDoc,evidence} from '../static/flow.js'
import * as views from '../static/views.js'
import * as memory from '../static/memory.js'
import {shortState} from '../static/session.js'

// Read the same public fixtures and optional local aggregates as the app, without a server.
const rows=JSON.parse(execFileSync('python',['-B','-X','utf8','-c',
  'from scripts.replay import Replay;from scripts.user_state import replay_state;import json,sys;r=Replay();print(json.dumps([dict(r.detail(i),user_state=replay_state(i)) for i in sys.argv[1:]]))',
  DEFAULT,'484408d83c73c33b03d320','4720b25f8f5d4dd1e16c79','b7cb569b0ab6c1d8926fcf',
  '043aa73ffb6a9f7228cd85','29886752ebf7c47408d531','e77be166e63aa5c2a1ddb5',
  '015ad4b83a28fabd7515dc','2acf6e86ef677094f9621e','4de56c7b5688ece6a0ad00'],
  {cwd:new URL('../',import.meta.url),encoding:'utf8'}))
const [sample,retain,silent,mood,flip,short,baseline,hotel,reading,genreCheck]=rows

test('backtracking removes future choices, constraints and messages',()=>{
  for(const n of [6,9,4,5,6,2,9]) {
    const f=frame(sample,n)
    const html=views.analysis(sample,f)
    assert.equal(f.active,n>=5)
    assert.equal(f.done,n===9)
    assert.equal(f.comparison,n>=6)
    assert.equal(html.includes('With condition'),n>=6)
    // Four catalog titles are exactly 90 minutes long even before a cap is stated.
    assert.equal(html.includes('≤ 90 min'),n>=5)
    assert.equal(html.includes('Shared at turn 5'),n>=5)
    assert.equal(html.includes('Full dialogue'),n===9)
    assert.deepEqual(publicDoc(sample,n),{dialogue_id:sample.id,turns:sample.turns.slice(0,n)})
  }
  const f=frame(sample,6)
  assert.deepEqual(f.counts,{support:32,conflict:66,unknown:2,idle:0})
  assert.equal(f.masked.runtime,118)
  assert.equal(f.actual.runtime,59)
  assert.match(views.message(sample,5,f),/<mark>90 minutes<\/mark>/)
})
test('a verification is not a second offer',()=>{
  const f=frame(retain,6)
  assert.equal(f.offers.length,1)
  assert.equal(f.decisions.length,2)
  assert.equal(f.actual.runtime,105)
  assert.equal(f.masked.id,f.actual.id)
  assert.equal(views.milestone(retain,6,6),'Check')
})
test('private conditions never activate, missing evidence stays uncertain',()=>{
  for(let n=1;n<=silent.count;n++) {
    const f=frame(silent,n)
    assert.equal(f.active,false)
    assert.equal(f.comparison,false)
    assert.equal(f.counts.idle,100)
  }
  assert.equal(evidence({audio:[]},{slot:'audio',value:'English'}),'unknown')
  assert.equal(evidence({genres:['Action']},{slot:'genre',value:'Comedy'}),'unknown')
})
test('extension items appear only once selected; no inferred mood counts',()=>{
  assert.equal(frame(mood,1).extras.length,0)
  const f=frame(mood,mood.count)
  assert.equal(f.matrix.length,100)
  assert.equal(f.extras.length,2)
  assert.equal(f.counts.idle,100)
})
test('public utterances remain text, even if they contain HTML',()=>{
  const d={...sample,turns:[{role:'user',text:'<b>text</b>'}]}
  assert.match(views.message(d,1,frame(d,1)),/&lt;b&gt;text&lt;\/b&gt;/)
})

const timeline=(d,n)=>memory.timeline(d,n,frame(d,n))
const panel=(d,n,history=false)=>memory.memory(d,n,frame(d,n),history)
const text=html=>html.replace(/<[^>]*>/g,' ').replace(/&minus;|−/g,'-')
  .replace(/([+-])\s+(?=\d+\.)/g,'$1').replace(/\s+/g,' ').trim()
const features=(d,n,history=false)=>text(panel(d,n,history).split('Session memory')[0])
const detail=(d,n,history=false)=>text(memory.details(d,n,frame(d,n),history))
// Inspect only the current conversation. A director preference or comedy in
// the rating history above it must not count as a fact heard in this dialogue.
const current=(d,n,history=false)=>text(panel(d,n,history).split('Session memory').at(-1))
const trace=(d,n)=>memory.trace(d,n,frame(d,n))
const noState={available:false,history:null,preferences:null,events:[]}
const countRows=html=>(html.match(/<li>/g)||[]).length

test('the timeline and trace expose only events reached at this utterance, even after rewinding',()=>{
  for (const d of rows) {
    const all=timeline(d,d.count)
    for (let n=d.count;n>=1;n--) {
      const expected=all.filter(r=>r.n<=n)
      assert.deepEqual(timeline(d,n),expected)
      assert.equal(countRows(panel(d,n).split('Session memory').at(-1)),0)
      assert.equal(countRows(trace(d,n)),expected.length)
      const choices=d.user_state.events.filter(e=>e.turn<=n&&e.type==='choice')
      assert.equal((trace(d,n).match(/class="choiceEvidence"/g)||[]).length,choices.length)
      assert.deepEqual(publicDoc(d,n),{dialogue_id:d.id,turns:d.turns.slice(0,n)})
    }
  }
})

test('hotel memory accumulates only disclosed facts and rewinds without leaking the director',()=>{
  const facts=[
    [1,/Hotel/], [3,/Muted/], [3,/English subtitles/],
    [4,/Punch-Drunk Love/], [4,/Comedy/], [4,/95\s*min/], [4,/Met/],
    [6,/Paul Thomas Anderson/], [7,/Accepted|Personalized\s*Accept/]
  ]
  for(const n of [1,2,3,4,5,6,7,6,5,4,3,2,1]) {
    const text=current(hotel,n)
    for(const [start,pattern] of facts)
      assert.equal(pattern.test(text),n>=start,`Turn ${n} · ${pattern} · ${text}`)
    if(n===5)assert.match(text,/Director/)
  }
  const bare={...hotel,user_state:noState}
  assert.doesNotMatch(current(bare,2),/subtitles|Muted|Punch-Drunk Love/)
  assert.match(current(bare,4),/Punch-Drunk Love/)
  assert.doesNotMatch(current(bare,5),/Paul Thomas Anderson/)
})

test('current offer follows a recheck, a replacement and a rejection without revealing private limits',()=>{
  assert.match(current(retain,6),/Grinch/)
  assert.match(current(retain,6),/Same pick · pending/)
  assert.match(current(retain,6),/105\s*min/)
  assert.doesNotMatch(current(retain,6),/Accepted|Personalized/)
  assert.match(current(sample,6),/Jammin/)
  assert.match(current(sample,6),/New pick · pending/)
  assert.match(current(sample,6),/59\s*min/)
  assert.match(current(sample,5),/Tyler Perry/)
  assert.doesNotMatch(current(sample,5),/Jammin|59\s*min/)
  assert.doesNotMatch(current(sample,4),/90\s*min/)
  for(let n=1;n<=silent.count;n++) assert.doesNotMatch(current(silent,n),/90\s*min/)
  assert.match(current(silent,7),/Rejected ·/)
  assert.match(current(silent,8),/The Aristocrats/)
  assert.doesNotMatch(current(silent,8),/Personalized/)
  assert.match(current(silent,11),/Rejected ·|User left|ended/)
})

test('the source dialogue controls the viewing situation, even with an optional rewrite',()=>{
  assert.doesNotMatch(current(reading,5),/Muted/)
  const d={...hotel,reference_turns:hotel.turns,turns:hotel.turns.map(t=>({...t,text:'Rephrased.'}))}
  assert.doesNotMatch(current(d,2),/Muted/)
  assert.match(current(d,5),/Muted/)
  assert.doesNotMatch(current(d,5),/Paul Thomas|Adam Sandler|Thriller/)
  assert.deepEqual(shortState(d,5).facts,{genre:'Comedy',runtime:95})
  assert.equal(shortState(d,6).question,null)
  assert.equal(shortState(d,6).choice,undefined)
})

test('a new offer resets the facts, while VERIFY updates the existing heard fields',()=>{
  assert.equal(shortState(sample,4).facts.plot,true)
  assert.equal(shortState(sample,5).check.text,'Pending')
  assert.equal(shortState(sample,5).facts.runtime,undefined)
  assert.equal(shortState(sample,6).facts.plot,undefined)
  assert.equal(shortState(sample,6).rejected.length,0)
  assert.equal(shortState(genreCheck,4).facts.genre,'Comedy')
  assert.equal(shortState(genreCheck,6).facts.genre,'Drama')
  assert.deepEqual(shortState(genreCheck,6).facts.director,['Rob Marshall'])
  assert.equal(shortState(genreCheck,6).offerTurn,4)
  assert.match(current(genreCheck,8),/Rating · Unverified/)
  assert.equal(shortState(genreCheck,8).facts.rating,undefined)
  assert.equal(shortState(flip,5).facts.rating,undefined)
  assert.equal(shortState(flip,6).facts.rating,'H')
})

test('unknown answers are not facts and previous rejections persist only after their utterances',()=>{
  assert.match(current(mood,4),/Cast · Unverified/)
  assert.equal(shortState(mood,4).facts.actor,undefined)
  assert.equal(shortState(mood,4).check.text,'Unverified')
  assert.equal(shortState(mood,6).answer,undefined)
  for(const n of [11,9,8,6,10,5,11]){
    assert.equal(shortState(silent,n).rejected.length,[7,9,11].filter(t=>t<=n).length)
    assert.equal(shortState(silent,n).check,null)
  }
  assert.equal(shortState(silent,8).facts.runtime,undefined)
  assert.doesNotMatch(current(silent,8),/Morgan Freeman/)
})

test('late disclosure, replacement, question and final choice have separate timestamps',()=>{
  const labels=['Context','Agent asks','User replies','First pick','Constraint shared','New pick','User asks','Agent replies','Accepted']
  assert.deepEqual(timeline(sample,9).map(r=>r.label),labels)
  for (const n of [9,6,7,8,4,5,6,9]) {
    const html=trace(sample,n)
    assert.equal(html.includes('≤ 90 min'),n>=5)
    assert.equal(html.includes('New pick'),n>=6)
    assert.equal(html.includes('User asks'),n>=7)
    assert.equal(html.includes('Director provided'),n>=8)
    assert.equal(html.includes('+0.016'),n>=9)
    assert.equal(html.includes('The follow-up left the decision unchanged'),n>=9)
  }
  assert.match(trace(retain,6),/Recheck/)
  assert.doesNotMatch(trace(retain,6),/New pick|Accepted|\+0\.375/)
  assert.match(trace(retain,7),/Threshold met · \+0\.375/)
  assert.doesNotMatch(trace(retain,7),/The follow-up left the decision unchanged/)
  assert.match(text(memory.profile(sample.user_state)),/Weighted share of high ratings\s*87\.5%/)
  assert.match(panel(sample,9),/Personalized .*Accept[\s\S]*Public only .*Reject/)
  assert.doesNotMatch(panel(sample,8),/Personalized|Public only/)
})

test('silent hard requirements can veto a positive margin without entering the ranking timeline',()=>{
  for (const n of [11,9,8,7,4,9]) {
    const html=trace(silent,n)
    assert.doesNotMatch(html,/Constraint shared|≤ 90 min|Preference shared/)
    assert.equal(html.includes('Constraint veto · +0.073'),n>=9)
    assert.equal(html.includes('Undisclosed need'),n>=7)
  }
  assert.equal(timeline(silent,9).at(-1).label,'Rejected')
  assert.doesNotMatch(trace(baseline,baseline.count),/Constraint shared|Undisclosed need|Preference shared/)
})

test('a changed acceptance after asking about ratings appears only at the user decision',()=>{
  assert.equal(timeline(flip,3).at(-1).label,'Preference shared')
  assert.match(trace(flip,6),/Rating provided/)
  assert.doesNotMatch(trace(flip,6),/The follow-up changed the decision|Removing the rating changes the decision/)
  assert.match(trace(flip,7),/The follow-up changed the decision/)
  assert.match(trace(flip,7),/With public facts alone, the user would accept. Removing the rating changes the decision/)
  assert.match(trace(mood,4),/Cast unknown/)
  assert.doesNotMatch(trace(mood,4),/Unverified constraint/)
  assert.match(trace(mood,5),/Unverified constraint/)
})

test('full and recent history windows change aggregate counts without changing the conversation',()=>{
  const full=memory.profile(sample.user_state), recent=memory.profile(sample.user_state,true)
  assert.match(memory.strip(sample),/37 ratings/)
  assert.match(memory.strip(sample),/Ask first · Director, Runtime/)
  assert.match(full,/data-act="alltime" aria-pressed="true"/)
  assert.match(recent,/data-act="recent" aria-pressed="true"/)
  assert.match(full,/4\.84[\s\S]*35 \/ 37/)
  assert.match(recent,/4\.80[\s\S]*5 \/ 5/)
  assert.match(full,/Drama · High ratings 17 of 17/)
  assert.doesNotMatch(recent,/Drama ·/)
  assert.equal(current(sample,8),current(sample,8,true))
  assert.equal(memory.profile(sample.user_state,false),full)
  assert.match(full,/37 ratings, 28 with positive weight/)
  assert.match(full,/Recurring cast<\/dt><dd><b>No/)
  assert.match(full,/Recurring director<\/dt><dd><b>Yes/)
  assert.equal((full.match(/ · High ratings /g)||[]).length,sample.user_state.history.genres.length)
  assert.equal((recent.match(/ · High ratings /g)||[]).length,sample.user_state.history.genres.filter(g=>g.recent).length)
  assert.doesNotMatch(full,/Jammin|Tyler Perry|Margin/)
})

// Synthetic model columns on real V2.12 utterances, independent of the optional
// local cache. The snapshot after an answer contains all facts known so far.
const row=(name,long,recent,support)=>({name,long,recent,support})
const genreRows=[
  row('Action',.3876111,.0581593,5),
  row('Comedy',.2645808,.0201641,14),
  row('Drama',.1089346,-.0535527,11)
]
const withFeatures=(d,offers)=>({...d,user_state:{...d.user_state,
  comparison:{genres:structuredClone(genreRows),offers}}})
const initial=[row('genre',.2645808,.0201641,14),row('runtime',-.0407826,0,3),row('title',0,0,0)]
const compared=withFeatures(hotel,[
  {turn:4,offer:4,rows:initial},
  {turn:6,offer:4,rows:[...initial,row('director',.3332121,-.0879913,2)]}
])

test('genre reference is ordered by support, not score, and can be revisited after an offer',()=>{
  for(const [n,history] of [[1,false],[3,false],[4,true],[7,true]]) {
    const small=features(compared,n,history), all=detail(compared,n,history)
    assert.match(small,/Long-term/)
    assert.match(small,/Recent/)
    assert.match(small,/\+0\.265/)
    assert.match(small,/\+0\.020/)
    assert.match(all,/Comedy.*Drama.*Action/)
    assert.match(all,/0\.264581/)
    assert.match(all,/0\.020164/)
    assert.doesNotMatch(all,/Punch-Drunk Love|Paul Thomas Anderson|0\.040783|0\.333212/)
    assert.equal(current(compared,n,true),current(compared,n))
  }
  assert.match(panel(compared,4),/Session memory/)
  assert.doesNotMatch(panel(compared,4),/data-act="alltime"|data-act="recent"/)
})

test('only the answer makes director scores available, including after seeking backward',()=>{
  for(const n of [3,4,5,6,7,6,5,4,3,6]) {
    const small=features(compared,n), all=detail(compared,n)
    assert.equal(small.includes('-0.041'),n>=4)
    assert.equal(all.includes('-0.040783'),n>=4)
    assert.equal(all.includes('0.333212'),n>=6)
    assert.equal(all.includes('-0.087991'),n>=6)
    if(n<6)assert.doesNotMatch(small+' '+all,/Paul Thomas Anderson|0\.333|0\.088/)
    if(n>=4) {
      assert.match(all,/(Runtime).*0\.000000/) // Real zero with positive support.
      assert.match(all,/Title.*No match/)     // A zero-support row cannot imply neutrality.
      assert.match(all,/0\.264581/)
    }
  }
  assert.match(current(compared,5),/Director/)
  assert.match(current(compared,6),/Paul Thomas Anderson/)
})

test('a replacement starts fresh and a verification revises the same offer',()=>{
  const replacement=withFeatures(sample,[
    {turn:4,offer:4,rows:[row('plot',.510811,.01,5)]},
    {turn:6,offer:6,rows:[row('actor',.621922,.02,3)]}
  ])
  const verify=withFeatures(genreCheck,[
    {turn:4,offer:4,rows:[row('genre',.510811,.01,5)]},
    {turn:6,offer:4,rows:[row('genre',.621922,.02,3)]}
  ])
  for(const d of [replacement,verify])for(const n of [4,5,6,7,5,4]) {
    const html=detail(d,n)
    assert.equal(html.includes('0.510811'),n<6)
    assert.equal(html.includes('0.621922'),n>=6)
  }
})

test('public rating is a conversation fact and is not a preference row',()=>{
  const known=[row('genre',.146753,-.081133,7),row('actor',.031553,.120506,1)]
  const d=withFeatures(flip,[4,6].map(turn=>({turn,offer:4,rows:known})))
  assert.doesNotMatch(current(d,5),/Rating ≥ 4 stars/)
  assert.match(current(d,6),/Rating ≥ 4 stars/)
  assert.deepEqual(features(d,5).match(/[+-]?\d+\.\d{3}/g),features(d,6).match(/[+-]?\d+\.\d{3}/g))
  assert.deepEqual(detail(d,5).match(/[+-]?\d+\.\d{6}/g),detail(d,6).match(/[+-]?\d+\.\d{6}/g))
  assert.match(detail(d,6),/0\.146753/)
  assert.doesNotMatch(detail(d,6),/Rating\s*[+-]?\d+\.\d{6}/)
})

test('empty genre probes and an offer without matches are distinct from missing local data',()=>{
  const d=withFeatures(hotel,[{turn:4,offer:4,rows:[row('title',0,0,0)]}])
  d.user_state.comparison.genres=[]
  assert.match(features(d,1),/No genres have positive weight/)
  assert.match(features(d,4),/Title No match/)
  assert.doesNotMatch(features(d,4),/No model features|No genres have positive weight/)
  assert.match(features(d,4,true),/No genres have positive weight/)
  assert.doesNotMatch(detail(d,4,true),/Punch-Drunk Love/)
})

test('the overview is limited to three genres while details preserve the full reference',()=>{
  const d=structuredClone(compared)
  d.user_state.comparison.genres.push(row('Animation',.77,.71,.85))
  assert.doesNotMatch(features(d,2),/Animation/)
  assert.match(detail(d,2),/Comedy.*Drama.*Action.*Animation/)
  assert.match(features(d,2),/Top 3 genres/)
  assert.doesNotMatch(features(d,6),/Animation/)
})

test('missing comparison data leaves the profile, timeline and spoken facts available',()=>{
  const d={...hotel,user_state:{...hotel.user_state,comparison:null}}
  for(const n of [1,4,6]) {
    assert.match(features(d,n),/No model features/)
    assert.equal(current(d,n),current(compared,n))
    assert.deepEqual(timeline(d,n),timeline(compared,n))
  }
  assert.match(memory.profile(d.user_state),/High ratings/)
})

test('pending, public-only and event-only states keep the public timeline usable',()=>{
  const pending={...sample,user_state:undefined}
  assert.match(memory.strip(pending),/Loading/)
  assert.match(panel(pending,4),/Loading/)
  const bare={...sample,user_state:noState}
  assert.match(memory.strip(bare),/View session memory/)
  assert.match(panel(bare,6),/Local history unavailable/)
  assert.equal(timeline(bare,6).at(-1).label,'New pick')
  assert.equal(timeline({...retain,user_state:noState},6).at(-1).label,'Recheck')
  assert.doesNotMatch(panel(bare,6),/data-act="profile"|Mean|Ask first/)
  assert.match(trace(bare,9),/Accepted/)
  assert.doesNotMatch(trace(bare,9),/choiceEvidence|\+0\.016/)
  const partial={...sample,user_state:{...noState,events:sample.user_state.events}}
  assert.match(trace(partial,9),/\+0\.016/)
  assert.doesNotMatch(panel(partial,9),/data-act="profile"/)
  const opening={...short,user_state:noState}
  assert.deepEqual(timeline(opening,3).map(r=>r.label),['Context','Preference shared','First pick','Accepted'])
  assert.doesNotMatch(trace(opening,3),/More context/)
  assert.equal(timeline({...mood,user_state:noState},3).at(-1).label,'User')
})

test('an abstention distinguishes insufficient evidence from infeasibility and creates no user rejection',()=>{
  // The frozen controlled cases contain no abstentions. Exercise both valid
  // end states produced when a live hard constraint has no verified match.
  for (const [status,reason] of [['unknown','Insufficient evidence'],['infeasible','No matching edition']]) {
    const d={...short,slot:'duration',value:90,outcome:'abstained',offers:[],user_state:noState,
      decisions:[{turn:2,actual:{id:null,status,extra:0,examined:0}}],
      turns:[{role:'user',text:'No more than 90 minutes.'},
             {role:'recommender',text:'No verified match.'},{role:'user',text:'I am done.'}]}
    assert.doesNotMatch(trace(d,1),/Agent abstained|User left/)
    const row=timeline(d,2).at(-1)
    assert.equal(row.label,'Agent abstained')
    assert.equal(row.value,reason)
    assert.equal(timeline(d,3).at(-1).label,'User left')
    assert.equal(shortState(d,2).movie,null)
    assert.match(current(d,3),/No pick · user left/)
    assert.deepEqual(shortState(d,3).rejected,[])
    assert.doesNotMatch(trace(d,3),/Rejected|First pick|choiceEvidence/)
  }
})

test('timeline values, fallbacks and genre labels escape HTML and tolerate an empty history',()=>{
  const d=structuredClone(sample)
  const marker='<em>"test"</em>'
  d.candidates.find(c=>c.id===d.offers[0].id).title=marker
  d.user_state.history.genres=[{name:marker,count:1,high:1,recent:0,recent_high:0}]
  for (const html of [panel(d,4),trace(d,4),memory.profile(d.user_state)]) {
    assert.doesNotMatch(html,/<em>/)
    assert.match(html,/&lt;em&gt;&quot;test&quot;&lt;\/em&gt;/)
  }
  assert.match(memory.profile(d.user_state,true),/No verified genre data/)
  d.user_state=noState
  d.turns[6].text=marker
  assert.match(trace(d,7),/&lt;em&gt;&quot;test&quot;/)
  assert.doesNotMatch(trace(d,7),/<em>/)
})

// Real speech and actions, illustrative score decompositions. None of the
// process tests relies on the optional preference cache having been built.
const withProcess=(d,process)=>({...d,user_state:{...d.user_state,
  comparison:{genres:[],offers:[],process}}})
const initialScore={long:.183,recent:-.041,other:.125,fit:.267,adjustment:0,
  score:.267,cutoff:.234,margin:.033,veto:false,eligible:true,level:1,accepted:true}
const finalScore={...initialScore,long:.219,recent:-.027,other:.161,fit:.353,
  score:.353,cutoff:.251,margin:.102,level:2}
const askDirector={offer:4,index:1,turn:5,before:initialScore,after:finalScore,
  inquiry:{gate:'close',values:{director:.427,actor:.085},override:false,field:'director'}}
async function decisionView(d,n) {
  const {processPanel,processDetails}=await import('../static/process.js')
  const f=frame(d,n)
  return text([processPanel(d,n,f),processDetails(d,n,f)].join(' '))
}

test('a director question exposes the initial calculation, not the final verdict until turn 7',async()=>{
  const d=withProcess(hotel,[askDirector])
  for(const n of [1,4,5,6,7,6,5,4,7]) {
    const s=await decisionView(d,n)
    for(const value of ['+0.183','-0.041','+0.267','+0.234','+0.427'])
      assert.equal(s.includes(value),n>=5,`initial ${value} at ${n}`)
    for(const value of ['+0.353','+0.251','+0.102'])
      assert.equal(s.includes(value),n>=7,`final ${value} at ${n}`)
    if(n>=5)for(const label of ['Long-term','Recent','Threshold','Director'])
      assert.ok(s.includes(label),`missing ${label} at ${n}`)
    if(n<7)assert.doesNotMatch(s,/Accepted|Final acceptance|Decision to accept|Rejected/)
    else assert.match(s,/Accept/i)
  }
})

test('reconsideration skips the superseded film and the new offer waits for its own user action',async()=>{
  const d=withProcess(sample,[{...askDirector,offer:6,index:2,turn:7,
    after:{...finalScore,cutoff:.337,margin:.016}}])
  for(const n of [4,5,6,7,8,9,6,5]) {
    const s=await decisionView(d,n)
    assert.equal(s.includes('+0.183'),n>=7)
    assert.equal(s.includes('+0.337'),n>=9)
  }
})

test('a positive margin can still be vetoed and the next movie clears the previous calculation',async()=>{
  const d=withProcess(silent,[{offer:8,index:2,turn:9,
    before:{...initialScore,adjustment:-.09,score:.177,cutoff:.104,margin:.073,
      veto:true,eligible:false,accepted:false},
    inquiry:{gate:'veto',values:{},override:false,field:null}}])
  const decision=await decisionView(d,9)
  assert.match(decision,/Constraint veto/)
  assert.match(decision,/\+0\.073/)
  assert.doesNotMatch(decision,/Accepted|Final acceptance|Decision to accept/)
  for(const n of [10,8])assert.doesNotMatch(await decisionView(d,n),/\+0\.073|\+0\.177/)
})

test('an extra public-rating probe and its changed judgement remain separate',async()=>{
  const d=withProcess(flip,[{...askDirector,
    before:{...initialScore,cutoff:.316,margin:-.049,accepted:false},
    inquiry:{gate:'below',values:{director:.427},override:true,field:'rating'},
    after:{...finalScore,cutoff:.293,margin:.06}}])
  for(const n of [5,6,7,5]) {
    const s=await decisionView(d,n)
    assert.match(s,/Rating/i)
    assert.equal(s.includes('+0.293'),n===7)
    if(n<7)assert.doesNotMatch(s,/Accepted|Final acceptance|Decision to accept/)
  }
})

test('missing process data never creates numeric contributions from the chosen outcome',async()=>{
  for(const state of [undefined,noState,{...hotel.user_state,comparison:null},compared.user_state]) {
    const s=await decisionView({...hotel,user_state:state},7)
    assert.ok(s.length>0)
    assert.doesNotMatch(s,/NaN|undefined|\+0\.183|\+0\.267|\+0\.353/)
  }
})

test('preference explanations use direct descriptions',()=>{
  for(const html of [panel(compared,4),detail(compared,1),detail(compared,6),
    memory.profile(compared.user_state),trace(compared,7)])
    assert.doesNotMatch(text(html),/cannot|does not equal/)
})

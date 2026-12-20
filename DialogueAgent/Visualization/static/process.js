import {icon} from './icons.js'
import {esc} from './views.js'
import {shortState} from './session.js'
import {labels} from './compare.js'

const names={genre:'Genre',title:'Title',plot:'Plot',runtime:'Runtime',actor:'Cast',director:'Director',rating:'Rating'}
const fmt=(n,digits=3)=>{
  const abs=Math.abs(n).toFixed(digits)
  if(n===0||Math.abs(n)<1e-10)return abs
  return (n<0?'−':'+')+(Number(abs)===0?Math.abs(n).toExponential(0):abs)
}
const verdict=a=>a.veto?'Constraint veto':!a.eligible?'Too little information':a.accepted?'Threshold met':'Below threshold'
const priority=p=>p?.ask.map(k=>names[k]).join(' → ')||'No data'

// A question reveals the initial score. INFO adds facts. Show the revised score
// on the next user turn. A new REC restarts the decision.
function current(d,step,f) {
  const state=d.user_state, s=shortState(d,step,f)
  const row=state?.comparison?.process?.find(x=>x.offer===s.offerTurn&&x.turn<=step)
  const hasAction=s.choice||s.question||s.answer
  if(!row||!hasAction)return {s,state}
  const {before,inquiry,index,turn}=row
  const after=s.choice&&inquiry.field&&step>=turn+2?row.after:null
  const initial=step>turn?shortState(d,turn):s
  return {s,state,index,turn,before,inquiry,after,initial,now:after||before}
}
function heard(s) {
  const f=s.facts
  return [f.genre&&(labels[f.genre]||f.genre),f.runtime&&f.runtime+' min',
    f.actor&&'Cast',f.director&&'Director',f.plot&&'Plot',f.rating&&(f.rating==='H'?'Rating ≥ 4 stars':'Rating < 4 stars')]
    .filter(Boolean).join(' · ')||(s.movie?'Title':s.scene)
}
function reason({before:a,inquiry:q}) {
  if(a.veto)return 'The hard constraint is unconfirmed, so the user skips follow-up.'
  if(q.gate==='budget')return 'The user saves the remaining turns for other picks.'
  if(q.gate==='sufficient')return 'The initial score meets the threshold. No question is needed.'
  if(q.gate==='sample')return 'The initial score meets the threshold. The user makes a spot check.'
  if(!a.eligible)return 'The user needs more information to decide.'
  if(!a.accepted)return 'Initial utility falls below the threshold.'
  return 'The initial score clears the threshold by less than 0.200.'
}
function inquiryText(c) {
  const q=c.inquiry,field=names[q.field]
  if(q.override)return 'The user checks the rating.'
  if(field)return `${field} has the highest net value.`
  return Object.keys(q.values).length?'No question has positive net value.':''
}
function answerText(s) {
  const a=s.answer
  if(!a)return ''
  const key=a.field
  if(!a.known)return `${names[key]} unverified`
  if(key==='rating')return s.facts.rating==='H'?'Rating ≥ 4 stars':'Rating < 4 stars'
  if(key==='runtime')return `Runtime ${s.facts.runtime} min`
  if(key==='actor'||key==='director')return names[key]+' '+(s.facts[key]||[]).join(', ')
  return names[key]+' provided'
}
function conclusion(c) {
  const {s,before,after,now}=c
  if(!s.choice)return s.answer?s.answer.known?names[s.answer.field]+' provided':'No new facts':'Waiting for the agent'
  if(now.veto)return 'Constraint veto'
  if(!now.eligible)return 'Too little information'
  if(after)return before.accepted===after.accepted?'Decision unchanged':after.accepted?'Switched to accept':'Switched to reject'
  return verdict(now)
}
function stage(n,title,content,side='') {
  return `<section class="decisionStage"><div class="row"><span class="stageIndex">${n}</span>
    <h3>${title}</h3>${side}</div>${content}</section>`
}
function preview(c,f) {
  const {s,state}=c,p=state?.preferences
  const missing=!state?'Loading local records…':!state.comparison?.process?'Decision details unavailable. Showing session facts.':''
  const why=!s.movie&&f.last?'The agent abstained. No film was offered.':
    f.waiting&&s.movie?'The agent is checking this film against the new request.':
    s.movie?'Scores and question choices appear when the user replies.':'Once the agent offers a film, the model matches known attributes to the user’s history.'
  const history=p?`<div class="previewInputs"><div>History<b>${state.history.count} ratings</b></div>
    <div>High ratings (weighted)<b>${Number.isFinite(p.like_rate)?(100*p.like_rate).toFixed(1)+'%':'—'}</b></div></div>`:''
  return `<div class="userProcess">
    <div class="processTitle"><strong>${esc(s.status.text)}</strong><button class="text" data-act="memory">Memory ${icon('right',13)}</button></div>
    ${stage(1,'Long-term and recent scores',history+'<p>The model matches known film attributes to past ratings. It weights long-term and recent scores separately, then adds other signals.</p>')}
    ${stage(2,'Session memory',`<p class="stageFacts">${esc(s.movie||s.scene)}</p>
      <p>${esc([s.need,s.check?.text,s.movie&&heard(s)].filter(Boolean).join(' · ')||'Waiting for the user’s request.')}</p>
      <p>${missing||why}</p>`)}
    ${stage(3,'Follow-up and choice',`${p?`<p class="stageFacts">Ask first · ${esc(priority(p))}</p>`:''}
      <p>The user may ask a question near or below the threshold, or for a spot check. A reply triggers a new utility score and threshold.</p>
      <p>The user accepts when the facts suffice, hard constraints pass and utility meets the threshold.</p>`)}
  </div>`
}

const channels=[['long','Long-term','longTerm'],['recent','Recent','recentTerm'],['other','Other','otherTerm']]
function contributions({before,after,now}) {
  return `<div class="contributions">${channels.map(([key,label,kind])=>
    `<div class="${kind}">${label}${after?`<small aria-label="Before the question">${fmt(before[key],4)}</small>`:''}
      <b aria-label="${after?'After the reply':'Current score'}">${fmt(now[key],4)}</b></div>`).join('')}</div>`
}
function values(q) {
  return Object.entries(q.values).filter(([k])=>names[k]).sort((a,b)=>b[1]-a[1])
}
function questionChart(q,full=false) {
  const list=values(q)
  if(!list.length||(!full&&q.override))return ''
  const max=Math.max(.001,...list.map(([,v])=>Math.abs(v)))
  return `<div class="questionChart" role="group" aria-label="Net question values, highest first">${list.slice(0,full?list.length:2)
    .map(([k,v])=>`<div class="${q.field===k?'picked':''}"><span>${names[k]}</span>
      <span class="valueTrack" aria-hidden="true"><i style="width:${50*Math.abs(v)/max}%;${v>=0?'left':'right'}:50%"></i></span>
      <b>${fmt(v)}</b></div>`).join('')}</div>`
}
function scoreTable({before,after,inquiry}) {
  const limit=Math.max(.001,Math.abs(before.margin),Math.abs(after?.margin||0))
  const row=(which,a)=>`<tr><th scope="row">${which}</th><td>${fmt(a.score)}</td><td>${fmt(a.cutoff)}</td>
    <td class="${a.margin<0?'deficit':'surplus'}">${fmt(a.margin)}
      <i class="valueTrack" aria-hidden="true"><i style="width:${50*Math.abs(a.margin)/limit}%;${a.margin>=0?'left':'right'}:50%"></i></i></td></tr>`
  return `<table class="scoreTable" aria-label="Margin equals utility minus the acceptance threshold">
    <thead><tr><th>Stage</th><th>Utility</th><th>Threshold</th><th>Margin</th></tr></thead>
    <tbody>${row(inquiry.field?'Before':'Now',before)}${after?row('After',after):''}</tbody>
  </table>`
}
export function processPanel(d,step,f) {
  const c=current(d,step,f)
  if(!c.before)return preview(c,f)
  const {s,index,inquiry:q,after,now}=c
  const act=q.field?'Ask · '+names[q.field]:'Decide now'
  const decision=s.choice?(s.choice.accepted?'Accepted':'Rejected'):s.answer?'Decision pending':'Asking'
  const tone=s.choice?(s.choice.accepted?'accept':'reject'):''
  const stageLabel=after?'Before → After':q.field?'Before':'Now'
  const facts=heard(after?s:c.initial)
  const level=after&&c.before.level!==after.level?c.before.level+' → '+now.level:now.level
  const check=s.need&&s.check?` · ${s.need} · ${s.check.text}`:''
  return `<div class="userProcess">
    <div class="processTitle"><strong title="${esc(s.movie)}">${esc(s.movie)}</strong>
      <button class="text" data-act="processDetails">Details ${icon('right',13)}</button></div>
    ${stage(1,'Memory and score',`<p class="stageFacts">${esc(facts+check)}</p>
      ${contributions(c)}
      <div class="fitEquation"><span>Fit <b>${fmt(now.score-now.adjustment)}</b></span><span>Adjustment <b>${fmt(now.adjustment)}</b></span></div>`,
      `<small>${stageLabel}</small>`)}
    ${stage(2,act,`<p>${reason(c)} ${inquiryText(c)}</p>${questionChart(q)}
      ${s.answer?`<p class="replyFact">${esc(answerText(s))}</p>`:''}`,
      `<small>Turn ${c.turn}</small>`)}
    ${stage(3,'Utility and threshold',scoreTable(c)+`<div class="processVerdict ${tone}">
      <strong>${decision}</strong><span>${conclusion(c)}</span></div>`,
      `<small>Pick ${index} · Info ${level}</small>`)}
  </div>`
}

function breakdown(c) {
  const {before,after,inquiry}=c
  const snapshots=after?[before,after]:[before]
  const rows=[
    ['Long-term',a=>fmt(a.long,6),'longTerm'],
    ['Recent',a=>fmt(a.recent,6),'recentTerm'],
    ['Other',a=>fmt(a.other,6)],
    ['Fit',a=>fmt(a.fit,6),'subtotal'],
    ['Adjustment',a=>fmt(a.adjustment)],
    ['Utility',a=>fmt(a.score),'subtotal'],
    ['Threshold',a=>fmt(a.cutoff)],
    ['Margin',a=>fmt(a.margin),'subtotal'],
    ['Info level',a=>a.level],
    ['Decision',verdict,'verdictRow']
  ]
  return `<table class="breakdown" aria-label="Fit and utility breakdown">
    <thead><tr><th>Measure</th><th>${inquiry.field?'Before':'Now'}</th>${after?'<th>After</th>':''}</tr></thead>
    <tbody>${rows.map(([name,get,cls])=>`<tr class="${cls||''}"><th scope="row">${name}</th>
      ${snapshots.map(a=>`<td>${get(a)}</td>`).join('')}</tr>`).join('')}</tbody></table>`
}
function questionDetails(c) {
  const {inquiry:q,state,s,turn}=c
  const hasValues=values(q).length>0
  const gate=reason(c)+' '+inquiryText(c)
  const selected=q.field?'Ask · '+names[q.field]:'Decide now'
  return `<h3>Turn ${turn} · ${selected}</h3>
    <p>${gate}</p>
    ${hasValues?`<div class="row valueCaption"><b>Net question value</b><span>Default order · ${esc(priority(state.preferences))}</span></div>
      ${questionChart(q,true)}
      <p>${q.override?'A rating spot check overrides the candidates shown here. ':''}Only unknown attributes qualify. History determines priority, the likelihood of an answer and the value of the information. After accounting for question cost, the risk of an unknown answer and random variation, the model normally selects the highest positive net value.</p>
      <p>Question cost rises with the absolute initial margin up to a limit of |margin| = 1.</p>`:''}
    ${s.answer?`<p class="decisionAnswer">Turn ${s.answer.turn} · ${esc(answerText(s))}.${!s.answer.known?' The reply added no new facts.':''}</p>`:''}`
}
export function processDetails(d,step,f) {
  const c=current(d,step,f)
  if(!c.before)return preview(c,f)
  const {s,before,after,initial,now,index,state}=c
  const rate=state.preferences?.like_rate
  const change=after?`<p>After the reply, utility changed by ${fmt(after.score-before.score)} and the threshold by ${fmt(after.cutoff-before.cutoff)}. ${after.accepted===before.accepted?'Decision unchanged.':conclusion(c)+'.'}</p>`:''
  const checks=now.veto?'The pick failed the hard constraint check, triggering a veto.':
    !now.eligible?'Film details or constraint evidence are missing.':
    'The user has enough information and no hard constraint blocks this pick.'
  return `<div class="guide processGuide">
    <h3>Pick ${index} · ${esc(s.movie)}</h3>
    <p>Initial evidence · Title${heard(initial)==='Title'?'':', '+esc(heard(initial))}.${s.need?' Request · '+esc(s.need)+' · '+esc(s.check?.text)+'.':''}</p>
    ${breakdown(c)}
    ${change}
    <p>${checks} ${s.choice?`The user ${s.choice.accepted?'accepted':'rejected'} the pick on turn ${s.choice.turn}.`:'Waiting for the user’s decision.'}</p>
    ${questionDetails(c)}
    <h3>From memory to utility</h3>
    <p>For each known attribute, the model weights long-term and recent preferences separately. Other signals include film metadata, the number of past matches, high ratings, review sentiment, plot meaning and community ratings.</p>
    <p>The three contributions sum to the fit score. The model rounds fit to three decimals and adds a constraint adjustment to obtain utility. The adjustment is 0 for a match, −0.090 for insufficient evidence and −0.750 for a conflict.</p>
    <h3>How the threshold changes</h3>
    <p>The threshold depends on the pick number, the weighted share of high ratings and the information level. ${Number.isFinite(rate)?'For pick '+index+', the weighted share is '+(rate*100).toFixed(1)+'%. ':''}Each known detail about plot, director, cast or runtime raises the information level by one, up to two.</p>
    <p>The margin equals utility minus the threshold. The user needs a genre, a content detail or a verified condition. The initial decision is to accept if the user has enough information, no hard constraint vetoes the pick and the margin is at least zero. After a follow-up, the model reassesses the pick using the reply.</p>
  </div>`
}

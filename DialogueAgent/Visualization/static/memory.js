import {icon} from './icons.js'
import {scenes,condition,soft} from './flow.js'
import {esc,pad} from './views.js'
import {shortState} from './session.js'
import {labels,selectSignals,chart,explain} from './compare.js'

const attrs={title:'Title',genre:'Genre',plot:'Plot',actor:'Cast',director:'Director',runtime:'Runtime',rating:'Rating'}
const reasons={private:'Undisclosed need',kind:'Genre',short:'Brief feedback',maker:'Director',cast:'Cast',uncertain:'Uncertain information',unconfirmed:'Unverified constraint',conflict:'Conflicting constraint',long:'Runtime',interest:'Personal interest',plot:'Plot',no_plot:'Missing plot',good_reviews:'Rating',low_reviews:'Low rating',actor:'Cast',director:'Director',genre:'Genre'}
const fields=arr=>arr?.map(k=>attrs[k]).filter(Boolean).join(', ')||'—'
const signed=x=> (x>=0?'+':'')+x.toFixed(3)
const title=c=>c?.title||'No film selected'
const rate=p=>Number.isFinite(p.like_rate)?(100*p.like_rate).toFixed(1)+'%':'—'

export function strip(d) {
  const state=d.user_state
  const desc=state?.available?'Ask first · '+fields(state.preferences.ask):state?'View session memory':'Loading history…'
  return `<button class="profile" data-act="memory" aria-label="Open Memory">
    <span class="personSign">${icon('person',19)}</span><span><b>Memory</b>
    ${state?.available?`<small>${state.history.count} ratings</small>`:''}
    <span>${desc}</span></span>${icon('right',15)}</button>`
}

// Use absolute turn numbers. Show only events and needs disclosed by this turn.
export function timeline(d,step,f) {
  const events=(d.user_state?.events||[]).filter(e=>e.turn<=step)
  const rows=[]
  for(let n=1;n<=step;n++) {
    const a=events.find(e=>e.turn===n)
    const offer=f.offers.find(o=>o.turn===n)
    const decision=f.decisions.find(x=>x.turn===n)
    const c=f.movie(offer?.id||decision?.actual.id)
    const row=(label,value)=>rows.push({n,label,value,event:a})
    if(n===1) row('Context',scenes[d.scene])
    if(n===d.disclosure) row(soft(d)?'Preference shared':'Constraint shared',condition(d))
    else if(a?.type==='choice') row(a.accepted?'Accepted':'Rejected',a.veto?'Constraint veto':'Margin '+signed(a.margin))
    else if(a?.type==='question') row('User asks',attrs[a.field])
    else if(a?.type==='answer') row('Agent replies',attrs[a.field]+(a.known?' provided':' unknown'))
    else if(a?.type==='keep'||(decision?.actual.id&&!offer)) row('Recheck',title(c))
    else if(offer) row(a?.type==='replace'||(d.disclosure===5&&n===6)?'New pick':offer===f.offers[0]?'First pick':'Another pick',title(c))
    else if(decision) row('Agent abstained',decision.actual.status==='unknown'?'Insufficient evidence':'No matching edition')
    else if(n===2) row('Agent asks','Viewing needs')
    else if(n===3 && d.disclosure!==1) row('User replies','More context')
    else if(n>=3) row(n===d.count?(d.outcome==='accepted'?'Accepted':'User left'):d.turns[n-1].role==='user'?'User':'Agent',d.turns[n-1].text)
  }
  return rows
}

function historyBars(h,recent) {
  const list=h.genres.map(g=>({name:g.name,n:recent?g.recent:g.count,high:recent?g.recent_high:g.high}))
    .filter(g=>g.n).sort((a,b)=>b.high-a.high||b.n-a.n)
  const max=Math.max(1,...list.map(g=>g.n))
  return `<div class="genreBars">${list.map(g=>`<div title="${esc(g.name)} · High ratings ${g.high} of ${g.n}">
      <span>${esc(labels[g.name]||g.name)}</span><span class="track"><i style="width:${100*g.n/max}%"><i style="width:${100*g.high/g.n}%"></i></i></span><b>${g.high}<small> / ${g.n}</small></b></div>`).join('')||'<p class="mini">No verified genre data.</p>'}</div>`
}
function choices(ev) {
  const verdict=ev.veto?'Constraint veto':ev.margin<0?'Below threshold':ev.accepted?'Threshold met':'Acceptance criteria unmet'
  return `<div class="choiceEvidence"><b>${verdict} · ${signed(ev.margin)}</b>
    <p>Known · ${fields(ev.heard)}${ev.flipped==null?'':ev.flipped?' · The follow-up changed the decision.':' · The follow-up left the decision unchanged.'}</p>
    ${reasons[ev.reason]?`<p>Feedback · ${reasons[ev.reason]}</p>`:''}
    <p>With public facts alone, the user would ${ev.public_only?'accept':'reject'}. Removing the rating ${ev.rating_flip?'changes the decision':'leaves the decision unchanged'}.</p></div>`
}
function comparison(ev) {
  if(ev?.type!=='choice')return ''
  const result=accept=>accept?'<b class="yes">Accept</b>':'<b>Reject</b>'
  return `<div class="judgement"><span>Personalized ${result(ev.accepted)}</span>
    <span>Public only ${result(ev.public_only)}</span></div>`
}
const eventList=events=>`<ol class="memTimeline">${events.map(({n,label,value,event})=>`<li>
  <span>${pad(n)}</span><b>${esc(label)}</b><span title="${esc(value)}">${esc(value)}</span>
  ${event?.type==='choice'?choices(event):''}</li>`).join('')}</ol>`

function knownFacts(state,step) {
  const {facts,learned}=state
  const values={
    genre:labels[facts.genre]||facts.genre,
    runtime:facts.runtime&&facts.runtime+' min',
    plot:facts.plot&&'Plot shared',
    rating:{H:'Rating ≥ 4 stars',L:'Rating < 4 stars'}[facts.rating],
    actor:facts.actor&&'Cast · '+facts.actor.join(', '),
    director:facts.director&&'Director · '+facts.director.join(', ')
  }
  const part=k=>`<span class="${learned[k]===step?'fresh':''}" title="Shared on turn ${learned[k]}">${esc(values[k])}</span>`
  const basic=['genre','runtime','plot','rating'].filter(k=>values[k]).map(part).join(' · ')
  const names=['actor','director'].filter(k=>values[k]).map(part)
  const lines=[basic,...names].filter(Boolean)
  return lines.join('<br>')||`<span class="unfilled">${state.movie?'No verified details':'None yet'}</span>`
}
function requestText(d,s) {
  if(!s.need)return '<span class="unfilled">No added request</span>'
  if(s.soft)return 'Prefers '+esc(s.need)
  if(d.slot==='duration')return 'Runtime '+esc(s.need)
  if(d.slot==='format')return 'DVD required'
  return 'Requires '+esc(s.need)
}
function rejectedList(rejected) {
  const line=r=>`<span>${esc(r.name)}</span>`
  if(rejected.length===1)return line(rejected[0])
  return `<details class="pastFilms"><summary>${rejected.length} films · Show titles ${icon('chevron',14)}</summary>
    ${rejected.map(line).join('<br>')}</details>`
}
function sessionMemory(d,step,s) {
  const empty='<span class="unfilled">None</span>'
  const row=(label,html,cls='')=>`<div class="${cls}"><dt>${label}</dt><dd>${html}</dd></div>`
  const check=s.check?`<span class="checkResult ${s.check.tone}">${s.check.tone==='ok'?icon('check',13):''}${s.check.text}</span>`:''
  const unresolved=s.answer&&!s.answer.known
  const pending=s.question?`<strong class="pending">${attrs[s.question.field]}</strong>`:
    unresolved?`<span class="warn">${attrs[s.answer.field]} · Unverified</span>`:empty
  const rejected=s.rejected.length?rejectedList(s.rejected):empty
  const feedback=s.rejected.length===0&&!unresolved?
    `<div class="pair"><dt>Pending</dt><dd>${pending}</dd><dt>Rejected</dt><dd>${rejected}</dd></div>`:
    row('Pending',pending)+row('Rejected',rejected)
  const decision=s.choice?`<small>${s.choice.veto?'Constraint veto':'Margin '+signed(s.choice.margin)}</small>`:''
  return `<div class="section sessionMemory">
    <div class="row"><h3>Session memory</h3><button data-act="trace" class="text">Timeline ${icon('right',13)}</button></div>
    <dl class="sessionFacts">
      ${row('Context',esc(s.scene))}
      ${row('Request',`<span>${requestText(d,s)}</span>${check}`,'requestState')}
      ${row('Pick',s.movie?`<b>${esc(s.movie)}</b>`:empty)}
      ${row('Known',knownFacts(s,step))}
      ${feedback}
      ${row('Decision',`<strong class="${s.status.tone}">${s.status.text}</strong>${decision}`,'decisionState')}
    </dl>
    ${comparison(s.choice)}
  </div>`
}

export function memory(d,step,f,historyMode=false) {
  const s=d.user_state,session=shortState(d,step,f)
  if(d.fictional)return sessionMemory(d,step,session)
  const order=s?.available?`<div class="row askOrder">
    <span>Ask first</span><b>${s.preferences.ask.map(k=>attrs[k]).join(' → ')||'None'}</b>
    <button data-act="profile" class="text">History ${icon('right',13)}</button></div>`:''
  return `<div class="section">${chart(selectSignals(s,session,step,historyMode))}${order}</div>`+
    sessionMemory(d,step,session)
}
export function details(d,step,f,historyMode=false) {
  return explain(selectSignals(d.user_state,shortState(d,step,f),step,historyMode),d.user_state?.history?.count)
}
export function historyStats(h,recent=false) {
  const stats=recent?h.recent:h
  return `<div class="row"><h3>Rating history</h3>
      <div class="windowSwitch"><button data-act="alltime" aria-pressed="${!recent}">All ${h.count}</button>
        <button data-act="recent" aria-pressed="${recent}">Last ${h.recent.count}</button></div></div>
    <div class="stats"><span>Mean <b>${stats.mean?.toFixed(2)||'—'}</b></span><span>High ratings <b>${stats.high} / ${stats.count}</b></span></div>
    <p>Dark bars count ratings of 4 stars or higher. The lighter segment fills out each genre total. A film can have several genres. This toggle only changes the displayed counts. Recent scores still use the full history.</p>
    ${historyBars(h,recent)}`
}
export function profile(s,recent=false) {
  const {history:h,preferences:p}=s
  return `<div class="guide">
    <h3>Ask first · ${fields(p.ask)}</h3>
    <p>The user has ${h.count} ratings, ${h.eligible} with positive weight in the question policy. The patterns below help prioritize questions. The next question also depends on the film and what the user already knows.</p>
    <dl>${[['Recurring cast',p.repeat_actor,'An actor appears at least twice'],['Recurring director',p.repeat_director,'A director appears at least twice'],['Similar runtimes',p.stable_runtime,'At least 5 runtimes with a standard deviation under 19 min'],['Genre variety',p.broad_genres,'At least 8 genres among highly rated films']].map(([name,hit,detail])=>`<div><dt>${name}</dt><dd><b>${hit?'Yes':'No'}</b> · ${detail}</dd></div>`).join('')}</dl>
    <h3>Weighted share of high ratings ${rate(p)}</h3>
    <p>The model weights each rating by record type and smooths the result with a prior equivalent to 10 ratings, 75% of them high. A higher rate generally lowers the acceptance threshold. The threshold also depends on the number of picks and the information available.</p>
    <div id="historyStats">${historyStats(h,recent)}</div></div>`
}
export function trace(d,step,f) {
  if(d.fictional)return `<p class="hint">Fictional example through turn ${step}.</p>${eventList(timeline(d,step,f))}`
  return `<p class="hint">Events through turn ${step}. The decision margin is the difference between utility and the acceptance threshold, divided by 1,000. A hard constraint can veto a pick even with a positive margin.</p>
    ${eventList(timeline(d,step,f))}
    <p class="hint">${d.user_state?.available?'Values come from the local simulation. ':''}Feedback reflects the user’s stated reasons. See Decisions for individual scores.</p>`
}

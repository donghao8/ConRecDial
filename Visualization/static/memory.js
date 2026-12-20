import {icon} from './icons.js'
import {scenes,changes,describe} from './flow.js'
import {esc,pad} from './views.js'
import {shortState} from './session.js'

const attrs={title:'Title',genre:'Genre',plot:'Plot',actor:'Cast',director:'Director',runtime:'Runtime',rating:'Rating',duration:'Runtime',subtitles:'Subtitles',audio:'Audio',format:'Format'}
const title=c=>c?.title||'No film selected'

// Use absolute turn numbers. Show only events and needs disclosed by this turn.
export function timeline(d,step,f) {
  const rows=[]
  for(let n=1;n<=step;n++) {
    const q=d.questions.find(item=>item.turn===n||item.answer_turn===n)
    const offer=f.offers.find(o=>o.turn===n)
    const decision=f.decisions.find(x=>x.turn===n)
    const c=f.movie(offer?.id||decision?.actual.id)
    const row=(label,value)=>rows.push({n,label,value})
    const act=d.turns[n-1].act
    const state=f.states.find(x=>x.turn===n)
    const need=state?describe(state.active):'Prefix only'
    if(act==='REQUEST')row('Request',scenes[d.scene]+' · '+need)
    else if(act==='ANSWER')row('User replies',need)
    else if(act==='REPAIR')row(changes[d.update]||'Updated',describe(f.states.findLast(x=>x.turn<n)?.active)+' → '+need)
    else if(act==='ASK')row('Agent asks','Viewing needs')
    else if(act==='REC')row(offer===f.offers[0]?'First pick':'New pick',title(c))
    else if(act==='VERIFY')row('Same pick',title(c))
    else if(act==='ASK_ITEM')row(q?.verification?'Verify edition':'User asks',attrs[q?.field]||'Film details')
    else if(act==='INFO')row('Agent replies',q?.known?attrs[q.field]||'Film details':'Unverified')
    else if(act==='REJECT'||act==='ACCEPT')row(act==='ACCEPT'?'Accepted':'Rejected',title(f.movie(f.offers.find(o=>o.response_turn===n)?.id)))
    else if(act==='ABSTAIN')row('No pick',decision?.actual.status==='unknown'?'Insufficient evidence':'No matching edition')
    else if(act==='EXIT')row('User left','Session closed')
  }
  return rows
}

const eventList=events=>`<ol class="memTimeline">${events.map(({n,label,value})=>`<li>
  <span>${pad(n)}</span><b>${esc(label)}</b><span${['First pick','New pick','Same pick','Accepted','Rejected'].includes(label)?' translate="no"':''} title="${esc(value)}">${esc(value)}</span>
  </li>`).join('')}</ol>`

function requestText(s) {
  return s.need?esc(s.need):'<span class="unfilled">No added request</span>'
}
function rejectedList(rejected) {
  const line=name=>`<span translate="no">${esc(name)}</span>`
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
  return `<div class="section sessionMemory">
    <div class="row"><h3>Session memory</h3><button data-act="trace" class="text">Timeline ${icon('right',13)}</button></div>
    <dl class="sessionFacts">
      ${row('Context',esc(s.scene))}
      ${row(d.prefix_only?'Request':step===d.count?'Last rule':'Online',`<span>${d.prefix_only?'Prefix only':requestText(s)}</span>${check}`,'requestState')}
      ${row('Pick',s.movie?`<b translate="no">${esc(s.movie)}</b>`:empty)}
      ${!d.prefix_only?row('Question',s.used?'Used':step===d.count?'Unused':'None yet'):''}
      ${feedback}
      ${row('Decision',`<strong class="${s.status.tone}">${s.status.text}</strong>`,'decisionState')}
    </dl>
  </div>`
}

export function memory(d,step,f) {
  const text=d.prefix_only?'No recommendation follows this opening.':'Follow the requirements, questions and feedback shared so far.'
  return `<div class="section"><h3>${d.prefix_only?'Request only':'Recorded conversation'}</h3>
    <p class="mini">${text}</p></div>`+sessionMemory(d,step,shortState(d,step,f))
}
export function trace(d,step,f) {
  return `<p class="hint">Recorded events through turn ${step}.</p>${eventList(timeline(d,step,f))}`
}

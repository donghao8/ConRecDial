import {icon} from './icons.js'
import {esc} from './views.js'

export const labels={
  'Science Fiction':'Sci-Fi', 'Film Noir':'Film noir', 'book adaptation':'Book adaptation',
  'independent film':'Independent film', 'TV Movie':'TV movie'
}
const genreName=name=>labels[name]||name

// Select the snapshot for the original offer turn. VERIFY can update its facts.
// Only use information the user has heard.
export function selectSignals(state,session,step,historyMode) {
  const comparison=state?.comparison
  const history=historyMode||!session.offerTurn
  const facts=session.facts
  const attributes={
    genre:facts.genre&&genreName(facts.genre),
    title:'Title',runtime:facts.runtime&&facts.runtime+' min',
    actor:facts.actor&&'Cast',director:facts.director&&'Director',plot:facts.plot&&'Plot terms'
  }
  const snapshot=comparison?.offers.findLast(e=>e.offer===session.offerTurn&&e.turn<=step)
  const rows=history?(comparison?.genres||[]).map(r=>({...r,label:genreName(r.name)}))
    .sort((a,b)=>b.support-a.support):
    Object.entries(attributes).flatMap(([name,label])=>{
      const r=label&&snapshot?.rows.find(item=>item.name===name)
      return r?[{...r,label}]:[]
    })
  const message=!state?'Loading history…':
    !state.available?'Local history unavailable. Showing session facts only.':
    !comparison?'No model features. Check the local cache and history.':
    rows.length?'':history?'No genres have positive weight in this history.':'No features available for this film.'
  return {history,rows,message,session,available:!!comparison}
}

function signed(value,digits=3) {
  const magnitude=Math.abs(value).toFixed(digits)
  if(value===0)return magnitude
  const sign=value>0?'+':'−'
  return sign+(Number(magnitude)===0?Math.abs(value).toExponential(0):magnitude)
}
function signalCell(value,scale,kind) {
  const side=value<0?'negative':'positive'
  return `<td class="${kind}"><span>${esc(signed(value))}</span>
    <i class="axis" aria-hidden="true"><i class="${side}" style="width:${50*Math.abs(value)/scale}%"></i></i></td>`
}
function signalRow(r,scale) {
  const diff=r.recent-r.long
  const label=`<th scope="row">${esc(r.label)}</th>`
  if(!r.support)return `<tr>${label}<td class="noMatch" colspan="3">No match</td></tr>`
  return `<tr>${label}${signalCell(r.long,scale,'longTerm')}${signalCell(r.recent,scale,'recentTerm')}
    <td class="gapValue">${esc(signed(diff))}</td></tr>`
}
function note(rows,history,total) {
  if(history)return `${total>rows.length?'Top ':''}${rows.length} genre${rows.length===1?'':'s'} by weighted support`
  if(!rows.some(r=>r.support))return 'No films in this history match these attributes.'
  const opposite=rows.find(r=>r.long*r.recent<0)
  if(opposite)return `<strong>${esc(opposite.label)}</strong> · Long-term ${opposite.long>0?'positive':'negative'}, recent ${opposite.recent>0?'positive':'negative'}`
  return 'Shared scale · negative to the left, positive to the right'
}
export function chart({history,rows,message,session,available}) {
  const visible=history?rows.slice(0,3):rows
  const peak=Math.max(.1,...visible.flatMap(r=>[Math.abs(r.long),Math.abs(r.recent)]))
  const scale=Math.ceil(10*peak)/10
  return `<div class="signalPanel">
    ${available?`<div class="row signalControls">
      <div class="windowSwitch" role="group" aria-label="Comparison scope">
        <button data-act="offerSignals" aria-pressed="${!history}" ${!session.offerTurn?'disabled title="Available after the first pick"':''}>Current film</button>
        <button data-act="genreSignals" aria-pressed="${history}">History</button>
      </div>
      <button data-act="signalDetails" class="text">Details ${icon('right',13)}</button>
    </div>`:''}
    <table class="signals" aria-label="Long-term and recent preferences by ${history?'historical genre':'known film attribute'}">
      <thead><tr><th scope="col">${history?'Genre':'Attribute'}${visible.length?`<small title="Both columns use the same symmetric scale">±${scale.toFixed(1)}</small>`:''}</th>
        <th scope="col" class="longTerm">Long-term<small>No decay</small></th>
        <th scope="col" class="recentTerm">Recent<small>Exp. decay</small></th>
        <th scope="col">Delta<small>Recent − LT</small></th>
      </tr></thead>
      <tbody>${visible.map(r=>signalRow(r,scale)).join('')}</tbody>
    </table>
    ${message?`<p class="hint">${message}</p>`:`<p class="signalNote">${note(visible,history,rows.length)}</p>`}
  </div>`
}

function detailRow(r) {
  const cells=r.support?[r.long,r.recent,r.recent-r.long].map(x=>`<td>${esc(signed(x,6))}</td>`).join(''):
    '<td class="noMatch" colspan="3">No match</td>'
  const kind={runtime:'Runtime · ',genre:'Genre · '}[r.name]||''
  return `<tr><th scope="row">${kind}${esc(r.label)}</th>${cells}<td>${r.support.toFixed(6)}</td></tr>`
}
export function explain({history,rows,message,session},count) {
  return `<div class="guide signalGuide">
    <h3>${history?'Genres by weighted support':esc(session.movie)}</h3>
    <p>${history?'This view scores every genre in the user’s history for comparison. Only genres mentioned in the dialogue affect the current film’s score.':
      'These are the film attributes the user has heard so far. Rows update as the agent adds facts and reset with each new pick.'}</p>
    ${rows.length?`<div class="signalValues"><table aria-label="Long-term and recent scores, difference and weighted support">
      <thead><tr><th>${history?'Genre':'Attribute'}</th><th>Long-term</th><th>Recent</th><th>Recent − LT</th><th>Support</th></tr></thead>
      <tbody>${rows.map(detailRow).join('')}</tbody></table></div>`:`<p>${message}</p>`}
    <p>Support sums each rating’s weight times its match strength. “No match” means zero support, which sets both scores to zero. Delta subtracts the long-term score (LT) from the recent score before rounding.</p>
    <h3>Time weighting</h3>
    <p>Both columns use ${count?count+' ':''}ratings recorded before this task. The model adjusts for each film’s community rating at the time, then subtracts the user’s weighted mean to obtain a relative rating.</p>
    <div class="signalFormula">Score = Σ(weight × match strength × relative rating × time weight) ÷ (2 + support)</div>
    <p><b class="longTerm">Long-term</b> uses a time weight of 1. <b class="recentTerm">Recent</b> uses exp(−k / 8), where k counts interactions back from the latest rating. The weight falls from 1 at k = 0 to about 0.368 at k = 8. Both scores share a denominator.</p>
    <h3>How scores affect decisions</h3>
    <p>Positive scores indicate that matching films generally rated above the user’s baseline. Negative scores indicate the opposite. Older ratings contribute less to the recent score.</p>
    <p>Title and plot matches use shared terms. Runtime similarity depends on the difference in minutes. The model weights the two scores separately, then adds signals such as plot meaning and community ratings. See Decisions for the full breakdown and threshold.</p>
  </div>`
}

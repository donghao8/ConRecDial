// A decision can select the same film again without making a second offer.
// Seeking rebuilds the display from the visible turns.
export const RELEASE='V26'
export const DEFAULT_CASE='v26_04839'
export const changes = {REPAIR:'Added',CORRECT:'Corrected',WITHDRAW:'Withdrawn'}
export const semantics = {opening:'At the start',direct_ask:'When asked',implicit:'After a hint',repair:'After first pick',background:'Setting only',negative:'No requirement'}
export const scenes = {visit:'With friends',family:'Family night',rail:'Train ride',club:'Film club',shift:'After work',holiday:'Holiday party',hotel:'Hotel',date:'Date night'}
export const slots = {duration:'Runtime',subtitles:'Subtitles',audio:'Audio',format:'Format',genre:'Genre',mood:'Mood',none:'None'}
export const splits = {test:'Test',dev:'Dev',train:'Train'}
export const outcomes = {accepted:'Accepted',
  exhausted:'Three picks declined',unknown:'Insufficient evidence',infeasible:'No viable pick',
  no_calibration:'Prefix only · No calibration',budget:'Turn limit'}
export const vals = {duration:[90,120],subtitles:['English'],audio:['English'],format:['DVD'],genre:['Comedy','Drama','Action','Thriller','Documentary','Adventure'],mood:['light'],none:[null]}
export const soft = d=> ['mood','genre'].includes(d.slot)
export function condition({slot,value}) {
  return ({duration:'≤ '+value+' min',subtitles:'English subtitles',audio:'English audio',format:'DVD',genre:value,mood:'Lighthearted',none:'None'})[slot]
}
// Annotate displayed edition metadata only. Every selection is read from the record.
export function evidence(movie,d) {
  if (!d || !movie || d.slot==='none') return 'idle'
  if (d.slot==='mood') return ({2:'support',1:'weak',0:'unknown','-1':'conflict'})[movie.mood]||'unknown'
  if (d.slot==='duration') return !movie.runtime || movie.runtime_disagreement ? 'unknown' : movie.runtime<=d.value?'support':'conflict'
  const key=({genre:'genres',format:'formats'})[d.slot] || d.slot
  return movie[key]?.some(v=>v.toLowerCase()===d.value.toLowerCase()) ? 'support':'unknown'
}
export function requirements(active) {
  return Object.entries(active||{}).map(([slot,value])=>({slot,value}))
}
export const describe = active=>requirements(active).map(condition).join(' + ')||'None'
export const hasHard = active=>requirements(active).some(c=>!soft(c))

// A release emits one final, empty state when the session closes. Keep it
// in the export, but show the conditions in force for the last decision.
export function observations(d,step) {
  return (d.observed_states||[]).filter(s=>s.turn<=step &&
    ['REQUEST','ANSWER','REPAIR'].includes(d.turns[s.turn-1]?.act))
}
export function evidenceFor(movie,rules) {
  const grades=rules.map(c=>evidence(movie,c))
  return ['conflict','unknown','weak','support'].find(k=>grades.includes(k))||'idle'
}
export function changeLabel(d,n) {
  const act=d.turns[n-1]?.act
  if(act==='REPAIR')return changes[d.update]||'Updated'
  if(act==='VERIFY')return 'Rechecked'
  if(act==='ASK_ITEM')return d.questions?.find(q=>q.turn===n)?.verification?'Verify edition':'Follow-up'
  if(act==='REJECT')return 'Rejected'
  if(act==='ACCEPT')return 'Accepted'
  if(observations(d,n).some(s=>s.turn===n&&Object.keys(s.active).length))return 'Condition shared'
  return ''
}
export function frame(d,step) {
  const states=observations(d,step)
  const observed=states.at(-1)
  const rules=requirements(observed?.active)
  const active=rules.length>0
  const decisions=d.decisions.filter(c=>c.turn<=step)
  const last=decisions.at(-1)
  const offers=d.offers.filter(o=>o.turn<=step)
  const movie=id=>d.candidates.find(c=>c.id===id)
  const actual=movie(last?.actual.id), masked=movie(last?.masked?.id)
  const matrix=[...d.candidates].sort((a,b)=>a.position-b.position)
  const counts={support:0,weak:0,conflict:0,unknown:0,idle:0}
  const status=c=>evidenceFor(c,rules)
  matrix.forEach(c=>counts[status(c)]++)
  const done=step===d.turns.length
  const waiting=!!observed&&(!last||last.turn<observed.turn)
  const comparison=!!last?.masked&&active&&!waiting
  const latest=last?.turn===step
  const replaced=latest && offers.length>1 && offers.at(-1).turn===step
  const disclosedNow=active && step===observed.turn
  let label=d.turns[step-1]?.role==='user'?'User':'Agent'
  if(step===1) label='Request'
  if(latest) label=!actual?'No pick':replaced?'New pick':offers.at(-1)?.turn!==step?'Check pick':'First pick'
  label=changeLabel(d,step)||label
  if(done) label=outcomes[d.outcome]
  const reference=step>=d.prefix_turns?d.prefix_requirements:null
  return {active,last,offers,decisions,actual,masked,matrix,counts,status,done,comparison,waiting,label,disclosedNow,latest,replaced,movie,
    rules,observed,states,reference,step}
}
// Exports include only the messages, requirements and outcomes seen so far.
function visibleRules(active) {
  return Object.fromEntries(Object.entries(active||{}).filter(([k,v])=>k!=='none'&&vals[k]?.includes(v)))
}
export function publicDoc(d,step) {
  const doc={release_name:RELEASE,source:'replay',scene:d.scene,
    turns:d.turns.slice(0,step).map(({role,act,text})=>({role,act,text})),
    observed_states:d.observed_states.filter(s=>s.turn<=step).map(({turn,active})=>({turn,active:visibleRules(active)})),
    offers:d.offers.filter(o=>o.turn<=step).map(o=>{
      const pick={turn:o.turn}
      if(/^M[0-9]{3}$/.test(o.work))pick.work=o.work
      if(/^E[0-9]{3}$/.test(o.edition))pick.edition=o.edition
      const resolved=o.response_turn!=null?step>=o.response_turn:
        o.outcome==='reconsidered'&&d.decisions.some(x=>x.turn>o.turn&&x.turn<=step)
      return resolved?{...pick,outcome:o.outcome,response_turn:o.response_turn??null}:pick
    })}
  if(/^v26_[0-9]{5}$/.test(d.id))doc.id=d.id
  if(step>=d.prefix_turns)Object.assign(doc,{prefix_turns:d.prefix_turns,
    prefix_requirements:visibleRules(d.prefix_requirements),prefix_status:d.prefix_status})
  if(step===d.turns.length)doc.terminal=d.terminal
  return doc
}

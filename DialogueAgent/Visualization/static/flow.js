// A decision can select the same film again without making a second offer.
// Seeking rebuilds the display from the visible turns.
export const DEFAULT = '1b63048120df308e00aa54'
export const scenes = {visit:'With friends',family:'Family night',rail:'Train ride',club:'Film club',shift:'After work',holiday:'Holiday party',hotel:'Hotel',date:'Date night'}
export const slots = {duration:'Runtime',subtitles:'Subtitles',audio:'Audio',format:'Format',genre:'Genre',mood:'Mood',none:'None'}
export const releases = {opening:'At the start',ask:'When asked',repair:'After first pick',silent:'Never'}
export const splits = {test:'Test',dev:'Dev',train:'Train'}
export const outcomes = {accepted:'Accepted',declined:'User left',abstained:'No pick'}
export const vals = {duration:[90,120],subtitles:['English'],audio:['English'],format:['DVD'],genre:['Comedy','Drama','Action','Thriller','Documentary','Adventure'],mood:['light'],none:[null]}
export const soft = d=> ['mood','genre'].includes(d.slot)
export function condition({slot,value}) {
  return ({duration:'≤ '+value+' min',subtitles:'English subtitles',audio:'English audio',format:'DVD',genre:value,mood:'Lighthearted',none:'None'})[slot]
}
export function evidence(movie,d) {
  if (!d || !movie || d.slot==='none' || d.slot==='mood') return 'idle'
  if (d.slot==='duration') return !movie.runtime ? 'unknown' : movie.runtime<=d.value?'support':'conflict'
  const key=({genre:'genres',format:'formats'})[d.slot] || d.slot
  return movie[key]?.some(v=>v.toLowerCase()===d.value.toLowerCase()) ? 'support':'unknown'
}
export function frame(d,step) {
  const active=d.disclosure!=null && step>=d.disclosure
  const decisions=d.decisions.filter(c=>c.turn<=step)
  const last=decisions.at(-1)
  const offers=d.offers.filter(o=>o.turn<=step)
  const movie=id=>d.candidates.find(c=>c.id===id)
  const actual=movie(last?.actual.id), masked=movie(last?.masked?.id)
  const matrix=d.candidates.filter(c=>c.position!=null).sort((a,b)=>a.position-b.position)
  const extras=d.candidates.filter(c=>c.position==null && decisions.some(x=>x.actual.id===c.id))
  const counts={support:0,conflict:0,unknown:0,idle:0}
  const status=c=>evidence(c,active?d:null)
  matrix.forEach(c=>counts[status(c)]++)
  const done=step===d.turns.length
  const comparison=!!last?.masked
  const latest=last?.turn===step
  const replaced=latest && offers.length>1 && offers.at(-1).turn===step
  const disclosedNow=active && step===d.disclosure
  const waiting=active && (!last || last.turn<d.disclosure)
  let label=step%2?'User':'Agent'
  if(step===1) label='Request'
  if(latest) label=!actual?'No pick':replaced?'New pick':offers.at(-1)?.turn!==step?'Check pick':'First pick'
  if(disclosedNow) label='Condition shared'
  if(done) label=outcomes[d.outcome]
  return {active,last,offers,decisions,actual,masked,matrix,extras,counts,status,done,comparison,waiting,label,disclosedNow,latest,replaced,movie}
}
export function publicDoc(d,step) {
  return {dialogue_id:d.id,turns:d.turns.slice(0,step).map(({role,text})=>({role,text}))}
}

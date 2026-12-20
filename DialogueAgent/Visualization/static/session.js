// Rebuild the state from visible turns only. The catalog is
// used for an announced title, never as the user's source of film attributes.
import {frame,scenes,condition,soft} from './flow.js'

// These descriptions come from V212/prompts/turns.toml. They explain the
// request, but don't introduce additional constraints for the recommender.
function sceneDetail(d,active) {
  if(!active)return ''
  const text=(d.reference_turns||d.turns)[d.disclosure-1].text.replaceAll('’',"'")
  if(d.slot==='subtitles') {
    if(/on mute|sound will be off|without the sound|sound won't be an option/i.test(text))return 'Muted'
    if(/sound down|volume (?:has to stay low|turned down)|sound barely on|can't listen at full volume/i.test(text))return 'Low volume'
    if(/reading along|relying on the text|read the dialogue/i.test(text))return 'Reading subtitles'
  }
  if(d.slot==='mood') {
    if(/drained|worn out/i.test(text))return 'Tired'
    if(/still tense/i.test(text))return 'Wants to relax'
    if(/change of pace/i.test(text))return 'Wants a change of pace'
  }
  if(d.slot==='format'&&/player|DVD drive/i.test(text))return 'DVD player'
  if(d.slot==='audio'&&/can't follow subtitles|won't be able to read subtitles/i.test(text))return 'Difficulty reading subtitles'
  return ''
}

function checkResult(d,f,signal,abstain) {
  if(!f.active)return null
  if(abstain)return {text:abstain==='unknown'?'Insufficient evidence':'No match',tone:'warn'}
  if(f.waiting)return {text:'Pending',tone:'pending'}
  if(signal===2)return {text:d.slot==='mood'?'Supported':'Met',tone:'ok'}
  if(signal===-1)return {text:'Mismatch',tone:'warn'}
  if(signal===0)return {text:'Unverified',tone:'warn'}
  return {text:d.user_state?'No check recorded':'Loading…',tone:'muted'}
}

function decision(d,step,f,abstain,choice,question,answer) {
  if(abstain)return {text:f.done?'No pick · user left':'No pick',tone:'warn'}
  if(choice) {
    if(choice.accepted)return {text:'Accepted',tone:'ok'}
    return {text:f.done?'Rejected · ended':'Rejected · awaiting new pick',tone:'warn'}
  }
  if(f.done)return d.outcome==='accepted'?{text:'Accepted',tone:'ok'}:{text:'User left',tone:'warn'}
  if(question)return {text:'Awaiting an answer',tone:'pending'}
  if(answer)return {text:answer.known?'Answered · pending':'Unknown · pending',tone:'pending'}
  if(!f.offers.length)return {text:step===2?'Awaiting user details':'Awaiting a pick',tone:'muted'}
  if(f.waiting)return {text:'New condition · pending',tone:'pending'}
  if(f.latest&&f.last.turn!==f.offers.at(-1).turn)return {text:'Same pick · pending',tone:'pending'}
  if(f.replaced)return {text:'New pick · pending',tone:'pending'}
  if(!f.latest&&!d.user_state?.events?.length)return {text:'In progress',tone:'muted'}
  return {text:'Awaiting a decision',tone:'pending'}
}

export function shortState(d,step,f=frame(d,step)) {
  const events=(d.user_state?.events||[]).filter(e=>e.turn<=step)
  const abstain=f.last&&!f.last.actual.id?f.last.actual.status:null
  const current=abstain?null:f.offers.at(-1)
  const filmName=o=>f.movie(o?.id)?.title
  const facts={},learned={}
  let signal
  // VERIFY revises the same offer. REC starts a new one. In particular,
  // a change of recommendation during a repair isn't a user rejection.
  for(const update of d.user_state?.updates||[]) {
    if(update.turn>step||!current||update.offer!==current.turn)continue
    for(const [key,value] of Object.entries(update.facts)) {
      facts[key]=value
      learned[key]=update.turn
    }
    if(update.signal!=null)signal=update.signal
  }
  const local=events.filter(e=>current&&e.offer===current.turn)
  const choice=local.find(e=>e.type==='choice')
  const inquiry=local.findLast(e=>e.type==='question')
  const answer=inquiry&&local.find(e=>e.type==='answer'&&e.turn>inquiry.turn)
  const question=answer?null:inquiry
  const rejected=[]
  for(const offer of f.offers) {
    const result=events.find(e=>e.offer===offer.turn&&e.type==='choice')
    // A public-only record may omit choice events. An earlier rejection
    // can be read once another offer or the end has actually been reached.
    const completed=offer!==current||f.done
    const wasRejected=result ? !result.accepted : completed&&offer.outcome==='REJECT'
    if(wasRejected) {
      rejected.push({name:filmName(offer),reason:result?.reason,turn:result?.turn})
    }
  }
  return {
    scene:[scenes[d.scene],sceneDetail(d,f.active)].filter(Boolean).join(' · '),
    need:f.active?condition(d):null, soft:f.active&&soft(d),
    check:checkResult(d,f,signal,abstain), movie:current?filmName(current):null,
    offerTurn:current?.turn, facts, learned, question, answer, rejected, choice,
    status:decision(d,step,f,abstain,choice,question,answer)
  }
}

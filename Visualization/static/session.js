// Rebuild from the visible turns. The catalog supplies the title of the
// current offer. The user's facts come only from the recorded conversation.
import {frame,scenes,describe,outcomes} from './flow.js'

function checkResult(f,abstain) {
  if(!f.active)return null
  if(abstain)return {text:abstain==='unknown'?'Insufficient evidence':'No match',tone:'warn'}
  if(f.waiting)return {text:'Pending',tone:'pending'}
  return ({support:{text:'Match',tone:'ok'},weak:{text:'Weak cue',tone:'muted'},
    unknown:{text:'Unverified',tone:'warn'},conflict:{text:'Conflict',tone:'warn'}})[f.status(f.actual)]
}

function responseLabel(d,step,f,abstain,choice,question,answer) {
  if(f.done)return {text:outcomes[d.outcome],tone:d.outcome==='accepted'?'ok':d.prefix_only?'muted':'warn'}
  if(abstain)return {text:'No pick',tone:'warn'}
  if(choice)return choice.accepted?{text:'Accepted',tone:'ok'}:{text:'Rejected · awaiting new pick',tone:'warn'}
  if(question?.verification)return {text:'Verifying edition',tone:'pending'}
  if(answer?.verification)return {text:'Verification complete · pending',tone:'pending'}
  if(question)return {text:'Awaiting an answer',tone:'pending'}
  if(answer)return {text:answer.known?'Answered · pending':'Unknown · pending',tone:'pending'}
  const act=d.turns[step-1].act
  if(act==='REPAIR')return {text:'Reviewing updated request',tone:'pending'}
  if(act==='VERIFY')return {text:'Same pick · pending',tone:'pending'}
  if(!f.offers.length)return {text:act==='ASK'?'Awaiting user details':'Awaiting a pick',tone:'muted'}
  if(f.replaced)return {text:'New pick · pending',tone:'pending'}
  return {text:'Awaiting a decision',tone:'pending'}
}

export function shortState(d,step,f=frame(d,step)) {
  // Every item here comes from an observed event, with its timestamp checked
  // before the label is shown. A replacement is not a rejection.
  const abstain=f.last&&!f.last.actual.id?f.last.actual.status:null
  const current=abstain?null:f.offers.at(-1)
  const filmName=o=>f.movie(o?.id)?.title
  const inquiry=d.questions.find(q=>q.offer===current?.turn && q.turn<=step)
  const question=inquiry&&!(inquiry.answer_turn&&inquiry.answer_turn<=step)
    ?{turn:inquiry.turn,field:inquiry.field,verification:inquiry.verification}:null
  const answer=inquiry&&inquiry.answer_turn&&inquiry.answer_turn<=step
    ?{turn:inquiry.answer_turn,field:inquiry.field,verification:inquiry.verification,known:inquiry.known}:null
  const answered=o=>o.response_turn!=null && o.response_turn<=step
  const choice=current&&answered(current)
    ?{accepted:current.outcome==='ACCEPT',turn:current.response_turn}:null
  const rejected=f.offers.filter(o=>answered(o)&&o.outcome==='REJECT').map(filmName)
  return {
    scene:scenes[d.scene], need:f.active?describe(f.observed.active):null,
    used:d.questions.some(q=>q.turn<=step),
    check:checkResult(f,abstain), movie:current?filmName(current):null,
    offerTurn:current?.turn, question, questionTurn:inquiry?.turn, answer, rejected, choice,
    status:responseLabel(d,step,f,abstain,choice,question,answer)
  }
}

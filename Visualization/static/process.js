import {icon} from './icons.js'
import {esc} from './views.js'
import {shortState} from './session.js'
import {slots} from './flow.js'

const names={...slots,genre:'Genre',title:'Title',plot:'Plot',runtime:'Runtime',actor:'Cast',director:'Director',rating:'Rating'}
function stage(n,title,content,side='') {
  return `<section class="decisionStage"><div class="row"><span class="stageIndex">${n}</span>
    <h3>${title}</h3>${side}</div>${content}</section>`
}

// Read events in chronological order through the selected turn.
export function processPanel(d,step,f) {
  const s=shortState(d,step,f)
  const note=(text)=>`<p>${esc(text)}</p>`
  const original=(text)=>`<p translate="no">${esc(text)}</p>`
  const head=`<div class="processTitle"><strong>${esc(s.status.text)}</strong>
    <button class="text" data-act="trace">Timeline ${icon('right',13)}</button></div>`
  if(d.prefix_only) return `<div class="userProcess">${head}
    ${stage(1,'Prefix only',note('No recommendation follows this opening.'))}</div>`
  const requested=s.need||'No active condition'
  const movie=s.movie||(!f.last?'Waiting for the first recommendation.':'No film selected.')
  const evidence=s.check?.text?note(s.check.text):''
  const question=s.question||s.answer
  const topic=question?(question.verification?'Verify · ':'Ask · ')+(names[question.field]||'Film details'):'Follow-up'
  const answer=s.answer
    ?original(d.turns[s.answer.turn-1].text)
    :note(s.question?'Waiting for the reply.':s.used?'The viewer used the follow-up on an earlier pick.':'No question on this pick so far.')
  const outcome=s.choice?original(d.turns[s.choice.turn-1].text):note(s.status.text)
  return `<div class="userProcess">${head}
    ${stage(1,'Selection',note(requested)+`<p class="stageFacts"${s.movie?' translate="no"':''}>${esc(movie)}</p>`+evidence)}
    ${stage(2,esc(topic),answer,s.questionTurn?`<small>Turn ${s.questionTurn}</small>`:'')}
    ${stage(3,s.choice?s.choice.accepted?'Accepted':'Rejected':'Response',outcome)}
  </div>`
}

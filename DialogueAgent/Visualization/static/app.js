import {icon} from './icons.js'
import {DEFAULT, frame, publicDoc, vals, outcomes} from './flow.js'
import * as V from './views.js'
import * as M from './memory.js'
import {processPanel,processDetails} from './process.js'
import {editConfig,modelChoice} from './settings.js'

const $=selector=>document.querySelector(selector)
const $$=selector=>[...document.querySelectorAll(selector)]
const modal=$('#modal'), body=$('#modalBody'), chat=$('#chat'), desk=$('.desk')
const action=name=>$('[data-act="'+name+'"]')
let cases=[], data, view, replay, snapshot, mode='replay', draft, applied
let step=0, timer=null, busy=false, page=0, toastTimer, job, previousModal
let source='replay'
let inspectorTab='memory', historyMode=false, modelCfg
const lastPosition={replay:0,live:0}
const cloneParams=d=>({base_id:d.id,scene:d.scene,slot:d.slot,value:d.value,release:d.release})
$$('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon))
function notify(text) {
  $('#toast').hidden=false
  $('#toast').textContent=text
  clearTimeout(toastTimer)
  toastTimer=setTimeout(()=>$('#toast').hidden=true,3800)
}
const narrow=matchMedia('(max-width:699px)')
function syncPanels() {
  const id=desk.dataset.view
  const active=id==='dialogue'&&!narrow.matches?'analysis':id
  $$('[data-panel]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.panel===active&&(!b.dataset.act||b.dataset.act===inspectorTab)))
}
narrow.addEventListener('change',syncPanels)
function panel(id) {
  desk.dataset.view=id
  syncPanels()
  if(id==='dialogue' && data) fitChat()
}
panel('dialogue')
function toBottom() {
  chat.scrollTop=chat.scrollHeight
  $('#latest').hidden=true
}
// Keep a complete group of turns in view. Older lines remain scrollable.
// When space is tight the previous offer keeps its card and an expand button.
function fitChat() {
  if(!chat.clientHeight) return
  chat.querySelector('.history')?.remove()
  chat.querySelectorAll('.fold').forEach(el=>el.classList.remove('fold'))
  chat.style.removeProperty('--extra-space')
  const rows=[...chat.querySelectorAll('.turn')]
  if(chat.scrollHeight>chat.clientHeight && rows.length>=3) {
    const prev=rows.at(-3)
    const top=()=>chat.scrollHeight-chat.clientHeight
    if(prev.querySelector('.movie') && prev.offsetTop<top()+15) prev.classList.add('fold')
    const anchor=rows.find(el=>el.offsetTop>=top()+32)
    const earlier=rows.indexOf(anchor)
    if(earlier>0 && anchor.offsetTop-top()<125) {
      const history=document.createElement('button')
      history.className='history'
      history.dataset.act='earlier'
      history.innerHTML=icon('chevron',14)+'Show '+earlier+' earlier '+(earlier===1?'turn':'turns')
      anchor.before(history)
      const delta=history.offsetTop-top()-5
      if(delta>0) chat.style.setProperty('--extra-space',delta+'px')
    }
  }
  toBottom()
}
chat.addEventListener('scroll',()=>$('#latest').hidden=chat.scrollHeight-chat.clientHeight-chat.scrollTop<95)
window.addEventListener('resize',()=>{if(data && $('#latest').hidden)fitChat()})

function pause() {
  clearTimeout(timer)
  timer=null
  playButton()
}
function playButton() {
  const verb=timer?'Pause':data&&step===data.count?'Replay':'Play'
  $('#play').innerHTML=icon(timer?'pause':'play',21)
  $('#play').setAttribute('aria-label',verb)
  $('#play').title=verb+' (Space)'
}
function schedule() {
  clearTimeout(timer)
  if(!data || step===data.count) return pause()
  const ms=Math.min(7200,2000+data.turns[step-1].text.length*24)/Number($('#rate').value)
  timer=setTimeout(()=>{draw(step+1);schedule()},ms)
  playButton()
}
function toggle() {
  if(timer) return pause()
  if(step===data.count) draw(1,true)
  schedule()
}
function seek(n) {
  pause()
  draw(n)
}
function updateSource() {
  const dirty=source==='live' && Object.keys(draft).some(key=>draft[key]!==applied[key])
  const label=dirty?'Changes pending':data.llm?.used?'LLM rewrite':data.llm?.warning?'Original text':source==='live'?'Local':'Replay'
  $('#source').innerHTML=`<i></i>${label}`+(data.llm?'<button data-act="llmInfo" aria-label="View LLM usage">'+icon('info',13)+'</button>':'')
  $('#source').className=dirty||data.llm?.warning?'pending':source
}
function renderInspector(reset=false,follow=true) {
  if(!data)return
  const el=$('#inspector')
  const showRejected=!reset&&el.querySelector('.pastFilms')?.open
  const scroll=el.scrollTop
  for(const btn of $$('.inspectorHead button')) btn.setAttribute('aria-pressed',inspectorTab===btn.dataset.act)
  $('#compactTitle').innerHTML=$('.inspectorHead button[aria-pressed=true]').innerHTML
  if(inspectorTab==='memory')el.innerHTML=M.memory(data,step,view,historyMode)
  else if(inspectorTab==='process')el.innerHTML=processPanel(data,step,view)
  else el.innerHTML=V.analysis(data,view)
  const records=el.querySelector('.pastFilms')
  if(records&&showRejected)records.open=true
  if(reset||inspectorTab==='process')el.scrollTop=0
  else if(!follow)el.scrollTop=scroll
  else if(inspectorTab==='memory')el.scrollTop=view.done?el.scrollHeight:scroll
}
$('#inspector').addEventListener('click',e=>{
  const summary=e.target.closest('.pastFilms summary')
  if(!summary)return
  pause()
  requestAnimationFrame(()=>summary.parentNode.scrollIntoView({block:'nearest'}))
})
function changeInspector(which) {
  inspectorTab=which
  panel('analysis')
  renderInspector(true)
}
function switchRange(history) {
  if(action(history?'genreSignals':'offerSignals').getAttribute('aria-pressed')==='true')return
  historyMode=history
  renderInspector(false,false)
  action(history?'genreSignals':'offerSignals').focus({preventScroll:true})
}
function switchStats(recent) {
  $('#historyStats').innerHTML=M.historyStats(data.user_state.history,recent)
  action(recent?'recent':'alltime').focus({preventScroll:true})
}
function refreshExtras() {
  if($('#profileStrip')&&data) $('#profileStrip').innerHTML=M.strip(data)
  if($('#modelChoice')) $('#modelChoice').innerHTML=modelChoice(modelCfg)
  $('#llmSettings').classList.toggle('enabled',!!modelCfg?.enabled)
  $('#llmSettings').title=modelCfg?.enabled?'Using '+modelCfg.model:'Custom LLM off'
}
async function configure() {
  pause()
  const btn=$('#llmSettings')
  if(btn.disabled)return
  btn.disabled=true
  try {modelCfg=await request('/api/llm')}
  catch {return notify('Cannot load settings. Check the local server.')}
  finally {btn.disabled=false}
  refreshExtras()
  if(modal.open)return
  editConfig(modelCfg,openModal,cfg=>{
    modelCfg=cfg
    refreshExtras()
    notify(cfg.enabled?'LLM enabled for the next dialogue.':'Settings saved. Using local templates.')
  })
}
function modelInfo() {
  const model=V.esc(data.llm.model)
  const html=data.llm.used?`<p class="hint">${model} rewrote the dialogue. v2.12 made the decisions. Automatic checks can miss changes in meaning. Compare the original turns below.</p>
    <pre>${V.esc(data.reference_turns.slice(0,step).map((t,i)=>V.pad(i+1)+' · '+t.text).join('\n\n'))}</pre>`:
    `<p>${model} · ${V.esc(data.llm.warning)} Using the original v2.12 dialogue.</p>`
  openModal('LLM usage',html)
}
function renderPlayer() {
  playButton()
  action('prev').disabled=action('restart').disabled=step===1
  action('next').disabled=step===data.count
  $('#counter').innerHTML=`<b>${V.pad(step)}</b><span>/</span>${V.pad(data.count)}<small>turns</small>`
  const scrub=$('#scrub')
  if(scrub.childElementCount!==data.count) {
    scrub.innerHTML=data.turns.map((_,i)=>`<button data-step="${i+1}" aria-label="Turn ${i+1}"><i></i><span></span></button>`).join('')
  }
  ;[...scrub.children].forEach((b,i)=>{
    const n=i+1, mark=V.milestone(data,n,step)
    b.className=n===step?'current':n<step?'prior':''
    b.title='Turn '+n+(mark?' · '+mark:'')
    b.setAttribute('aria-label',b.title)
    const label=b.querySelector('span')
    label.dataset.turn=V.pad(n)
    label.textContent=mark||label.dataset.turn
    b.setAttribute('aria-current',n===step?'step':'false')
  })
}
function draw(n,reset=false) {
  if(!data) return
  const prev=step
  step=Math.max(1,Math.min(data.count,n))
  lastPosition[source]=step
  view=frame(data,step)
  if(!view.offers.length)historyMode=false
  $('#moment').textContent='Turn '+step
  updateSource()
  if(reset) chat.replaceChildren()
  chat.querySelector('.history')?.remove()
  chat.querySelector('.finish')?.remove()
  for(let node=chat.lastElementChild; node && Number(node.dataset.n)>step;node=chat.lastElementChild) node.remove()
  chat.querySelector('.current')?.classList.remove('current')
  const start=reset?1:Math.min(prev,step)+1
  for(let i=start;i<=step;i++) chat.insertAdjacentHTML('beforeend',V.message(data,i,view))
  chat.lastElementChild?.classList.add('current')
  if(view.done) chat.insertAdjacentHTML('beforeend',`<div class="finish">${icon('check',14)}${outcomes[data.outcome]} · End of dialogue<button class="text" data-act="json">Full JSON ${icon('right',13)}</button></div>`)
  renderInspector(reset)
  renderPlayer()
  fitChat()
  action('json').disabled=false
}
function params() {
  $$('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode))
  $('#params').innerHTML=mode==='live'?V.liveForm(draft):V.config(replay,cases.length)
  refreshExtras()
}
function show(d,kind,n) {
  pause()
  historyMode=false
  source=kind
  data=d
  params()
  draw(n,true)
}
function setMode(next) {
  if(next===mode) return
  pause()
  mode=next
  if(mode==='replay') show(replay,'replay',lastPosition.replay)
  else if(snapshot) show(snapshot,'live',lastPosition.live)
  else params()
  $('#config .inner').scrollTop=0
}

function loading(on) {
  busy=on
  desk.inert=on
  $('.player').inert=on
  $('#compact').inert=on
  $('#status').className=on?'pending':'connected'
  $('#status').textContent=on?'Loading…':'Connected'
}
async function request(path) {
  const res=await fetch(path)
  if(!res.ok) throw Error('Cannot load the dialogue. Check the data files.')
  return res.json()
}
async function loadCase(id,initial=null) {
  pause()
  loading(true)
  try {
    const d=await request('/api/cases/'+encodeURIComponent(id))
    replay=d
    request('/api/cases/'+encodeURIComponent(id)+'/state').catch(()=>({available:false,events:[]})).then(state=>{
      d.user_state=state
      if(data===d){refreshExtras();renderInspector()}
    })
    snapshot=null
    draft=cloneParams(d)
    mode='replay'
    if(initial?.tab) inspectorTab=initial.tab
    show(d,'replay',initial?.step||1)
    panel(initial?.tab?'analysis':'dialogue')
    if(!initial) schedule()
  } catch(err) {
    if(initial) throw err
    notify('Could not load a new dialogue. Check the local server.')
  } finally { loading(false) }
}
async function init() {
  loading(true)
  try {
    cases=await request('/api/cases')
    const link=new URLSearchParams(location.search)
    if(cases[0]?.fictional) {
      document.title='Fictional demo · Dialogue Explorer'
      $('.version').textContent='Fictional demo'
      for(const el of $$('#llmSettings, #config .switch, [data-act="library"], [data-act="process"]')) el.hidden=true
      const tab=link.get('panel')==='memory'?'memory':'decision'
      const n=Number(link.get('step'))
      return await loadCase(cases[0].id,{step:Number.isInteger(n)&&n>0?n:6,tab})
    }
    modelCfg=await request('/api/llm').catch(()=>null)
    const selected=cases.find(c=>c.id===link.get('case'))
    const id=selected?.id||cases.find(c=>c.id===DEFAULT)?.id||cases[0].id
    const n=Number(link.get('step'))
    const start=selected&&Number.isInteger(n)&&n>0?n:id===DEFAULT?6:1
    const tab=['memory','process','decision'].find(k=>k===link.get('panel'))
    await loadCase(id,{step:start,tab})
  } catch(err) {
    loading(false)
    $('#status').textContent='Unavailable'
    $('#status').className='error'
    chat.innerHTML='<div class="empty">Cannot load dialogues. Check the local server and dataset.<button class="outline" data-act="retry">Retry</button></div>'
    console.error(err)
  }
}

function openModal(title,html,style='') {
  pause()
  $('#modalTitle').textContent=title
  modal.className=style
  body.innerHTML=html
  body.scrollTop=0
  if(!modal.open) modal.showModal()
}
function cancelModal() {
  if(job) {job.abort();return}
  if(previousModal) {
    const old=previousModal
    previousModal=null
    old()
  } else modal.close()
}
modal.addEventListener('cancel',e=>{e.preventDefault();cancelModal()})
modal.addEventListener('click',e=>{
  if(e.target!==modal) return
  const r=modal.getBoundingClientRect()
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom) cancelModal()
})
function library() {
  page=0
  openModal(mode==='live'?'Choose history':'Library',V.library(cases,mode==='live'),'large')
  filter()
}
function filter() {
  const filters=$$('#filters select').filter(el=>el.value)
  const term=$('#search').value.trim().toLowerCase().replace(/^#/,'')
  const rows=cases.filter(r=>r.id.includes(term)&&filters.every(el=>r[el.name]===el.value))
  $('#cases').innerHTML=V.caseRows(rows,page,mode==='live'?draft.base_id:replay.id)
}
function selectCase(id) {
  modal.close()
  if(mode==='live') {
    draft.base_id=id
    params()
    updateSource()
    notify('History changed. Select Generate to start a new dialogue.')
  } else loadCase(id)
}
function jsonText() {
  return JSON.stringify(publicDoc(data,step),null,2)
}
function jsonView() {
  openModal(view.done?'Full dialogue':'Dialogue so far',`<div class="row jsonTools"><span>${view.done?'Complete':'In progress'} · ${step} / ${data.count} turns</span>
    <button class="outline" data-act="copy">${icon('copy',15)}Copy</button>
    <button class="primary" data-act="save">${icon('download',15)}Download JSON</button></div>
    <pre>${V.esc(jsonText())}</pre><p class="hint">${view.done?'Uses the v2.12 public dialogue format. ':'You can download the full dialogue after playback ends. '}Candidates and evaluation records appear separately.</p>`,'large')
}
function save() {
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([jsonText()+'\n'],{type:'application/json'}))
  a.download=data.id+(view.done?'':'-through-'+step)+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
function help() {
  if(data?.fictional) return openModal('Fictional demo',`<div class="guide">
    <h3>Compare two picks</h3><p>Start at turn 4. Press → twice to see the 90-minute limit change the recommendation. Use ← to rewind or Space to play and pause.</p>
    <h3>Follow the conversation</h3><p>Ranking compares the picks with and without the limit. Memory tracks facts revealed so far. JSON exports the visible turns.</p>
    <p>The films and conversation were invented for this read-only example. It uses no research data, model or viewer history.</p></div>`)
  openModal('Help',`<div class="guide">
    <h3>Explore a dialogue</h3>
    <p>The example opens at turn 6. Select Restart or jump to any turn on the timeline. Press Space to play or pause, or use ← and → to move one turn at a time.</p>
    <h3>Replay</h3><p>The library contains 1,200 sets of three simulated dialogues from v2.12. Each set shares a viewing history and setting. One dialogue has no extra condition and the other two each add one. Covers are illustrative.</p>
    <h3>Generate</h3><p>Choose a history, setting and optional condition, then select Generate. The local model uses templates to build the dialogue. Playback starts automatically. Your previous dialogue stays visible while you edit. Reusing the same setup usually gives the same result.</p>
    <h3>Memory</h3><p>Long-term and recent scores use the same earlier interactions. Recent scores give more weight to newer interactions using exponential decay. Both columns share a scale. The difference is the recent score minus the long-term score.</p>
    <p>Before the first pick, you see genres from the viewing history. After a pick, you see known details about that movie. Filtering to the last five ratings changes only the history summary.</p>
    <p>Try “Hotel · Director” in the library. Play turns 3 to 7. Memory follows the timeline and adds details as the agent answers questions. A recheck keeps known details. A new pick starts fresh. A movie can meet a condition before the user decides whether to accept it.</p>
    <h3>Decisions</h3><p>Try “Ratings · Change of heart” and open Decisions. At turn 5, see why the user asks about ratings. At turn 6, read the reply. At turn 7, compare the scores and acceptance threshold before and after the reply.</p>
    <h3>Ranking</h3><p>The agent uses only conditions the user has shared. Hard constraints require evidence. Soft preferences affect rank. Tiles follow the initial ranking, with the current pick outlined. Compare strategies at the same point in the dialogue.</p>
    <h3>LLM settings</h3><p>Choose an API protocol, enter the base URL, model ID and key, then test and save. The LLM rewrites only newly generated dialogues. Select the info icon to see the original turns. If the request or checks fail, the full original dialogue is used.</p>
    <h3>Data use</h3><p>This demo uses anonymous candidates and the public dialogue format. Newly generated dialogues have no independent evaluation. JSON downloads exclude private histories. Use the data for local research and check permissions before sharing the catalog or text.</p></div>`)
}
function progress() {
  const phases=['Load model and history','Build candidate pool and profile','Simulate dialogue and picks','Prepare dialogue data']
  if(modelCfg?.enabled) phases.push('Rewrite dialogue with the LLM')
  openModal('Generating dialogue',`<div class="progress"><div id="phases">${phases.map((label,i)=>`<div><span>${i+1}</span>${label}</div>`).join('')}</div>
  <p id="message" role="status">Starting…</p><p class="hint">The first run usually takes 15–30 seconds.</p></div>`)
}
async function generate() {
  if(job) return
  const controller=new AbortController()
  job=controller
  progress()
  try {
    const payload=modelCfg?.enabled?{...draft,llm_revision:modelCfg.revision}:draft
    const response=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:controller.signal})
    if(!response.ok) throw Error((await response.json()).message)
    let buffer='',result
    const reader=response.body.pipeThrough(new TextDecoderStream()).getReader()
    while(true) {
      const part=await reader.read()
      if(part.done) break
      buffer+=part.value
      const lines=buffer.split('\n')
      buffer=lines.pop()
      for(const line of lines) {
        const e=JSON.parse(line)
        if(e.type==='progress') {
          $('#message').textContent=e.message
          $$('#phases div').forEach((el,i)=>el.className=e.stage>i+1?'done':e.stage===i+1?'running':'')
        }
        if(e.type==='error') throw Error(e.message)
        if(e.type==='result') result=e.data
      }
    }
    if(!result) throw Error('Incomplete response. Try generating again.')
    modal.close()
    snapshot=result
    applied={...draft}
    show(result,'live',1)
    if(result.llm?.warning)notify(result.llm.warning+' Using the original dialogue.')
    panel('dialogue')
    schedule()
  } catch(err) {
    if(controller.signal.aborted) {
      modal.close()
      notify('Stopped waiting. Your previous dialogue is still available.')
    } else {
      const message=err instanceof TypeError?'Cannot reach the local server. Check the launch window.':err.message
      openModal('Generation stopped',`<p>${V.esc(message)}</p><p class="hint">Your previous dialogue is still available. Close this window to adjust the settings or choose Replay.</p>`)
    }
  } finally { job=null }
}

function pool() {openModal('Candidates · Turn '+step,V.pool(data,view),'large')}
const handlers={
  llm:configure,llmInfo:modelInfo,
  decision:()=>changeInspector('decision'),memory:()=>changeInspector('memory'),
  process:()=>changeInspector('process'),
  processDetails:()=>openModal('Decision details · Turn '+step,processDetails(data,step,view),'processModal'),
  alltime:()=>switchStats(false),recent:()=>switchStats(true),
  offerSignals:()=>switchRange(false),genreSignals:()=>switchRange(true),
  signalDetails:()=>openModal('Preferences · Turn '+step,M.details(data,step,view,historyMode),'signalModal'),
  profile:()=>openModal('Preferences and history',M.profile(data.user_state)),
  trace:()=>openModal('Memory timeline',M.trace(data,step,view)),
  restart:()=>seek(1),prev:()=>seek(step-1),next:()=>seek(step+1),play:toggle,latest:toBottom,
  earlier:()=>{pause();chat.querySelector('.history')?.remove();chat.style.removeProperty('--extra-space');chat.scrollTop=0},
  close:cancelModal,help,library,json:jsonView,save,pool,
  compare:()=>openModal('Ranking history',V.records(data,view)),
  copy:async()=>{try {await navigator.clipboard.writeText(jsonText());action('copy').textContent='Copied'}catch{action('copy').textContent='Copy manually'}},
  pageprev:()=>{page--;filter()},pagenext:()=>{page++;filter()},
  random:()=>{const others=cases.filter(r=>r.id!==replay.id);if(others.length) loadCase(others[Math.floor(Math.random()*others.length)].id)},
  retry:init,full:async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{notify('Fullscreen unavailable. Open in a browser to try again.')}}
}
document.addEventListener('click',e=>{
  const btn=e.target.closest('button')
  if(!btn||btn.disabled) return
  const {act,mode:next,step:n,case:id,movie,panel:tab}=btn.dataset
  if(act==='retry'||act==='full'||act==='help'||act==='close'||act==='llm') return handlers[act]()
  if(!data||busy) return
  if(act==='unfold') {
    pause()
    const line=btn.closest('.turn')
    line.classList.remove('fold')
    line.scrollIntoView({block:'nearest'})
    return
  }
  if(act) return handlers[act]?.()
  if(tab) return panel(tab)
  if(next) return setMode(next)
  if(n) return seek(Number(n))
  if(id) return selectCase(id)
  if(movie) {
    if(modal.open) {
      const scroll=$('.table').scrollTop
      previousModal=()=>{pool();$('.table').scrollTop=scroll}
    }
    openModal('Movie details',V.movieInfo(view.movie(movie)))
  }
})
document.addEventListener('input',e=>{if(e.target.closest('#filters')){page=0;filter()}})
document.addEventListener('change',e=>{
  const el=e.target
  if(el.id==='rate' && timer) return schedule()
  if(!el.closest('#liveForm')) return
  draft[el.name]=el.name==='value'&&draft.slot==='duration'?Number(el.value):el.value
  if(el.name==='slot') {
    draft.value=vals[draft.slot][0]
    draft.release=draft.slot==='none'?'none':draft.release==='none'?'opening':draft.release
    params()
    $('#liveForm select[name=slot]').focus()
  }
  updateSource()
})
document.addEventListener('submit',e=>{e.preventDefault();if(e.target.id==='liveForm')generate()})
document.addEventListener('keydown',e=>{
  if(modal.open||!data||busy||e.ctrlKey||e.altKey||e.metaKey||e.target.closest('select,input,textarea'))return
  if(e.code==='Space'&&e.target.closest('button')&&e.target!==action('play'))return
  const act={Space:toggle,ArrowLeft:handlers.prev,ArrowRight:handlers.next}[e.code]
  if(act){e.preventDefault();act()}
})
document.addEventListener('fullscreenchange',()=>{
  const label=document.fullscreenElement?'Exit fullscreen':'Fullscreen'
  action('full').title=label
  action('full').setAttribute('aria-label',label)
})
init()

import {icon} from './icons.js'
import {RELEASE, DEFAULT_CASE, frame, publicDoc, outcomes} from './flow.js'
import * as V from './views.js'
import * as M from './memory.js'
import {processPanel} from './process.js'
import {setupLanguage} from './locale.js'

const $=selector=>document.querySelector(selector)
const $$=selector=>[...document.querySelectorAll(selector)]
const modal=$('#modal'), body=$('#modalBody'), chat=$('#chat'), desk=$('.desk')
const action=name=>$('[data-act="'+name+'"]')
let cases=[], data, view, counts
let step=0, timer=null, busy=false, page=0, toastTimer, previousModal
let inspectorTab='decision'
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
  $('#source').innerHTML='<i></i>'+(data.prefix_only?'Prefix only':'Replay')
  $('#source').className=data.prefix_only?'prefix':'replay'
}
function renderInspector(reset=false) {
  if(!data)return
  const el=$('#inspector')
  const showRejected=!reset&&el.querySelector('.pastFilms')?.open
  const scroll=el.scrollTop
  for(const btn of $$('.inspectorHead button')) btn.setAttribute('aria-pressed',inspectorTab===btn.dataset.act)
  const [symbol,label]={memory:['person','Memory'],process:['target','Decisions'],decision:['chart','Ranking']}[inspectorTab]
  $('#compactTitle').innerHTML=icon(symbol)+label
  if(inspectorTab==='memory')el.innerHTML=M.memory(data,step,view)
  else if(inspectorTab==='process')el.innerHTML=processPanel(data,step,view)
  else el.innerHTML=V.analysis(data,view)
  const records=el.querySelector('.pastFilms')
  if(records&&showRejected)records.open=true
  if(reset||inspectorTab==='process')el.scrollTop=0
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
  view=frame(data,step)
  $('#params').innerHTML=V.config(data,counts,view)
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
  if(view.done) chat.insertAdjacentHTML('beforeend',`<div class="finish">${icon('check',14)}${outcomes[data.outcome]}${data.prefix_only?'':' · End of dialogue'}<button class="text" data-act="json">JSON ${icon('right',13)}</button></div>`)
  renderInspector(reset)
  renderPlayer()
  fitChat()
  action('json').disabled=false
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
    if(d.id!==id||d.release_name!==RELEASE) throw Error('Unexpected dialogue release.')
    data=d
    if(initial?.tab) inspectorTab=initial.tab
    draw(initial?.step||1,true)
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
    const rows=await request('/api/cases')
    if(!rows.length||!rows.every(c=>c.release_name===RELEASE&&c.version==='26'&&/^v26_[0-9]{5}$/.test(c.id)))throw Error('Unexpected dialogue release.')
    cases=rows
    counts=V.corpusCounts(rows)
    const link=new URLSearchParams(location.search)
    const selected=rows.find(c=>c.id===link.get('case'))
    const id=selected?.id||rows.find(c=>c.id===DEFAULT_CASE)?.id||rows[0].id
    const n=Number(link.get('step'))
    const start=Number.isInteger(n)&&n>0?n:id===DEFAULT_CASE?6:1
    const tab=['memory','process','decision'].find(k=>k===link.get('panel'))
    await loadCase(id,{step:start,tab})
    if(link.has('case')&&!selected)notify('Record unavailable. Showing the default example.')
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
  openModal('Library · '+RELEASE,V.library(cases),'large')
  filter()
}
function filter() {
  const filters=$$('#filters select').filter(el=>el.value)
  const term=$('#search').value.trim().toLowerCase().replace(/^#/,'')
  const rows=cases.filter(r=>r.id.replace(/^v26_/,'').includes(term.replace(/^v26_/,''))&&filters.every(el=>r[el.name]===el.value))
  $('#cases').innerHTML=V.caseRows(rows,page,data.id)
}
function selectCase(id) {
  modal.close()
  loadCase(id)
}
function jsonText() {
  return JSON.stringify(publicDoc(data,step),null,2)
}
function jsonView() {
  const category=data.prefix_only?'Prefix only':'Frozen replay'
  openModal(view.done?(data.prefix_only?'Request prefix':'Full dialogue'):'Dialogue so far',`<div class="row jsonTools"><span>${category} · ${step} / ${data.count} turns</span>
    <button class="outline" data-act="copy">${icon('copy',15)}Copy</button>
    <button class="primary" data-act="save">${icon('download',15)}Download JSON</button></div>
    <pre>${V.esc(jsonText())}</pre><p class="hint">Only turns and conditions reached so far are included. Movie references apply within this dialogue. Private histories, candidate lists and evaluation scores are excluded.</p>`,'large')
}
function save() {
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([jsonText()+'\n'],{type:'application/json'}))
  a.download=RELEASE+'-'+data.id+(view.done?'':'-through-'+step)+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
function help() {
  openModal('Dialogue Explorer · '+RELEASE,`<div class="guide">
    <h3>Replay the paper experiment</h3>
    <p>Interface language only. Dialogue text and movie titles stay in their original language.</p>
    <p>The library contains 15,230 complete simulated dialogues and 70 request prefixes. The prefixes end before a recommendation because the simulator could not calibrate an acceptance threshold. The separate controlled development set is excluded.</p>
    <p>Open <b>Correct runtime</b> in the library. At turn 3 the viewer sets a 120-minute limit. At turn 5 the limit drops to 90 minutes. At turn 6 the agent suggests an 80-minute film. Switch to Ranking to compare the two picks.</p>
    <p>Click a turn or use ← and → to step through the dialogue. Space plays or pauses. On small screens, use the tabs to switch panels.</p>
    <h3>Ranking</h3>
    <p>The grid shows candidates in their original order. The outline marks the recorded pick. The comparison shows two recorded picks for the same turn, with and without the active condition.</p>
    <h3>Memory and decisions</h3>
    <p>Memory follows the request, the current film and the viewer’s replies. Decisions shows the recorded selection, follow-up and response through the current turn.</p>
    <h3>Privacy and export</h3>
    <p>Record numbers are display aliases. JSON contains the visible part of the dialogue and excludes private histories and evaluation scores. Movie covers are illustrations. Check data permissions before sharing dialogue text.</p></div>`)
}
function pool() {openModal('Candidates · Turn '+step,V.pool(data,view),'large')}
const handlers={
  decision:()=>changeInspector('decision'),memory:()=>changeInspector('memory'),
  process:()=>changeInspector('process'),
  trace:()=>openModal('Memory timeline',M.trace(data,step,view)),
  restart:()=>seek(1),prev:()=>seek(step-1),next:()=>seek(step+1),play:toggle,latest:toBottom,
  earlier:()=>{pause();chat.querySelector('.history')?.remove();chat.style.removeProperty('--extra-space');chat.scrollTop=0},
  close:cancelModal,help,library,json:jsonView,save,pool,
  compare:()=>openModal('Ranking history',V.records(data,view)),
  copy:async()=>{try {await navigator.clipboard.writeText(jsonText());action('copy').textContent='Copied'}catch{action('copy').textContent='Copy manually'}},
  pageprev:()=>{page--;filter()},pagenext:()=>{page++;filter()},
  random:()=>{const others=cases.filter(r=>r.id!==data.id&&!r.prefix_only);if(others.length) loadCase(others[Math.floor(Math.random()*others.length)].id)},
  retry:init,full:async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{notify('Fullscreen unavailable. Open in a browser to try again.')}}
}
document.addEventListener('click',e=>{
  const btn=e.target.closest('button')
  if(!btn||btn.disabled) return
  const {act,step:n,case:id,movie,panel:tab}=btn.dataset
  if(act==='retry'||act==='full'||act==='help'||act==='close') return handlers[act]()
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
})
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
setupLanguage(()=>{if(data && $('#latest').hidden)fitChat()})
init()

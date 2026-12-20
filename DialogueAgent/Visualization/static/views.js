import {icon} from './icons.js'
import {cover} from './art.js'
import {scenes,slots,releases,splits,outcomes,vals,condition,soft} from './flow.js'

export const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
export const short=id=>id.slice(0,8).toUpperCase()
export const pad=i=>String(i).padStart(2,'0')
const strength=d=>d.slot==='none'?'':soft(d)?'Soft':'Hard'
const runtime=c=>c?.runtime?c.runtime+' min':'Unknown'
const poster=c=>`<div class="poster" title="Illustration">${cover(c)}</div>`
const select=(key,label,options,picked,disabled=false)=>`<label class="select"><span>${label}</span>
  <select name="${key}" ${disabled?'disabled':''} aria-label="${label}">${Object.entries(options).map(([v,t])=>`<option value="${esc(v)}" ${v===String(picked)?'selected':''}>${esc(t)}</option>`).join('')}</select>${icon('chevron',16)}</label>`
const meta=(ic,name,val)=>`<div class="meta">${icon(ic,16)}<span>${name}</span><b>${val}</b></div>`

export function config(d,n) {
  const setup=`<div class="scene"><span>Setting</span><strong>${scenes[d.scene]}</strong></div>
    <div class="facts">
      ${meta('tag','Condition',slots[d.slot])}
      ${d.slot!=='none'?meta(d.slot==='duration'?'clock':'target','Value',condition(d))+meta('layers','Type',strength(d)):''}
      ${meta('chat','Shared',releases[d.release]||'None')}
    </div>
    <div id="profileStrip"></div>`
  if(d.fictional) return setup+`<div class="sample guide">
    <h3>Fictional example</h3><p>The conversation and both films were written for this demo.</p>
    <p>Step through turns 4–6 to see how the time limit changes the recommendation.</p></div>`
  return setup+`<div class="sample">
      <button class="sampleLink" data-act="library" title="${d.id}"><span class="split">${splits[d.split]}</span><code>#${short(d.id)}</code>${icon('right',15)}</button>
      <div class="row mini"><span>Controlled set</span><span>${n.toLocaleString('en-US')} dialogues</span></div>
    </div>
    <div class="bottom"><button data-act="random" class="wide outline">${icon('shuffle')}Random dialogue</button></div>`
}
export function liveForm(p) {
  const values=Object.fromEntries(vals[p.slot].map(v=>[v,condition({slot:p.slot,value:v})]))
  return `<form id="liveForm">
    <div class="basis"><span>History</span><button class="text" type="button" data-act="library" title="Choose a different history">#${short(p.base_id)} ${icon('edit',14)}</button></div>
    ${select('scene','Setting',scenes,p.scene)}
    ${select('slot','Condition',slots,p.slot)}
    ${p.slot!=='none'?select('value','Value',values,p.value,vals[p.slot].length===1)+select('release','Shared',releases,p.release):''}
    <div class="bottom">
      <div id="modelChoice"></div>
      <p class="mini">Allow 15–30 seconds for the first run. Playback starts automatically.</p>
      <button type="submit" class="wide primary">${icon('bolt')}Generate</button>
    </div>
  </form>`
}

export function message(d,n,f) {
  const t=d.turns[n-1], user=t.role==='user'
  const offer=f.offers.find(o=>o.turn===n)
  const c=f.movie(offer?.id)
  const card=c?`<button class="movie" data-movie="${c.id}">
    ${poster(c)}<div><span class="eyebrow">${offer===f.offers[0]?'First pick':'New pick'}</span><b>${esc(c.title)}</b>
    <span class="filmMeta">${icon('clock',13)}${runtime(c)}${c.genres?.length?`<em></em>${esc(c.genres[0])}`:''}</span></div>${icon('right',15)}
  </button>`:''
  const text=esc(t.text)
  const marked=d.slot==='duration' && n===d.disclosure
    ? text.replace(/\b(?:90|120)\s+(?:mins?|minutes?)\b/i,'<mark>$&</mark>') : text
  return `<article class="turn ${user?'user':'agent'}" data-n="${n}">
    <div class="avatar">${icon(user?'person':'robot',20)}</div>
    <div class="msg"><div class="by"><b>${user?'User':'Agent'}</b><span>${pad(n)}</span>${d.disclosure===n?`<small>${icon('bolt',11)}Condition shared</small>`:''}
      ${card?'<button data-act="unfold" class="text unfold">Show text</button>':''}</div>
      <div class="bubble"><div lang="en">${marked}</div>${card}</div>
    </div>
  </article>`
}

export const marks={support:'Match',conflict:'Conflict',unknown:'Unverified',idle:'Unchecked'}
function capsule(d,f) {
  const no=d.slot==='none'
  const state=f.active?'Shared at turn '+d.disclosure:no?'Setting only':f.done?'Never shared':'Not shared yet'
  let explain=no?'Based on history and feedback':f.active?
    (soft(d)?'Affects ranking':'Only verified matches qualify'):'No extra condition applied'
  if(f.active && d.slot==='duration' && d.release==='repair') {
    const minutes=f.movie(f.offers[0]?.id)?.runtime
    if(minutes) explain=minutes>d.value?'First pick was '+(minutes-d.value)+' min too long':'First pick fits the limit'
  }
  return `<div class="section">
    <div class="row"><h3>Condition</h3><span class="mini">${state}</span></div>
    <div class="constraint ${f.active?'active':''}"><div class="sign">${icon(d.slot==='duration' && f.active?'clock':'target',22)}</div>
      <div><strong>${f.active?condition(d):scenes[d.scene]}</strong><p>${explain}</p></div>
      ${f.active?`<span class="badge">${strength(d)}</span>`:''}
    </div></div>`
}
function candidates(d,f) {
  if(d.fictional) return `<div class="section">
    <div class="row"><h3>Candidates <b class="num">${f.matrix.length}</b></h3>
      <button class="text" data-act="pool">Details ${icon('right',13)}</button></div>
    ${f.matrix.map(c=>`<button class="demoFilm" data-movie="${c.id}" aria-current="${c===f.actual}">
      ${poster(c)}<span><b>${esc(c.title)}</b><small>${runtime(c)} · ${marks[f.status(c)]}</small></span>
      ${c===f.actual?icon('check',17):icon('right',14)}</button>`).join('')}
    </div>`
  const keys=f.counts.idle?['idle']:['support',...(d.slot==='duration'?['conflict']:[]),'unknown']
  const stats=keys.map(k=>`<span><i class="dot ${k}"></i>${k==='conflict'?'Over limit':k==='idle'?'Initial':k==='unknown'&&d.slot==='duration'?'Unknown':marks[k]} <b>${f.counts[k]}</b></span>`).join('')
  const grid=f.matrix.map(c=>`<span class="${f.status(c)} ${c===f.actual?'chosen':''}" title="${esc('#'+c.position+' · '+c.title+' · '+runtime(c))}"></span>`).join('')
  return `<div class="section"><div class="row"><h3>Candidates <b class="num">${f.matrix.length}</b></h3>
    <button class="text" data-act="pool">Details ${icon('right',13)}</button></div>
    <button class="matrix" data-act="pool" aria-label="View candidates by initial rank">${grid}</button>
    <div class="legend">${stats}</div>
    ${d.slot==='mood'&&f.active?'<p class="mini">Mood data is incomplete.</p>':''}
    ${f.last?.actual.extra?`<p class="mini">Wider search checked ${f.last.actual.examined} and added ${f.last.actual.extra}.</p>`:''}</div>`
}
const compareRow=(d,c,real)=>`<div class="pick ${real?'real':''}">
  <span>${real?'With condition':'Without condition'}</span>
  <strong>${c?(d.slot==='duration'&&c.runtime?`${c.runtime}<small> min</small>`:c.position?'#'+c.position:'Extra'):'None'}</strong>
  <small title="${esc(c?.title)}">${esc(c?.title||'No verified match')}</small></div>`

function decision(d,f) {
  const more=f.last?`<button class="text" data-act="compare">History ${icon('right',13)}</button>`:''
  let body
  if(f.comparison) {
    const changed=f.last.actual.id!==f.last.masked.id
    const text=changed?'The condition changed the pick':'Same pick either way'
    body=`<button class="comparison" data-act="compare">${compareRow(d,f.masked,false)}${icon('arrow',16)}${compareRow(d,f.actual,true)}</button>
       <p class="conclusion">${icon(changed?'switch':'check',16)}Turn ${f.last.turn} · ${text}</p>`
  } else {
    const explain=f.waiting?'Condition shared. Waiting for the next pick.':!f.last?'Waiting for the first pick.':d.slot==='none'?'This dialogue has no extra condition.':'No condition was shared before this pick.'
    body=`<div class="single">${f.actual?`<button data-movie="${f.actual.id}">${poster(f.actual)}<div><b>${esc(f.actual.title)}</b><span>${runtime(f.actual)}</span></div></button>`:''}<p>${explain}</p></div>`
  }
  return `<div class="section"><div class="row"><h3>Compare picks</h3>${more}</div>${body}</div>`
}
export function analysis(d,f) {
  return capsule(d,f)+candidates(d,f)+decision(d,f)+(f.done?`<button class="wide final" data-act="json">${icon('code')}Full dialogue ${icon('right',16)}</button>`:'')
}

export function milestone(d,n,step) {
  if(n>step) return ''
  if(n===d.count) return 'End'
  if(n===d.disclosure) return 'Shared'
  if(n===d.offers[0]?.turn) return 'First pick'
  if(d.offers.some(o=>o.turn===n)) return 'New pick'
  if(d.decisions.some(o=>o.turn===n)) return 'Check'
  return n===1?'Start':''
}

export function library(rows,live) {
  const featured={
    '1b63048120df308e00aa54':'Friends · New pick','015ad4b83a28fabd7515dc':'Hotel · Director',
    'ec498672c490021cb4aaf3':'Cast · Threshold shift','071d1de410323123838c3c':'Drama · Preferences',
    '484408d83c73c33b03d320':'Date · Same pick','4720b25f8f5d4dd1e16c79':'Holiday · Unshared',
    'b7cb569b0ab6c1d8926fcf':'Family · Wider search','043aa73ffb6a9f7228cd85':'Ratings · Change of heart'
  }
  return `<p class="hint">${live?'Choose a viewing history. Your other settings stay the same.':'Choose a simulated dialogue to replay from the start.'}</p>
    <div class="quick">${Object.entries(featured).filter(([id])=>rows.some(r=>r.id===id)).map(([id,text])=>`<button data-case="${id}">${text}</button>`).join('')}</div>
    <div class="filters" id="filters">
    <label class="search">${icon('search',16)}<input id="search" autocomplete="off" type="search" placeholder="Search by ID" aria-label="Search by ID"></label>
    ${select('split','Split',{'':'All splits',...splits},'')}
    ${select('scene','Setting',{'':'All settings',...scenes},'')}
    ${select('slot','Condition',{'':'All types',...slots},'')}
    ${select('release','Timing',{'':'All times',...releases},'')}</div>
    <div id="cases"></div>`
}
export function caseRows(list,page,selected) {
  const per=8, total=Math.max(1,Math.ceil(list.length/per))
  return `<div class="cases">${list.slice(page*per,page*per+per).map(r=>`<button data-case="${r.id}" title="${r.id}" class="${selected===r.id?'selected':''}">
      <code>${short(r.id)}</code><span>${splits[r.split]}</span><b>${scenes[r.scene]}</b>
      <span>${condition(r)}</span><span>${releases[r.release]||'—'}</span><span>${r.count} turns</span>${icon('right',14)}
    </button>`).join('')||'<p>No matches. Try different filters.</p>'}</div>
    <div class="pages"><span>${list.length.toLocaleString('en-US')} ${list.length===1?'result':'results'}</span><button data-act="pageprev" ${page===0?'disabled':''}>Previous</button>
    <span>${page+1} / ${total}</span><button data-act="pagenext" ${page+1>=total?'disabled':''}>Next</button></div>`
}

export function pool(d,f) {
  const more=f.extras.length?` plus ${f.extras.length} selected from a wider search`:''
  return `<p class="hint">Candidates appear in rank order${more}. Missing details are marked unverified.${f.active&&d.slot!=='mood'?' Current filter · '+condition(d)+'.':''}</p>
    <div class="table"><table><thead><tr><th>Rank</th><th>Title</th><th>Runtime</th><th>Evidence</th></tr></thead>
    <tbody>${f.matrix.concat(f.extras).map(c=>`<tr class="${f.actual===c?'selected':''}"><td>${c.position||'Extra'}</td>
    <td><button data-movie="${c.id}">${esc(c.title)}</button>${f.actual===c?' <b>Selected</b>':''}</td>
    <td>${runtime(c)}</td><td><i class="dot ${f.status(c)}"></i>${marks[f.status(c)]}</td></tr>`).join('')}</tbody></table></div>`
}
export function movieInfo(c) {
  const fields={runtime:'Runtime',genres:'Genres',directors:'Directors',actors:'Cast',audio:'Audio',subtitles:'Subtitles',formats:'Formats'}
  return `<div class="feature">${poster(c)}<div><h3>${esc(c.title)}</h3><p>${c.position?'Initial rank #'+c.position:'Wider search'} · Illustration</p></div></div>
  <dl>${Object.entries(fields).map(([k,name])=>`<div><dt>${name}</dt><dd>${k==='runtime'?runtime(c):esc(c[k]?.join(' · ')||'Unverified')}</dd></div>`).join('')}</dl>
  <p class="hint">Details apply to this edition. Missing catalog entries are marked unverified.</p>`
}
export function records(d,f) {
  const names={actual:'Actual pick',masked:'Without condition',fixed:'Fixed pool',limited:'Limited boost',legacy:'Old weights'}
  return `<p class="hint">All strategies use the same dialogue history. “Without condition” removes only the extra condition. The user sees the actual pick.</p>
  ${f.decisions.map(x=>`<h3>Turn ${x.turn} · ${d.offers.some(o=>o.turn===x.turn)?'Pick':x.actual.id?'Check':'No pick'}</h3>
    <dl>${Object.keys(names).filter(k=>x[k]).map(k=>{const c=f.movie(x[k].id)
      return `<div><dt>${names[k]}</dt><dd>${c?esc(c.title)+' · '+runtime(c):x[k].status==='infeasible'?'No match':'Insufficient evidence'}${x[k].extra?' · '+x[k].extra+' added':''}</dd></div>`
    }).join('')}</dl>`).join('')}
  ${f.done?`<p>Decisions · ${f.decisions.length} &nbsp; Picks · ${f.offers.length} &nbsp; ${outcomes[d.outcome]}</p>`:''}`
}

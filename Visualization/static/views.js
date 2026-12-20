import {icon} from './icons.js'
import {cover} from './art.js'
import {DEFAULT_CASE,scenes,slots,splits,outcomes,condition,changes,changeLabel,semantics,describe,hasHard,evidence,requirements} from './flow.js'

export const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
export const short=id=>/^v26_[0-9]{5}$/.test(id)?id.slice(-5):'Local'
export const pad=i=>String(i).padStart(2,'0')
const runtime=c=>c?.runtime?esc(c.runtime)+' min':'Unknown'
const poster=c=>`<div class="poster" title="Illustration">${cover(c)}</div>`
const select=(key,label,options,picked,disabled=false)=>`<label class="select"><span>${label}</span>
  <select name="${key}" ${disabled?'disabled':''} aria-label="${label}">${Object.entries(options).map(([v,t])=>`<option value="${esc(v)}" ${v===String(picked)?'selected':''}>${esc(t)}</option>`).join('')}</select>${icon('chevron',16)}</label>`
const meta=(ic,name,val)=>`<div class="meta">${icon(ic,16)}<span>${name}</span><b>${val}</b></div>`

export function corpusCounts(rows) {
  const prefixes=rows.filter(r=>r.prefix_only).length
  return {complete:rows.length-prefixes,prefixes}
}
function countLabel(counts) {
  return `<span><b>${counts.complete.toLocaleString('en-US')}</b> complete</span>
    <span><b>${counts.prefixes.toLocaleString('en-US')}</b> prefix only</span>`
}
export function config(d,counts,f) {
  const info=f.observed?.active
  const change=f.states.find(s=>d.turns[s.turn-1].act==='REPAIR')
  const previous=change&&f.states[f.states.indexOf(change)-1]
  return `<div class="scene"><span>Setting</span><strong>${scenes[d.scene]}</strong></div>
    <div class="facts">
      ${meta('clock','Record',d.prefix_only?'Prefix only':'Complete')}
      ${meta('tag',f.done?'Last condition':'Online condition',info?esc(describe(info)):'—')}
      ${meta('layers','Type',!f.active?'—':hasHard(info)?'Hard':'Soft')}
      ${meta('chat',change?changes[d.update]||'Updated':'Dialogue',change?'Turn '+change.turn:d.prefix_only&&f.done?'Prefix only':f.done?'Closed':'Turn '+f.step)}
      ${change?`<div class="transition">${esc(describe(previous?.active))} ${icon('arrow',14)} <b>${esc(describe(info))}</b></div>`:''}
    </div><button class="profile" data-act="memory" aria-label="Open Memory">
      <span class="personSign">${icon('person',19)}</span><span><b>Memory</b><span>View session memory</span></span>${icon('right',15)}</button>
    <div class="sample">
      <button class="sampleLink" data-act="library" title="Open record library"><span class="split">${splits[d.split]}</span><code>#${short(d.id)}</code>${icon('right',15)}</button>
      <div class="corpusCounts mini" aria-label="Frozen corpus">${countLabel(counts)}</div>
    </div>
    <div class="bottom"><button data-act="random" class="wide outline">${icon('shuffle')}Random dialogue</button></div>`
}
export function message(d,n,f) {
  const t=d.turns[n-1], user=t.role==='user'
  const offer=f.offers.find(o=>o.turn===n)
  const c=f.movie(offer?.id)
  const genre=d.observed_states.findLast(s=>s.turn<=n)?.active?.genre
  const card=c?`<button class="movie" data-movie="${c.id}">
    ${poster(c)}<div><span class="eyebrow">${offer===f.offers[0]?'First pick':'New pick'}</span><b translate="no">${esc(c.title)}</b>
    <span class="filmMeta">${icon('clock',13)}${runtime(c)}${c.genres?.length?`<em></em>${esc(c.genres.includes(genre)?genre:c.genres[0])}`:''}</span></div>${icon('right',15)}
  </button>`:''
  const text=esc(t.text)
  const label=changeLabel(d,n)
  const marked=d.slot==='duration' && (n===d.disclosure||t.act==='REPAIR')
    ? text.replace(/\b(?:90|120)\s+(?:mins?|minutes?)\b/i,'<mark>$&</mark>') : text
  return `<article class="turn ${user?'user':'agent'}" data-n="${n}">
    <div class="avatar">${icon(user?'person':'robot',20)}</div>
    <div class="msg"><div class="by"><b>${user?'User':'Agent'}</b><span>${pad(n)}</span>${label?`<small>${icon('bolt',11)}${label}</small>`:''}
      ${card?'<button data-act="unfold" class="text unfold">Show text</button>':''}</div>
      <div class="bubble"><div lang="en" translate="no">${marked}</div>${card}</div>
    </div>
  </article>`
}

export const marks={support:'Match',weak:'Weak cue',conflict:'Conflict',unknown:'Unverified',idle:'Unchecked'}
function capsule(d,f) {
  const active=f.observed?.active
  const main=f.observed?describe(active):'No online reading'
  const note=d.prefix_only?'Only the opening request is available.':f.active?
    hasHard(active)?'Hard criteria require edition evidence.':'Soft preferences adjust ranking.':'Picks use history and any prior feedback.'
  const mismatch=f.reference&&describe(f.states.findLast(s=>s.turn<=d.prefix_turns)?.active)!==describe(f.reference)
  return `<div class="section">
    <div class="row"><h3>${f.done&&!d.prefix_only?'Final selection criteria':'Online reading'}</h3>
    <button class="text" data-act="trace">Timeline ${icon('right',13)}</button></div>
    <div class="constraint ${f.active?'active':''}"><div class="sign">${icon(active?.duration?'clock':'target',22)}</div>
      <div><strong>${esc(main)}</strong><p>${note}</p></div></div>
    ${f.reference?`<div class="referenceLine"><span>Prefix reference · T${d.prefix_turns}</span><b>${esc(describe(f.reference))}</b></div>`:''}
    ${!d.prefix_only&&mismatch?`<p class="mini mismatch">At T${d.prefix_turns} the agent read “${esc(describe(f.states.findLast(s=>s.turn<=d.prefix_turns)?.active))}”.</p>`:''}
    </div>`
}
function candidates(d,f) {
  const keys=f.counts.idle?['idle']:['support','weak','conflict','unknown'].filter(k=>k==='support'||f.counts[k])
  const stats=keys.map(k=>`<span><i class="dot ${k}"></i>${k==='conflict'&&d.slot==='duration'?'Over limit':k==='idle'?'Initial':k==='unknown'?'Unknown':marks[k]} <b>${f.counts[k]}</b></span>`).join('')
  const grid=f.matrix.map(c=>`<span class="${f.status(c)} ${c===f.actual?'chosen':''}" title="${esc('#'+c.position+' · '+c.title+' · '+runtime(c))}"></span>`).join('')
  return `<div class="section"><div class="row"><h3>Candidates <b class="num">${f.matrix.length}</b></h3>
    <button class="text" data-act="pool">Details ${icon('right',13)}</button></div>
    <button class="matrix" data-act="pool" aria-label="View candidates by initial rank">${grid}</button>
    <div class="legend">${stats}</div>
  </div>`
}
const compareRow=(d,c,real)=>`<div class="pick ${real?'real':''}">
  <span>${real?'With condition':'Without condition'}</span>
  <strong>${c?(d.slot==='duration'&&c.runtime?`${c.runtime}<small> min</small>`:'#'+c.position):'None'}</strong>
  <small${c?' translate="no"':''} title="${esc(c?.title)}">${esc(c?.title||'No verified match')}</small></div>`

function decision(d,f) {
  const more=f.last?`<button class="text" data-act="compare">History ${icon('right',13)}</button>`:''
  let body
  if(f.comparison) {
    const changed=f.last.actual.id!==f.last.masked.id
    const text=changed?'The condition changed the pick':'Same pick either way'
    body=`<button class="comparison" data-act="compare">${compareRow(d,f.masked,false)}${icon('arrow',16)}${compareRow(d,f.actual,true)}</button>
       <p class="conclusion">${icon(changed?'switch':'check',16)}Turn ${f.last.turn} · ${text}</p>`
  } else {
    const explain=d.prefix_only?'No recommendation was simulated.':f.waiting?'Waiting for the agent to apply this request.':!f.last?'Waiting for the first pick.':!f.actual?'No verified pick.':!f.active?'No active condition at this selection.':'No comparison recorded.'
    body=`<div class="single">${f.actual?`<button data-movie="${f.actual.id}">${poster(f.actual)}<div><b>${esc(f.actual.title)}</b><span>${runtime(f.actual)}</span></div></button>`:''}<p>${explain}</p></div>`
  }
  return `<div class="section"><div class="row"><h3>Compare picks</h3>${more}</div>${body}</div>`
}
export function analysis(d,f) {
  return capsule(d,f)+candidates(d,f)+decision(d,f)+(f.done?`<button class="wide final" data-act="json">${icon('code')}${d.prefix_only?'Request prefix':'Full dialogue'} ${icon('right',16)}</button>`:'')
}

export function milestone(d,n,step) {
  if(n>step) return ''
  if(n===d.count) return 'End'
  const act=d.turns[n-1].act
  if(act==='REPAIR')return {WITHDRAW:'Drop',CORRECT:'Edit',REPAIR:'Add'}[d.update]||'Edit'
  if(act==='REC')return d.offers[0]?.turn===n?'First pick':'New pick'
  return {VERIFY:'Check',ASK_ITEM:'Ask',INFO:'Info',REJECT:'Reject',ABSTAIN:'Stop',REQUEST:'Start',ANSWER:'Reply'}[act]||''
}

export function library(rows) {
  const featured={
    [DEFAULT_CASE]:'Date night',
    v26_13536:'Film club',
    v26_00058:'Correct runtime',
    v26_11510:'Withdraw DVD',
    v26_03596:'Recheck audio',
    v26_10273:'Verify edition',
    v26_09467:'Follow-up',
    v26_03457:'Two conditions',
    v26_02071:'Stop early',
    v26_02220:'Prefix only'
  }
  return `<p class="hint">Choose a frozen dialogue or prefix to replay from the start.</p>
    <div class="quick">${Object.entries(featured).filter(([id])=>rows.some(r=>r.id===id)).map(([id,text])=>`<button data-case="${id}">${text}</button>`).join('')}</div>
    <div class="filters" id="filters">
    <label class="search">${icon('search',16)}<input id="search" autocomplete="off" type="search" placeholder="Search by record number" aria-label="Search by record number"></label>
    ${select('split','Split',{'':'All splits',...splits},'')}
    ${select('scene','Setting',{'':'All settings',...scenes},'')}
    ${select('slot','Condition',{'':'All conditions',...slots},'')}
    ${select('semantic','Request',{'':'All requests',...semantics},'')}
    ${select('update','After first pick',{'':'All updates',...changes},'')}
    ${select('outcome','Ending',{'':'All endings',accepted:'Accepted',exhausted:'Exhausted',unknown:'No evidence',no_calibration:'Prefix only'},'')}</div>
    <div id="cases"></div>`
}
export function caseRows(list,page,selected) {
  const per=8, total=Math.max(1,Math.ceil(list.length/per))
  return `<div class="cases">${list.slice(page*per,page*per+per).map(r=>`<button data-case="${r.id}" title="${r.id}" class="${selected===r.id?'selected':''}">
      <code>${short(r.id)}</code><span>${splits[r.split]}</span><b>${scenes[r.scene]}</b>
      <span>${esc(condition(r))}</span><span>${r.prefix_only?'Prefix only':changes[r.update]||semantics[r.semantic]||'—'}</span><span>${r.count} ${r.count===1?'turn':'turns'}</span>${icon('right',14)}
    </button>`).join('')||'<p>No matches. Try different filters.</p>'}</div>
    <div class="pages"><span>${list.length.toLocaleString('en-US')} ${list.length===1?'result':'results'}</span><button data-act="pageprev" ${page===0?'disabled':''}>Previous</button>
    <span>${page+1} / ${total}</span><button data-act="pagenext" ${page+1>=total?'disabled':''}>Next</button></div>`
}

export function pool(d,f) {
  const filter=describe(f.observed?.active)
  const grades=c=>f.active?f.rules.map(r=>`<div><i class="dot ${evidence(c,r)}"></i>${slots[r.slot]} · ${marks[evidence(c,r)]}</div>`).join(''):
    `<i class="dot ${f.status(c)}"></i>${marks[f.status(c)]}`
  return `<p class="hint">Candidates appear in initial rank order. Missing details are marked unverified.${f.active?' Current filter · '+esc(filter)+'.':''}</p>
    <div class="table"><table><thead><tr><th>Rank</th><th>Title</th><th>Runtime</th><th>Evidence</th></tr></thead>
    <tbody>${f.matrix.map(c=>`<tr class="${f.actual===c?'selected':''}"><td>${c.position}</td>
    <td><button data-movie="${c.id}" translate="no">${esc(c.title)}</button>${f.actual===c?' <b>Selected</b>':''}</td>
    <td>${runtime(c)}</td><td>${grades(c)}</td></tr>`).join('')}</tbody></table></div>`
}
export function movieInfo(c) {
  const fields={runtime:'Runtime',genres:'Genres',directors:'Directors',actors:'Cast',audio:'Audio',subtitles:'Subtitles',formats:'Formats'}
  return `<div class="feature">${poster(c)}<div><h3 translate="no">${esc(c.title)}</h3><p>${'Initial rank #'+c.position} · Illustration</p></div></div>
  ${c.edition?`<dl class="edition"><div><dt>Work</dt><dd>${esc(c.work)} · ${esc(c.year||'—')}</dd></div>
    <div><dt>Edition</dt><dd>${esc(c.edition)} · ${esc(c.edition_year||'—')}</dd></div>
    <div><dt>Lighthearted</dt><dd>${marks[evidence(c,{slot:'mood'})]}</dd></div></dl>`:''}
  ${c.runtime_disagreement?'<p class="hint">Sources disagree on runtime. The agent treats duration as unverified.</p>':''}
  <dl>${Object.entries(fields).map(([k,name])=>`<div><dt>${name}</dt><dd${["directors","actors"].includes(k)?' translate="no"':''}>${k==='runtime'?runtime(c):esc(c[k]?.join(' · ')||'Unverified')}</dd></div>`).join('')}</dl>
  <p class="hint">Details apply to this edition. Missing catalog entries are marked unverified.</p>`
}
export function records(d,f) {
  const names={actual:'Actual pick',masked:'Without condition'}
  return `<p class="hint">Each comparison holds the edition pool, earlier picks and feedback fixed. The second row shows the recorded result without the active condition.</p>
  ${f.decisions.map(x=>`<h3>Turn ${x.turn} · ${d.offers.some(o=>o.turn===x.turn)?'Pick':x.actual.id?'Check':'No pick'}</h3>
    <p class="mini">Online · ${esc(describe(x.active))}</p>
    <dl>${Object.keys(names).filter(k=>x[k]&&(k!=='masked'||requirements(x.active).length)).map(k=>{const c=f.movie(x[k].id)
      return `<div><dt>${names[k]}</dt><dd>${c?'<span translate="no">'+esc(c.title)+'</span> · '+runtime(c):x[k].status==='infeasible'?'No match':'Insufficient evidence'}</dd></div>`
    }).join('')}</dl>`).join('')}
  ${f.done?`<p>Decisions · ${f.decisions.length} &nbsp; Picks · ${f.offers.length} &nbsp; ${outcomes[d.outcome]}</p>`:''}`
}

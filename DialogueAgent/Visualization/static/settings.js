import {esc} from './views.js'
import {icon} from './icons.js'

const $=s=>document.querySelector(s)
export async function post(path,params) {
  const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(params)})
  const data=await r.json()
  if(!r.ok) throw Error(data.message||'Request failed.')
  return data
}
export function settingForm(cfg) {
  const option=(v,t)=>`<option value="${v}" ${cfg.protocol===v?'selected':''}>${t}</option>`
  const keySource={session:'Current session',environment:'Environment variable',windows:'Protected by Windows'}[cfg.key_mode]
  return `<form id="settingsForm" autocomplete="off">
    <label class="enable"><span><b>Use a custom LLM</b><small>Rewrites new dialogue in English. The v2.12 model still selects movies and simulates user decisions.</small></span>
      <input class="toggle" type="checkbox" name="enabled" ${cfg.enabled?'checked':''}></label>
    <div class="settingsGrid">
      <label>API protocol<select name="protocol">${option('chat','OpenAI · Chat Completions')}${option('responses','OpenAI · Responses')}${option('anthropic','Anthropic · Messages')}</select></label>
      <label>Model<input autocomplete="off" name="model" placeholder="Provider model ID" value="${esc(cfg.model)}" maxlength="200"></label>
      <label class="long"><span>Base URL</span><input type="url" name="base_url" value="${esc(cfg.base_url)}" required placeholder="https://api.openai.com/v1"></label>
      <div class="examples long"><span>Presets</span><button type="button" data-preset="openai">OpenAI</button><button type="button" data-preset="anthropic">Anthropic</button><button type="button" data-preset="local">Local Ollama</button></div>
      <label class="long"><span>API key <small>${cfg.has_key?'Set · '+keySource:'Optional for local servers without authentication'}</small></span>
        <input type="password" name="api_key" autocomplete="new-password" maxlength="4096" placeholder="${cfg.has_key?'Keep blank to reuse. Re-enter for a new URL.':'Session only by default'}"></label>
      <div class="checks long">
        ${cfg.can_remember?'<label><input type="checkbox" name="remember">Remember this key for my Windows account</label>':''}
        ${cfg.has_key?'<label><input type="checkbox" name="clear_key">Clear saved key</label>':''}
      </div>
      <div class="numeric long">
        <label>Temperature<input type="number" name="temperature" step="any" min="0" max="2" value="${cfg.temperature??''}" placeholder="Model default"></label>
        <label>Max output tokens<input type="number" name="max_tokens" min="256" max="65536" required value="${cfg.max_tokens}"></label>
        <label>Timeout (s)<input type="number" name="timeout" min="5" max="300" required value="${cfg.timeout}"></label>
      </div>
    </div>
    <p class="privacy">${icon('info',15)}<span>Testing sends a short prompt. With the LLM enabled, generating a dialogue sends the simulated English lines to your provider and may incur charges. Rating histories, preference scores and decision logs stay local.</span></p>
    <div id="settingNotice" role="status">${esc(cfg.notice)}</div>
    <div class="settingsActions">
      <button type="button" class="outline" data-act="probe">${icon('bolt',15)}Test connection</button>
      <button type="button" class="outline" data-act="close">Cancel</button>
      <button class="primary" type="submit">Save</button>
    </div>
  </form>`
}
function formData(form,cfg) {
  const values=Object.fromEntries(new FormData(form))
  const result={revision:cfg.revision}
  for(const name of ['enabled','remember','clear_key']) result[name]=values[name]==='on'
  for(const name of ['base_url','api_key','model','protocol']) result[name]=values[name].trim()
  for(const name of ['timeout','max_tokens','temperature']) result[name]=values[name]===''?null:Number(values[name])
  return result
}

export function editConfig(cfg,openModal,onSave) {
  openModal('LLM settings',settingForm(cfg),'settingsModal')
  const form=$('#settingsForm'), note=$('#settingNotice'), dlg=form.closest('dialog')
  const report=(text,ok=false)=>{note.className=ok?'success':'';note.textContent=text}
  const clear=()=>{form.elements.api_key.value=''}
  dlg.addEventListener('close',clear,{once:true})
  form.addEventListener('input',()=>report(''))
  const start=async testing=>{
    if(!form.reportValidity()||form.inert)return
    const params=formData(form,cfg)
    form.inert=true
    report(testing?'Testing connection…':'Saving…',true)
    try {
      const reply=await post(testing?'/api/llm/test':'/api/llm',params)
      if(!testing){clear();onSave(reply);if(form.isConnected&&dlg.open)dlg.close()}
      else report(reply.message,true)
    } catch(err) {
      report(err instanceof TypeError?'Cannot reach the local server.':err.message)
    } finally { form.inert=false }
  }
  form.addEventListener('submit',e=>{e.preventDefault();start(false)})
  form.addEventListener('click',e=>{
    const b=e.target.closest('button')
    if(!b)return
    if(b.dataset.act==='probe') {e.stopPropagation();start(true)}
    if(!b.dataset.preset)return
    const examples={openai:['chat','https://api.openai.com/v1'],anthropic:['anthropic','https://api.anthropic.com/v1'],local:['chat','http://127.0.0.1:11434/v1']}
    const [protocol,url]=examples[b.dataset.preset]
    form.elements.protocol.value=protocol
    form.elements.base_url.value=url
    clear()
    report('Preset loaded. Check the model ID and API key.',true)
  })
}

export function modelChoice(cfg) {
  return `<button type="button" class="modelRow ${cfg?.enabled?'enabled':''}" data-act="llm">
    ${icon('cpu',16)}<span>${cfg?.enabled?'LLM · '+esc(cfg.model):'Local templates'}</span>${icon('edit',14)}</button>
    ${cfg?.enabled?`<p class="mini">Sends simulated lines to ${esc(new URL(cfg.base_url).host)}.</p>`:''}`
}

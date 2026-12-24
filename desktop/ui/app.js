/* Propelo Desktop's window. It never holds an API key or the runtime's token: inside the app every request goes
   through the shell (`rt`, `rt_stream`), which adds the token. Opened in a browser for development, it uses the
   token from the address instead. */
'use strict';
const T = window.__TAURI__ || null;
const DEV_TOKEN = new URLSearchParams(location.hash.slice(1)).get('token') || '';
const QUICK = new URLSearchParams(location.search).has('quick');
const $ = s => document.querySelector(s);
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const num = n => Number(n || 0).toLocaleString();

async function api(method, path, body){
  if (T) return T.core.invoke('rt', {method, path, body: body === undefined ? null : body});
  const r = await fetch(path, {method, headers: {Authorization: 'Bearer ' + DEV_TOKEN, 'Content-Type': 'application/json'}, body: body === undefined ? undefined : JSON.stringify(body)});
  return {status: r.status, body: await r.json().catch(() => ({}))};
}
/* The shell starts the local service again if it stops. Wait for it, briefly, before telling the person. */
async function awake(ms){
  for (const end = Date.now() + ms; Date.now() < end; ){
    try { if ((await api('GET', '/v1/health')).status === 200) return true; } catch (e){ /* not yet */ }
    await new Promise(r => setTimeout(r, 200));
  }
  return false;
}
/* For requests that are safe to repeat. */
async function sure(method, path, body){
  try { return await api(method, path, body); } catch (e){ if (!await awake(12000)) throw e; return api(method, path, body); }
}
async function stream(path, body, onEvent){
  if (T){ const ch = new T.core.Channel(); ch.onmessage = onEvent; return T.core.invoke('rt_stream', {path, body, onEvent: ch}); }
  const r = await fetch(path, {method: 'POST', headers: {Authorization: 'Bearer ' + DEV_TOKEN, 'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  if (!r.ok || !(r.headers.get('content-type') || '').includes('event-stream')) return {status: r.status, body: await r.json().catch(() => ({}))};
  const reader = r.body.getReader(), dec = new TextDecoder(); let buf = '';
  for (;;){
    const {done, value} = await reader.read(); if (done) break;
    buf += dec.decode(value, {stream: true});
    let i; while ((i = buf.indexOf('\n\n')) >= 0){
      const block = buf.slice(0, i); buf = buf.slice(i + 2);
      const ev = (block.match(/^event: (.*)$/m) || [])[1], data = (block.match(/^data: (.*)$/m) || [])[1];
      if (ev && data) onEvent({event: ev, data: JSON.parse(data)});
    }
  }
  return {status: 200, body: {}};
}

const state = {convs: [], conv: null, providers: [], settings: {}, pick: '', busy: null, view: 'jobs', q: '', drafts: {}};

/* Text from a model is shown as text. Only code fences, inline code, bold and simple lists get markup. */
function md(src){
  const out = []; const parts = String(src).split(/```/);
  parts.forEach((part, i) => {
    if (i % 2){ const nl = part.indexOf('\n'); const code = nl >= 0 ? part.slice(nl + 1) : part; out.push(`<pre><button class="copy" type="button" data-copy>Copy</button><code>${esc(code.replace(/\n$/, ''))}</code></pre>`); return; }
    const inline = s => esc(s).replace(/`([^`\n]+)`/g, '<code>$1</code>').replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>');
    let list = null; const flush = () => { if (list){ out.push(`<${list.t}>${list.items.map(x => `<li>${x}</li>`).join('')}</${list.t}>`); list = null; } };
    for (const para of part.split(/\n{2,}/)){
      const lines = para.split('\n').filter(l => l.trim() !== '');
      if (!lines.length) continue;
      const ul = lines.every(l => /^\s*[-*•]\s+/.test(l)), ol = lines.every(l => /^\s*\d+[.)]\s+/.test(l));
      if (ul || ol){ const t = ul ? 'ul' : 'ol'; if (!list || list.t !== t){ flush(); list = {t, items: []}; } lines.forEach(l => list.items.push(inline(l.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '')))); continue; }
      flush(); out.push(`<p>${lines.map(l => inline(l.replace(/^#{1,6}\s+/, ''))).join('<br>')}</p>`);
    }
    flush();
  });
  return out.join('');
}
function msgHtml(m){
  if (m.role === 'user') return `<div class="msg user">${esc(m.content)}</div>`;
  const tag = m.status === 'streaming' ? (m.content ? '<span class="tag writing">Writing…</span>' : '<span class="tag thinking">Thinking…</span>')
    : m.status === 'stopped' ? '<span class="tag stopped">Stopped</span>' : m.status === 'error' ? '<span class="tag failed">Failed</span>' : '';
  const used = m.status === 'done' && (m.input_tokens || m.output_tokens) ? `<span>${num(m.input_tokens)} tokens in, ${num(m.output_tokens)} out</span>` : '';
  const retry = m.status === 'error' ? '<button class="btn sm" type="button" data-retry>Try again</button>' : '';
  const err = m.error ? `<p class="err">${esc(m.error)}</p>` : '';
  return `<div class="msg assistant${m.status === 'error' ? ' error' : ''}" data-id="${esc(m.id)}">${m.content ? md(m.content) : ''}${err}<div class="meta">${tag}<span>${esc(m.model || '')}</span>${used}${retry}</div></div>`;
}

const ready = () => state.providers.filter(p => p.ready);
function currentPick(){ const r = ready(); return r.find(p => p.id === state.pick) || r.find(p => p.id === state.settings.defaultProvider) || r[0] || null; }

function renderChats(){
  const el = $('#chats');
  el.innerHTML = state.convs.length ? state.convs.map(c => `<button class="chat-item" type="button" data-conv="${esc(c.id)}" ${state.conv && state.conv.id === c.id ? 'aria-current="true"' : ''}>${esc(c.title || 'New chat')}</button>`).join('')
    : `<p class="empty-list">${state.q ? 'No chat matches that search.' : 'Your chats will appear here.'}</p>`;
}
function renderThread(){
  const el = $('#thread'), c = state.conv, has = ready().length > 0;
  $('#chat-title').textContent = c && c.title ? c.title : 'New chat';
  for (const id of ['#chat-export', '#chat-rename', '#chat-delete']) $(id).hidden = !(c && c.messages.length);
  const sel = $('#model'), pick = currentPick();
  sel.innerHTML = ready().map(p => `<option value="${esc(p.id)}"${pick && pick.id === p.id ? ' selected' : ''}>${esc(p.name.replace(/ \(.*/, ''))} · ${esc(p.model)}</option>`).join('');
  sel.hidden = !has;
  if (!has){ el.innerHTML = `<div class="welcome"><h2>Connect an AI provider to start</h2><p class="muted">Propelo works with your own Anthropic, OpenAI, Google Gemini or OpenRouter account, or with Ollama running on this computer. It takes about a minute.</p><button class="btn solid" type="button" id="welcome-setup">Set up a provider</button></div>`; }
  else if (!c || !c.messages.length){ el.innerHTML = `<div class="welcome"><h2>What can I help with?</h2><p class="muted">This version chats with the model you chose. It can't see your screen or act on your computer yet.</p></div>`; }
  else { el.innerHTML = c.messages.map(msgHtml).join(''); el.scrollTop = el.scrollHeight; }
  $('#send').hidden = !!state.busy; $('#stop').hidden = !state.busy; $('#send').disabled = !has;
  $('#composer').disabled = !has;
}
function setStatus(t){ $('#status').textContent = t || ''; }
function notice(html, bad){ const n = $('#notice'); n.hidden = !html; n.className = 'notice' + (bad ? ' bad' : ''); n.innerHTML = html || ''; }

/* What was typed but not sent belongs to the chat it was typed in. */
function swapDraft(next){ const ta = $('#composer'); state.drafts[state.conv ? state.conv.id : ''] = ta.value; ta.value = state.drafts[next || ''] || ''; ta.dispatchEvent(new Event('input')); }

async function loadChats(){ const r = await sure('GET', '/v1/conversations' + (state.q ? '?q=' + encodeURIComponent(state.q) : '')); state.convs = (r.body.conversations || []); renderChats(); }
/* The draft, the title and the messages change together, once the chat is here: swapping the draft any earlier would let
   a quick Enter send it to the chat being left. If another chat is chosen meanwhile, this one is dropped. */
let opening = 0;
async function openConv(id){
  const mine = ++opening, r = await sure('GET', '/v1/conversations/' + id);
  if (mine !== opening) return;
  if (r.status !== 200){ state.conv = null; await loadChats(); renderThread(); return; }
  if (!QUICK && !(state.conv && state.conv.id === id)) swapDraft(id);
  state.conv = state.busy && state.busy.conv && state.busy.conv.id === id ? state.busy.conv : r.body;   // the one being written is live
  state.view = 'chat'; show(); renderChats(); renderThread();
}
async function loadCore(){
  const [p, s] = await Promise.all([sure('GET', '/v1/providers'), sure('GET', '/v1/settings')]);
  state.providers = p.body.providers || []; state.settings = s.body || {};
  document.documentElement.dataset.theme = state.settings.theme === 'system' ? '' : state.settings.theme;
  if (!document.documentElement.dataset.theme) delete document.documentElement.dataset.theme;
}

async function send(text, target){
  if (!text.trim()) return;
  const back = () => { if (!target){ $('#composer').value = text; $('#composer').dispatchEvent(new Event('input')); } else if ($('#quick-input')) $('#quick-input').value = text; };
  const down = 'Propelo\'s local service stopped answering, so this wasn\'t sent. Your message is still in the box. Try again; if it keeps happening, close and reopen the app.';
  if (state.busy){ back(); notice('Propelo is still writing in “' + esc((state.busy.conv && state.busy.conv.title) || 'another chat') + '”. Press Stop or wait for it to finish, then send this.', true); return; }
  const pick = currentPick(); if (!pick){ openSettings(); return; }
  if (!state.conv){
    let made; try { made = await sure('POST', '/v1/conversations'); } catch (e){ made = {status: 0}; }
    if (made.status !== 200){ back(); if (target) $('#quick-answer').textContent = down; else notice(esc(down), true); return; }
    state.conv = made.body; state.conv.messages = [];
  }
  const c = state.conv;
  const last = c.messages[c.messages.length - 1], prev = c.messages[c.messages.length - 2];
  if (last && last.status === 'error' && prev && prev.content === text) c.messages.splice(-2, 2);   // "Try again" replaces the failed attempt
  c.messages.push({role: 'user', content: text, status: 'done'});
  const reply = {id: '', role: 'assistant', content: '', status: 'streaming', model: pick.model, error: '', conv: c};
  c.messages.push(reply); if (!c.title) c.title = text.replace(/\s+/g, ' ').slice(0, 60);
  state.busy = reply; notice(''); setStatus('Thinking…'); paint();
  let raf = 0; const repaint = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; paint(); }); };
  function paint(){ if (target) target(c); else if (state.conv === c) renderThread(); }
  const ended = d => { reply.status = d.status; reply.error = d.error || ''; reply.input_tokens = d.inputTokens; reply.output_tokens = d.outputTokens; };
  let r;
  try {
    r = await stream('/v1/conversations/' + c.id + '/messages', {content: text, provider: pick.id, model: pick.model}, ev => {
      const d = ev.data || {};
      if (ev.event === 'start'){ reply.id = d.messageId; reply.model = d.model; if (reply.wantStop) stop(); }
      else if (ev.event === 'delta'){ reply.content += d.text; if (state.busy === reply && !reply.wantStop) setStatus('Writing…'); repaint(); }
      else if (ev.event === 'retry'){ setStatus('The provider didn\'t answer. Trying once more with the same model…'); }
      else if (ev.event === 'done') ended(d);
    });
  } catch (e){ r = {status: 0, body: {error: down}}; awake(12000); }
  if (r.status !== 200){
    c.messages.splice(-2, 2);
    const b = r.body || {};
    notice(esc(b.error || 'That didn\'t work.') + (b.code === 'no_provider' || b.code === 'no_model' || b.code === 'limit' ? ' <button class="btn sm" type="button" data-open-settings>Open Settings</button>' : ''), true);
    if (state.conv === c || target) back(); else state.drafts[c.id] = text;
  } else if (reply.status === 'streaming'){
    if (r.body && r.body.done) ended(r.body.done);   // this call finished before its last event arrived
    else { reply.status = 'error'; reply.error = 'The reply ended early.'; }
  }
  state.busy = null;
  setStatus(reply.status === 'stopped' ? 'Stopped.' : reply.status === 'error' ? 'That reply failed.' : '');
  paint(); loadChats();
}
async function stop(){ const m = state.busy; if (!m) return; m.wantStop = true; setStatus('Stopping…'); if (m.id){ await api('POST', '/v1/messages/' + m.id + '/cancel'); } }

/* Settings */
function providerHtml(p){
  const models = (p.models || []).length ? `<select data-model="${p.id}" id="m-${p.id}">${[...new Set([p.model, ...p.models].filter(Boolean))].map(m => `<option${m === p.model ? ' selected' : ''}>${esc(m)}</option>`).join('')}</select>`
    : `<input data-model="${p.id}" id="m-${p.id}" type="text" value="${esc(p.model)}" placeholder="Check the connection to list models…" autocomplete="off" spellcheck="false">`;
  return `<div class="prov" data-prov="${p.id}">
    <div class="prov-head"><b>${esc(p.name)}</b><span>${p.ready ? '<span class="ok">Ready</span>' : '<span class="muted">Not set up</span>'}${state.settings.defaultProvider === p.id ? ' · default' : ''}</span></div>
    ${p.needsKey ? `<div class="row"><div class="field"><label for="k-${p.id}">API key${p.keySaved ? ` (saved, ends ${esc(p.keyHint)})` : ` from ${esc(p.keyHelp)}`}</label>
      <input id="k-${p.id}" type="password" placeholder="${p.keySaved ? 'Paste a new key to replace it…' : 'Paste your key…'}" autocomplete="off" spellcheck="false"></div></div>` : `<p class="muted">${esc(p.keyHelp)}. No key needed; nothing leaves this computer.</p>`}
    <div class="row"><div class="field"><label for="m-${p.id}">Model</label>${models}</div>
      <div class="field"><label for="b-${p.id}">Address</label><input id="b-${p.id}" type="url" value="${esc(p.baseUrl)}" autocomplete="off" spellcheck="false"></div></div>
    <div class="row"><button class="btn sm solid" type="button" data-save="${p.id}">Save and check</button>
      ${p.ready && state.settings.defaultProvider !== p.id ? `<button class="btn sm" type="button" data-default="${p.id}">Use by default</button>` : ''}
      ${p.keySaved ? `<button class="btn sm danger" type="button" data-forget="${p.id}">Remove key</button>` : ''}
      <span class="muted" role="status" data-msg="${p.id}">${p.checkedAt ? 'Checked ' + esc(new Date(p.checkedAt).toLocaleString()) : 'Checking a key lists its models and uses no tokens.'}</span></div>
  </div>`;
}
async function renderSettings(){
  await loadCore();
  $('#providers').innerHTML = state.providers.map(providerHtml).join('');
  $('#keys-note').textContent = state.settings.keysPersist ? '' : ' (this computer has none Propelo can use, so keys last only until you close the app)';
  $('#theme').value = state.settings.theme || 'system';
  $('#limit').value = state.settings.monthlyTokenLimit || 0;
  const u = (await api('GET', '/v1/usage')).body;
  $('#usage').textContent = `This month: ${num(u.inputTokens)} tokens sent and ${num(u.outputTokens)} received across ${num(u.replies)} replies` + (u.byModel && u.byModel.length ? ' (' + u.byModel.map(b => `${b.model}: ${num(b.inputTokens + b.outputTokens)}`).join(', ') + ').' : '.') + ' Replies you stopped are estimated. Your provider\'s price list turns tokens into cost.';
  let info = {}; if (T) try { info = await T.core.invoke('app_info'); } catch (e){ info = {}; }
  $('#about').textContent = `Propelo Desktop ${state.settings.version || ''}.` + (T ? (info.shortcutOk ? ` Press ${info.shortcut} anywhere to ask a quick question.` : ` The shortcut ${info.shortcut || ''} is taken by another app, so the quick window opens from the tray icon instead.`) : ' Running in a browser for development.');
}
function show(){
  for (const v of ['team', 'jobs', 'apps', 'activity', 'chat', 'settings']) $('#view-' + v).hidden = state.view !== v;
  document.querySelectorAll('[data-view]').forEach(b => { if (b.dataset.view === state.view) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); });
  $('#chat-side').hidden = state.view !== 'chat'; $('#skip').hash = state.view === 'chat' ? '#composer' : state.view === 'settings' ? '#close-settings' : `#${state.view}-title`;
}
function openSettings(){ state.view = 'settings'; show(); renderSettings().then(() => $('#close-settings').focus()); }

function ask(title, text, opts){
  opts = opts || {}; const d = $('#dialog'), inp = $('#dialog-input');
  $('#dialog-title').textContent = title; $('#dialog-text').textContent = text || ''; inp.hidden = opts.value === undefined; inp.value = opts.value || '';
  $('#dialog-ok').textContent = opts.ok || 'OK'; $('#dialog-ok').className = 'btn sm ' + (opts.danger ? 'danger' : 'solid');
  $('#dialog-cancel').onclick = () => d.close('');
  return new Promise(res => { d.onclose = () => res(d.returnValue === 'ok' ? (inp.hidden ? true : inp.value.trim()) : null); d.returnValue = ''; d.showModal(); (inp.hidden ? $('#dialog-ok') : inp).focus(); });
}
async function download(name, text, type){
  if (T){ try { const where = await T.core.invoke('save_text', {name, text}); notice('Saved to ' + esc(where)); setStatus('Saved to ' + where); } catch (e){ notice('Couldn\'t save the file: ' + esc(e), true); } return; }
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], {type: type || 'text/plain'})); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const asMarkdown = c => `# ${c.title || 'Chat'}\n\n` + c.messages.filter(m => m.content).map(m => `**${m.role === 'user' ? 'You' : 'Propelo' + (m.model ? ' (' + m.model + ')' : '')}:**\n\n${m.content}`).join('\n\n---\n\n') + '\n';

function wireMain(){
  $('#new-chat').onclick = () => { opening++; if (state.conv) swapDraft(''); state.conv = null; state.view = 'chat'; show(); renderChats(); renderThread(); $('#composer').focus(); };
  $('#chats').onclick = e => { const b = e.target.closest('[data-conv]'); if (b) openConv(b.dataset.conv); };
  let st; $('#search').oninput = e => { clearTimeout(st); st = setTimeout(() => { state.q = e.target.value.trim(); loadChats(); }, 180); };
  $('#open-settings').onclick = openSettings; $('[data-settings]').onclick = openSettings;
  $('#close-settings').onclick = async () => { state.view = 'chat'; await loadCore(); show(); renderThread(); $('#composer').focus(); };
  $('#model').onchange = e => { state.pick = e.target.value; };
  const ta = $('#composer'); const grow = () => { ta.style.height = 'auto'; ta.style.height = Math.min(180, ta.scrollHeight) + 'px'; ta.style.overflowY = ta.scrollHeight > 180 ? 'auto' : 'hidden'; };
  grow();
  ta.oninput = grow;
  ta.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing){ e.preventDefault(); $('#composer-form').requestSubmit(); } };
  $('#composer-form').onsubmit = e => { e.preventDefault(); const t = ta.value; if (!t.trim()) return; ta.value = ''; grow(); send(t); };
  $('#stop').onclick = stop;
  $('#thread').onclick = async e => {
    if (e.target.closest('#welcome-setup')) return openSettings();
    const cp = e.target.closest('[data-copy]'); if (cp){ try { await navigator.clipboard.writeText(cp.nextElementSibling.textContent); cp.textContent = 'Copied'; setTimeout(() => { cp.textContent = 'Copy'; }, 1200); } catch (err){ cp.textContent = 'Select and copy'; } return; }
    if (e.target.closest('[data-retry]')){ const ms = state.conv.messages; const u = ms[ms.length - 2]; if (u && u.role === 'user') send(u.content); }
  };
  $('#notice').onclick = e => { if (e.target.closest('[data-open-settings]')) openSettings(); };
  $('#chat-rename').onclick = async () => { const t = await ask('Rename chat', '', {value: state.conv.title, ok: 'Rename'}); if (t){ await api('PATCH', '/v1/conversations/' + state.conv.id, {title: t}); await openConv(state.conv.id); loadChats(); } };
  $('#chat-delete').onclick = async () => { if (await ask('Delete this chat?', 'It is removed from this computer and can\'t be brought back.', {ok: 'Delete', danger: true})){ await api('DELETE', '/v1/conversations/' + state.conv.id); state.conv = null; await loadChats(); renderThread(); } };
  $('#chat-export').onclick = () => download((state.conv.title || 'chat').replace(/[^\w -]+/g, '').trim().slice(0, 50) + '.md', asMarkdown(state.conv), 'text/markdown');
  $('#providers').onclick = async e => {
    const save = e.target.closest('[data-save]'), def = e.target.closest('[data-default]'), forget = e.target.closest('[data-forget]');
    if (save){
      const id = save.dataset.save, msg = $(`[data-msg="${id}"]`), key = ($('#k-' + id) || {}).value || '';
      const body = {model: $('#m-' + id).value.trim()}; const p = state.providers.find(x => x.id === id);
      if ($('#b-' + id).value.trim().replace(/\/$/, '') !== p.baseUrl) body.baseUrl = $('#b-' + id).value.trim();
      if (key.trim()) body.apiKey = key.trim();
      save.disabled = true; msg.textContent = 'Checking…'; msg.className = 'muted';
      const r1 = await api('PUT', '/v1/providers/' + id, body);
      const r = r1.status === 200 ? await api('POST', '/v1/providers/' + id + '/check') : r1;
      if (r.status === 200){ await renderSettings(); const m2 = $(`[data-msg="${id}"]`); m2.textContent = r.body.model ? 'Connected. ' + (r.body.models || []).length + ' models available.' : 'Connected. Now choose a model and save.'; m2.className = 'ok'; }
      else { save.disabled = false; msg.textContent = (r.body && r.body.error) || 'That didn\'t work.'; msg.className = 'err'; }
    }
    if (def){ await api('PUT', '/v1/settings', {defaultProvider: def.dataset.default}); renderSettings(); }
    if (forget && await ask('Remove this key?', 'It is deleted from this computer\'s credential store.', {ok: 'Remove', danger: true})){ await api('DELETE', '/v1/providers/' + forget.dataset.forget + '/key'); renderSettings(); }
  };
  $('#limit-form').onsubmit = async e => { e.preventDefault(); await api('PUT', '/v1/settings', {monthlyTokenLimit: Number($('#limit').value || 0)}); renderSettings(); };
  $('#theme').onchange = async e => { await api('PUT', '/v1/settings', {theme: e.target.value}); await loadCore(); };
  $('#export-all').onclick = async () => download('propelo-data.json', JSON.stringify((await api('GET', '/v1/export')).body, null, 2), 'application/json');
  $('#delete-all').onclick = async () => { if (await ask('Delete everything?', 'Every job, application, chat, setting and saved API key is removed from this computer. This can\'t be undone.', {ok: 'Delete everything', danger: true})){ await api('DELETE', '/v1/data'); state.conv = null; await loadChats(); await Hunt.load(); renderSettings(); } };
  $('#check-update').onclick = async () => { const n = $('#update-note'); n.textContent = 'Checking…'; const u = (await api('GET', '/v1/update')).body; n.textContent = u.note || (u.available ? `Version ${u.latest} is available. Download it from ${u.url}` : 'You have the latest version.'); };
  document.addEventListener('keydown', e => {
    const mod = e.metaKey || e.ctrlKey;
    if (mod && e.key.toLowerCase() === 'n'){ e.preventDefault(); $('#new-chat').click(); }
    else if (mod && e.key.toLowerCase() === 'k'){ e.preventDefault(); state.view = 'chat'; show(); $('#search').focus(); }
    else if (mod && e.key === ','){ e.preventDefault(); openSettings(); }
    else if (e.key === 'Escape' && state.busy && !$('#dialog').open){ stop(); }
  });
}

function wireQuick(){
  const inp = $('#quick-input'), ans = $('#quick-answer');
  const paint = c => { const m = c.messages[c.messages.length - 1]; ans.innerHTML = m ? msgHtml(m) : ''; $('#quick-stop').hidden = !state.busy; ans.scrollTop = ans.scrollHeight; };
  $('#quick-form').onsubmit = async e => {
    e.preventDefault(); const t = inp.value; if (!t.trim() || state.busy) return;
    await loadCore();
    if (!ready().length){ ans.innerHTML = '<div class="msg assistant">Set up an AI provider first: press <b>Open app</b>, then Settings.</div>'; return; }
    inp.value = ''; await send(t, paint); paint(state.conv);
  };
  $('#quick-stop').onclick = stop;
  $('#quick-open').onclick = () => { if (T) T.core.invoke('open_main', {conversation: state.conv ? state.conv.id : null}); };
  ans.onclick = e => { if (e.target.closest('[data-retry]')){ const ms = state.conv.messages, u = ms[ms.length - 2]; if (u) send(u.content, paint); } };
  document.addEventListener('keydown', e => { if (e.key === 'Escape'){ if (state.busy) stop(); else if (T) T.core.invoke('hide_quick'); } });
  if (T) T.event.listen('quick-shown', () => { state.conv = null; ans.innerHTML = ''; inp.value = ''; inp.focus(); });
  inp.focus();
}

async function boot(){
  if (T) document.querySelectorAll('[data-drag]').forEach(el => el.setAttribute('data-tauri-drag-region', ''));
  // The runtime starts a moment after the window. The first start on a computer can take much longer (the system
  // checks a new program before letting it run), so wait while it is still starting and stop only if it has failed.
  const began = Date.now(), starting = $('#starting');
  for (let tries = 1; ; tries++){
    try { const h = await api('GET', '/v1/health'); if (h.status === 200) break; } catch (e){ /* not up yet */ }
    const waited = Date.now() - began;
    let state = 'starting';
    let why = '';
    if (T && tries % 7 === 0) try { const i = await T.core.invoke('app_info'); state = i.runtime; why = i.runtimeError || ''; } catch (e){ /* keep waiting */ }
    if (waited > 120000 || state === 'exited' || state === 'missing' || state === 'failed'){
      starting.hidden = false;
      if (why){ starting.textContent = why; return; }
      starting.textContent = "Propelo's local service didn't start. Close the app and open it again. If it keeps happening, see Troubleshooting in the help.";
      return;
    }
    if (waited > 1200) starting.hidden = false;
    if (waited > 8000) starting.textContent = 'Starting Propelo… the first start on a computer can take a little longer.';
    await new Promise(r => setTimeout(r, 150));
  }
  // Reading the saved keys can make the computer ask for its password. Until that is answered nothing can load, so say so.
  const locked = setTimeout(() => { starting.hidden = false; starting.textContent = 'Waiting for this computer\'s password store, where your API keys are kept. If it is asking for your password, enter it to continue.'; }, 2500);
  await loadCore();
  clearTimeout(locked); starting.hidden = true;
  if (QUICK){ document.body.classList.add('is-quick'); $('#quick').hidden = false; wireQuick(); }
  else {
    wireMain(); await loadChats(); renderThread(); await Hunt.start(); Team.wire(); show(); $('#app').hidden = false;
    if (T) T.event.listen('open-conversation', e => { if (e.payload) openConv(e.payload); else $('#new-chat').click(); });
        if (state.settings.damagedCopy) notice('Your saved chats couldn\'t be read, so Propelo started with an empty list. The old file was kept: ' + esc(state.settings.damagedCopy), true);
  }
  if (T){
    let report = null, readyMs = null;
    if (!QUICK) try {
      await new Promise(r => requestAnimationFrame(() => r()));   // the window has drawn by the next frame
      const info = await T.core.invoke('app_info'); readyMs = info.elapsedMs;
      if (info.smokeUpstream) report = await selfCheck(info.smokeUpstream);
    } catch (e){ report = {error: String(e)}; }
    T.core.invoke('ui_ready', {quick: QUICK, report, readyMs}).catch(() => {});
  }
}
/* The build check only (the shell passes an address when PROPELO_SMOKE_UPSTREAM is set): one real streamed chat
   through the shell against a stand-in provider, then everything it made is removed again. */
async function selfCheck(upstream){
  const out = {text: '', events: 0, hunt: (await api('GET', '/v1/hunt')).status};
  await api('PUT', '/v1/providers/ollama', {baseUrl: upstream});
  const chk = await api('POST', '/v1/providers/ollama/check'); out.check = chk.status;
  await api('PUT', '/v1/providers/ollama', {model: (chk.body.models || [])[0] || ''});
  const conv = (await api('POST', '/v1/conversations')).body;
  const r = await stream('/v1/conversations/' + conv.id + '/messages', {content: 'ping', provider: 'ollama'}, ev => { out.events++; if (ev.event === 'delta') out.text += ev.data.text; if (ev.event === 'done') out.status = ev.data.status; });
  out.http = r.status;
  await api('DELETE', '/v1/conversations/' + conv.id);
  await api('PUT', '/v1/providers/ollama', {baseUrl: '', model: ''});
  return out;
}
boot();

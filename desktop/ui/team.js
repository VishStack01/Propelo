/* The Team screen: ten bots, what each can do now, and what it will learn next. A task's form, its answer and its
   buttons are all described by the local service, so a new task needs no new screen. */
'use strict';
const Team = (() => {
  const t = {data: null, bot: null, task: null, busy: false};
  const STATE = {now: 'Works now', part: 'Partly works', next: 'Coming', later: 'Later', change: 'Done differently'};
  const face = b => `<span class="face ${esc(b.colour)}" aria-hidden="true">${esc(b.name.slice(0, 1).toUpperCase())}</span>`;
  const bot = () => t.data.bots.find(b => b.id === t.bot);

  async function open(){ t.bot = null; t.task = null; await load(); draw(); }
  async function load(){ const r = await sure('GET', '/v1/team'); if (r.status === 200) t.data = r.body; }
  function draw(){
    $('#bot-back').hidden = $('#bot-rename').hidden = !t.bot;
    $('#team-title').textContent = t.bot ? bot().name : 'Team';
    $('#team-body').innerHTML = t.bot ? page(bot()) : `<p class="for muted">Ten bots, one for each part of the job hunt. They share what you tell them. Nothing is sent or submitted without you.</p>
      <ul class="crew">${t.data.bots.map(b => `<li><button type="button" class="bot" data-bot="${esc(b.id)}">${face(b)}<span class="bot-text"><b>${esc(b.name)}</b><span class="part">${esc(b.part)}</span><span class="does">${esc(b.does)}</span></span></button></li>`).join('')}</ul>`;
  }
  function page(b){
    const groups = ['now', 'part', 'next', 'change', 'later'].map(s => [s, b.features.filter(f => f.state === s)]).filter(g => g[1].length);
    return `<div class="bot-head">${face(b)}<div><p><b>${esc(b.part)}</b></p><p class="muted">${esc(b.does)}</p></div></div>
      <div class="row">${b.tasks.map((k, i) => `<button class="btn${i ? '' : ' solid'}" type="button" data-task="${esc(k.id)}">${esc(k.label)}</button>`).join('')}</div>
      <div id="bot-form"></div><div id="bot-answer" aria-live="polite"></div>
      <section aria-labelledby="can"><h2 id="can">What ${esc(b.name)} can do</h2>${groups.map(([s, fs]) => `<div class="can"><h3><span class="tag ${s}">${STATE[s]}</span></h3><ul>${fs.map(f => `<li>${esc(f.name)}${f.note ? `<span class="muted">${esc(f.note)}</span>` : ''}</li>`).join('')}</ul></div>`).join('')}</section>`;
  }

  /* Forms */
  function field(f, saved){
    const id = 'g-' + f.id, v = saved[f.id];
    if (f.type === 'check') return `<label class="check" data-when="${esc(f.when || '')}" data-id="${esc(f.id)}"><input type="checkbox" id="${id}"${v ? ' checked' : ''}><span>${esc(f.label)}</span></label>`;
    let input;
    if (f.type === 'job') input = `<select id="${id}">${t.data.jobs.map(j => `<option value="${esc(j.id)}">${esc(j.label)}</option>`).join('')}</select>`;
    else if (f.type === 'select') input = `<select id="${id}"><option value="">Choose one</option>${f.options.map(o => `<option value="${esc(o.value)}"${o.value === v ? ' selected' : ''}>${esc(o.label)}</option>`).join('')}</select>`;
    else input = `<input id="${id}" type="${esc(f.type)}" value="${esc(v == null ? '' : v)}" autocomplete="off"${f.type === 'number' ? ' min="0" step="any" inputmode="decimal"' : ''}>`;
    return `<div class="field" data-when="${esc(f.when || '')}" data-id="${esc(f.id)}"><label for="${id}">${esc(f.label)}</label>${input}${f.hint ? `<p class="muted">${esc(f.hint)}</p>` : ''}</div>`;
  }
  const saved = () => ({...t.data.visa, ...(t.data.me ? {me: t.data.me.name, school: t.data.me.school} : {})});
  /* A field that belongs to another one (a visa's dates) shows only for the choice that needs it. */
  function fit(){
    for (const el of document.querySelectorAll('#bot-form [data-when]')){
      const parent = el.dataset.when; if (!parent) continue;
      const opt = (t.task.fields.find(f => f.id === parent).options || []).find(o => o.value === $('#g-' + parent).value);
      el.hidden = !(opt && (opt.shows || []).includes(el.dataset.id));
    }
  }
  function start(id){
    if (id.startsWith('go:')) return Hunt.view(id.slice(3));
    t.task = bot().tasks.find(k => k.id === id); $('#toast').hidden = true;
    document.querySelectorAll('[data-task]').forEach(b => { b.classList.remove('solid'); b.classList.toggle('on', b.dataset.task === id); }); $('#bot-answer').innerHTML = ''; $('#bot-form').innerHTML = '';
    if (!t.task.fields.length) return run(id, {});
    if (t.task.fields.some(f => f.type === 'job') && !t.data.jobs.length){
      $('#bot-answer').innerHTML = `<div class="notice inset"><p>Approve a job first, then ${esc(bot().name)} can work on it.</p><button class="btn sm" type="button" data-see-jobs>See jobs</button></div>`; return; }
    $('#bot-form').innerHTML = `<form class="look">${t.task.fields.map(f => field(f, saved())).join('')}<div class="row"><button class="btn solid" type="submit">Start</button></div></form>`;
    fit(); $('#bot-form select, #bot-form input').focus();
  }
  function given(){
    const out = {};
    for (const f of t.task.fields){ const el = $('#g-' + f.id); if (!el.closest('[hidden]')) out[f.id] = f.type === 'check' ? el.checked : f.type === 'number' ? (el.value === '' ? '' : Number(el.value)) : el.value; }
    return out;
  }
  async function run(task, body, into){
    if (t.busy) return;
    t.busy = true; const el = into || $('#bot-answer'), who = t.bot; el.innerHTML = `<p class="muted">${esc(bot().name)} is working…</p>`;
    let r; try { r = await api('POST', '/v1/team/do', {bot: who, task, given: body}); } catch (e){ r = {status: 0, body: {error: 'Propelo\'s local service didn\'t answer. Try again.'}}; }
    t.busy = false; if (t.bot !== who || !el.isConnected) return;
    el.innerHTML = r.status === 200 ? answer(r.body) : `<div class="notice bad inset" role="alert"><p>${esc((r.body && r.body.error) || 'That didn\'t work.')}</p></div>`;
    if (r.status === 200 && !into){ await load(); el.scrollIntoView({block: 'nearest'}); }
  }
  function answer(a){
    const MARK = {ok: '<span class="mk ok">Good</span>', fix: '<span class="mk fix">Fix</span>', gap: '<span class="mk fix">Gap</span>', due: '<span class="mk fix">Due</span>'};
    return `<div class="answer"><h2 class="${esc(a.tone || '')}">${esc(a.headline)}</h2>${a.note ? `<p>${esc(a.note)}</p>` : ''}
      ${a.rows && a.rows.length ? `<ul class="rows">${a.rows.map(r => `<li>${MARK[r.mark] || ''}<div>${r.title ? `<b>${esc(r.title)}</b>` : ''}${r.text ? `<p>${esc(r.text)}</p>` : ''}</div>${r.act ? `<button class="btn sm" type="button" data-act="${esc(JSON.stringify(r.act))}">${esc(r.act.label)}</button>` : ''}</li>`).join('')}</ul>` : ''}
      ${(a.questions || []).map(q => `<form class="ask" data-n="${q.n}"><label for="q-${q.n}">${esc(q.text)}</label><textarea id="q-${q.n}" rows="3"></textarea><div class="row"><button class="btn sm" type="submit">Check my answer</button></div><div class="said" aria-live="polite"></div></form>`).join('')}
      ${(a.copy || []).map(c => `<div class="draft"><div class="row"><b>${esc(c.title)}</b><button class="btn sm" type="button" data-copy-draft>Copy</button></div><pre>${esc(c.text)}</pre></div>`).join('')}
      ${a.links && a.links.length ? `<div class="row links">${a.links.map(l => `<button class="btn sm" type="button" data-link="${l.n}">${esc(l.label)}</button>`).join('')}</div>` : ''}
      ${a.foot ? `<p class="muted foot">${esc(a.foot)}</p>` : ''}</div>`;
  }
  function show(id){ $('#toast').hidden = true; t.bot = id; t.task = null; draw(); $('#team-body').scrollTop = 0; $('#team-title').focus({preventScroll: true}); }

  function wire(){
    $('#bot-back').onclick = async () => { const was = t.bot; await open(); const b = document.querySelector(`[data-bot="${was}"]`); if (b) b.focus(); };
    $('#bot-rename').onclick = async () => {
      const b = bot(), name = await ask(`Rename ${b.name}`, `Its original name is ${b.original}.`, {value: b.name, ok: 'Rename'});
      if (name === null) return;
      const r = await api('PUT', '/v1/team/name', {bot: b.id, name});
      if (r.status === 200){ t.data = r.body; draw(); } else Hunt.toast((r.body && r.body.error) || 'That didn\'t work.');
    };
    const el = $('#team-body');
    el.onchange = e => { if (e.target.closest('#bot-form')) fit(); };
    el.onsubmit = e => {
      e.preventDefault(); const q = e.target.closest('.ask');
      if (q) return run('answer', {n: Number(q.dataset.n), answer: q.querySelector('textarea').value}, q.querySelector('.said'));
      run(t.task.id, given());
    };
    el.onclick = async e => {
      const hit = s => e.target.closest(s); let x;
      if ((x = hit('[data-bot]'))) return show(x.dataset.bot);
      if ((x = hit('[data-task]'))) return start(x.dataset.task);
      if (hit('[data-see-jobs]')) return Hunt.view('jobs');
      if ((x = hit('[data-act]'))){ const a = JSON.parse(x.dataset.act); return run(a.task, a.given); }
      if ((x = hit('[data-link]'))){ const r = await api('POST', '/v1/team/open', {n: Number(x.dataset.link)}); Hunt.toast(r.status === 200 ? 'Opened in your browser.' : r.body.error); return; }
      if ((x = hit('[data-copy-draft]'))){ try { await navigator.clipboard.writeText(x.closest('.draft').querySelector('pre').textContent); x.textContent = 'Copied'; } catch (err){ x.textContent = 'Select and copy'; } }
    };
  }
  return {open, wire};
})();

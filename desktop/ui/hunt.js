/* The job hunt screens: Jobs, Applications and Activity. Loaded before app.js, which owns the helpers used here
   ($, esc, api, sure, state, show) and calls Hunt.start() once the local service answers. */
'use strict';
const Hunt = (() => {
  const h = {info: null, found: [], all: [], editing: false, timer: 0, undo: null, wasRunning: false};
  const GROUPS = [['approved', 'Ready to apply'], ['applied', 'Applied'], ['interview', 'Interview'], ['offer', 'Offer'], ['rejected', 'Turned down']];
  const running = () => !!(h.info && h.info.run && h.info.run.state === 'running');
  const day = iso => { const d = new Date(iso); return isNaN(d) ? '' : d.toLocaleDateString(undefined, {day: 'numeric', month: 'short'}); };
  const clock = iso => { const d = new Date(iso); return isNaN(d) ? '' : d.toLocaleString(undefined, {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'}); };
  const ago = iso => { const d = Math.floor((Date.now() - new Date(iso)) / 864e5); return isNaN(d) ? '' : d <= 0 ? 'posted today' : d === 1 ? 'posted yesterday' : `posted ${d} days ago`; };
  const say = t => { $('#hunt-status').textContent = t || ''; };
  const problem = r => (r && r.body && r.body.error) || 'Propelo\'s local service didn\'t answer. Try again.';

  async function load(){
    const [a, b] = await Promise.all([sure('GET', '/v1/hunt'), sure('GET', '/v1/hunt/jobs?stage=found')]);
    if (a.status === 200) h.info = a.body;
    if (b.status === 200) h.found = b.body.jobs;
    counts();
  }
  function counts(){
    const c = (h.info && h.info.counts) || {}, apps = GROUPS.reduce((n, g) => n + (c[g[0]] || 0), 0);
    $('#n-jobs').textContent = c.found ? c.found : ''; $('#n-apps').textContent = apps ? apps : '';
  }

  /* What are you looking for? */
  function form(){
    const p = (h.info && h.info.profile) || {roles: [], years: '', home: '', countries: [], remote: true, needsVisa: false}, r = h.info && h.info.resume;
    const first = ['GB', 'US', 'IE', 'NL'], list = (h.info && h.info.countries) || [], name = c => (list.find(x => x.code === c) || {}).name || c;
    const extra = p.countries.filter(c => !first.includes(c));
    return `<form id="look" class="look">
      <div><h2>What job are you looking for?</h2><p class="muted">Propelo checks employers' own career pages for you. No account and no AI key needed. Your answers and resume stay on this computer.</p></div>
      <div class="field"><label for="f-roles">Job titles, separated by commas</label><input id="f-roles" type="text" value="${esc(p.roles.join(', '))}" placeholder="Data analyst, data engineer" autocomplete="off" required></div>
      <div class="two"><div class="field"><label for="f-home">Where you live now</label><select id="f-home" required><option value="">Choose a country</option>${list.map(c => `<option value="${esc(c.code)}"${c.code === p.home ? ' selected' : ''}>${esc(c.name)}</option>`).join('')}</select></div>
        <div class="field"><label for="f-years">Years of experience</label><input id="f-years" type="number" min="0" max="50" step="0.5" inputmode="decimal" value="${p.years === null ? '' : esc(p.years)}" autocomplete="off"></div></div>
      <fieldset><legend>Where you want to work</legend><div class="checks">${first.concat(extra).map(c => `<label><input type="checkbox" name="country" value="${esc(c)}"${p.countries.includes(c) ? ' checked' : ''}>${esc(name(c))}</label>`).join('')}
        <label><input type="checkbox" id="f-remote"${p.remote ? ' checked' : ''}>Remote jobs I can do from home</label></div></fieldset>
      <label class="check"><input type="checkbox" id="f-visa"${p.needsVisa ? ' checked' : ''}><span>I need the employer to sponsor my visa<small>Propelo leaves out employers that say they can't, and UK employers missing from the government's sponsor register.</small></span></label>
      <div class="field"><label for="f-resume">Your resume, PDF or text (optional)</label><input id="f-resume" type="file" accept=".pdf,.txt,.md">
        <p class="muted">${r ? `Using ${esc(r.name)}, ${num(r.words)} words. <button class="link" type="button" data-forget-resume>Remove it</button>` : 'It is used to show which skills in a posting you already have. Only the text is kept.'}</p></div>
      <p id="look-err" class="err" role="alert"></p>
      <div class="row"><button class="btn solid" type="submit" id="look-go">Find my jobs</button>${h.info && h.info.profile ? '<button class="btn ghost" type="button" data-cancel-look>Cancel</button>' : ''}</div>
    </form>`;
  }
  const asBase64 = file => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1] || ''); r.onerror = () => no(new Error('That file couldn\'t be opened.')); r.readAsDataURL(file); });
  async function submit(){
    const err = $('#look-err'), go = $('#look-go'), file = $('#f-resume').files[0]; err.textContent = '';
    const body = {roles: $('#f-roles').value.split(','), years: $('#f-years').value, home: $('#f-home').value, countries: [...document.querySelectorAll('#look [name=country]:checked')].map(x => x.value),
      remote: $('#f-remote').checked, needsVisa: $('#f-visa').checked};
    go.disabled = true;
    try {
      if (file){
        if (file.size > 5e6) throw new Error('That resume is larger than 5 MB.');
        go.textContent = 'Reading your resume…';
        const r = await api('PUT', '/v1/hunt/resume', {name: file.name, data: await asBase64(file)}); if (r.status !== 200) throw new Error(problem(r));
      }
      const r = await api('PUT', '/v1/hunt/profile', body); if (r.status !== 200) throw new Error(problem(r));
      h.editing = false; await find();
    } catch (e){ err.textContent = e.message || problem(); go.disabled = false; go.textContent = 'Find my jobs'; }
  }

  /* Jobs */
  function visa(j){ const c = (j.checks || []).find(x => x.gate === 'Visa sponsorship'); return c ? `<p class="line"><b>Visa</b> ${esc(c.value)}</p>` : ''; }
  function facts(j){ return [j.company, j.location || 'Place not stated', j.postedAt ? ago(j.postedAt) : '', j.salary].filter(Boolean).map(x => `<span>${esc(x)}</span>`).join(''); }
  function why(j){
    return `<details><summary>Why it's here</summary><ul class="why">${(j.checks || []).filter(c => c.gate !== 'Company' && c.value !== 'None found').map(c => `<li><b>${esc(c.gate)}</b> ${esc(c.value)}${c.quote && c.quote !== c.value ? `<q>${esc(c.quote)}</q>` : ''}</li>`).join('')}</ul></details>`;
  }
  function risk(j){ const r = j.risk || {}; return r.level && r.level !== 'ok' ? `<p class="care${r.level === 'high' ? ' high' : ''}"><b>${r.level === 'high' ? 'This looks like a scam.' : 'Check this one.'}</b> ${esc(r.reasons.map(x => x.why).join(' '))} <q>${esc(r.reasons[0].quote)}</q></p>` : ''; }
  function skills(j){
    return (j.have.length ? `<p class="line"><b>In your resume</b> ${esc(j.have.join(', '))}</p>` : '') + (j.lack.length ? `<p class="line"><b>Not in your resume</b> ${esc(j.lack.join(', '))}</p>` : '');
  }
  function card(j){
    return `<li class="job" data-job="${esc(j.id)}"><div class="job-main"><h3>${esc(j.title)}</h3><p class="facts">${facts(j)}</p>${risk(j)}${visa(j)}${skills(j)}${why(j)}</div>
      <div class="job-act"><button class="btn sm solid" type="button" data-to="approved" aria-label="Approve ${esc(j.title)} at ${esc(j.company)}">Approve</button><button class="btn sm" type="button" data-to="skipped" aria-label="Skip ${esc(j.title)} at ${esc(j.company)}">Skip</button></div></li>`;
  }
  function renderJobs(){
    const el = $('#jobs-body'), run = (h.info && h.info.run) || null, set = !!(h.info && h.info.profile), look = !set || h.editing, going = running();
    $('#hunt-find').hidden = look || going; $('#hunt-stop').hidden = !going; $('#hunt-edit').hidden = look || going;
    if (look){ if (!$('#look')) el.innerHTML = form(); say(''); $('#hunt-status').hidden = true; return; }
    $('#hunt-status').hidden = false; say(run && run.state !== 'failed' ? run.text : '');
    const p = h.info.profile, where = p.countries.map(c => (h.info.countries.find(x => x.code === c) || {}).name || c).concat(p.remote ? ['remote'] : []).join(', ');
    const failed = run && run.state === 'failed' ? `<div class="notice bad inset"><p>${esc(run.text)}</p><button class="btn sm" type="button" data-again>Try again</button></div>` : '';
    const body = h.found.length ? `<ul class="jobs">${h.found.map(card).join('')}</ul>`
      : going ? `<div class="welcome"><h2>Looking for jobs</h2><p class="muted">The first search downloads today's jobs, about 60 MB. Press Stop at any time.</p></div>`
      : failed ? '' : `<div class="welcome"><h2>${run && run.state === 'stopped' ? 'You stopped the search' : 'You\'ve been through them all'}</h2><p class="muted">${run && run.state === 'stopped' ? 'Nothing was changed.' : 'New jobs appear through the day. Look again later, or widen your search.'}</p><div class="row"><button class="btn solid" type="button" data-again>Find new jobs</button><button class="btn" type="button" data-edit>Change search</button></div></div>`;
    el.innerHTML = `<p class="for muted">${esc(p.roles.join(', '))} in ${esc(where)}${p.needsVisa ? ', with visa sponsorship' : ''}${run && run.jobsAt ? `. Jobs as of ${esc(clock(run.jobsAt))}` : ''}</p>` + failed + body;
  }
  async function find(){
    const r = await api('POST', '/v1/hunt/find');
    if (r.status !== 200){ await load(); renderJobs(); say(problem(r)); return; }
    h.info.run = r.body.run; h.info.profile = h.info.profile || {}; await load(); renderJobs(); watch();
  }
  function watch(){
    clearTimeout(h.timer);
    h.timer = setTimeout(async () => {
      let r; try { r = await sure('GET', '/v1/hunt'); } catch (e){ say('Propelo\'s local service stopped answering. Close and reopen the app.'); return; }
      h.info = r.body;
      if (running()){ if (state.view === 'jobs') say(h.info.run.text); watch(); return; }
      await load(); if (state.view === 'jobs') renderJobs(); else if (state.view === 'activity') openActivity();
    }, 400);
  }
  async function stopFind(){ say('Stopping…'); await api('POST', '/v1/hunt/stop'); }

  /* Decisions. The next card takes the focus, so a list can be worked through from the keyboard. */
  async function move(id, to, quiet){
    const r = await api('POST', '/v1/hunt/move', {id, to});
    if (r.status !== 200){ toast(problem(r)); await load(); return null; }
    if (!quiet){ const j = r.body.job; toast(to === 'approved' ? `Approved ${j.title}. It's in Applications.` : to === 'skipped' ? `Skipped ${j.title}.` : 'Saved.', to === 'approved' || to === 'skipped' ? {id, from: 'found'} : null); }
    return r.body.job;
  }
  function toast(text, undo){
    const t = $('#toast'); clearTimeout(toast.t); h.undo = undo || null;
    t.innerHTML = `<span>${esc(text)}</span>${undo ? '<button class="btn sm" type="button" data-undo>Undo</button>' : ''}`; t.hidden = false;
    toast.t = setTimeout(() => { if (!t.contains(document.activeElement)) t.hidden = true; }, 7000);
  }
  async function decide(btn){
    const li = btn.closest('[data-job]'), at = [...document.querySelectorAll('#jobs-body [data-job]')].indexOf(li);
    li.querySelectorAll('button').forEach(b => { b.disabled = true; });
    const y = $('#jobs-body').scrollTop;
    if (!await move(li.dataset.job, btn.dataset.to)){ renderJobs(); return; }
    await load(); renderJobs(); $('#jobs-body').scrollTop = y;
    const next = document.querySelectorAll('#jobs-body [data-job]'), to = next[Math.min(at, next.length - 1)];
    (to ? to.querySelector('[data-to="approved"]') : $('#jobs-title')).focus({preventScroll: !!to});
  }

  /* Applications */
  function appRow(j){
    const asked = j.stage === 'approved' && j.openedAt;
    const act = {approved: `<button class="btn sm${asked ? '' : ' solid'}" type="button" data-open>${asked ? 'Open again' : 'Open application'}</button><button class="btn sm${asked ? ' solid' : ''}" type="button" data-to="applied">I applied</button><button class="btn sm ghost" type="button" data-to="found">Put back</button>`,
      applied: '<button class="btn sm" type="button" data-to="interview">Got an interview</button><button class="btn sm" type="button" data-to="rejected">Turned down</button><button class="btn sm ghost" type="button" data-to="approved">Undo</button>',
      interview: '<button class="btn sm" type="button" data-to="offer">Got an offer</button><button class="btn sm" type="button" data-to="rejected">Turned down</button><button class="btn sm ghost" type="button" data-to="applied">Undo</button>',
      offer: '<button class="btn sm ghost" type="button" data-to="interview">Undo</button>', rejected: '<button class="btn sm ghost" type="button" data-to="applied">Undo</button>'}[j.stage];
    const note = asked ? `<p class="line"><b>Did you send it?</b> You opened it on ${esc(clock(j.openedAt))}.</p>` : j.stage === 'applied' ? `<p class="line">You said you applied on ${esc(day(j.appliedAt))}. Propelo hasn't checked that it arrived.</p>` : '';
    return `<li class="job" data-job="${esc(j.id)}"><div class="job-main"><h3>${esc(j.title)}</h3><p class="facts">${facts(j)}</p>${j.stage === 'approved' ? risk(j) + visa(j) : ''}${note}</div><div class="job-act">${act}</div></li>`;
  }
  async function openApps(){
    const r = await sure('GET', '/v1/hunt/jobs'); h.all = r.body.jobs || []; await load();
    const skipped = h.all.filter(j => j.stage === 'skipped').reverse(), some = GROUPS.map(([s, t]) => [t, h.all.filter(j => j.stage === s)]).filter(g => g[1].length);
    $('#apps-body').innerHTML = (some.length ? '<p class="for muted">Propelo doesn\'t fill in forms yet. Open the application, send it yourself, then press I applied.</p>' + some.map(([t, js]) => `<section><h2>${t} <span class="muted">${js.length}</span></h2><ul class="jobs">${js.map(appRow).join('')}</ul></section>`).join('')
      : '<div class="welcome"><h2>Nothing here yet</h2><p class="muted">Approve a job and it moves here, ready for you to apply.</p><button class="btn solid" type="button" data-go="jobs">See jobs</button></div>')
      + (skipped.length ? `<details class="skipped"><summary>Skipped, ${skipped.length}</summary><ul class="jobs">${skipped.map(j => `<li class="job" data-job="${esc(j.id)}"><div class="job-main"><h3>${esc(j.title)}</h3><p class="facts">${facts(j)}</p></div><div class="job-act"><button class="btn sm" type="button" data-to="found">Put back</button></div></li>`).join('')}</ul></details>` : '');
  }
  async function appClick(e){
    const go = e.target.closest('[data-go]'); if (go) return view(go.dataset.go);
    const li = e.target.closest('[data-job]'); if (!li) return;
    const id = li.dataset.job, to = e.target.closest('[data-to]'), y = $('#apps-body').scrollTop;
    if (e.target.closest('[data-open]')){ const r = await api('POST', '/v1/hunt/open', {id}); toast(r.status === 200 ? 'Opened in your browser.' : problem(r)); }
    else if (to) await move(id, to.dataset.to, false);
    else return;
    const wasOpen = !!document.querySelector('.skipped[open]'); await openApps();
    if (wasOpen && $('.skipped')) $('.skipped').open = true;
    $('#apps-body').scrollTop = y;
    const b = [...document.querySelectorAll('#apps-body [data-job]')].find(x => x.dataset.job === id); (b ? b.querySelector('button') : $('#apps-title')).focus({preventScroll: true});
  }

  /* Activity */
  const TAG = {completed: 'Done', done: 'Done', stopped: 'Stopped', failed: 'Failed'};
  async function openActivity(){
    const r = await sure('GET', '/v1/team/activity'), rows = r.body.activity || [];
    $('#activity-body').innerHTML = rows.length ? `<ol class="log">${rows.map(a => `<li><time datetime="${esc(a.at)}">${esc(clock(a.at))}</time><span class="tag ${a.state === 'failed' ? 'failed' : a.state === 'stopped' ? 'stopped' : ''}">${TAG[a.state] || esc(a.state)}</span><p>${a.who ? `<b>${esc(a.who)}</b> ` : ''}${esc(a.text)}</p></li>`).join('')}</ol>`
      : '<div class="welcome"><h2>Nothing has happened yet</h2><p class="muted">Everything Propelo does for you is written here, newest first.</p></div>';
  }

  async function view(v){
    state.view = v; show(); $('#toast').hidden = true;
    if (v === 'jobs'){ await load(); renderJobs(); } else if (v === 'apps') await openApps(); else if (v === 'activity') await openActivity(); else if (v === 'team') await Team.open();
    const t = $({team: '#team-title', jobs: '#jobs-title', apps: '#apps-title', activity: '#activity-title', chat: '#chat-title'}[v]); if (t) t.focus({preventScroll: true});
  }
  function wire(){
    document.querySelectorAll('[data-view]').forEach(b => { b.onclick = () => view(b.dataset.view); });
    $('#hunt-find').onclick = find; $('#hunt-stop').onclick = stopFind;
    $('#hunt-edit').onclick = () => { h.editing = true; renderJobs(); $('#f-roles').focus(); };
    $('#jobs-body').onsubmit = e => { e.preventDefault(); submit(); };
    $('#jobs-body').onclick = async e => {
      const to = e.target.closest('[data-to]'); if (to) return decide(to);
      if (e.target.closest('[data-again]')) return find();
      if (e.target.closest('[data-edit]')) return $('#hunt-edit').onclick();
      if (e.target.closest('[data-cancel-look]')){ h.editing = false; renderJobs(); $('#hunt-edit').focus(); }
      if (e.target.closest('[data-forget-resume]')){ await api('DELETE', '/v1/hunt/resume'); h.info.resume = null; e.target.closest('p').textContent = 'Removed.'; }
    };
    $('#apps-body').onclick = appClick;
    $('#toast').onclick = async e => { if (!e.target.closest('[data-undo]') || !h.undo) return; const u = h.undo; $('#toast').hidden = true; await move(u.id, u.from, true); await view(state.view); };
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && running() && !$('#dialog').open) stopFind(); });
  }
  async function start(){ wire(); await load(); renderJobs(); if (running()) watch(); }
  return {start, view, load, toast};
})();

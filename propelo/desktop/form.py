"""The small scripts that read a form in the Chrome window and type into it. They run in their own world, so a page can't
change them. None of them presses Enter, a link or a button that sends: the only things clicked are the choices of a
question (an option in a list, a radio button, or a Yes and No made of buttons that say they are choices).
"""

# Shared by all: every element with this id, looking inside open shadow roots too.
LIB = r"""
  const deep = (sel, root = document) => { const out = [...root.querySelectorAll(sel)]; for (const e of root.querySelectorAll('*')) if (e.shadowRoot) out.push(...deep(sel, e.shadowRoot)); return out; };
  const T = e => (e ? (e.innerText || e.textContent || '') : '').replace(/\s+/g, ' ').trim();
  const seen = e => { if (!e) return false; const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && r.right + scrollX > 0 && r.bottom + scrollY > 0 && e.checkVisibility({opacityProperty: true, visibilityProperty: true}); };
  const rest = ms => new Promise(r => setTimeout(r, ms));
  const at = k => deep('[data-propelo-k="' + k + '"]');
  const press = e => { for (const t of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) e.dispatchEvent(new MouseEvent(t, {bubbles: true, cancelable: true, composed: true, view: window})); };
  const key = (e, k) => e.dispatchEvent(new KeyboardEvent('keydown', {key: k, code: k, bubbles: true, cancelable: true, composed: true}));
  const put = (e, v) => { const p = e.tagName === 'TEXTAREA' ? HTMLTextAreaElement : e.tagName === 'SELECT' ? HTMLSelectElement : HTMLInputElement; e.focus({preventScroll: true}); Object.getOwnPropertyDescriptor(p.prototype, 'value').set.call(e, v); for (const t of ['input', 'change']) e.dispatchEvent(new Event(t, {bubbles: true, composed: true})); };
  // The choices of this list only. Without a link from the box to its list, they are the ones that appeared when it was opened:
  // a page can have another long list open or hidden, such as the country codes beside a phone number.
  let before = new Set();
  const list = e => { const id = e.getAttribute('aria-controls') || e.getAttribute('aria-owns'), box = id && e.getRootNode().getElementById?.(id); return (box ? [...box.querySelectorAll('[role=option]')] : deep('[role=option]').filter(o => !before.has(o))).filter(o => seen(o) && o.getAttribute('aria-disabled') !== 'true'); };
  const openList = async e => { before = new Set(deep('[role=option]').filter(seen)); e.scrollIntoView({block: 'center'}); e.focus({preventScroll: true}); if (!list(e).length) press(e.closest('[class*="control"]') || e); for (let i = 0; i < 12 && !list(e).length; i++) { await rest(80); if (i === 3 && !list(e).length) key(e, 'ArrowDown'); } return list(e); };
  const shut = async e => { key(e, 'Escape'); e.blur(); await rest(60); };
  const choices = g => [...g.querySelectorAll('button[aria-pressed], [role=radio]')].filter(b => b.type !== 'submit');
  const isOn = b => (b.getAttribute('aria-pressed') || b.getAttribute('aria-checked')) === 'true';
  const chosen = e => { if (e.tagName !== 'INPUT') return T(e); const box = e.closest('[class*="container"], [class*="select"], .field') || e.parentElement; return T(box && box.querySelector('[class*="singleValue"], [class*="single-value"]')) || e.value; };
"""

READ = "async () => {" + LIB + r"""
  const labelOf = e => {
    const root = e.getRootNode(), by = e.getAttribute('aria-labelledby');
    if (e.id) { const l = root.querySelector('label[for="' + CSS.escape(e.id) + '"]'); if (T(l)) return T(l); }
    if (by) { const t = by.split(/\s+/).map(i => T(root.getElementById ? root.getElementById(i) : null)).join(' ').trim(); if (t) return t; }
    if (e.getAttribute('aria-label')) return e.getAttribute('aria-label').trim();
    const w = e.closest('label'); if (T(w)) return T(w);
    const box = e.closest('.field, .application-question, .form-group, [class*="field"], [class*="question"]');
    const l = box && box.querySelector('label, legend, .label, .application-label, [class*="label"]'); if (T(l)) return T(l);
    return (e.getAttribute('placeholder') || '').trim();
  };
  const group = els => { const e = els[0], fs = e.closest('fieldset, [role=radiogroup], [role=group]'); let t = '';
    if (fs) { const by = fs.getAttribute('aria-labelledby'); t = T(fs.querySelector('legend')) || (by && T(document.getElementById(by))) || fs.getAttribute('aria-label') || ''; }
    if (!t) { let box = e.parentElement; while (box && !els.every(x => box.contains(x))) box = box.parentElement; for (let i = 0; box && i < 3 && !t; i++, box = box.parentElement) { t = T(box); for (const x of els) t = t.replace(labelOf(x), ''); t = t.trim(); } }
    return t.slice(0, 400); };
  // Some forms draw the star with the page's styling, so it isn't in the words.
  const starred = l => !!l && (/required/i.test(l.className) || /[*✱]/.test(getComputedStyle(l, '::after').content + getComputedStyle(l, '::before').content));
  const titled = e => { const root = e.getRootNode(), by = (e.getAttribute('aria-labelledby') || '').split(' ')[0]; return e.id && root.querySelector('label[for="' + CSS.escape(e.id) + '"]') || by && root.getElementById?.(by) || e.closest('.field, .application-question, .form-group, [class*="field"], [class*="question"]')?.querySelector('label, legend, [class*="label"]'); };
  // The nearest title around something, without straying into the next question.
  const over = (e, not) => { for (let p = e.parentElement, i = 0; p && i < 7; p = p.parentElement, i++) { if ([...p.querySelectorAll('input:not([type=hidden]), select, textarea')].some(x => !e.contains(x) && x !== e && seen(x))) return ['', null]; const by = p.getAttribute('aria-labelledby'), l = by && p.getRootNode().getElementById?.(by) || [...p.querySelectorAll('label, legend, [class*="label"], [class*="heading"]')].find(x => T(x) && !not.test(T(x))); if (l && T(l) && !not.test(T(l))) return [T(l), l]; } return ['', null]; };
  const star = /[*✱]\s*$|\(required\)\s*$/i, out = [], done = new Set(); let n = 0;
  deep('[data-propelo-k]').forEach(e => e.removeAttribute('data-propelo-k'));
  for (const e of deep('input, select, textarea, button[aria-haspopup=listbox], [role=combobox], [role=group], [role=radiogroup], fieldset')) {
    if (/^(group|radiogroup)$/.test(e.getAttribute('role')) || e.tagName === 'FIELDSET') {
      const all = choices(e); if (done.has(e) || all.length < 2 || all.length > 12 || !all.every(seen) || [...e.querySelectorAll('[role=group], [role=radiogroup]')].some(g => choices(g).length)) continue;
      const k = 'p' + n++; all.forEach((b, i) => b.setAttribute('data-propelo-k', k + '-' + i)); e.querySelectorAll('input').forEach(x => done.add(x));
      const by = e.getAttribute('aria-labelledby'), l = by && e.getRootNode().getElementById?.(by) || e.querySelector('legend'), [t, el] = l && T(l) ? [T(l), l] : e.getAttribute('aria-label') ? [e.getAttribute('aria-label'), null] : over(e, /^$/);
      out.push({k, label: t.slice(0, 400), type: 'buttons', required: star.test(t) || starred(el) || e.getAttribute('aria-required') === 'true', options: all.map(b => T(b) || b.getAttribute('aria-label') || '')});
      continue;
    }
    if (done.has(e) || e.disabled || e.readOnly && e.getAttribute('role') !== 'combobox') continue;
    let type = e.tagName === 'SELECT' ? 'select' : e.tagName === 'TEXTAREA' ? 'textarea' : e.tagName === 'INPUT' ? (e.type || 'text').toLowerCase() : 'combobox';
    if (e.getAttribute('role') === 'combobox' || e.getAttribute('aria-autocomplete') === 'list') type = 'combobox';
    if (/^(hidden|submit|button|image|reset|search|range|color)$/.test(type)) continue;
    const near = e.closest('label') || (e.id && e.getRootNode().querySelector('label[for="' + CSS.escape(e.id) + '"]')) || e.parentElement;
    // A file box is nearly always hidden behind a button of the form's own.
    const about = type === 'file' && near && (seen(near) ? near : near.parentElement);
    if (!(seen(e) || /^(radio|checkbox)$/.test(type) && seen(near) || about && seen(about)) || e.closest('[aria-hidden=true]')) continue;
    const k = 'p' + n++;
    if (type === 'radio' || type === 'checkbox') {
      const box = e.closest('fieldset, [role=group], [role=radiogroup]');
      const all = deep('input[type=' + type + ']').filter(x => type === 'radio' ? x.name === e.name && x.form === e.form : x === e || box && box.contains(x) || e.name && x.name === e.name);
      if (type === 'radio' || all.length > 1) {
        all.forEach((x, i) => { done.add(x); x.setAttribute('data-propelo-k', k + '-' + i); });
        const label = group(all);
        out.push({k, label, type: type === 'radio' ? 'radio' : 'many', required: all.some(x => x.required) || star.test(label) || starred(box?.querySelector('legend, label')) || box?.getAttribute('aria-required') === 'true', options: all.map(labelOf)});
        continue;
      }
    }
    done.add(e); e.setAttribute('data-propelo-k', k);
    let label = labelOf(e).slice(0, 400) || (type === 'password' ? 'Password' : '');
    let title = titled(e);
    if (about && !/resume|\bcv\b|curriculum|cover|transcript|portfolio/i.test(label)) { const [t, l] = over(e, /^(attach|upload|choose|browse|enter manually|drop|or )/i); if (t) { label = t.slice(0, 200); title = l; } }
    const f = {k, label, type, required: e.required || e.getAttribute('aria-required') === 'true' || star.test(label) || starred(title), options: [], accept: e.accept || '', max: e.maxLength > 0 ? e.maxLength : 0};
    if (type === 'select') f.options = [...e.options].filter(o => !o.disabled && o.value !== '').map(o => T(o) || o.text.trim());
    if (type === 'combobox') { const had = scrollY; f.options = (await openList(e)).map(T).filter(Boolean); if (f.options.length > 400) f.options = []; await shut(e); scrollTo(0, had); }
    out.push(f);
  }
  const words = document.body ? document.body.innerText : '';
  const vis = s => deep(s).some(seen);
  // A required box nobody can name is still shown, so it isn't a surprise when the form refuses to send.
  out.forEach(f => { if (!f.label && f.required) f.label = 'A required question without a title'; });
  return {fields: out.filter(f => f.label), text: words.slice(0, 200000), url: location.href, title: document.title,
    captcha: vis('.g-recaptcha:not([data-size=invisible]), .h-captcha, .cf-turnstile, iframe[src*="hcaptcha"], iframe[src*="recaptcha/api2/anchor"], iframe[src*="challenges.cloudflare"]') || /verify (that )?you are human|checking your browser/i.test(words.slice(0, 3000)),
    password: vis('input[type=password]')};
}"""

TYPE = "async ({k, type, value}) => {" + LIB + r"""
  const same = (a, b) => a.replace(/\s+/g, ' ').trim() === String(b).replace(/\s+/g, ' ').trim();
  if (type === 'radio') { const all = deep('[data-propelo-k^="' + k + '-"]'), e = all[value]; if (!e) return false; if (!e.checked) e.click(); return e.checked; }
  if (type === 'buttons') { const b = deep('[data-propelo-k^="' + k + '-"]')[value]; if (!b || b.type === 'submit') return false; if (!isOn(b)) press(b); await rest(80); return isOn(b); }
  const e = at(k)[0]; if (!e) return false;
  e.scrollIntoView({block: 'center'});
  if (type === 'select') { const o = [...e.options].find(o => same(T(o) || o.text, value)); if (!o) return false; put(e, o.value); return e.value === o.value; }
  if (type === 'combobox') { const o = (await openList(e)).find(o => same(T(o), value)); if (!o) { await shut(e); return false; } press(o); await rest(150); const got = chosen(e); if (list(e).length) await shut(e); return got.includes(String(value).trim()) || same(got, value); }
  put(e, String(value)); await rest(20); return e.value === String(value) || type === 'tel' && e.value.replace(/\D/g, '').endsWith(String(value).replace(/\D/g, '').slice(-7));
}"""

FILE = "(k) => {" + LIB + " return at(k)[0]; }"

# What the form holds now. `here` is how many of the fields we read are still on the page.
LOOK = "(rows) => {" + LIB + r"""
  const now = {}; let here = 0; const bad = [];
  for (const {k, type} of rows) {
    if (type === 'secret') { const e = at(k)[0] || at(k + '-0')[0]; if (e) { here++; if (e.getAttribute('aria-invalid') === 'true') bad.push(k); } continue; }
    if (type === 'radio' || type === 'many') { const all = deep('[data-propelo-k^="' + k + '-"]'); if (!all.length) continue; here++; now[k] = all.map((x, i) => x.checked ? i : -1).filter(i => i >= 0); if (all.some(x => x.getAttribute('aria-invalid') === 'true')) bad.push(k); continue; }
    if (type === 'buttons') { const all = deep('[data-propelo-k^="' + k + '-"]'); if (!all.length) continue; here++; now[k] = all.map((b, i) => isOn(b) ? i : -1).filter(i => i >= 0); continue; }
    const e = at(k)[0]; if (!e) continue; here++;
    now[k] = type === 'file' ? [...(e.files || [])].map(f => f.name).join(', ') : type === 'checkbox' ? e.checked : type === 'select' ? (e.value ? T(e.selectedOptions[0]) : '') : type === 'combobox' ? chosen(e) : e.value;
    if (e.getAttribute('aria-invalid') === 'true') bad.push(k);
  }
  return {now, here, bad, text: document.body ? document.body.innerText.slice(0, 200000) : '', url: location.href};
}"""

# A coloured edge on what was filled in and what is left, so the person sees both at a glance.
MARK = "({done, left}) => {" + LIB + r"""
  const css = new CSSStyleSheet(); css.replaceSync('[data-propelo-m=done]{outline:2px solid #ff85ba!important;outline-offset:2px}[data-propelo-m=left]{outline:3px dashed #3859f9!important;outline-offset:3px}');
  if (!document.__propelo) { document.adoptedStyleSheets = [...document.adoptedStyleSheets, css]; document.__propelo = true; }
  const set = (k, m) => deep('[data-propelo-k="' + k + '"], [data-propelo-k^="' + k + '-"]').forEach(e => (seen(e) && !/^(radio|checkbox)$/.test(e.type) ? e : e.closest('label') || e.parentElement).setAttribute('data-propelo-m', m));
  done.forEach(k => set(k, 'done')); left.forEach(k => set(k, 'left'));
  const first = left.length && (at(left[0])[0] || at(left[0] + '-0')[0]); if (first) first.scrollIntoView({block: 'center'}); else { const b = deep('button[type=submit], input[type=submit]').find(seen); if (b) b.scrollIntoView({block: 'center'}); }
}"""

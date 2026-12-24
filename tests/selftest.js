/* Tiny Model Classroom: browser self-test (2026-12-24).
   Runs inside the real page when you open  http://127.0.0.1:8770/?selftest
   It clicks through the pages the way a student would, checks how they look and read,
   and compares every number on screen with what the server recorded.
   It never starts training and never saves anything except its own report
   (tests/results/browser-latest.txt). Refresh the page afterwards to use the classroom normally. */
(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const errs = []; addEventListener('error', e => errs.push(String(e.message)));
  addEventListener('unhandledrejection', e => errs.push('unhandled: ' + String(e.reason?.message || e.reason)));   // async errors too (Iso #18)
  const RUN_ID = new URLSearchParams(location.search).get('selftest') || 'by hand';   // run_all gives each run its own ID, so an old report is never mistaken for this one
  let finished = false;
  const rows = []; let section = '';
  const box = document.createElement('div');
  box.id = 'selftest-panel'; box.setAttribute('role', 'status');
  box.style.cssText = 'position:fixed;right:1rem;bottom:1rem;width:30rem;max-height:70vh;overflow:auto;z-index:999;background:var(--raise);color:var(--ink);border:1px solid var(--line);border-radius:var(--r-m);padding:var(--s-4);font-size:var(--t-small);line-height:var(--lh);box-shadow:0 0.5rem 2rem rgba(0,0,0,.5)';
  document.body.append(box);
  /* Rows are written as plain text, never as HTML, so a run's name can't put markup into the panel (Iso #18). */
  const icon = r => r.ok === true ? '✅' : r.ok === false ? '❌' : '⏭️';
  const lineOf = r => { const d = document.createElement('div'); d.textContent = `${icon(r)} ${r.name}${r.detail ? ` (${r.detail})` : ''}`; return d; };
  const bold = t => { const b = document.createElement('b'); b.textContent = t; return b; };
  const show = () => { const p = rows.filter(r => r.ok === true).length, f = rows.filter(r => r.ok === false).length, s = rows.filter(r => r.ok === null).length;
    box.replaceChildren(bold('Self-test'), ` ${p} pass · ${f} fail · ${s} skipped`, ...rows.slice(-14).map(lineOf)); };
  const check = (name, ok, detail = '') => { rows.push({ section, name, ok: ok === null ? null : !!ok, detail: String(detail) }); show(); };
  const head = s => { section = s; };
  const visibleText = () => document.getElementById('main').innerText;

  try {
    S = await api('state');
    head('Structure');
    check('every sidebar step has a page', STEPS.length === PAGES.length && PAGES.every(f => typeof f === 'function'), `${STEPS.length} steps, ${PAGES.length} pages`);

    /* 1. Every page before training, for each active lesson */
    head('Pages before training');
    const active = S.profiles.filter(p => p.kind === 'good' && !LESSONS_OFF.includes(p.id));
    check('there are lessons to test', active.length > 0, active.map(l => l.name).join(', '));
    for (const lesson of active) {
      door = true; choose(lesson);
      for (let i = 0; i < WATCH; i++) {
        go(i); await wait(600);
        const d = document.documentElement, m = document.getElementById('main');
        const h1 = m.querySelector('h1')?.textContent.trim();
        const leaks = [...m.querySelectorAll('*')].filter(e => !e.children.length && /\$\{|undefined|NaN|\[object /.test(e.textContent)).length;
        const blanks = [...m.querySelectorAll('input:not([hidden]):not([type=hidden]),textarea')].filter(x => !x.value && !x.placeholder && !x.disabled).length;
        const problems = [!h1 && 'no title', d.scrollWidth > d.clientWidth + 1 && 'scrolls sideways', leaks && `${leaks} bits of raw code`, blanks && `${blanks} empty fields`].filter(Boolean);
        check(`${lesson.name}: ${STEPS[i]}`, !problems.length, problems.join(', ') || h1);
      }
    }

    /* 2. The numbered tour picture on What you'll see */
    head("Tour picture");
    door = true; choose(active[0]); go(STEPS.indexOf("What you'll see")); await wait(700);
    const pins = [...document.querySelectorAll('.mini .pin')].map(p => ({ n: p.textContent, r: p.getBoundingClientRect() }));
    const hit = (a, b) => a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1;
    check('10 numbered pins', pins.length === 10, pins.length + ' found');
    const pp = []; pins.forEach((a, i) => pins.slice(i + 1).forEach(b => hit(a.r, b.r) && pp.push(a.n + '&' + b.n)));
    check('no pin overlaps another pin', !pp.length, pp.join(', '));
    const texts = []; const tw = document.createTreeWalker(document.querySelector('.mini'), NodeFilter.SHOW_TEXT); let t;
    while ((t = tw.nextNode())) { if (!t.textContent.trim() || t.parentElement.closest('.pin')) continue; const rg = document.createRange(); rg.selectNodeContents(t); for (const r of rg.getClientRects()) texts.push(r); }
    check('no pin covers any text', !pins.some(p => texts.some(x => hit(p.r, x))));
    const mini = document.querySelector('.mini').getBoundingClientRect();
    check('every pin sits inside the picture', !pins.some(p => p.r.left < mini.left || p.r.right > mini.right));

    /* 3. Accessibility, on every page that exists before and after training */
    head('Accessibility');
    const a11y = label => {
      const m = document.getElementById('main'), bad = [];
      m.querySelectorAll('.tip').forEach(b => { if (b.tagName !== 'BUTTON' || !b.getAttribute('aria-label') || !document.getElementById(b.getAttribute('aria-describedby'))) bad.push('tooltip without a name or note'); });
      m.querySelectorAll('svg').forEach(s => { if (s.getAttribute('aria-hidden') !== 'true' && !(s.getAttribute('role') === 'img' && s.getAttribute('aria-label')?.length > 10)) bad.push('graphic without alt text'); });
      m.querySelectorAll('img').forEach(i => { if (!i.hasAttribute('alt')) bad.push('image without alt'); });
      m.querySelectorAll('[role=progressbar]').forEach(b => { if (!b.getAttribute('aria-valuetext') || !b.getAttribute('aria-label')) bad.push('progress bar without words'); });
      m.querySelectorAll('button').forEach(b => { if (!b.textContent.trim() && !b.getAttribute('aria-label')) bad.push('button with no name'); });
      m.querySelectorAll('input:not([type=hidden]),textarea,select').forEach(f => { if (!(f.id && m.querySelector(`label[for="${f.id}"]`)) && !f.closest('label') && !f.getAttribute('aria-label') && !f.getAttribute('aria-labelledby')) bad.push(`${f.tagName.toLowerCase()} without a label`); });
      check(label, !bad.length, [...new Set(bad)].join(', '));
    };
    for (let i = 0; i < WATCH; i++) { go(i); await wait(500); a11y(STEPS[i]); }
    go(STEPS.indexOf("What you'll see")); await wait(500);          // a page that's sure to have slide-outs
    const dots = getComputedStyle(document.querySelector('.why summary') || document.body, '::before').content;
    check('slide-out "···" badge is silent for screen readers', /\/\s*""/.test(dots), dots);

    /* 4. What's on screen matches what the server recorded, for each finished test run */
    head('Screen matches server');
    S = await api('state');
    const latest = {};
    for (const r of S.runs.filter(r => r.lesson.name.startsWith('TEST: ') && r.summary)) if (!latest[r.lesson.name] || r.lesson.started > latest[r.lesson.name].lesson.started) latest[r.lesson.name] = r;
    if (!Object.keys(latest).length) check('finished test runs to compare', null, 'none yet: run the lesson test first');
    /* Every enabled lesson must have been trained. From Run Tests, it must be in this session, not left over (Iso #18). */
    const SINCE = Number(new URLSearchParams(location.search).get('since')) || 0;
    for (const l of active) { const r = latest['TEST: ' + l.name];
      check(`${l.name} has a finished test run${SINCE ? ' from this test session' : ''}`, r ? r.lesson.started >= SINCE : (SINCE ? false : null),
        r ? 'started ' + new Date(r.lesson.started * 1000).toLocaleString() : 'none'); }
    for (const k of Object.keys(latest)) {
      const name = latest[k].run; await openRun(name); await wait(2500);
      const B = await api('run', { run: name }), ev = B.records.filter(x => x.type === 'eval' && typeof x.val_loss === 'number'), sm = B.records.filter(x => x.type === 'sample');
      const z = ev.at(-1), stp = B.records.filter(x => x.type === 'step').at(-1), now = B.summary ? (B.lesson.set.steps ?? S.recipe.steps) : Math.max(stp?.step || 0, z?.step || 0),   /* a finished run did every step: worked out on its own, not copied from the page (Iso #18) */ max = B.lesson.set.steps ?? S.recipe.steps, s3 = sm.at(-3) || sm.at(-1);
      const L = k.replace('TEST: ', '') + ': ';
      check(L + 'title says it finished', $('#wt').textContent === B.lesson.name + ' has finished', $('#wt').textContent);
      const shown = [...document.querySelectorAll('#lvA .stat b')].map(b => b.textContent.trim()), want = [num(now), fx(z.val_loss), num(Math.max(1, Math.round(Math.exp(z.val_loss))))];
      check(L + 'Steps / Loss / Uncertainty boxes', JSON.stringify(shown) === JSON.stringify(want), `shown ${shown.join(' / ')}, server ${want.join(' / ')}`);
      check(L + '"of N steps"', document.querySelector('#lvA .stat span').textContent === `of ${num(max)} steps`);
      check(L + 'step in the writing heading', document.getElementById('sayh')?.textContent.includes(num(s3.step)), 'step ' + num(s3.step));
      const panel = document.querySelector('#lvC .story')?.textContent || '', gen = s3.text.slice(s3.prompt.length).replace(/^[ \t]+/, '');
      check(L + 'prompt and writing shown word for word', panel.includes(s3.prompt) && panel.includes(gen.slice(0, 80)));
      check(L + 'chart: one dot per exam, per line', document.querySelectorAll('#lvB svg circle').length === ev.length * 2, `${document.querySelectorAll('#lvB svg circle').length} dots, ${ev.length} exams`);
      check(L + "chart alt text gives today's loss", document.querySelector('#lvB svg').getAttribute('aria-label').includes(fx(z.val_loss)));
      check(L + 'progress bar says it in words', document.querySelector('#lvA .bar').getAttribute('aria-valuetext').startsWith(`${num(now)} of ${num(max)}`));
      go(STEPS.indexOf('Watch it grow up')); await wait(1200);
      const sl = document.getElementById('sl'), ages = new Set(sm.map(x => x.step)).size;
      check(L + 'grow-up slider has one stop per sample age', Number(sl?.max) + 1 === ages, `${Number(sl?.max) + 1} vs ${ages}`);
      go(STEPS.indexOf('What happened?')); await wait(1500);
      const fl = Number(B.summary.final_dev_loss).toFixed(2);
      check(L + 'What happened? shows the final loss', visibleText().includes(fl), fl);
      const realPrint = window.print; let asked = 0; window.print = () => { asked++ };          // never opens the real print window
      document.getElementById('pdf')?.click(); window.print = realPrint;
      const pr = document.getElementById('printout'), prText = pr?.innerText || '';
      check(L + 'Print or save as PDF builds the full report', asked === 1 && pr.querySelectorAll('h2').length === 7 && prText.includes(fl) && pr.querySelectorAll('svg circle').length === ev.length * 2 && !/\$\{|undefined|NaN|\[object /.test(prText),
        `${pr?.querySelectorAll('h2').length} sections, ${pr?.querySelectorAll('svg circle').length} chart dots`);
      go(STEPS.indexOf('Talk to it')); await wait(1000);
      // Iso #18: check the writing box itself, not whether the page grew (a short answer can be shorter than the placeholder)
      const tx = () => document.getElementById('tx')?.textContent || '', placeholder = tx(), prompt = document.getElementById('pr')?.value || '';
      document.getElementById('wr')?.click();
      for (let i = 0; i < 40 && (tx() === placeholder || /^Writing/.test(tx())); i++) await wait(250);
      check(L + 'Talk to it: "Let it write" answers', tx() !== placeholder && tx().startsWith(prompt) && tx().length > prompt.length, JSON.stringify(tx().slice(0, 60)));
    }

    head('Run history');
    histShown = 15; runHistory(); await wait(500);
    const shownRows = document.querySelectorAll('#main tr').length - 1, countLine = [...document.querySelectorAll('#main p.soft')].at(-1)?.textContent || '';
    check('shows at most 15 runs, and says how many there are', shownRows === Math.min(15, S.runs.length) && countLine.includes(String(S.runs.length)), countLine);
    {
      const db = document.querySelector('#main [data-del]'); db?.click(); await wait(800);          // opens the "You sure?" popup, then backs out
      const open = document.getElementById('delask')?.open, said = document.getElementById('delwhat')?.textContent || '';
      document.getElementById('delno')?.click();
      check('Delete asks first, naming the run and its size, and Keep it backs out', open && /\d (KB|MB|GB)\./.test(said) && !document.getElementById('delask').open, said);
    }
    const pb = document.querySelector('#main [data-print]');
    if (!pb) check('Print button on finished runs', null, 'no finished runs yet');
    else {
      const keepR = R, realPrint = window.print; let asked = 0; window.print = () => { asked++ };
      pb.click(); await wait(2000); window.print = realPrint;
      const pr = document.getElementById('printout');
      check('Print builds that run\'s report', asked === 1 && pr?.innerText.includes(pb.dataset.print) && pr.querySelectorAll('h2').length === 7);
      check('Print leaves the open run as it was', R === keepR);
    }

    head('Errors');
    check('no errors in the page while testing', !errs.length, errs.join(' | '));
    finished = true;
  } catch (e) {
    check('the self-test itself ran to the end', false, e.message);
  }

  /* Save the report through the classroom, so the test runner can collect it */
  const p = rows.filter(r => r.ok === true).length, f = rows.filter(r => r.ok === false).length, s = rows.filter(r => r.ok === null).length;
  let text = `Browser self-test, ${new Date().toLocaleString()} (run ${RUN_ID})\n${p} pass, ${f} fail, ${s} skipped\n`
    + `Status: ${finished ? 'complete' : 'INCOMPLETE: it stopped before the end, so this is not a pass'}\n`, last = '';
  for (const r of rows) { if (r.section !== last) { text += `\n== ${r.section}\n`; last = r.section; } text += `  ${r.ok === true ? 'PASS' : r.ok === false ? 'FAIL' : 'SKIP'}  ${r.name}${r.detail ? '   (' + r.detail + ')' : ''}\n`; }
  try { await api('selftest_save', { text }); } catch (e) { text += '\n(Could not save this report: ' + e.message + ')'; }
  window.SELFTEST = { pass: p, fail: f, skip: s, text };
  box.replaceChildren(bold(finished ? 'Self-test finished:' : 'Self-test stopped early:'), ` ${p} pass · ${f} fail · ${s} skipped`,
    ...rows.filter(r => r.ok === false).map(lineOf),
    Object.assign(document.createElement('p'), { textContent: 'The full list is saved in tests\\results\\browser-latest.txt. Refresh the page to use the classroom normally.' }));
})();

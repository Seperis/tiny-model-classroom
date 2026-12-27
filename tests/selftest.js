/* Tiny Model Classroom: browser self-test (2026-12-24).
   Runs inside the real page when you open  http://127.0.0.1:8770/?selftest
   It clicks through the pages the way a student would, checks how they look and read,
   and compares every number on screen with what the server recorded.
   It saves nothing except its own report (tests/results/browser-latest.txt), with one exception: part 5, the lesson
   statuses, makes lessons named TEST: (one First Look lesson trains for real, about a minute) and moves them to the
   trash at the end. Part 5 is skipped if you have a lesson of your own going, so it's never touched.
   Refresh the page afterwards to use the classroom normally. */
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
      const name = latest[k].run; await openRun(name); await wait(1500);
      check(k.replace('TEST: ', '') + ': opening a finished run lands on What happened? (G8)', step === STEPS.indexOf('What happened?'), STEPS[step]);
      go(WATCH); await wait(2500);                                                     // then its Watch it learn, to compare with the server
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
      go(STEPS.indexOf('What happened?')); await wait(1500);
      const fl = Number(B.summary.final_dev_loss).toFixed(2);
      check(L + 'What happened? shows the final loss', visibleText().includes(fl), fl);
      const realPrint = window.print; let asked = 0; window.print = () => { asked++ };          // never opens the real print window
      document.getElementById('pdf')?.click(); window.print = realPrint;
      const pr = document.getElementById('printout'), prText = pr?.innerText || '';
      check(L + 'Print or save as PDF builds the full report', asked === 1 && pr.querySelectorAll('h2').length === 7 && prText.includes(fl) && pr.querySelectorAll('svg circle').length === ev.length * 2 && !/\$\{|undefined|NaN|\[object /.test(prText),
        `${pr?.querySelectorAll('h2').length} sections, ${pr?.querySelectorAll('svg circle').length} chart dots`);
      document.getElementById('meetjump')?.click(); await wait(800);
      check(L + 'the Meet Your Model link near the top jumps to the big button', document.activeElement?.id === 'meetgo', document.activeElement?.id);
      check(L + 'What happened? ends with GO MEET YOUR MODEL!', document.getElementById('meetgo')?.textContent === 'GO MEET YOUR MODEL!');
      check(L + 'a lesson you made keeps Try next and Print or save as PDF (Watch First drops them: JW8, manual)', [...document.querySelectorAll('#main h2')].some(h => h.textContent === 'Try next') && !!document.getElementById('pdf'));
      document.getElementById('meetgo')?.click(); await wait(1500);
      const tabs = [...document.querySelectorAll('#main [role=tab]')].map(b => b.textContent).join(' | ');
      check(L + 'GO MEET YOUR MODEL! opens Meet Your Model, two tabs, on Watch It Grow Up (note 62)', xp === 'meet' && tabs === 'Watch It Grow Up | Talk to It' && document.getElementById('tab-grow')?.getAttribute('aria-selected') === 'true', tabs);
      const sl = document.getElementById('sl'), ages = new Set(sm.map(x => x.step)).size;
      check(L + 'Watch It Grow Up tab: the slider has one stop per sample age', Number(sl?.max) + 1 === ages, `${Number(sl?.max) + 1} vs ${ages}`);
      check(L + 'Meet Your Model is off the sidebar (no links for its tabs)', !document.querySelector(`#nav [data-step="${STEPS.indexOf('Watch it grow up')}"],#nav [data-step="${STEPS.indexOf('Talk to it')}"]`));
      document.querySelector('#main [role=tablist]')?.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true })); await wait(1000);
      check(L + 'the right arrow key moves to the Talk to It tab', document.getElementById('tab-talk')?.getAttribute('aria-selected') === 'true' && document.activeElement?.id === 'tab-talk' && !!document.getElementById('pr'));
      // Iso #18: check the writing box itself, not whether the page grew (a short answer can be shorter than the placeholder)
      const tx = () => document.getElementById('tx')?.textContent || '', placeholder = tx(), prompt = document.getElementById('pr')?.value || '';
      document.getElementById('wr')?.click();
      for (let i = 0; i < 40 && (tx() === placeholder || /^Writing/.test(tx())); i++) await wait(250);
      check(L + 'Talk to It tab: "Let it write" answers', tx() !== placeholder && tx().startsWith(prompt) && tx().length > prompt.length, JSON.stringify(tx().slice(0, 60)));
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
    const meetBtn = document.querySelector('#main [data-meet]');
    if (!meetBtn) check('Meet it on finished runs', null, 'no finished runs yet');
    else {
      meetBtn.click(); await wait(2000);
      check('Meet it on a finished run opens Meet Your Model for that run (note 62)', xp === 'meet' && V === meetBtn.dataset.meet && document.getElementById('tab-grow')?.getAttribute('aria-selected') === 'true', `xp=${xp}`);
      xp = null; V = null; VB = false; R = null; run = null; clearInterval(timer); timer = null;
    }

    /* 5. Lesson statuses, clicked the way a student would (tests/STATUS_MATRIX.md; each check starts with its row ID).
       Its lessons are named "TEST:" and go to the trash at the end. It trains one First Look lesson for real.
       If you have a lesson of your own going, this part is skipped, so your lesson is never touched. */
    head('Lesson statuses');
    S = await api('state');
    const mineGoing = S.lesson && !S.lesson.lesson.name.startsWith('TEST: ');
    if (mineGoing) check('lesson status checks', null, `skipped: you have a lesson going (${S.lesson.lesson.name}). Finish it or cancel it, then run the test again.`);
    else if (S.lesson && FROZEN.includes(S.lesson.status)) check('lesson status checks', null, 'skipped: a TEST lesson from an earlier self-test is still frozen. Finish or stop it first.');
    else {
      const t0 = Date.now() / 1000; TESTING = true; V = null; VB = false; useLesson(S.lesson);
      const until = async (f, ms = 15000) => { for (let i = 0; i < ms / 250 && !f(); i++) await wait(250); return f(); };
      const click = async (sel, ms = 800) => { const b = document.querySelector(sel); if (b && !b.disabled) b.click(); await wait(ms); return b; };
      const side = (name, ms) => click(`#nav [data-step="${STEPS.indexOf(name)}"]`, ms);
      const card = async id => { await click(`#main [data-p="${id}"]`, 900); };
      const yes = () => click('#pickyes', 1000), cont = () => click('#main [data-go="1"]', 700);
      const srv = async id => (await api('state')).runs.find(r => r.run === id)?.status || {};
      const isNow = (status, page) => L && L.status === status && (page === undefined || step === STEPS.indexOf(page));
      const other = (S.profiles.find(p => p.id === 'shakespeare' && !LESSONS_OFF.includes(p.id)) || S.profiles.find(p => p.id === 'first-look')).id;
      door = true; nav();
      if (L) { await side('Pick a lesson'); await card('storyteller'); await yes(); }        // a TEST lesson left over: cancel it the normal way
      else { await side('Pick a lesson'); await card('storyteller'); }
      check('A1 a lesson name starts the lesson on Meet the data', isNow('Started', 'Meet the data') && L.lesson.name === 'TEST: Storyteller', L?.status);
      check('B1 Choose a size is off in the sidebar while Started', document.querySelector(`#nav [data-step="${STEPS.indexOf('Choose a size')}"]`).disabled);
      const off = name => document.querySelector(`#nav [data-step="${STEPS.indexOf(name)}"]`)?.disabled === true;
      check('Sidebar: pages not reached yet are off (Split the data, Choose a size); the page you\'re on is on', off('Split the data') && off('Choose a size') && !off('Meet the data'));
      await click('#main [data-go="-1"]');
      check('B3 Back to Pick a lesson keeps it Started', isNow('Started', 'Pick a lesson'), L?.status);
      check('Pick a lesson says how to get back to it', !!document.getElementById('goback'));
      let id = L.id; await card('storyteller');
      check('A4a the same lesson asks first', document.getElementById('pickask').open && /Start Storyteller over\?/.test($('#pickq').textContent), $('#pickq').textContent);
      await click('#pickno');
      check('B14 Keep my lesson changes nothing', L.id === id && isNow('Started', 'Pick a lesson') && !document.getElementById('pickask').open);
      await card('storyteller'); await yes();
      check('A4a "Yes, start over" cancels it and starts again', (await srv(id)).reason === 'new_lesson' && L.id !== id && isNow('Started', 'Meet the data'));
      await click('#main [data-go="-1"]'); id = L.id; await card(other);
      check('A4b another lesson asks first, naming both', /Start a new lesson\?/.test($('#pickq').textContent) && $('#pickwhat').textContent.includes('TEST: Storyteller'), $('#pickwhat').textContent);
      await yes();
      check('A4b "Yes" cancels the old one and starts the other', (await srv(id)).status === 'Canceled' && isNow('Started', 'Meet the data') && L.lesson.profile === other);
      await click('#nav [data-history]', 1000);
      check('A3 Run history pauses a Started lesson', L.status === 'Paused' && L.paused_from === 'Started', L.status);
      const rowOf = rid => [...document.querySelectorAll('#main tr')].find(tr => tr.querySelector(`[data-run="${rid}"],[data-del="${rid}"]`) || tr.textContent.includes(rid));
      const cur = document.querySelector(`#main [data-run="${L.id}"]`)?.closest('tr');
      check('F2 the current lesson says so', cur?.textContent.includes('Your current lesson'), cur?.textContent);
      check('B17 the current lesson has no Delete', !document.querySelector(`#main [data-del="${L.id}"]`));
      const gone = [...document.querySelectorAll('#main tr')].find(tr => tr.textContent.includes('Canceled: you picked another lesson'));
      check('F2/F3 an untrained canceled lesson says why, and has no Open', gone && !gone.querySelector('[data-run]'), gone?.textContent);
      await click(`#main [data-run="${L.id}"]`, 1000);
      check('A9 opening it goes back to the last page you reached, Started again', isNow('Started', 'Meet the data') && !L.paused_from, L?.status);
      for (let i = 0; i < 3; i++) await cont();
      check('A2 Continue on See like a model makes it In Progress, on Choose a size (Jenn, 10:40)', isNow('In Progress', 'Choose a size'), L?.status);
      await cont();
      check('Sidebar: every page reached is on, the next ones (Review your choices, Make a guess) are off', !off('Split the data') && !off('Choose a size') && off('Review your choices') && off('Make a guess'));
      await side('Welcome');
      check('A6 Welcome pauses an In Progress lesson', L.status === 'Paused' && L.paused_from === 'In Progress' && !!document.getElementById('goback'));
      await click('#goback', 1000);
      check('A10 Go back to it: In Progress, on the last page you reached', isNow('In Progress', 'Choose the settings'), L?.status);
      await cont(); id = L.id;
      check('Review your choices keeps it In Progress', isNow('In Progress', 'Review your choices'));
      await click('#over', 500); await click('#overyes', 1200);
      check('A7 Start over cancels it and goes to Welcome', (await srv(id)).reason === 'start_over' && !L && step === 0);
      door = true; nav(); await side('Pick a lesson'); await card('storyteller');   // Create a Model opens Pick a lesson again after Start over
      for (let i = 0; i < 4; i++) await cont();
      await side('Pick a lesson'); id = L.id;
      check('B3 the sidebar to Pick a lesson keeps it In Progress', isNow('In Progress', 'Pick a lesson'));
      await card('first-look'); await yes();
      check('A8 another lesson from In Progress cancels it', (await srv(id)).reason === 'new_lesson' && isNow('Started', 'Meet the data') && L.lesson.profile === 'first-look');
      await click('#nav [data-history]', 1000); await side('Pick a lesson'); id = L.id;
      check('A11 setup: Paused on Pick a lesson', L.status === 'Paused');
      await card('first-look'); await yes();
      check('A11 a lesson name cancels a Paused lesson', (await srv(id)).reason === 'new_lesson' && isNow('Started', 'Meet the data'));
      for (let i = 0; i < 3; i++) await cont();
      check('B2/LIM Hatchling offers only its sizes (the rest off)', [...document.querySelectorAll('#main [data-size]')].filter(b => !b.disabled).map(b => b.dataset.size).join() === (S.profiles.find(p => p.id === 'first-look').limits?.sizes || []).join());
      for (let i = 0; i < 4; i++) await cont();
      check('Make a guess, still In Progress', isNow('In Progress', 'Make a guess'));
      await click('#main [data-g]', 500); await click('#start', 1500);
      await until(() => step === WATCH && L && L.status === 'In Training');
      check('A5 Start training: In Training, on Watch it learn', isNow('In Training', 'Watch it learn'), L?.status);
      const trainId = L.id;
      check('B6 Continue is off while it trains', document.getElementById('wgo')?.disabled === true);
      await side('Choose a size', 900);
      check('B5 leaving Watch it learn keeps it In Training', L.status === 'In Training');
      check('D1 the training notice, with Go watch it', /^Your model is training, so these pages are read-only/.test($('#busy')?.textContent || '') && !!document.getElementById('gobusy'), $('#busy')?.textContent);
      check('B12 every size is off', [...document.querySelectorAll('#main [data-size]')].every(b => b.disabled));
      await side('See like a model', 900);
      check('D1 the tokenizer box and its Reset still work while frozen', document.getElementById('ti')?.disabled === false && document.getElementById('tireset')?.disabled === false);
      await side('Pick a lesson', 900);
      check('B4 every lesson name is off', [...document.querySelectorAll('#main [data-p]')].every(b => b.disabled));
      await click('#nav [data-history]', 1000);
      check('F2 Run history says Training now', document.querySelector(`#main [data-run="${trainId}"]`)?.closest('tr')?.textContent.includes('Training now'));
      const lockedNav = () => [...document.querySelectorAll('#nav button:not(.stage)')].every(b => b.dataset.step === String(WATCH) ? !b.disabled : b.disabled);
      if (!L?.summary) await side('Meet the data', 900);   // be on another page when training finishes: it freezes (note 61)
      await until(() => L && L.summary && /^Your model has finished training\./.test($('#busy')?.textContent || ''), 150000);
      check('training finished', L?.summary === true, L?.status);
      check('D2 the lock, already elsewhere: the page freezes, with the finished-training notice and Go see it', /^Your model has finished training\./.test($('#busy')?.textContent || '') && !!document.getElementById('gobusy'), $('#busy')?.textContent);
      check('D2 the lock: every control on the page is off', [...document.querySelectorAll('#main button,#main input,#main select,#main textarea')].every(x => x.disabled || x.matches('.tip,[data-open]')));
      check('D2 the lock: every sidebar link is off except Watch it learn', lockedNav());
      const spot = [step, hist, xp].join(); goTo(0); await wait(700); goTo('history'); await wait(700);
      check('D2 the lock: moving away is refused, to a step or to Run History', [step, hist, xp].join() === spot, `${spot} -> ${[step, hist, xp].join()}`);
      runHistory(); await wait(500);                                                 // ISO-020-03: Run History drawn during the lock, then the trash list opened
      const trashBox = document.getElementById('trash');
      if (!trashBox) check('D2 the lock: trash controls stay off when the list opens later (ISO-020-03)', null, 'the trash is empty');
      else { trashBox.open = true; await until(() => document.querySelector('#trashlist [data-restore], #trashlist button, #trashlist p:not(:first-child)') || /empty/i.test(document.getElementById('trashlist')?.textContent || ''), 5000); await wait(300);
        check('D2 the lock: trash controls stay off when the list opens later (ISO-020-03)', [...document.querySelectorAll('#trashlist button:not([data-open])')].every(b => b.disabled), `${document.querySelectorAll('#trashlist button:not([data-open])').length} buttons`); }
      check('Reopening: a finished model waiting for Continue skips Welcome Back and opens Watch it learn', !leftOff() && L.page === WATCH);
      await click('#gobusy', 1500);
      check('Go see it opens Watch it learn', step === WATCH && !hist && !back && !xp);   // not out(): this block has its own const out
      await until(() => document.getElementById('wgo') && !document.getElementById('wgo').disabled);
      check('the lock on Watch it learn: every sidebar link is off except Watch it learn, Run History included', lockedNav() && document.querySelector('#nav [data-history]').disabled);
      check('the lock on Watch it learn: no Back, and Continue is on', !document.querySelector('#main [data-go="-1"]') && !document.getElementById('wgo').disabled);
      check('the lock: the top bar says the model is ready', /^Your model is ready\./.test(document.getElementById('ready')?.textContent || ''), $('#barnote')?.textContent);
      goTo('history'); await wait(800); goTo(STEPS.indexOf('Make a guess')); await wait(800);
      check('the lock: Run History and earlier steps are refused even when asked for directly', !hist && step === WATCH && L?.status === 'In Training');
      await click('#wgo', 1500);
      check('A12 Continue on Watch it learn: Complete, and What happened? opens (note 61)', !L && step === STEPS.indexOf('What happened?') && (await srv(trainId)).status === 'Complete');
      check('Wrapping Up: right after finishing, the top bar shows the lesson with five done markers and Complete', document.querySelector('#barnote .lstate')?.textContent === 'Complete' && document.querySelectorAll('#barnote .mk-done').length === STAGES.length, document.getElementById('barnote')?.innerText);
      check('Wrapping Up: a Complete run shows all five stages done in the sidebar', document.querySelectorAll('#nav .nlesson .mk-done').length === STAGES.length && !document.querySelector('#nav .nlesson .mk-cur'));
      check('A12 the finished lesson shows as a past run without the past-run bar', !document.getElementById('viewbar') && /what happened\?/i.test(visibleText()));   // any case: titles are title case since 2026-12-27 (note 50)
      check('Sidebar on a just-finished What happened?: every step is on (Jenn)', [...document.querySelectorAll('#nav [data-step]')].every(b => !b.disabled));
      await click('#nav [data-history]', 1000);
      const bigPictureAndClassroom = () => [...document.querySelectorAll('#nav [data-step]')].every(b => (b.dataset.step === '0' || b.dataset.step === '1') ? !b.disabled : b.disabled);   // Classroom is always on since note 58 (Jenn, 2026-12-27 07:34)
      check('…leaving it by Run history opens Run history, with The Big Picture and Classroom on (neither current) and every lesson step off', hist && !V && bigPictureAndClassroom()
        && document.querySelector('#nav [data-history]').getAttribute('aria-current') === 'step' && !document.querySelector('#nav [data-step="0"]').hasAttribute('aria-current') && !document.querySelector('#nav [data-step="1"]').hasAttribute('aria-current'));
      check('…and the top bar has no lesson line once you leave', !document.querySelector('#barnote .lname'));
      enterView(trainId, await api('run', { run: trainId }), false); go(STEPS.indexOf('What happened?')); await wait(900);   // back to a just-finished What happened?, as Continue on Talk to it leaves it
      await side('Meet the data', 900);
      check('…and any earlier step goes to The Big Picture, with Classroom on and every lesson step off', step === 0 && !V && !off('Pick a lesson') && off('Meet the data') && off('Watch it learn'), `step=${STEPS[step]}`);
      await side('Pick a lesson', 900);   // Classroom after leaving: the visit ended (door=false), so it opens the doors (notes 57/58)
      check('…and Classroom then opens the doors, with no way in shown', xp === 'classroom' && !document.querySelector('#nav .nway') && /how do you want to learn\?/i.test(visibleText()), `xp=${xp}`);
      await side('Welcome', 900);
      check('D4 nothing is frozen once it\'s Complete', !document.getElementById('busy') && !document.getElementById('going'));
      await click('#nav [data-history]', 1000);
      check('F2 a finished lesson says Finished', document.querySelector(`#main [data-run="${trainId}"]`)?.closest('tr')?.textContent.includes('Finished'));
      await click(`#main [data-run="${trainId}"]`, 2500);
      check('G4 a past run with no lesson going: the bar offers Back to Run history', /past run/.test($('#viewbar')?.textContent || '') && $('#viewback')?.textContent === 'Back to Run history', $('#viewbar')?.textContent);
      check('G8 a Complete run opens on What happened?, with every step on (Jenn, 20:47)', step === STEPS.indexOf('What happened?') && [...document.querySelectorAll('#nav [data-step]')].every(b => !b.disabled), STEPS[step]);
      check('G8 the Complete run opened from Run History: all five stages done, and no lesson line in the top bar (it isn\'t just finished)', document.querySelectorAll('#nav .nlesson .mk-done').length === STAGES.length && !document.querySelector('#barnote .lname'));
      await side('Welcome', 900);                                                     // leaving it: a fresh start at Welcome (G7)
      door = true; nav(); await side('Pick a lesson'); await card('storyteller'); await cont(); id = L.id;
      await click('#nav [data-history]', 1000); await click(`#main [data-run="${trainId}"]`, 2500);
      check('G1 a past run opens without touching your lesson', V === trainId && L?.id === id && L.status === 'Paused' && $('#viewback')?.textContent === 'Back to your lesson');
      check('B1/G3 with a past run open, Choose a size stays off while your lesson is Started (Iso R3-1)', document.querySelector(`#nav [data-step="${STEPS.indexOf('Choose a size')}"]`).disabled);
      await side('Watch it learn', 1500);
      await cont(); await wait(500);
      check('G5 Continue on a past run only moves between pages (Watch it learn to What happened?)', step === STEPS.indexOf('What happened?') && L?.status === 'Paused' && (await srv(trainId)).status === 'Complete');
      await click('#viewback', 1200);
      check('G2 Back to your lesson: the last page you reached, Started again', !V && isNow('Started', 'Split the data'), L?.status);
      await click('#nav [data-history]', 1000); await click(`#main [data-run="${trainId}"]`, 2500); await side('Meet the data', 900);
      check('G3 a page before Watch it learn puts your lesson back', !V && isNow('Started', 'Meet the data'), L?.status);
      await side('Welcome', 800);
      check('D4 nothing frozen, and Welcome leads back to a paused lesson', !document.getElementById('busy') && !!document.getElementById('goback'));
      /* Clean up the normal way: Start over, then the TEST lessons this test made go to the trash (they can be restored from there). */
      await click('#goback', 900);
      check('E1 coming back opens the last page you reached (Split the data), not the page you were rereading (Meet the data)', isNow('Started', 'Split the data'), `${L?.status}, ${STEPS[step]}`);
      for (let i = 0; i < 8 && step !== STEPS.indexOf('Review your choices'); i++) await cont();   // to Review your choices
      await click('#over', 500); await click('#overyes', 1200);
      check('cleanup: no TEST lesson is left going', !L && !(await api('state')).lesson);
      /* ISO-020-01: a Watch First lesson is read-only on the page too, though Hatchling itself is unlocked within limits. */
      autoLesson('watch', document.createElement('button')); await until(() => L && L.lesson.auto === 'watch' && step === STEPS.indexOf('Meet the data'));
      for (let i = 0; i < 3; i++) await cont();
      await wait(5000);                                                               // the pick-for-you animation (JW7b)
      check('ISO-020-01 Watch First, Choose the Size: only the picked size is on, and the reason shows', step === STEPS.indexOf('Choose a size') && [...document.querySelectorAll('#main [data-size]')].filter(b => !b.disabled).map(b => b.dataset.size).join() === L.lesson.size && document.getElementById('pk') && !document.getElementById('pk').hidden, STEPS[step]);
      await cont(); await wait(6000);
      check('ISO-020-01 Watch First, Choose the Settings: every setting is off, and the reason shows', step === STEPS.indexOf('Choose the settings') && [...document.querySelectorAll('#main select[data-pick]')].length > 0 && [...document.querySelectorAll('#main select[data-pick]')].every(s => s.disabled) && document.getElementById('pk') && !document.getElementById('pk').hidden, STEPS[step]);
      await api('lesson_start_clean', { lesson: L.id }); S = await api('state'); useLesson(S.lesson); go(0); await wait(500);
      check('cleanup: the Watch First check left no lesson going', !L && !(await api('state')).lesson);
      S = await api('state');
      const made = S.runs.filter(r => r.lesson.name.startsWith('TEST: ') && r.when >= t0 - 1 && r.run !== S.running).map(r => r.run);
      const out = made.length ? await api('delete_runs', { runs: made }) : { moved: [], failed: [] };
      check('cleanup: this test\'s lessons are in the trash', out.moved.length === made.length && !out.failed.length, `${out.moved.length} moved to the trash`);
      TESTING = false; S = await api('state');

      /* Request order (Iso R3-4, R2-4): answers are held back and released in the worst order, so nothing here depends
         on timing. Only lesson saves, Run history's list and Open are held; everything else goes to the classroom as usual. */
      head('Request order');
      const realApi = api, held = [], HOLD = ['lesson_save', 'state', 'run'];
      api = (name, body) => HOLD.includes(name) ? new Promise((res, rej) => held.push({ name, body, res, rej })) : realApi(name, body);
      const keptL = L;
      try {
        L = { id: 'order-test', status: 'Started', page: 2, lesson: {} };
        const a = send({ lesson: 'order-test', page: 3 }), b = send({ lesson: 'order-test', page: 4 });
        await wait(50);
        check('R3-4 a second save waits for the first', held.length === 1 && held[0].body.page === 3, held.map(h => h.body.page).join(','));
        held[0].res({ lesson: { id: 'order-test', page: 3 } }); await a; await wait(50);
        check('R3-4 then the second one goes, after the first answer', held.length === 2 && held[1].body.page === 4);
        held[1].res({ lesson: { id: 'order-test', page: 4 } }); await b.then(keepLesson);
        check('R3-4 the newest answer lands last', L.page === 4, L.page);
        L = null; held.length = 0;
        goTo('history'); await wait(50); goTo(0); await wait(50);   // Run history's list is held; then you move on to Welcome
        held.filter(h => h.name === 'state')[0]?.res(S); await wait(400);
        check('R3-4 an older Run history answer doesn\'t pull you back from a newer move', !hist && step === 0, `hist=${hist}, step=${step}`);
        held.length = 0;
        openRun('order-a'); openRun('order-b'); await wait(50);
        const opens = held.filter(h => h.name === 'run');
        opens[1]?.res({ lesson: { name: 'B', set: {} }, records: [], status: {}, live: false });
        opens[0]?.res({ lesson: { name: 'A', set: {} }, records: [], status: {}, live: false }); await wait(400);
        check('R2-4 of two Opens, the newer one wins even when the older answer arrives last', V === 'order-b', V);
      } finally {
        api = realApi;
        held.forEach(h => realApi(h.name, h.body).then(h.res, h.rej));   // release anything still held, with real answers
        L = keptL; V = null; VB = false; run = null; R = null; clearInterval(timer); timer = null;
        S = await api('state'); useLesson(S.lesson); go(0); await wait(500);
      }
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

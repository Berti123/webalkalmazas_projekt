"""A webkliens W04 nézetéből egyetlen, hálózat nélkül is használható HTML-t készít."""
from pathlib import Path
import json
import re

base = Path(__file__).resolve().parent
client = base.parent / 'MeetingNotes_HTML5'
def read(path):
    return path.read_text(encoding="utf-8")

index = read(client / "index.html")
start = index.index('<section class="view comparison"')
section = index[start:index.index('</section>', start)+10].replace('class="view comparison"', 'class="comparison"')
icons = re.search(r'<svg class="icon-sprite".*?</svg>', index, re.S).group()
# A mintaszöveg nem zárhat le script elemet, a demó sem értelmezi HTML-ként.
samples = json.dumps(json.loads(read(base / 'mintak.json')), ensure_ascii=False).replace("<", r"\u003c")
styles = read(client / 'css/site.css') + '\n' + read(client / 'css/compare.css')
html = '''<!doctype html>
<html lang="hu">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
  <title>MeetingNotes · Összehasonlítás – bemutató</title>
  <style>''' + styles + '''
    .sample-bar {background: white; border-bottom: 1px solid var(--line)}
    .sample-inner, .sample-main {width: min(1120px, calc(100% - 64px)); margin: auto}
    .sample-inner, .sample-brand, .sample-choice {display:flex; align-items:center; gap:12px}
    .sample-inner {min-height:78px; justify-content:space-between; padding:14px 0; flex-wrap:wrap}
    .sample-brand {font-size:21px; font-weight:750; letter-spacing:-.7px; color:var(--green-900)}
    .sample-brand svg {width:38px; height:38px; stroke:none}
    .sample-brand small {font-size:12px; font-weight:600; color:#537159; letter-spacing:0; border-left:1px solid #d5e0d4; padding-left:13px}
    .sample-choice {font-size:13px; font-weight:600; color:var(--ink-soft)}
    .sample-choice select {background:#f5f8f4; color:var(--green-900); font-weight:650; border:1px solid #d6e5d7; padding:10px 12px; border-radius:10px; cursor:pointer}
    .sample-main {padding:26px 0 42px}
    .sample-foot {display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; font-size:13px; color:#53695c; margin:20px 2px 0; line-height:1.55}
    .sample-checks {padding:20px 24px; margin-top:14px; font-size:14px}
    .sample-checks ul {margin:12px 0 0; padding:0; list-style:none; display:grid; gap:6px}
    .sample-checks button {text-align:left; font-size:14px; color:#136b3b; border:0; padding:6px 0; background:none}
    .sample-checks button:hover {text-decoration:underline}
    .sample-checks button.problem {color:#963d25}
    @media print { .cmp-body {max-height:none; overflow:visible} .sample-foot button {display:none} body {-webkit-print-color-adjust:exact; print-color-adjust:exact} }
    @media(max-width:700px){
      .sample-inner, .sample-main {width:calc(100% - 28px)}
      .sample-choice {width:100%; justify-content:space-between}
      .sample-choice select {min-width:0; flex:1}
      .sample-main {padding-top:12px}
      .sample-brand {font-size:19px; gap:9px}
      .sample-brand small {font-size:11px; padding-left:9px}
    }
  </style>
</head>
<body>''' + icons + '''
  <header class="sample-bar">
    <div class="sample-inner">
      <div class="sample-brand">''' + read(client / 'assets/logo.svg') + '''MeetingNotes <small>Offline bemutató</small></div>
      <label class="sample-choice">Példa
        <select id="example">
          <option value="0">Eltérő szövegek</option>
          <option value="1">Azonos szövegek</option>
          <option value="2">HTML szövegként</option>
          <option value="3">Feldolgozás alatt</option>
          <option value="4">Hiányzó összesítő</option>
          <option value="" disabled>Egyéni választás</option>
        </select>
      </label>
    </div>
  </header>
  <main class="sample-main">
    ''' + section + '''
    <div class="sample-foot">
      <span>A bemutató kitalált megbeszéléseket használ. Minden adat a böngészőben marad.</span>
      <button type="button" class="btn btn-soft" id="runCases">5 példa ellenőrzése</button>
    </div>
    <section class="panel sample-checks" aria-live="polite" id="caseResults" hidden>
      <strong id="caseCount"></strong>
      <ul id="caseList"></ul>
    </section>
  </main>
  <script>''' + read(client / 'js/compare.js') + '''</script>
  <script>
    'use strict';
    const samples = ''' + samples + ''';
    const items = samples.map((s, i) => ({
      ...s, id: (i+1).toString(16).padStart(32,'0'), time: s.started_at + ':00+01:00',
      status: s.status || 'completed', has_transcript: !!s.transcript, has_summary: !!s.summary
    }));
    async function readSample(path) {
      if (path === '/meetings') return items.map(({id,title,time}) => ({id,title,time}));
      const [, , id, kind] = path.split('/');
      const job = items.find(m => m.id === id);
      if (!job) throw Object.assign(new Error('Nincs ilyen minta'), {status:404});
      return kind ? job[kind] : job;
    }
    const root = document.getElementById('compareView');
    const view = window.MeetingComparison.create(root, readSample);
    const example = document.getElementById('example');
    const pairs = [[0,1],[1,2],[3,4],[1,5],[1,6]];
    function chooseExample() {
      const index = Number(example.value);
      view.clear();
      if (index === 4) root.querySelector('[data-kind="summary"]').click();
      view.open(pairs[index].map(i => items[i].id));
    }
    example.addEventListener('change', chooseExample);
    root.addEventListener('change', e => { if (e.target.matches('[data-select]')) example.value = ''; });
    root.querySelector('[data-swap]').addEventListener('click', () => {example.value = '';});
    root.querySelectorAll('[data-kind]').forEach(button => button.addEventListener('click', () => {
      if (example.value === '4' && button.dataset.kind === 'transcript') example.value = '';
    }));
    chooseExample();

    // A tesztek ugyanazt a nézetet futtatják egy különálló példányon. Az éppen olvasott
    // összehasonlítást nem változtatják meg. Az eredményre kattintva megnyílik a példa.
    const run = document.getElementById('runCases');
    run.addEventListener('click', async () => {
      run.disabled = true;
      const report = document.getElementById('caseResults');
      const list = document.getElementById('caseList');
      const title = document.getElementById('caseCount');
      report.hidden = false;
      list.replaceChildren();
      title.textContent = 'Ellenőrzés folyamatban…';
      const checks = [
        ['Négy változás a létszámtól a desszertig', (a,b) =>
          Array.from(a.querySelectorAll('del'), el => el.textContent).join('|') === '48|18|burgonyapürét|almás pite' &&
          Array.from(b.querySelectorAll('ins'), el => el.textContent).join('|') === '54|19|basmati rizst|tiramisu'],
        ['Azonos szövegek hamis eltérés nélkül', (a,b) => a.textContent.length > 0 &&
          a.textContent === b.textContent && !a.querySelector('del') && !b.querySelector('ins')],
        ['A HTML-jelölések szövegként olvashatók', (a,b) =>
          b.textContent === samples[4].transcript && !a.querySelector('strong,script') && !b.querySelector('strong,script')],
        ['A folyamatban lévő feldolgozás jelzése', (a,b) =>
          a.textContent === samples[1].transcript && b.textContent.includes('még tart') && !a.querySelector('del')],
        ['Hiányzó összesítő jelzése', (a,b) => a.textContent === samples[1].summary &&
          b.textContent.includes('nem készült összesítő') && !a.querySelector('del')]
      ];
      let success = 0;
      for (const [i, [name, check]] of checks.entries()) {
        const testRoot = root.cloneNode(true);
        const testView = window.MeetingComparison.create(testRoot, readSample);
        let ok = false;
        try {
          if (i === 4) testRoot.querySelector('[data-kind="summary"]').click();
          await testView.open(pairs[i].map(index => items[index].id));
          ok = !testRoot.querySelector('[data-columns]').hidden && check(...testRoot.querySelectorAll('.cmp-body'));
        } finally {
          testView.clear();
        }
        const row = document.createElement('li');
        const button = document.createElement('button');
        button.textContent = (ok ? '✓ Sikeres · ' : '✗ Sikertelen · ') + name;
        button.classList.toggle('problem', !ok);
        button.addEventListener('click', () => {
          example.value = String(i);
          chooseExample();
          root.scrollIntoView({block:'start'});
        });
        row.append(button);
        list.append(row);
        if (ok) success++;
      }
      title.textContent = success + ' / ' + checks.length + ' sikeres ellenőrzés. A példák kattintással megnyithatók.';
      run.disabled = false;
      report.scrollIntoView({block:'nearest'});
    });
  </script>
</body>
</html>
'''
(base.parent / "W04_bemutato.html").write_text(html, encoding="utf-8")


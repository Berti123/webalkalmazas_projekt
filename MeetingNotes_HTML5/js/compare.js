/* W04 – Két saját megbeszélés összehasonlítása. Az API-t az alkalmazás adja át. */
(() => {
  'use strict';

  // Szavak, számok és írásjelek. A szóköz nem önálló eltérés, az eredeti tördelés megmarad.
  function tokenize(text) {
    const pattern = /<\/?[\p{L}][^<>\n]*>|[\p{L}\p{N}\p{M}]+(?:[-’'][\p{L}\p{N}\p{M}]+)*|[^\s]/gu;
    return Array.from(text.matchAll(pattern), m => ({
      value: m[0].normalize('NFC'), start: m.index, end: m.index + m[0].length
    }));
  }

  // A leghosszabb közös részsorozat (LCS) adja a két szöveg azonos sorrendű szavait.
  // A közös elejét és végét kihagyjuk a mátrixból. A nagy fájloknál külön memóriakorlát van.
  function changes(a, b) {
    let i = 0, j = 0, endA = a.length, endB = b.length;
    while (i < endA && j < endB && a[i].value === b[j].value) { i++; j++; }
    while (endA > i && endB > j && a[endA - 1].value === b[endB - 1].value) { endA--; endB--; }
    const first = i, width = endB - j + 1, cells = (endA - i + 1) * width;
    const edits = [];
    function record(fromA, fromB) {
      if (i !== fromA || j !== fromB) edits.push([[fromA, i], [fromB, j]]);
    }
    if (i === endA || j === endB) {
      i = endA; j = endB;
      record(first, first);
      return edits;
    }

    let table;
    if (cells <= 2000000) {
      table = new Uint16Array(cells);
      for (let x = endA - 1; x >= first; x--) {
        for (let y = endB - 1; y >= first; y--) {
          const k = (x - first) * width + y - first;
          table[k] = a[x].value === b[y].value ? table[k + width + 1] + 1
            : Math.max(table[k + width], table[k + 1]);
        }
      }
    }

    let fromA = i, fromB = j;
    while (i < endA && j < endB) {
      if (a[i].value === b[j].value) {
        record(fromA, fromB);
        fromA = ++i; fromB = ++j;
      } else if (table) {
        const k = (i - first) * width + j - first;
        if (table[k + width] >= table[k + 1]) i++; else j++;
      } else {
        // Hosszú átiratnál a legközelebbi közös három szót keressük egy kis ablakban.
        // Ha nincs kapaszkodó, 32 elemmel lépünk tovább. Az illesztés ilyenkor közelítő.
        const match = nextAnchor(a, b, i, j, endA, endB);
        i = match ? match[0] : Math.min(i + 32, endA);
        j = match ? match[1] : Math.min(j + 32, endB);
      }
    }
    i = endA; j = endB;
    record(fromA, fromB);
    return edits;
  }

  function nextAnchor(a, b, i, j, endA, endB) {
    const key = (tokens, x) => tokens[x].value + '\n' + tokens[x + 1].value + '\n' + tokens[x + 2].value;
    const positions = new Map();
    for (let y = j; y < Math.min(endB - 2, j + 96); y++) {
      const phrase = key(b, y);
      if (!positions.has(phrase)) positions.set(phrase, y);
    }
    let best = null;
    for (let x = i; x < Math.min(endA - 2, i + 96); x++) {
      const y = positions.get(key(a, x));
      if (y !== undefined && (!best || x + y < best[0] + best[1])) best = [x, y];
    }
    return best;
  }

  // A szöveg egyetlen karakteréből sem készül HTML-kód. A jelölőket mi hozzuk létre.
  function draw(body, text, tokens, edits, side) {
    const fragment = document.createDocumentFragment();
    let offset = 0;
    for (const edit of edits) {
      const [start, end] = edit[side];
      const left = tokens[start]?.start ?? text.length;
      const right = start === end ? left : tokens[end - 1].end;
      fragment.append(text.slice(offset, left));
      const mark = document.createElement(start === end ? 'span' : side === 0 ? 'del' : 'ins');
      mark.textContent = text.slice(left, right);
      fragment.append(mark);
      offset = right;
    }
    fragment.append(text.slice(offset));
    body.replaceChildren(fragment);
  }

  function dateLabel(job, item) {
    const date = new Date(job?.started_at);
    const started = Boolean(job?.started_at) && !Number.isNaN(date.getTime());
    // A MeetingJobs.CreatedAtUtc SQLite-ból időzónajel nélkül is érkezhet.
    const raw = String(item.time || item.createdAtUtc || '');
    const time = started ? date : new Date(/^\d{4}-\d\d-\d\dT[\d:.]+$/.test(raw) ? raw + 'Z' : raw);
    if (Number.isNaN(time.getTime())) return 'Nincs megadott időpont';
    const label = time.toLocaleString('hu-HU', {
      year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'
    });
    return started ? label : 'Feltöltve ' + label;
  }

  function friendlyError(error) {
    switch (error.status) {
      case 401: return 'Jelentkezz be újra.';
      case 403: case 404: return 'A megbeszélés már nem érhető el. Frissítsd a listát.';
      case 429: return 'Túl sok kérés érkezett. Próbáld újra később.';
      default: return 'Nem sikerült elérni a szolgáltatást. Próbáld újra a Frissítés gombbal.';
    }
  }

  async function loadSide(api, item, kind, signal) {
    const path = '/meetings/' + encodeURIComponent(item.id);
    let job;
    try {
      job = await api(path, {signal});
      if (!job || job.id !== item.id) throw new Error('Érvénytelen állapotválasz');
      const available = job['has_' + kind];
      const name = kind === 'summary' ? 'összesítő' : 'átirat';
      if (available !== true && ['queued', 'running'].includes(job.status)) {
        return {job, issue: 'A feldolgozás még tart. Frissítsd az eredményt később.'};
      }
      if (available === false && ['failed', 'canceled', 'interrupted'].includes(job.status)) {
        return {job, issue: 'A feldolgozás megszakadt. Nem készült ' + name + '.'};
      }
      if (available === false) return {job, issue: 'Ehhez a megbeszéléshez nem készült ' + name + '.'};
      const text = await api(path + '/' + kind, {signal});
      if (typeof text !== 'string' || !text.trim()) return {job, issue: 'Az eredmény üres.'};
      return {job, text};
    } catch (error) {
      if (signal.aborted) throw error;
      return {job, issue: job && error.status === 404 ? 'A kiválasztott szöveg még nem érhető el.' : friendlyError(error)};
    }
  }

  function create(root, api, hiddenIds = () => []) {
    const get = selector => root.querySelector(selector);
    const all = selector => Array.from(root.querySelectorAll(selector));
    const selects = all('[data-select]'), types = all('[data-kind]');
    const refresh = get('[data-refresh]'), swap = get('[data-swap]');
    const columns = get('[data-columns]'), bodies = all('.cmp-body');
    const message = get('[data-message]'), legend = get('[data-legend]');
    const jump = get('[data-jump]'), highlight = get('[data-highlight]');
    const meetings = new Map();
    // Százalékos hasonlóság megjelenítése
    const similarity = document.createElement('span');
    jump.after(similarity);
    let kind = 'transcript', request, timer, count = 0, current = -1;

    function startRequest() {
      request = new AbortController();
      timer = setTimeout(() => {
        resetResult();
        refresh.disabled = false;
        message.className = 'cmp-warn';
        message.textContent = 'A szolgáltatás nem válaszolt időben. Próbáld újra a Frissítés gombbal.';
      }, 30000);
      return request.signal;
    }

    // Új választás, kilépés vagy másik fiók esetén a lassú régi válasz nem írhat a nézetbe.
    function resetResult() {
      clearTimeout(timer);
      request?.abort();
      count = 0; current = -1;
      columns.hidden = legend.hidden = jump.hidden = true;
      columns.classList.remove('has-pair');
      highlight.disabled = true;
      message.textContent = '';
      similarity.textContent = '';
      message.className = '';
      for (const el of all('article h2, article p, .cmp-body')) el.replaceChildren();
    }
    function clear() {
      resetResult();
      meetings.clear();
      for (const select of selects) {
        select.replaceChildren(new Option('Válassz megbeszélést…', ''));
        select.disabled = true;
      }
      refresh.disabled = swap.disabled = true;
      kind = 'transcript';
      types.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.kind === kind)));
      highlight.checked = false;
      columns.classList.remove('show-common');
    }
    async function open(chosen = selects.map(s => s.value)) {
      resetResult();
      const signal = startRequest();
      refresh.disabled = swap.disabled = true;
      meetings.clear();
      for (const select of selects) {
        select.replaceChildren(new Option('Válassz megbeszélést…', ''));
        select.disabled = true;
      }
      message.textContent = 'Megbeszélések betöltése…';
      try {
        const list = await api('/meetings', {signal});
        if (signal.aborted) return;
        if (!Array.isArray(list)) throw new Error('Érvénytelen lista');
        const hidden = new Set(hiddenIds());
        for (const item of list) {
          if (typeof item?.id === 'string' && /^[a-f0-9]{32}$/i.test(item.id) && !hidden.has(item.id)) {
            meetings.set(item.id, item);
          }
        }
        selects.forEach((select, index) => {
          for (const item of meetings.values()) {
            select.add(new Option((item.title || item.id) + ' · ' + dateLabel(null, item), item.id));
          }
          if (meetings.has(chosen[index])) select.value = chosen[index];
          select.disabled = meetings.size < 2;
        });
      } catch (error) {
        if (!signal.aborted) {
          message.className = 'cmp-warn';
          message.textContent = friendlyError(error);
        }
        return;
      } finally {
        if (!signal.aborted) {
          clearTimeout(timer);
          refresh.disabled = false;
        }
      }
      await compare();
    }

    async function compare() {
      if (refresh.disabled) return;
      resetResult();
      const ids = selects.map(select => select.value);
      selects.forEach((select, index) => {
        for (const option of select.options) option.disabled = !!option.value && option.value === ids[1 - index];
      });
      const items = ids.map(id => meetings.get(id));
      swap.disabled = !items.every(Boolean) || ids[0] === ids[1];
      if (meetings.size < 2) {
        message.textContent = meetings.size === 0 ? 'Még nincs elérhető megbeszélés. Az összehasonlításhoz kettő szükséges.'
          : 'Egy megbeszélés érhető el. Az összehasonlításhoz még egy szükséges.';
        return;
      }
      if (swap.disabled) {
        message.textContent = 'A két oszlophoz válassz két különböző megbeszélést.';
        return;
      }
      const signal = startRequest();
      message.textContent = 'Szövegek betöltése…';
      try {
        const pair = await Promise.all(items.map(item => loadSide(api, item, kind, signal)));
        if (signal.aborted) return;
        clearTimeout(timer);
        pair.forEach(({job, text, issue}, side) => {
          const article = bodies[side].closest('article');
          article.querySelector('h2').textContent = items[side].title || job?.title || items[side].id;
          article.querySelector('p').textContent = dateLabel(job, items[side]);
          bodies[side].classList.toggle('cmp-issue', !!issue);
          bodies[side].textContent = issue || text;
          bodies[side].scrollTop = 0;
        });
        columns.hidden = false;
        if (pair.some(result => result.issue)) {
          message.className = 'cmp-warn';
          message.textContent = 'Az összehasonlításhoz mindkét szövegnek elérhetőnek kell lennie.';
          return;
        }
        const tokens = pair.map(result => tokenize(result.text));
        // Szavak és karakterek számának meghatározása
        tokens.forEach((parts, side) => {
          const words = parts.filter(t => /^[\p{L}\p{N}]/u.test(t.value)).length;
          const text = pair[side].text.replace(/\r\n/g, '\n').normalize('NFC');
          const chars = Array.from(text).length;
          const info = bodies[side].closest('article').querySelector('p');

          info.textContent += ` · ${words} szó · ${chars} karakter`;
        });
        const edits = changes(tokens[0], tokens[1]);
        count = edits.length;
        // Az egyező szavak és számok aránya a két szövegben.
        const wordCount = parts => parts.filter(t => /^[\p{L}\p{N}]/u.test(t.value)).length;
        const total = wordCount(tokens[0]) + wordCount(tokens[1]);
        let changed = 0;

        for (const [[a1, a2], [b1, b2]] of edits) {
          changed += wordCount(tokens[0].slice(a1, a2));
          changed += wordCount(tokens[1].slice(b1, b2));
        }

        if (total > 0) {
          const percent = Math.round(100 * (total - changed) / total);
          similarity.textContent = `Szóegyezés: ${percent}%`;
        }
        pair.forEach((result, side) => draw(bodies[side], result.text, tokens[side], edits, side));
        columns.classList.add('has-pair');
        highlight.disabled = false;
        legend.hidden = jump.hidden = count === 0;
        message.textContent = count ? count + ' eltérés' :
          pair[0].text === pair[1].text ? 'A két szöveg azonos.' : 'A szavak és az írásjelek azonosak.';
      } catch (error) {
        if (!signal.aborted) {
          resetResult();
          message.className = 'cmp-warn';
          message.textContent = 'A szövegeket nem sikerült összehasonlítani. Próbáld újra.';
        }
      }
    }

    function move(step) {
      if (!count) return;
      current = current === -1 ? (step > 0 ? 0 : count - 1) : (current + step + count) % count;
      message.textContent = (current + 1) + ' / ' + count + ' eltérés';
      for (const body of bodies) {
        body.querySelector('.cmp-active')?.classList.remove('cmp-active');
        const mark = body.children[current];
        mark.classList.add('cmp-active');
        body.scrollTop = mark.offsetTop - body.clientHeight / 3;
      }
    }
    selects.forEach(select => select.addEventListener('change', compare));
    refresh.addEventListener('click', () => open());
    swap.addEventListener('click', () => {
      [selects[0].value, selects[1].value] = [selects[1].value, selects[0].value];
      compare();
    });
    types.forEach(button => button.addEventListener('click', () => {
      if (button.dataset.kind === kind) return;
      kind = button.dataset.kind;
      types.forEach(other => other.setAttribute('aria-pressed', String(button === other)));
      compare();
    }));
    highlight.addEventListener('change', () => columns.classList.toggle('show-common', highlight.checked));
    get('[data-prev]').addEventListener('click', () => move(-1));
    get('[data-next]').addEventListener('click', () => move(1));
    clear();
    return {open, clear};
  }

  window.MeetingComparison = Object.freeze({create});
})();

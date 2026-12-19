(function () {
  const I = window.I18N || {};
  const csrf = document.querySelector('meta[name="csrf"]').content;
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;   // textContent keeps AI output from injecting HTML
    return e;
  };

  async function post(url, body) {
    const r = await fetch(url, {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf},
      body: JSON.stringify(body),
    });
    let data = {};
    try { data = await r.json(); } catch (e) {}
    if (!r.ok) throw new Error(data.error || I.error);
    return data;
  }

  // ---- Ask AI
  $('ask-btn').addEventListener('click', async (ev) => {
    const btn = ev.currentTarget, out = $('answer');
    const question = $('question').value.trim();
    if (!question) return;
    btn.disabled = true; out.textContent = I.working;
    try { out.textContent = (await post('/api/ask', {question})).answer; }
    catch (e) { out.textContent = e.message; }
    btn.disabled = false;
  });

  // ---- Notes / flashcards / quiz
  const result = $('result');

  function addSaveButton(kind, content) {
    const btn = el('button', '', I.save);
    btn.style.marginTop = '12px';
    btn.addEventListener('click', async () => {
      const subject = $('subject');
      const title = subject.options[subject.selectedIndex].text + ': ' +
        ($('topic').value.trim() || $('material').value || kind);
      try { await post('/api/save', {kind, title, content}); btn.textContent = I.saved_ok; btn.disabled = true; }
      catch (e) { alert(e.message); }
    });
    result.appendChild(btn);
  }

  function renderNotes(data) {
    result.textContent = data.notes;
    addSaveButton('notes', data.notes);
  }

  function renderCards(data) {
    result.textContent = '';
    result.appendChild(el('p', 'muted', I.flip));
    const grid = el('div', 'cards');
    data.cards.forEach((c) => {
      const card = el('div', 'fc', c.front);
      let showingFront = true;
      card.addEventListener('click', () => {
        showingFront = !showingFront;
        card.textContent = showingFront ? c.front : c.back;
        card.classList.toggle('back', !showingFront);
      });
      grid.appendChild(card);
    });
    result.appendChild(grid);
    addSaveButton('flashcards', data.cards);
  }

  function renderQuiz(data, meta) {
    result.textContent = '';
    const blocks = data.questions.map((q, i) => {
      const box = el('div', 'q');
      box.appendChild(el('b', '', (i + 1) + '. ' + q.question));
      q.options.forEach((opt, j) => {
        const label = el('label');
        const radio = el('input'); radio.type = 'radio'; radio.name = 'q' + i; radio.value = j;
        label.appendChild(radio); label.appendChild(el('span', '', opt));
        box.appendChild(label);
      });
      result.appendChild(box);
      return box;
    });
    const check = el('button', '', I.check);
    const scoreLine = el('p');
    check.addEventListener('click', async () => {
      let score = 0;
      data.questions.forEach((q, i) => {
        const picked = document.querySelector('input[name="q' + i + '"]:checked');
        const ok = picked && Number(picked.value) === q.answer;
        if (ok) score++;
        blocks[i].classList.add(ok ? 'right' : 'wrong');
        if (q.explanation) blocks[i].appendChild(el('div', 'expl', q.explanation));
        blocks[i].querySelectorAll('input').forEach((r) => (r.disabled = true));
      });
      check.disabled = true;
      scoreLine.textContent = I.score + ': ' + score + '/' + data.questions.length;
      try { await post('/api/progress', {subject: meta.subject, topic: meta.topic, score, total: data.questions.length}); }
      catch (e) { /* progress not saved; quiz result still shown */ }
    });
    result.appendChild(check);
    result.appendChild(scoreLine);
    addSaveButton('quiz', data.questions);
  }

  document.querySelectorAll('.study').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const kind = btn.dataset.kind;
      const meta = {subject: $('subject').value, topic: $('topic').value.trim(),
                    material: $('material').value, count: Number($('count').value) || 6};
      document.querySelectorAll('.study').forEach((b) => (b.disabled = true));
      result.textContent = I.working;
      try {
        const data = await post('/api/' + kind, meta);
        if (kind === 'notes') renderNotes(data);
        else if (kind === 'flashcards') renderCards(data);
        else renderQuiz(data, meta);
      } catch (e) { result.textContent = e.message; }
      document.querySelectorAll('.study').forEach((b) => (b.disabled = false));
    });
  });
})();

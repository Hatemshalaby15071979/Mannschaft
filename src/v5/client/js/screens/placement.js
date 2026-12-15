/* Screen 13, Einstufung. A short placement test over A1–C2 drawn from the
   lessons' own glossaries: one question at a time, then an honest level
   estimate with the per-level breakdown. It is a placement hint, not a
   certificate. */

import { api } from '../api.js';
import { el, link, setPill, statusBlock, toast } from '../ui.js';

export async function render() {
  let payload;
  try {
    payload = await api.studyPlacement();
  } catch (error) {
    return statusBlock('Einstufung nicht erreichbar', error.message);
  }

  setPill('Einstufung');
  const root = el('section', { class: 'accent-karten' });
  root.append(
    el('h1', {}, 'Einstufung'),
    el('p', { class: 'lede' },
      'Achtzehn Fragen aus den Lektionen, drei pro Stufe. Der Test schätzt, wo du einsteigst — er ist kein Zertifikat.'),
  );

  const latest = payload.latest;
  if (latest) root.append(summaryBlock(latest));

  const stage = el('div', {});
  const start = el('button', { class: 'button primary', type: 'button' },
    latest ? 'Test wiederholen' : 'Test starten');
  const questions = payload.questions || [];
  start.addEventListener('click', () => {
    if (!questions.length) {
      toast('Keine Fragen verfügbar.');
      return;
    }
    start.disabled = true;
    startTest(stage, questions, start);
  });
  root.append(stage, el('div', { class: 'button-row' }, start));

  document.getElementById('screen').append(root);
  return { node: root };
}

function figure(value, label) {
  return el(
    'div',
    { class: 'figure-cell' },
    el('span', { class: 'figure-value' }, value),
    el('span', { class: 'figure-label' }, label),
  );
}

function summaryBlock(latest) {
  const perLevel = latest.per_level || [];
  return el(
    'div',
    { class: 'card' },
    el('p', { class: 'card-kind' }, 'Zuletzt'),
    el('p', {}, `Empfohlene Stufe: ${latest.level} — ${latest.score} von ${latest.total} richtig.`),
    perLevel.length
      ? el('div', { class: 'figures' },
          ...perLevel.map((row) => figure(`${row.correct}/${row.total}`, row.level)))
      : null,
  );
}

async function startTest(stage, questions, startButton) {
  const answers = {};
  let index = 0;

  async function showQuestion() {
    if (index >= questions.length) {
      stage.replaceChildren(el('p', { class: 'loading' }, 'Wird ausgewertet …'));
      try {
        const payload = await api.studyPlacementSubmit({ answers });
        showResult(stage, payload.result, startButton);
      } catch (error) {
        stage.replaceChildren(statusBlock('Auswertung fehlgeschlagen', error.message));
        startButton.disabled = false;
      }
      return;
    }

    const question = questions[index];
    const last = index === questions.length - 1;
    let chosen = answers[question.id] || '';
    const options = el('div', { class: 'placement-options' });
    const next = el('button', { class: 'button primary', type: 'button', disabled: !chosen },
      last ? 'Auswerten' : 'Weiter');

    for (const option of question.options) {
      const input = el('input', { type: 'radio', name: 'placement-answer', value: option });
      if (option === chosen) input.checked = true;
      input.addEventListener('change', () => {
        chosen = option;
        answers[question.id] = option;
        next.disabled = false;
      });
      options.append(el('label', { class: 'row' }, input, el('span', {}, option)));
    }

    next.addEventListener('click', () => {
      if (!chosen) return;
      answers[question.id] = chosen;
      index += 1;
      showQuestion();
    });

    const card = el('div', { class: 'card' },
      el('p', { class: 'card-progress' }, `${index + 1} von ${questions.length}`),
      el('p', { class: 'card-kind' }, `Stufe ${question.level}`),
      el('p', { class: 'card-prompt', lang: 'de' }, question.prompt),
      el('p', { class: 'muted' }, 'Was bedeutet das auf Englisch?'),
      options,
      el('div', { class: 'button-row' }, next),
    );
    stage.replaceChildren(card);
  }

  await showQuestion();
}

function showResult(stage, result, startButton) {
  const perLevel = result.per_level || [];
  const details = result.details || [];
  const card = el('div', { class: 'card' },
    el('p', { class: 'card-kind' }, 'Ergebnis'),
    el('h2', {}, `Empfohlene Stufe: ${result.level}`),
    el('p', {}, `${result.score} von ${result.total} richtig.`),
    el('p', { class: 'muted' },
      'Ein Einstufungshinweis aus dem Wortschatz der Lektionen, kein Zertifikat.'),
    perLevel.length
      ? el('div', { class: 'figures' },
          ...perLevel.map((row) => figure(`${row.correct}/${row.total}`, row.level)))
      : null,
  );
  if (details.length) {
    card.append(
      el('details', {},
        el('summary', {}, 'Antworten ansehen'),
        ...details.map((row) =>
          el('div', { class: 'row' },
            el('span', {}, row.prompt),
            el('span', { class: 'sub' },
              row.correct
                ? `richtig: ${row.expected}`
                : `deine Antwort: ${row.given || '—'} · richtig: ${row.expected}`))),
      ),
    );
  }
  card.append(
    el('div', { class: 'button-row' },
      link('#/library', 'Zur Bibliothek', 'button primary'),
      link('#/session', 'Wiederholung', 'button quiet')),
  );
  stage.replaceChildren(card);
  startButton.disabled = false;
  startButton.textContent = 'Test wiederholen';
}

/* Screen 12, Wiederholung. The daily session: what is due, what was wrong, and
   one step of practice at a time — a word to recall, a sentence to type from
   the audio, or a missing word in a real corpus sentence. The machine schedules;
   the learner judges every answer. */

import { api } from '../api.js';
import { el, link, setPill, statusBlock, toast } from '../ui.js';

/* Four buttons, four grades. The learner says how it went; the schedule follows. */
const GRADES = [
  { value: 0, label: 'Nochmal', hint: 'Nicht gewusst' },
  { value: 2, label: 'Schwer', hint: 'Nur mit Mühe' },
  { value: 3, label: 'Okay', hint: 'Gewusst' },
  { value: 5, label: 'Einfach', hint: 'Sofort gewusst' },
];

export async function render() {
  let plan;
  try {
    plan = await api.studyPlan();
  } catch (error) {
    return statusBlock('Wiederholung nicht erreichbar', error.message);
  }

  setPill('Wdh');
  const counts = plan.counts || {};
  const root = el('section', { class: 'accent-karten' });
  root.append(
    el('h1', {}, 'Wiederholung'),
    el('p', { class: 'lede' },
      'Was fällig ist, was neu kommt und was zuletzt falsch war — in einer Session.'),
    el('div', { class: 'figures' },
      figure(String(counts.due || 0), 'fällig'),
      figure(String(counts.new || 0), 'neu'),
      figure(String(counts.errors || 0), 'im Fehlerprotokoll'),
      figure(String(counts.learned || 0), 'gelernt'),
    ),
  );

  const stage = el('div', {});
  root.append(stage);

  const start = el('button', { class: 'button primary', type: 'button' }, 'Session starten');
  start.addEventListener('click', () => startSession(stage, start));
  root.append(el('div', { class: 'button-row' }, start));

  const errors = plan.errors || [];
  if (errors.length) {
    root.append(
      el('h2', { class: 'section-heading' }, 'Fehlerprotokoll'),
      el('p', { class: 'muted' },
        'Was zuletzt falsch war. Jede Zeile wartet, bis du sie wieder richtig beantwortest.'),
      el('div', { class: 'row-list' },
        ...errors.map((row) =>
          el('div', { class: 'row' },
            el('span', {}, row.prompt),
            el('span', { class: 'sub' }, row.expected)),
        ),
      ),
    );
  }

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

/* ------------------------------------------------------------------ session */

async function startSession(stage, startButton) {
  startButton.disabled = true;
  let payload;
  try {
    payload = await api.studyDue({ limit: 15 });
  } catch (error) {
    stage.replaceChildren(statusBlock('Session nicht erreichbar', error.message));
    return;
  }
  const items = payload.items || [];
  if (!items.length) {
    stage.replaceChildren(
      el('div', { class: 'card' },
        el('p', {}, 'Alles erledigt. Nichts ist fällig, es gibt keine neuen Karten.')),
    );
    startButton.disabled = false;
    return;
  }

  let index = 0;
  let right = 0;
  let wrong = 0;

  async function showNext() {
    if (index >= items.length) {
      stage.replaceChildren(
        el('div', { class: 'card' },
          el('h2', {}, 'Session fertig'),
          el('p', {}, `${right} richtig, ${wrong} falsch. Die falschen kommen heute zurück.`),
          el('div', { class: 'button-row' },
            link('#/', 'Zurück zu Heute', 'button primary'),
            link('#/progress', 'Fortschritt', 'button quiet'),
          ),
        ),
      );
      return;
    }
    const item = items[index];
    stage.replaceChildren(el('p', { class: 'card-progress' }, `${index + 1} von ${items.length}`));
    if (item.kind === 'dictation') {
      showDictation(item);
    } else if (item.kind === 'corpus') {
      showCorpus(item);
    } else {
      showRecall(item);
    }
  }

  async function graded(item, knewIt) {
    try {
      await api.studyGrade({ item_id: item.item_id, grade: knewIt ? 3 : 0 });
    } catch (error) {
      toast(error.message);
    }
    if (knewIt) right += 1;
    else wrong += 1;
    index += 1;
    await showNext();
  }

  function gradeRow(item) {
    const row = el('div', { class: 'button-row' });
    for (const grade of GRADES) {
      row.append(
        el('button', {
          class: grade.value === 3 ? 'button primary' : 'button quiet',
          type: 'button',
          title: grade.hint,
          onClick: () => graded(item, grade.value >= 3),
        }, grade.label),
      );
    }
    return row;
  }

  function showRecall(item) {
    const card = el('div', { class: 'card' },
      el('p', { class: 'card-kind' }, 'Wort'),
      el('p', { class: 'card-prompt', lang: 'de' }, item.front),
      el('p', { class: 'muted' },
        item.lesson_id ? `aus ${item.lesson_id}` : 'aus deinem Stapel'),
    );
    const reveal = el('button', { class: 'button', type: 'button' }, 'Antwort zeigen');
    reveal.addEventListener('click', () => {
      card.append(el('p', { class: 'card-answer' }, item.back || 'keine Übersetzung hinterlegt'));
      card.append(gradeRow(item));
      reveal.remove();
    });
    card.append(reveal);
    stage.append(card);
  }

  function showCorpus(item) {
    const lines = String(item.front || '').split('\n');
    const sentence = lines[0] || '';
    const gloss = lines.slice(1).join(' ').trim();
    const card = el('div', { class: 'card' },
      el('p', { class: 'card-kind' }, 'Lückentext'),
      el('p', { class: 'card-prompt', lang: 'de' }, sentence),
      gloss ? el('p', { class: 'muted' }, `Gesucht: ${gloss}`) : null,
      el('p', { class: 'muted' }, 'Schreibe das fehlende Wort.'),
    );
    const input = el('input', {
      type: 'text',
      class: 'card-tokens',
      placeholder: 'Fehlendes Wort …',
      'aria-label': 'Fehlendes Wort',
      autocomplete: 'off',
    });
    const check = el('button', { class: 'button primary', type: 'button' }, 'Prüfen');

    const submit = async () => {
      const given = input.value.trim();
      if (!given) {
        toast('Schreibe das Wort zuerst auf.');
        return;
      }
      check.disabled = true;
      try {
        const result = await api.studyCorpus({ item_id: item.item_id, given });
        card.append(
          el('p', { class: 'card-answer' },
            result.correct ? 'Richtig.' : (result.close ? 'Fast richtig.' : 'Falsch.')),
          el('p', { class: 'card-hint' }, `Richtig wäre: ${result.expected}`),
          gradeRow(item),
        );
        check.remove();
      } catch (error) {
        check.disabled = false;
        toast(error.message);
      }
    };

    check.addEventListener('click', submit);
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        submit();
      }
    });

    card.append(input, el('div', { class: 'button-row' }, check));
    stage.append(card);
  }

  function showDictation(item) {
    const card = el('div', { class: 'card' },
      el('p', { class: 'card-kind' }, 'Diktat'),
      el('p', { class: 'card-prompt' }, item.front),
      el('p', { class: 'muted' }, 'Hör den Satz und schreibe ihn auf.'),
    );
    const input = el('input', {
      type: 'text',
      class: 'card-tokens',
      placeholder: 'Satz hier eintippen …',
      'aria-label': 'Gehörter Satz',
      autocomplete: 'off',
    });
    const play = el('button', { class: 'button', type: 'button' }, 'Satz hören');
    const check = el('button', { class: 'button primary', type: 'button' }, 'Prüfen');
    const audio = new Audio();

    play.addEventListener('click', () => {
      if (!item.has_audio) {
        toast('Für diese Lektion gibt es kein Audio.');
        return;
      }
      audio.src = api.lineUrl(item.lesson_id, item.segment_id);
      audio.play().catch(() => toast('Der Satz lässt sich gerade nicht abspielen.'));
    });

    const submit = async () => {
      const given = input.value.trim();
      if (!given) {
        toast('Schreibe den Satz zuerst auf.');
        return;
      }
      check.disabled = true;
      try {
        const result = await api.studyDictation({
          lesson_id: item.lesson_id,
          segment_id: item.segment_id,
          given,
        });
        card.append(
          el('p', { class: 'card-answer' },
            result.correct ? 'Richtig.' : (result.close ? 'Fast richtig.' : 'Falsch.')),
          el('p', { class: 'card-hint' }, `Richtig wäre: ${result.expected}`),
          gradeRow(item),
        );
        check.remove();
        play.remove();
      } catch (error) {
        check.disabled = false;
        toast(error.message);
      }
    };

    check.addEventListener('click', submit);
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        submit();
      }
    });

    card.append(
      el('div', { class: 'button-row' }, play),
      input,
      el('div', { class: 'button-row' }, check),
    );
    stage.append(card);
  }

  await showNext();
}

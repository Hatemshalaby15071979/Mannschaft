/* Screen 16, Schreiben. Write a short text for a lesson and check it with
   deterministic local rules — no model, no network, no invented score. */

import { api } from '../api.js';
import { getDetail } from '../store.js';
import { el, setPill, statusBlock, toast } from '../ui.js';

const DRAFT_PREFIX = 'v6.writing.';

function draftKey(lessonId) {
  return `${DRAFT_PREFIX}${lessonId}`;
}

function readDraft(lessonId) {
  try {
    return localStorage.getItem(draftKey(lessonId)) || '';
  } catch {
    return '';
  }
}

function writeDraft(lessonId, text) {
  try {
    if (text) localStorage.setItem(draftKey(lessonId), text);
    else localStorage.removeItem(draftKey(lessonId));
  } catch {
    /* private mode — in-memory only */
  }
}

export async function render([id]) {
  let lessonsPayload;
  try {
    lessonsPayload = await api.lessons();
  } catch (error) {
    return statusBlock('Schreiben nicht erreichbar', error.message);
  }
  const lessons = lessonsPayload.lessons || [];
  if (!lessons.length) {
    return statusBlock('Keine Lektionen', 'Ohne Lektionen gibt es keine Schreibaufgabe.');
  }

  let lessonId = id || lessons[0].id;
  let lessonSummary = lessons.find((item) => item.id === lessonId);
  if (!lessonSummary) {
    lessonId = lessons[0].id;
    lessonSummary = lessons[0];
  }

  let detail;
  try {
    detail = await getDetail(lessonId);
  } catch (error) {
    return statusBlock('Lektion nicht erreichbar', error.message);
  }
  const lesson = detail.lesson;
  setPill(lesson.level || lessonSummary.level);

  const root = el('section', {},
    el('h1', {}, 'Schreiben'),
    el('p', { class: 'lede' },
      'Schreibe einen kurzen Text und lass ihn lokal nach festen Regeln prüfen — ohne Modell, ohne Netz.'),
  );

  const select = el('select', { 'aria-label': 'Lektion wählen' },
    ...lessons.map((item) =>
      el('option', { value: item.id }, `${item.level} · ${item.title ? item.title.de : item.id}`)),
  );
  select.value = lessonId;
  select.addEventListener('change', () => {
    location.hash = `#/writing/${select.value}`;
  });
  root.append(el('label', { class: 'writing-picker' }, 'Lektion ', select));

  const canDo = lesson.scene && lesson.scene.can_do_de ? lesson.scene.can_do_de : '';
  const glossary = (lesson.glossary || []).slice(0, 8);
  const promptCard = el('div', { class: 'card writing-prompt' },
    el('p', { class: 'card-kind' }, 'Schreibaufgabe'),
    el('h2', {}, lesson.title ? lesson.title.de : lessonId),
    canDo ? el('p', {}, canDo) : null,
    el('p', { class: 'muted' },
      'Schreibe 3–4 Sätze. Nutze mindestens zwei Wörter aus dem Glossar dieser Lektion.'),
  );
  if (glossary.length) {
    promptCard.append(
      el('div', { class: 'chip-row' },
        ...glossary.map((entry) =>
          el('span', { class: 'chip', title: entry.en || '' }, entry.de))),
    );
  }
  root.append(promptCard);

  const textarea = el('textarea', {
    class: 'writing-text',
    rows: '8',
    placeholder: 'Schreibe hier 3–4 Sätze …',
    'aria-label': 'Dein Text',
    lang: 'de',
  });
  textarea.value = readDraft(lessonId);
  textarea.addEventListener('input', () => writeDraft(lessonId, textarea.value));
  root.append(textarea);

  const result = el('div', { class: 'writing-result', 'aria-live': 'polite' });
  const check = el('button', { class: 'button primary', type: 'button' }, 'Prüfen');
  check.addEventListener('click', async () => {
    const text = textarea.value.trim();
    if (!text) {
      toast('Schreibe zuerst einen Text.');
      return;
    }
    check.disabled = true;
    try {
      const data = await api.writingCheck({ lesson_id: lessonId, text });
      result.replaceChildren(renderResult(data));
    } catch (error) {
      toast(error.message);
    } finally {
      check.disabled = false;
    }
  });
  root.append(el('div', { class: 'button-row' }, check), result);

  document.getElementById('screen').append(root);
  return { node: root };
}

function renderResult(data) {
  const passed = Boolean(data.passed);
  const open = (data.checks || []).filter((item) => !item.ok).length;
  const hits = (data.glossary_hits || []).length;
  return el('div', { class: 'card' },
    el('p', { class: 'card-kind' }, 'Ergebnis'),
    el('p', {}, passed
      ? 'Bestanden — alle Regeln erfüllt.'
      : `Noch ${open} ${open === 1 ? 'Regel' : 'Regeln'} offen.`),
    el('p', { class: 'muted' },
      `${data.word_count} Wörter, ${data.sentence_count} Sätze, ${hits} Lektionswörter getroffen.`),
    el('ul', { class: 'writing-checks' },
      ...(data.checks || []).map((item) =>
        el('li', { class: item.ok ? 'ok' : 'fail' },
          el('span', { class: item.ok ? 'badge ok' : 'badge' }, item.ok ? 'erfüllt' : 'offen'),
          el('span', { class: 'writing-check-label' }, item.label),
          el('span', { class: 'muted' }, item.detail),
        )),
    ),
  );
}

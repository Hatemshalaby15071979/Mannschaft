/* Screen 15, Fertigkeiten. The skill matrix: practice and accuracy per skill
   and CEFR level, derived on the server from recorded reviews and shadowing
   attempts. Empty cells stay a dash, never a fake zero. */

import { api } from '../api.js';
import { el, link, setPill, statusBlock } from '../ui.js';

function percent(rate) {
  return `${Math.round((rate || 0) * 100)} %`;
}

function cellText(cell) {
  if (!cell || !cell.attempts) return '–';
  return `${cell.correct}/${cell.attempts} · ${percent(cell.rate)}`;
}

export async function render() {
  let data;
  try {
    data = await api.studySkills();
  } catch (error) {
    return statusBlock('Fertigkeiten nicht erreichbar', error.message);
  }

  setPill('Matrix');
  const levels = data.levels || [];
  const skills = data.skills || [];
  const matrix = data.matrix || {};
  const totals = data.totals || {};

  const head = el('tr', {},
    el('th', { scope: 'col' }, 'Fertigkeit'),
    ...levels.map((level) => el('th', { scope: 'col' }, level)),
    el('th', { scope: 'col' }, 'Gesamt'),
  );
  const rows = skills.map((skill) =>
    el('tr', {},
      el('th', { scope: 'row' },
        skill.label,
        el('span', { class: 'muted' }, ` · ${skill.from}`)),
      ...levels.map((level) =>
        el('td', {}, cellText((matrix[skill.id] || {})[level]))),
      el('td', {}, cellText(totals[skill.id])),
    ),
  );
  const table = el('table', { class: 'skill-matrix' },
    el('caption', {}, 'Versuche: richtig/gesamt · Trefferquote'),
    el('thead', {}, head),
    el('tbody', {}, ...rows),
  );

  const root = el('section', {},
    el('h1', {}, 'Fertigkeiten'),
    el('p', { class: 'lede' },
      'Was du je Fertigkeit und Niveau geübt hast — gezählt aus deinen eigenen Wiederholungen und Shadowing-Versuchen.'),
  );

  if (!data.attempts) {
    root.append(
      el('div', { class: 'card' },
        el('p', {}, 'Noch keine Versuche. Sobald du eine Wiederholung oder ein Shadowing machst, füllt sich die Matrix.'),
        el('div', { class: 'button-row' },
          link('#/session', 'Zur Wiederholung', 'button primary'),
          link('#/library', 'Zur Bibliothek', 'button quiet'),
        ),
      ),
    );
  }

  root.append(
    table,
    el('p', { class: 'muted' },
      'Ein Diktat zählt für Hören und Schreiben, ein Lückentext für Lesen und Schreiben, Wortkarten für Lesen, Shadowing für Sprechen. Eine leere Zelle heißt: noch nicht geübt — nicht null Prozent.'),
  );

  document.getElementById('screen').append(root);
  return { node: root };
}

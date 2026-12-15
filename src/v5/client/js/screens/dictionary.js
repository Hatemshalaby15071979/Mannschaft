/* Screen 11, Wörterbuch. Local seed first (built from the 18 lessons' own
   glossaries, with source attribution), then clearly labelled outbound links.
   Each entry shows its gender/plural, the definite-article case table for nouns,
   real lesson sentences containing the word, and browser speech (de-DE). The app
   never scrapes or stores a dictionary page and never calls the network itself. */

import { api } from '../api.js';
import { el, link, statusBlock, toast } from '../ui.js';

const SUGGESTIONS = ['ich bin', 'hallo', 'Termin', 'Bescheid', 'obwohl'];

export async function render(_params, query) {
  const initial = (query && query.get('q')) || '';
  let payload;
  try {
    payload = await api.dict(initial);
  } catch (error) {
    return statusBlock('Wörterbuch nicht erreichbar', error.message);
  }

  const root = el('section', { class: 'accent-woerter' });
  root.append(
    el('h1', {}, 'Wort nachschlagen'),
    el('p', { class: 'mono-label' }, 'Wörterbuch, lokal zuerst'),
    el('p', { class: 'lede' },
      payload.count
        ? `${payload.count} Einträge aus den eigenen Lektionen. Erst lokal, dann Links zu DWDS, Wiktionary, Cambridge und Collins.`
        : 'Der lokale Bestand ist noch nicht erzeugt. Die Links funktionieren trotzdem.'),
    el('p', { class: 'muted' },
      'Wort und Beispiel lassen sich über die Stimmen deines Browsers vorlesen (de-DE); Mannschaft sendet nichts.'),
  );

  const input = el('input', {
    type: 'search',
    name: 'q',
    value: initial,
    placeholder: 'z. B. Bescheid, obwohl, ich bin …',
    'aria-label': 'Wort suchen',
    autocomplete: 'off',
  });
  const form = el('form', {
    class: 'dict-search',
    onSubmit: (event) => {
      event.preventDefault();
      const q = input.value.trim();
      location.hash = q ? `#/dict?q=${encodeURIComponent(q)}` : '#/dict';
    },
  },
    input,
    el('button', { type: 'submit', class: 'button' }, 'Suchen'),
  );
  root.append(form);

  if (!initial) {
    root.append(
      el('div', { class: 'chip-row' },
        ...SUGGESTIONS.map((word) =>
          link(`#/dict?q=${encodeURIComponent(word)}`, word, 'chip'))),
    );
  }

  const results = el('div', {});
  const local = payload.local || [];
  if (initial && !local.length) {
    results.append(
      el('p', { class: 'loading' },
        `„${initial}“ steht nicht im lokalen Bestand. Die Links unten sind der ehrliche nächste Schritt.`),
    );
  } else if (!initial) {
    results.append(el('h2', { class: 'section-heading' }, 'Bestand'),
      el('p', { class: 'muted' }, 'Erste Einträge, suche oben nach einem Wort.'));
  }

  for (const entry of local.slice(0, 30)) {
    results.append(entryCard(entry));
  }
  root.append(results);

  if (payload.links && payload.links.length) {
    root.append(
      el('h2', { class: 'section-heading' }, 'Extern nachschlagen'),
      el('div', { class: 'dict-links' },
        ...payload.links.map((item) =>
          el('a', { href: item.url, target: '_blank', rel: 'noopener noreferrer' },
            item.label,
            el('span', {}, item.note || '↗')))),
      el('p', { class: 'dict-source' },
        'Links öffnen die Seite des Anbieters. Es wird nichts heruntergeladen oder gespeichert.'),
    );
  }

  document.getElementById('screen').append(root);
  return { node: root };
}

function sourceLabel(source) {
  if (!source) return 'Lektionsglossar';
  return source.replace(/^v5 lesson glossary/i, 'Lektionsglossar');
}

function entryCard(entry) {
  const forms = entry.forms;
  const badges = [
    entry.pos ? el('span', { class: 'dict-pos' }, entry.pos) : null,
    forms ? el('span', { class: 'dict-pos' }, forms.gender) : null,
    entry.plural ? el('span', { class: 'dict-pos' }, `Plural: ${entry.plural}`) : null,
  ].filter(Boolean);
  return el('article', { class: 'dict-result', style: { marginBottom: '0.75rem' } },
    el('div', { style: { display: 'flex', gap: '0.5rem', alignItems: 'baseline', flexWrap: 'wrap' } },
      el('h2', {}, entry.de),
      ...badges,
    ),
    el('p', { class: 'dict-en' }, entry.en),
    entry.example_de ? el('p', { class: 'dict-example' }, entry.example_de) : null,
    entry.example_en ? el('p', { class: 'dict-example' }, entry.example_en) : null,
    entry.note_de ? el('p', { class: 'muted' }, entry.note_de) : null,
    el('div', { class: 'button-row' },
      el('button', {
        class: 'button quiet',
        type: 'button',
        onClick: () => speakText(entry.de),
      }, 'Wort hören'),
      entry.example_de
        ? el('button', {
          class: 'button quiet',
          type: 'button',
          onClick: () => speakText(entry.example_de),
        }, 'Beispiel hören')
        : null,
    ),
    forms ? formsBlock(forms) : null,
    entry.attestations && entry.attestations.length
      ? attestationBlock(entry.attestations)
      : null,
    el('p', { class: 'dict-source' },
      `Quelle: ${sourceLabel(entry.source)}, ${(entry.sources || [entry.source_lesson]).join(', ')}`),
    el('div', { class: 'button-row' },
      el('button', {
        class: 'button quiet',
        type: 'button',
        onClick: () => addToDeck(entry),
      }, 'Zum Wiederholungsdeck')),
  );
}

/* The seed carries der/die/das but no genitive or verb principal parts, so the
   table is the standard definite-article paradigm for the noun's gender — never
   an invented word form. */
function formsBlock(forms) {
  return el('details', { class: 'dict-forms' },
    el('summary', {}, `Fälle · ${forms.gender} (bestimmter Artikel)`),
    el('table', {},
      el('thead', {}, el('tr', {},
        el('th', { scope: 'col' }, 'Fall'),
        el('th', { scope: 'col' }, 'Singular'),
        el('th', { scope: 'col' }, 'Plural'),
      )),
      el('tbody', {}, ...forms.rows.map((row) =>
        el('tr', {},
          el('th', { scope: 'row' }, row.case),
          el('td', {}, row.singular),
          el('td', {}, row.plural),
        ))),
    ),
  );
}

function attestationBlock(rows) {
  return el('div', { class: 'dict-attest' },
    el('p', { class: 'mono-label' }, 'In den Lektionen'),
    el('ul', { class: 'dict-attest-list' },
      ...rows.map((row) =>
        el('li', {},
          el('a', { href: `#/lesson/${encodeURIComponent(row.lesson_id)}` }, row.text),
          el('span', { class: 'dict-source' },
            `${row.lesson_id}${row.segment_id && row.segment_id !== 'glossary' ? ` · ${row.segment_id}` : ''}`),
        )),
    ),
  );
}

function speakText(text) {
  if (!('speechSynthesis' in window)) {
    toast('Keine Browser-Sprachausgabe verfügbar.');
    return;
  }
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = 'de-DE';
  utterance.rate = 0.9;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
}

/* A word the learner wants to keep goes into the spaced-repetition deck, so it
   comes back on its own instead of being looked up again and forgotten. */
async function addToDeck(entry) {
  try {
    await api.studyAdd({ word: entry.de, meaning: entry.en });
    toast(`„${entry.de}“ liegt jetzt im Wiederholungsdeck.`);
  } catch (error) {
    toast(error.message);
  }
}

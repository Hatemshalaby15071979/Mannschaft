/* Screen 14, Shadowing. Listen to a lesson line, repeat it aloud, and let the
   browser's speech recognition (de-DE) compare what it heard with the line.
   Scoring reuses the dictation comparison via POST /api/study/shadow, which
   records the attempt for the skill matrix; a wrong attempt can be sent to the
   error log deliberately. When the browser has no SpeechRecognition the screen
   says so and falls back to honest self-assessment. */

import { api } from '../api.js';
import { getDetail, prefs } from '../store.js';
import { el, setPill, statusBlock, toast, typo } from '../ui.js';

export async function render([id]) {
  let detail;
  try {
    detail = await getDetail(id);
  } catch (error) {
    return statusBlock('Keine Lektion', error.message);
  }

  const lesson = detail.lesson;
  const rendered = Boolean(detail.timeline && detail.summary && detail.summary.rendered);
  const segments = (lesson.segments || []).filter(
    (segment) => segment.type === 'line' && String(segment.text || '').trim(),
  );
  setPill(lesson.level);
  if (!segments.length) {
    return statusBlock('Kein Shadowing', 'Diese Lektion hat keine gesprochenen Zeilen.');
  }

  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition || null;
  const audio = new Audio();
  let index = 0;
  let recognition = null;
  let disposed = false;

  const root = el('section', {});
  const progress = el('p', { class: 'card-progress' });
  const prompt = el('p', { class: 'card-prompt', lang: 'de' });
  const translation = el('p', { class: 'muted' });
  const resultBox = el('div', { 'aria-live': 'polite' });
  const hear = el('button', { class: 'button', type: 'button' }, 'Anhören');
  const speak = el('button', { class: 'button primary', type: 'button' }, 'Sprechen');
  const actions = el('div', { class: 'button-row' }, hear, Recognition ? speak : null);
  const nav = el('div', { class: 'button-row' });

  const card = el('div', { class: 'card' },
    el('p', { class: 'card-kind' }, 'Shadowing'),
    progress,
    prompt,
    translation,
    actions,
    resultBox,
  );

  root.append(
    el('h1', {}, `${lesson.title ? lesson.title.de : id}, Shadowing`),
    el('p', { class: 'lede' },
      'Hör den Satz, sprich ihn laut nach und lass den Browser vergleichen, was er versteht.'),
    el('p', { class: 'muted' },
      'Die Spracherkennung ist die Funktion deines Browsers (de-DE). Mannschaft selbst sendet nichts; je nach Browser kann die Erkennung online laufen.'),
    card,
    nav,
  );

  function current() {
    return segments[index];
  }

  function stopAll() {
    try {
      audio.pause();
      audio.removeAttribute('src');
    } catch {
      /* nothing playing */
    }
    if (recognition) {
      try {
        recognition.abort();
      } catch {
        /* already stopped */
      }
      recognition = null;
    }
    if ('speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        /* nothing speaking */
      }
    }
  }

  function speakText(text) {
    if (!('speechSynthesis' in window)) {
      toast('Keine Browser-Sprachausgabe verfügbar.');
      return;
    }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'de-DE';
    utterance.rate = Math.min(1, Math.max(0.6, prefs.rate || 0.9));
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }

  function playLine() {
    const segment = current();
    stopRecognitionOnly();
    if (rendered) {
      audio.src = api.lineUrl(id, segment.id);
      audio.playbackRate = prefs.rate || 1;
      audio.play().catch(() => speakText(segment.text));
    } else {
      speakText(segment.text);
    }
  }

  function stopRecognitionOnly() {
    if (recognition) {
      try {
        recognition.abort();
      } catch {
        /* already stopped */
      }
      recognition = null;
    }
  }

  function nextSentence() {
    index = (index + 1) % segments.length;
    if (index === 0) toast('Alle Sätze durch, noch eine Runde.');
    paint();
  }

  function prevSentence() {
    index = (index - 1 + segments.length) % segments.length;
    paint();
  }

  function paint() {
    stopAll();
    const segment = current();
    progress.textContent = `Satz ${index + 1} von ${segments.length}`;
    prompt.textContent = segment.text;
    translation.textContent =
      prefs.translations && segment.translation ? typo(segment.translation) : '';
    translation.hidden = !translation.textContent;
    resultBox.replaceChildren();

    if (Recognition) {
      resultBox.append(
        el('p', { class: 'muted' },
          'Tippe auf Sprechen und lies den Satz laut. Der Browser vergleicht, was er hört.'),
      );
      speak.disabled = false;
    } else {
      resultBox.append(
        el('p', { class: 'muted' },
          'Spracherkennung ist in diesem Browser nicht verfügbar. Hör zu, sprich laut nach und beurteile dich selbst.'),
        el('div', { class: 'button-row' },
          el('button', { class: 'button primary', type: 'button', onClick: nextSentence },
            'Gut gesprochen'),
          el('button', { class: 'button quiet', type: 'button', onClick: playLine },
            'Nochmal hören'),
        ),
      );
    }
    nav.replaceChildren(
      el('button', { class: 'button quiet', type: 'button', onClick: prevSentence }, 'Zurück'),
      el('button', { class: 'button quiet', type: 'button', onClick: nextSentence }, 'Weiter'),
    );
  }

  function startRecognition() {
    if (!Recognition) return;
    const segment = current();
    stopAll();
    resultBox.replaceChildren(el('p', { class: 'muted' }, 'Höre zu … sprich den Satz nach.'));
    speak.disabled = true;

    let handled = false;
    const rec = new Recognition();
    rec.lang = 'de-DE';
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.continuous = false;

    rec.onresult = (event) => {
      handled = true;
      const transcript = String(event.results?.[0]?.[0]?.transcript || '').trim();
      if (!transcript) {
        showRecognitionError('Nichts erkannt. Versuch es noch einmal.');
        return;
      }
      scoreAttempt(segment, transcript);
    };
    rec.onerror = (event) => {
      handled = true;
      const code = event && event.error;
      let message = 'Die Spracherkennung hat nicht funktioniert.';
      if (code === 'not-allowed' || code === 'service-not-allowed') {
        message = 'Mikrofon nicht erlaubt. Erlaube den Zugriff und versuch es noch einmal.';
      } else if (code === 'no-speech') {
        message = 'Nichts gehört. Sprich näher am Mikrofon und versuch es noch einmal.';
      } else if (code === 'network') {
        message = 'Die Spracherkennung des Browsers ist gerade nicht erreichbar.';
      } else if (code) {
        message = `Spracherkennung: ${code}`;
      }
      showRecognitionError(message);
    };
    rec.onend = () => {
      if (recognition === rec) recognition = null;
      if (!handled && !disposed) speak.disabled = false;
    };

    recognition = rec;
    try {
      rec.start();
    } catch {
      showRecognitionError('Die Spracherkennung konnte nicht starten.');
    }
  }

  function showRecognitionError(message) {
    if (disposed) return;
    speak.disabled = false;
    resultBox.replaceChildren(
      el('p', { class: 'card-hint' }, message),
      el('div', { class: 'button-row' },
        el('button', { class: 'button primary', type: 'button', onClick: startRecognition },
          'Nochmal sprechen'),
        el('button', { class: 'button quiet', type: 'button', onClick: nextSentence },
          'Überspringen'),
      ),
    );
  }

  async function scoreAttempt(segment, transcript) {
    let result;
    try {
      result = await api.studyShadow({
        lesson_id: id,
        segment_id: segment.id,
        given: transcript,
      });
    } catch (error) {
      showRecognitionError(error.message);
      return;
    }
    if (disposed) return;
    speak.disabled = false;
    const pct = Math.round((result.similarity || 0) * 100);
    const label = result.correct ? 'Sehr gut.' : (result.close ? 'Fast richtig.' : 'Noch nicht ganz.');
    const row = el('div', { class: 'button-row' },
      el('button', { class: 'button primary', type: 'button', onClick: nextSentence },
        index === segments.length - 1 ? 'Fertig' : 'Weiter'),
      el('button', { class: 'button quiet', type: 'button', onClick: startRecognition },
        'Nochmal sprechen'),
    );
    if (!result.correct) {
      const log = el('button', { class: 'button quiet', type: 'button' }, 'In den Fehlerlog');
      log.addEventListener('click', async () => {
        log.disabled = true;
        try {
          await api.studyError({
            kind: 'shadow',
            prompt: segment.text,
            expected: result.expected,
            given: transcript,
            lesson_id: id,
            segment_id: segment.id,
          });
          log.textContent = 'Im Fehlerprotokoll';
          toast('In den Fehlerlog geschrieben.');
        } catch (error) {
          log.disabled = false;
          toast(error.message);
        }
      });
      row.append(log);
    }
    resultBox.replaceChildren(
      el('p', { class: 'card-answer' }, label),
      el('p', { class: 'card-hint' }, `Erkannt: ${transcript} · Übereinstimmung ${pct} %`),
      el('p', { class: 'card-hint' }, `So lautet der Satz: ${result.expected}`),
      row,
    );
  }

  hear.addEventListener('click', playLine);
  if (Recognition) speak.addEventListener('click', startRecognition);

  paint();
  document.getElementById('screen').append(root);
  return {
    node: root,
    cleanup() {
      disposed = true;
      stopAll();
    },
  };
}

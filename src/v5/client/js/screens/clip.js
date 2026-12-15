/* Screen 9, Clip. One recommended video for this lesson, embedded from the
   privacy-enhanced host. Never autoplays; the user presses play. If the corpus
   has no suitable clip the screen says so and points at the rendered audio.
   The video needs internet; offline the screen swaps the embed for the clip's
   local transcript (readable and spoken via browser de-DE speech), so the
   corpus text stays usable without downloading or re-hosting the video. */

import { api } from '../api.js';
import { getDetail } from '../store.js';
import { el, link, setPill, statusBlock, toast } from '../ui.js';

function embedFor(pick) {
  const start = Math.floor(pick.start_s);
  const end = Math.floor(pick.end_s);
  return `https://www.youtube-nocookie.com/embed/${pick.video_id}?start=${start}&end=${end}&rel=0`;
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

export async function render([id]) {
  let media;
  let detail = null;
  try {
    [media, detail] = await Promise.all([
      api.media(id),
      Promise.resolve(getDetail(id)).catch(() => null),
    ]);
  } catch (error) {
    return statusBlock('Kein Video', error.message);
  }

  if (detail) setPill(detail.lesson.level);
  const title = detail ? detail.lesson.title.de : id;

  const root = el('section', { class: 'accent-video' });
  root.append(
    el('h1', {}, title),
    el('p', { class: 'mono-label' }, 'Video, ein Clip ohne Autoplay'),
  );

  if (!media.primary) {
    root.append(
      el('div', { class: 'clip-frame is-empty' },
        el('p', {},
          el('strong', {}, 'Kein passender freier Clip gefunden. '),
          'Die App nutzt dein gerendertes Audio, das ist ehrlicher als ein unpassendes Video.'),
      ),
      el('div', { class: 'button-row' },
        link(`#/play/${id}`, 'Gerendertes Audio hören'),
        link(`#/lesson/${id}`, 'Zur Lektion', 'button quiet'),
      ),
    );
    document.getElementById('screen').append(root);
    return { node: root };
  }

  let selected = media.primary;
  let offline = typeof navigator !== 'undefined' && navigator.onLine === false;
  const transcripts = media.transcripts || {};

  const frame = el('div', { class: 'clip-frame' });
  root.append(frame);

  const watchLink = el('a', { target: '_blank', rel: 'noopener noreferrer' }, 'Auf YouTube ansehen ↗');
  root.append(
    el('div', { class: 'clip-actions' },
      watchLink,
      link(`#/cards/${id}`, 'Karten üben', 'button quiet'),
      link(`#/play/${id}`, 'Audio hören', 'button quiet'),
    ),
  );

  const note = el('div', { class: 'clip-note' });
  root.append(note);

  const transcriptBox = el('div', { class: 'clip-transcript' });
  root.append(transcriptBox);

  function paintFrame() {
    frame.replaceChildren();
    frame.classList.toggle('is-offline', offline);
    if (offline) {
      frame.append(
        el('div', { class: 'clip-offline' },
          el('p', {},
            el('strong', {}, 'Offline. '),
            'Das Video braucht Internet und wird nicht zwischengespeichert.'),
          el('p', { class: 'muted' },
            'Das Transkript dieses Clips liegt lokal — lies es unten oder lass es vorlesen.'),
        ),
      );
      return;
    }
    frame.append(
      el('iframe', {
        src: embedFor(selected),
        title: `Video zur Lektion ${title}`,
        loading: 'lazy',
        allow: 'accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture',
        allowfullscreen: true,
        referrerpolicy: 'strict-origin-when-cross-origin',
      }),
    );
  }

  function paintNote() {
    note.replaceChildren();
    note.append(el('p', {}, selected.reason || 'Empfohlener Clip für diese Lektion.'));
    if (media.relevance && media.relevance.level_gap > 0) {
      note.append(
        el('p', {},
          el('strong', {}, `Niveau-Abstand ${media.relevance.level_gap}: `),
          'Der Korpus hat keinen Clip auf genau diesem Niveau. Der Clip ist als Material gedacht, nicht als Prüfung.'),
      );
    }
  }

  function paintTranscript() {
    transcriptBox.replaceChildren();
    const text = transcripts[selected.clip_id] || '';
    if (!text) return;
    const listen = el('button', { class: 'button quiet', type: 'button' }, 'Vorlesen');
    listen.addEventListener('click', () => speakText(text));
    transcriptBox.append(
      el('h2', {}, 'Transkript des Clips'),
      el('p', { class: 'clip-transcript-text', lang: 'de' }, text),
      listen,
    );
  }

  function paintAll() {
    watchLink.href = `https://www.youtube.com/watch?v=${selected.video_id}&t=${Math.floor(selected.start_s)}s`;
    paintFrame();
    paintNote();
    paintTranscript();
  }

  function goOffline() {
    offline = true;
    paintFrame();
  }

  function goOnline() {
    offline = false;
    paintFrame();
  }

  window.addEventListener('offline', goOffline);
  window.addEventListener('online', goOnline);
  paintAll();

  if (media.alternates && media.alternates.length) {
    const list = el('ul', { class: 'row-list' });
    for (const alt of media.alternates) {
      list.append(
        el('li', {},
          el('button', {
            type: 'button',
            class: 'button quiet',
            onClick: () => {
              selected = alt;
              paintAll();
            },
          }, 'Anderer Clip'),
          ` ${Math.floor(alt.start_s)} bis ${Math.floor(alt.end_s)} s`,
        ),
      );
    }
    root.append(el('h2', {}, 'Alternativen'), list);
  }

  /* Fire-and-forget: the clip event is additive, never a reason to fail. */
  api
    .event({
      lesson_id: id,
      event: 'clip_opened',
      detail: { clip_id: selected.clip_id, video_id: selected.video_id },
    })
    .catch(() => {});

  document.getElementById('screen').append(root);
  return {
    node: root,
    cleanup: () => {
      window.removeEventListener('offline', goOffline);
      window.removeEventListener('online', goOnline);
      if ('speechSynthesis' in window) {
        try {
          window.speechSynthesis.cancel();
        } catch {
          /* nothing speaking */
        }
      }
    },
  };
}

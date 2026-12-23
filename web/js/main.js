// Controller: wires the DOM to the API. State lives in one small object.
import { fetchImage, getHealth, getModels, saveImage, startJob, waitForJob } from './api.js';
import { setupDictation } from './dictation.js';
import { h } from './dom.js';
import { setupGallery } from './gallery.js';
import { blobToPngDataUrl, photoToPngDataUrl } from './photo.js';
import { DURATIONS, VIDEO_FORMATS, renderVideoOptions } from './video.js';

const $ = (id) => document.getElementById(id);

const FORMATS = [
  { label: '1:1', w: 1024, h: 1024 },
  { label: '3:2', w: 1536, h: 1024 },
  { label: '2:3', w: 1024, h: 1536 },
  { label: '16:9', w: 1344, h: 768 },
  { label: '9:16', w: 768, h: 1344 },
];

const EXAMPLES = [
  'Portrait of an elderly fisherman, overcast light, 85mm photograph, natural skin texture',
  'A quiet street in Montréal after snowfall, early morning, long shadows, 35mm film',
  'Product photo of a ceramic mug on a walnut table, soft window light, shallow depth of field',
];

const state = {
  mode: 'image', // 'image' | 'video'
  seconds: DURATIONS[0],
  videoFormat: VIDEO_FORMATS[0],
  model: 'fast',
  format: FORMATS[0],
  photo: null, // PNG data URL or null
  original: null, // first photo of an edit chain, kept so a bad edit can be undone
  busy: false,
  current: null, // { blob, url, seed, caption }
};

// ---------- setup ----------
function renderFormats() {
  const scale = 20 / 1536;
  $('formats').replaceChildren(...FORMATS.map((f, i) => h('div', { class: 'format' }, [
    h('input', { type: 'radio', name: 'format', id: `fmt${i}`, value: String(i), checked: i === 0 }),
    h('label', { for: `fmt${i}` }, [h('i', { style: `width:${f.w * scale}px;height:${f.h * scale}px` }), f.label]),
  ])));
  $('formats').onchange = (e) => { state.format = FORMATS[Number(e.target.value)]; };
}

async function renderModels() {
  const models = await getModels();
  $('models').replaceChildren(...Object.entries(models).map(([key, m], i) => h('div', { class: 'choice' }, [
    h('input', { type: 'radio', name: 'model', id: `mdl-${key}`, value: key, checked: i === 0 }),
    h('label', { for: `mdl-${key}` }, [h('b', {}, [m.label]), h('span', {}, [m.detail])]),
  ])));
  $('models').onchange = (e) => { state.model = e.target.value; syncVisibility(); };
  state.model = Object.keys(models)[0];
  state.modelLabels = Object.fromEntries(Object.entries(models).map(([k, m]) => [k, m.label]));
}

function renderExamples() {
  $('examples').replaceChildren(...EXAMPLES.map((text) => h('li', {}, [h('button', { type: 'button' }, [text])])));
  $('examples').onclick = (e) => {
    const btn = e.target.closest('button');
    if (!btn) return;
    $('prompt').value = btn.textContent;
    $('prompt').focus();
  };
}

function syncVisibility() {
  const video = state.mode === 'video';
  const editing = state.photo !== null && !video;
  $('videoSection').classList.toggle('hidden', !video);
  $('modelSection').classList.toggle('hidden', video);
  $('negSection').classList.toggle('hidden', video || editing || state.model === 'fast');
  $('formatSection').classList.toggle('hidden', video || editing);
  $('editNote').classList.toggle('hidden', !editing);
  const hasOriginal = editing && state.original !== null && state.original !== state.photo;
  $('originalBar').classList.toggle('hidden', !hasOriginal);
  if (hasOriginal) $('originalThumb').src = state.original;
  $('go').textContent = video ? 'Générer la vidéo' : 'Générer';
  $('prompt').placeholder = video
    ? 'Décris le mouvement, en anglais : ex. the camera slowly pushes in, her hair moves in the wind.'
    : "Décris l'image, de préférence en anglais, ou dicte-la avec le micro.";
}

async function refreshHealth() {
  const el = $('health');
  const up = await getHealth().then((h) => h.comfy).catch(() => false);
  el.className = `health ${up ? 'up' : 'down'}`;
  el.lastElementChild.textContent = up ? 'ComfyUI prêt' : 'ComfyUI hors ligne';
}

// ---------- photo input ----------
async function setPhoto(file) {
  try {
    state.photo = await photoToPngDataUrl(file);
    state.original = state.photo;
  } catch (err) {
    return setStatus(err.message, true);
  }
  $('preview').src = state.photo;
  $('preview').classList.remove('hidden');
  $('dropIdle').classList.add('hidden');
  $('clear').classList.remove('hidden');
  syncVisibility();
}

function clearPhoto() {
  state.photo = null;
  state.original = null;
  $('file').value = '';
  $('preview').classList.add('hidden');
  $('clear').classList.add('hidden');
  $('dropIdle').classList.remove('hidden');
  syncVisibility();
}

function bindPhotoEvents() {
  const drop = $('drop');
  drop.onclick = (e) => { if (e.target !== $('clear')) $('file').click(); };
  drop.onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('file').click(); } };
  $('file').onchange = (e) => setPhoto(e.target.files[0]);
  $('clear').onclick = (e) => { e.stopPropagation(); clearPhoto(); };
  for (const ev of ['dragenter', 'dragover']) drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add('over'); });
  for (const ev of ['dragleave', 'drop']) drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove('over'); });
  drop.addEventListener('drop', (e) => setPhoto(e.dataTransfer.files[0]));
  window.addEventListener('paste', (e) => {
    const file = [...(e.clipboardData?.files ?? [])].find((f) => f.type.startsWith('image/'));
    if (file) setPhoto(file);
  });
}

// ---------- reuse an output as the next input ----------
async function usePhoto(blob, { keepOriginal = false } = {}) {
  try {
    state.photo = await blobToPngDataUrl(blob);
    if (!keepOriginal || state.original === null) state.original = state.photo;
  } catch (err) {
    return setStatus(err.message, true);
  }
  $('preview').src = state.photo;
  $('preview').classList.remove('hidden');
  $('dropIdle').classList.add('hidden');
  $('clear').classList.remove('hidden');
  syncVisibility();
  setStatus('Image placée en photo de départ. Décris ce qu\'il faut changer.');
  $('prompt').focus();
}

// ---------- output ----------
function setStatus(text, isError = false) {
  const el = $('exif');
  el.textContent = text;
  el.classList.toggle('error', isError);
}

function setWorking(on, text = '', note = '') {
  $('working').classList.toggle('hidden', !on);
  $('workingText').textContent = text;
  $('workingNote').textContent = note;
}

function dimensionsOf(url) {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(`${img.naturalWidth} × ${img.naturalHeight}`);
    img.onerror = () => resolve('');
    img.src = url;
  });
}

function showImage(item, { animate }) {
  state.current = item;
  const isVideo = item.kind === 'video';
  $('invite').classList.add('hidden');
  $('print').classList.remove('hidden');
  $('print').classList.remove('develop');
  $('result').classList.toggle('hidden', isVideo);
  $('resultVideo').classList.toggle('hidden', !isVideo);
  if (isVideo) {
    $('resultVideo').src = item.url;
    $('resultVideo').play().catch(() => {});
  } else {
    $('resultVideo').pause();
    $('result').src = item.url;
    if (animate) { void $('print').offsetWidth; $('print').classList.add('develop'); }
  }
  $('download').disabled = false;
  $('copy').disabled = $('reuse').disabled = isVideo;
  setStatus(item.caption);
  for (const btn of $('sheet').children) btn.setAttribute('aria-current', String(btn.dataset.url === item.url));
}

function addToSheet(item) {
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.dataset.url = item.url;
  btn.title = item.caption;
  btn.append(item.kind === 'video'
    ? h('video', { src: item.url, muted: true, preload: 'metadata', style: 'width:44px;height:44px;object-fit:cover;display:block' })
    : h('img', { src: item.url, alt: 'Image précédente' }));
  btn.onclick = () => showImage(item, { animate: false });
  $('sheet').prepend(btn);
}

// ---------- generation ----------
// The model has no memory: the app keeps the original and attaches it when the prompt asks for it.
const ORIGINAL_WORDS = /\b(original|originale|originaux|d'origine|initiale?|premi[eè]re photo|first photo|first image)\b/i;

function wantsOriginal(video) {
  if (video || state.original === null || state.original === state.photo) return false;
  return ORIGINAL_WORDS.test($('prompt').value);
}

function buildPayload() {
  const seed = $('seed').value.trim();
  const video = state.mode === 'video';
  const format = video ? state.videoFormat : state.format;
  return {
    kind: state.mode,
    seconds: state.seconds,
    prompt: $('prompt').value.trim(),
    model: state.model,
    negative: video ? '' : $('neg').value,
    width: format.w,
    height: format.h,
    seed: seed === '' ? null : Number(seed),
    image: state.photo,
    reference: wantsOriginal(video) ? state.original : null,
  };
}

async function generate() {
  if (state.busy) return;
  const payload = buildPayload();
  if (!payload.prompt) { setStatus('Écris un prompt avant de générer.', true); $('prompt').focus(); return; }

  state.busy = true;
  $('go').disabled = true;
  const video = payload.kind === 'video';
  const verb = video ? 'Vidéo en cours de génération' : state.photo ? 'Retouche en cours' : 'Génération en cours';
  setWorking(true, verb);
  setStatus('Envoi à ComfyUI…');
  const t0 = performance.now();
  try {
    if (payload.reference) setStatus('Photo originale jointe comme référence…');
    const { id, seed } = await startJob(payload);
    const done = await waitForJob(id, (s) => {
      const minutes = Math.floor(s / 60);
      const elapsed = minutes ? `${minutes} min ${Math.round(s % 60)} s` : `${Math.round(s)} s`;
      setWorking(true, verb, s > 25 && !video ? 'Le premier lancement charge le modèle en mémoire, c\'est plus long.' : elapsed);
    });
    const blob = await fetchImage(done);
    const url = URL.createObjectURL(blob);
    const seconds = ((performance.now() - t0) / 1000).toFixed(1);
    const dims = video ? `${payload.width} × ${payload.height}` : await dimensionsOf(url);
    const mode = video ? `Vidéo ${payload.seconds} s` : (state.photo ? 'Retouche ' : '') + state.modelLabels[state.model];
    const item = { blob, url, seed, kind: payload.kind, caption: `${dims}  ·  ${mode}  ·  seed ${seed}  ·  ${seconds} s` };
    addToSheet(item);
    showImage(item, { animate: true });
  } catch (err) {
    setStatus(err.message, true);
  } finally {
    state.busy = false;
    $('go').disabled = false;
    setWorking(false);
  }
}

async function download() {
  const btn = $('download');
  btn.disabled = true;
  try {
    const ext = state.current.kind === 'video' ? 'mp4' : 'png';
    const path = await saveImage(state.current.blob, state.current.seed, ext);
    setStatus(`Enregistrée : ${path}`);
  } catch (err) {
    setStatus(err.message, true);
  } finally {
    btn.disabled = false;
  }
}

async function copy() {
  const btn = $('copy');
  try {
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': state.current.blob })]);
    btn.textContent = 'Copiée';
  } catch {
    btn.textContent = 'Copie impossible';
  }
  setTimeout(() => { btn.textContent = 'Copier'; }, 1600);
}

// ---------- boot ----------
renderFormats();
renderVideoOptions({
  durations: $('durations'),
  formats: $('videoFormats'),
  onDuration: (s) => { state.seconds = s; },
  onFormat: (f) => { state.videoFormat = f; },
});
$('modes').onchange = (e) => { state.mode = e.target.value; syncVisibility(); };
renderExamples();
bindPhotoEvents();
renderModels().then(syncVisibility).catch((err) => setStatus(err.message, true));
refreshHealth();
setInterval(refreshHealth, 10000);

setupDictation({
  button: $('mic'),
  label: $('micText'),
  translate: $('translate'),
  onText: (text) => {
    const prompt = $('prompt');
    prompt.value = prompt.value.trim() ? `${prompt.value.trim()} ${text}` : text;
    prompt.focus();
    setStatus('Dictée ajoutée au prompt. Relis-la, puis génère.');
  },
  onError: (message) => setStatus(message, true),
});

// ---------- tabs ----------
const gallery = setupGallery({
  onStatus: (message, isError) => setStatus(message, isError),
  onUseAsPhoto: async (blob) => { selectTab('create'); await usePhoto(blob); },
});

function selectTab(name) {
  const isGallery = name === 'gallery';
  $('createView').classList.toggle('hidden', isGallery);
  $('galleryView').classList.toggle('hidden', !isGallery);
  $('tabCreate').classList.toggle('on', !isGallery);
  $('tabGallery').classList.toggle('on', isGallery);
  $('tabCreate').setAttribute('aria-selected', String(!isGallery));
  $('tabGallery').setAttribute('aria-selected', String(isGallery));
  if (isGallery) gallery.refresh();
}
$('tabCreate').onclick = () => selectTab('create');
$('tabGallery').onclick = () => selectTab('gallery');

$('form').addEventListener('submit', (e) => { e.preventDefault(); generate(); });
window.addEventListener('keydown', (e) => { if (e.ctrlKey && e.key === 'Enter') generate(); });
$('download').onclick = download;
$('reuse').onclick = () => usePhoto(state.current.blob, { keepOriginal: true });
$('restoreOriginal').onclick = () => {
  state.photo = state.original;
  $('preview').src = state.photo;
  syncVisibility();
  setStatus('Photo originale restaurée. Relance une retouche à partir d\'elle.');
};
$('copy').onclick = copy;

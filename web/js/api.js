// Network layer: the only module that talks to the local server.

async function request(url, options) {
  const res = await fetch(url, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `Erreur ${res.status}`);
  return body;
}

export const getModels = () => request('/api/models');
export const getHealth = () => request('/api/health');

export const startJob = (payload) =>
  request('/api/generate', { method: 'POST', body: JSON.stringify(payload) });

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Polls until the job finishes; calls onTick(seconds) each round. Resolves with {file, sub}. */
export async function waitForJob(id, onTick) {
  const started = performance.now();
  for (;;) {
    await sleep(800);
    const job = await request(`/api/status?id=${encodeURIComponent(id)}`);
    if (job.state === 'error') throw new Error(job.detail);
    onTick((performance.now() - started) / 1000);
    if (job.state === 'done') return job;
  }
}

export async function fetchImage({ file, sub, type }) {
  const res = await fetch(`/api/image?file=${encodeURIComponent(file)}&sub=${encodeURIComponent(sub)}&type=${encodeURIComponent(type)}`);
  if (!res.ok) throw new Error("L'image n'a pas pu être récupérée.");
  return res.blob();
}

/** The only call that writes an image to disk. Resolves with the saved path. */
export async function saveImage(blob, seed, ext = 'png') {
  const res = await fetch(`/api/save?seed=${encodeURIComponent(seed)}&ext=${ext}`, { method: 'POST', body: blob });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `Erreur ${res.status}`);
  return body.path;
}

export const listGallery = () => request('/api/gallery');
export const galleryFileUrl = (name) => `/api/gallery/file?name=${encodeURIComponent(name)}`;
export const deleteGalleryImage = (name) =>
  request(`/api/gallery?name=${encodeURIComponent(name)}`, { method: 'DELETE' });
export const openGalleryFolder = () => request('/api/gallery/open', { method: 'POST' });

// Gallery tab: a view of the save folder. Browse, enlarge, copy, delete, open in Explorer.
import { deleteGalleryImage, galleryFileUrl, listGallery, openGalleryFolder } from './api.js';
import { h } from './dom.js';

const $ = (id) => document.getElementById(id);
const CONFIRM_WINDOW_MS = 4000;
const isVideo = (name) => /\.(mp4|webm)$/i.test(name);

const formatSize = (bytes) => (bytes >= 1e6 ? `${(bytes / 1e6).toFixed(1)} Mo` : `${Math.max(1, Math.round(bytes / 1e3))} Ko`);
const formatDate = (epoch) => new Date(epoch * 1000).toLocaleString('fr-CA', { dateStyle: 'medium', timeStyle: 'short' });

export function setupGallery({ onStatus, onUseAsPhoto }) {
  let items = [];
  let folder = '';
  let index = -1;
  let confirmTimer = null;

  function renderInfo() {
    const total = items.reduce((sum, i) => sum + i.size, 0);
    $('galleryInfo').textContent = items.length
      ? `${items.length} image${items.length > 1 ? 's' : ''} · ${formatSize(total)} · ${folder}`
      : folder;
    $('galleryEmpty').classList.toggle('hidden', items.length > 0);
  }

  function renderGrid() {
    $('galleryGrid').replaceChildren(...items.map((item, i) => {
      const media = isVideo(item.name)
        ? [h('video', { src: galleryFileUrl(item.name), muted: true, preload: 'metadata' }), h('span', { class: 'badge' }, ['vidéo'])]
        : [h('img', { src: galleryFileUrl(item.name), alt: item.name, loading: 'lazy' })];
      const card = h('button', { type: 'button', class: 'card', title: `${item.name} · ${formatDate(item.modified)}` }, media);
      card.onclick = () => openViewer(i);
      return card;
    }));
  }

  async function refresh() {
    try {
      const data = await listGallery();
      items = data.items;
      folder = data.folder;
      renderGrid();
      renderInfo();
    } catch (err) {
      onStatus(err.message, true);
    }
  }

  // ---- viewer
  function resetDeleteButton() {
    clearTimeout(confirmTimer);
    $('viewerDelete').textContent = 'Supprimer';
    $('viewerDelete').classList.remove('confirm');
  }

  function showAt(i) {
    index = (i + items.length) % items.length;
    const item = items[index];
    resetDeleteButton();
    const video = isVideo(item.name);
    $('viewerImg').classList.toggle('hidden', video);
    $('viewerVideo').classList.toggle('hidden', !video);
    $('viewerVideo').pause();
    if (video) {
      $('viewerVideo').src = galleryFileUrl(item.name);
      $('viewerVideo').play().catch(() => {});
    } else {
      $('viewerImg').src = galleryFileUrl(item.name);
      $('viewerImg').alt = item.name;
    }
    $('viewerCopy').disabled = $('viewerReuse').disabled = video;
    $('viewerInfo').textContent = `${item.name}  ·  ${formatDate(item.modified)}  ·  ${formatSize(item.size)}`;
    const many = items.length > 1;
    $('viewerPrev').disabled = $('viewerNext').disabled = !many;
  }

  function openViewer(i) {
    showAt(i);
    if (!$('viewer').open) $('viewer').showModal();
  }

  function closeViewer() {
    $('viewerVideo').pause();
    resetDeleteButton();
    $('viewer').close();
  }

  async function removeCurrent() {
    const button = $('viewerDelete');
    if (!button.classList.contains('confirm')) {
      button.textContent = 'Confirmer la suppression';
      button.classList.add('confirm');
      confirmTimer = setTimeout(resetDeleteButton, CONFIRM_WINDOW_MS);
      return;
    }
    const { name } = items[index];
    try {
      await deleteGalleryImage(name);
    } catch (err) {
      return onStatus(err.message, true);
    }
    items = items.filter((_, i) => i !== index);
    renderGrid();
    renderInfo();
    if (items.length === 0) closeViewer();
    else showAt(Math.min(index, items.length - 1));
    refresh();
  }

  async function copyCurrent() {
    const button = $('viewerCopy');
    try {
      const blob = await (await fetch(galleryFileUrl(items[index].name))).blob();
      await navigator.clipboard.write([new ClipboardItem({ [blob.type]: blob })]);
      button.textContent = 'Copiée';
    } catch {
      button.textContent = 'Copie impossible';
    }
    setTimeout(() => { button.textContent = 'Copier'; }, 1600);
  }

  $('galleryRefresh').onclick = refresh;
  $('galleryOpen').onclick = () => openGalleryFolder().catch((err) => onStatus(err.message, true));
  $('viewerClose').onclick = closeViewer;
  $('viewerPrev').onclick = () => showAt(index - 1);
  $('viewerNext').onclick = () => showAt(index + 1);
  $('viewerDelete').onclick = removeCurrent;
  $('viewerCopy').onclick = copyCurrent;
  $('viewerReuse').onclick = async () => {
    const blob = await (await fetch(galleryFileUrl(items[index].name))).blob();
    closeViewer();
    onUseAsPhoto(blob);
  };
  $('viewer').addEventListener('close', resetDeleteButton);
  $('viewer').addEventListener('click', (e) => { if (e.target === $('viewer')) closeViewer(); });
  window.addEventListener('keydown', (e) => {
    if (!$('viewer').open) return;
    if (e.key === 'ArrowLeft') showAt(index - 1);
    if (e.key === 'ArrowRight') showAt(index + 1);
  });

  return { refresh };
}

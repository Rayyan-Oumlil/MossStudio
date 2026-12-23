// Push-to-talk dictation: records with MediaRecorder, sends the audio to the local server for Whisper.

/**
 * @param {{button: HTMLButtonElement, label: HTMLElement, translate: HTMLInputElement,
 *          onText: (text: string) => void, onError: (message: string) => void}} ui
 */
export function setupDictation({ button, label, translate, onText, onError }) {
  let recorder = null;
  let chunks = [];
  let timer = null;

  const setIdle = () => {
    clearInterval(timer);
    button.classList.remove('recording');
    button.setAttribute('aria-pressed', 'false');
    button.disabled = false;
    label.textContent = 'Dicter';
  };

  async function send(blob) {
    button.disabled = true;
    label.textContent = 'Transcription…';
    try {
      const res = await fetch(`/api/transcribe?translate=${translate.checked ? 1 : 0}`, { method: 'POST', body: blob });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || `Erreur ${res.status}`);
      if (body.text) onText(body.text);
      else onError("Je n'ai rien entendu. Réessaie en parlant plus près du micro.");
    } catch (err) {
      onError(err.message);
    } finally {
      setIdle();
    }
  }

  async function start() {
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      return onError("Accès au micro refusé. Autorise le micro dans la fenêtre, puis réessaie.");
    }
    chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = () => {
      for (const track of stream.getTracks()) track.stop();
      send(new Blob(chunks, { type: recorder.mimeType }));
    };
    recorder.start();
    const t0 = Date.now();
    button.classList.add('recording');
    button.setAttribute('aria-pressed', 'true');
    label.textContent = 'Arrêter (0 s)';
    timer = setInterval(() => { label.textContent = `Arrêter (${Math.round((Date.now() - t0) / 1000)} s)`; }, 500);
  }

  button.addEventListener('click', () => {
    if (recorder?.state === 'recording') recorder.stop();
    else start();
  });
}

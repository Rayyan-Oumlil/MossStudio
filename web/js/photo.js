// Reads a user photo and re-encodes it as PNG (normalises the format and strips metadata).

export function photoToPngDataUrl(file) {
  return new Promise((resolve, reject) => {
    if (!file || !file.type.startsWith('image/')) return reject(new Error("Ce fichier n'est pas une image."));
    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Lecture de la photo impossible.'));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error("Cette image n'a pas pu être ouverte."));
      img.onload = () => {
        const canvas = document.createElement('canvas');
        canvas.width = img.naturalWidth;
        canvas.height = img.naturalHeight;
        canvas.getContext('2d').drawImage(img, 0, 0);
        resolve(canvas.toDataURL('image/png'));
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}

/** Turns an image Blob (e.g. a generated result) into a PNG data URL usable as the start photo. */
export function blobToPngDataUrl(blob) {
  return photoToPngDataUrl(new File([blob], 'result.png', { type: blob.type || 'image/png' }));
}

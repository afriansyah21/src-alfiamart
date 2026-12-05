const MAX_BYTES = 150 * 1024; // 150 KB

function dataUrlByteSize(dataUrl) {
  const base64 = dataUrl.split(',')[1] || '';
  return Math.ceil((base64.length * 3) / 4);
}

/**
 * Mengubah file gambar menjadi rasio 1:1 (3x3) dengan crop tengah (tanpa stretch)
 * dan mengompresnya otomatis agar ukurannya maksimal 150 KB.
 */
export function processProductImage(file) {
  return new Promise((resolve, reject) => {
    if (!file || !file.type.startsWith('image/')) {
      return reject(new Error('File harus berupa gambar (JPG, PNG, atau WebP)'));
    }

    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Gagal membaca file gambar'));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error('Format gambar tidak didukung'));
      img.onload = () => {
        const side = Math.min(img.width, img.height);
        const sx = Math.floor((img.width - side) / 2);
        const sy = Math.floor((img.height - side) / 2);

        const sizes = [600, 480, 360, 240];
        const qualities = [0.85, 0.72, 0.58, 0.45, 0.32];

        const canvas = document.createElement('canvas');
        const ctx = canvas.getContext('2d');

        for (const targetSize of sizes) {
          const dim = Math.min(side, targetSize);
          canvas.width = dim;
          canvas.height = dim;
          ctx.fillStyle = '#FFFFFF';
          ctx.fillRect(0, 0, dim, dim);
          ctx.drawImage(img, sx, sy, side, side, 0, 0, dim, dim);

          for (const q of qualities) {
            const dataUrl = canvas.toDataURL('image/jpeg', q);
            const sizeBytes = dataUrlByteSize(dataUrl);
            if (sizeBytes <= MAX_BYTES) {
              return resolve({ dataUrl, sizeBytes });
            }
          }
        }

        // Fallback terakhir ukuran paling kecil
        const fallback = canvas.toDataURL('image/jpeg', 0.25);
        resolve({ dataUrl: fallback, sizeBytes: dataUrlByteSize(fallback) });
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}

const displayCache = new Map();

/**
 * Mengompres Data URL gambar yang sudah ada agar ukurannya maksimal `maxKb` (default 50 KB)
 * saat ditampilkan di Katalog dan Kasir POS, dengan cache di memori.
 */
export function compressImageForDisplay(src, maxKb = 50) {
  if (!src) return Promise.resolve('');
  const cacheKey = `${maxKb}:${src.slice(0, 64)}:${src.length}`;
  if (displayCache.has(cacheKey)) {
    return Promise.resolve(displayCache.get(cacheKey));
  }

  const maxBytes = maxKb * 1024;
  if (src.startsWith('data:image/') && dataUrlByteSize(src) <= maxBytes) {
    displayCache.set(cacheKey, src);
    return Promise.resolve(src);
  }

  return new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onerror = () => resolve(src);
    img.onload = () => {
      const side = Math.min(img.width, img.height);
      const sx = Math.floor((img.width - side) / 2);
      const sy = Math.floor((img.height - side) / 2);

      const sizes = [360, 280, 220, 160];
      const qualities = [0.75, 0.6, 0.45, 0.32, 0.22];
      const canvas = document.createElement('canvas');
      const ctx = canvas.getContext('2d');

      for (const targetSize of sizes) {
        const dim = Math.min(side, targetSize);
        canvas.width = dim;
        canvas.height = dim;
        ctx.fillStyle = '#FFFFFF';
        ctx.fillRect(0, 0, dim, dim);
        ctx.drawImage(img, sx, sy, side, side, 0, 0, dim, dim);

        for (const q of qualities) {
          const out = canvas.toDataURL('image/jpeg', q);
          if (dataUrlByteSize(out) <= maxBytes) {
            displayCache.set(cacheKey, out);
            return resolve(out);
          }
        }
      }

      const fallback = canvas.toDataURL('image/jpeg', 0.2);
      displayCache.set(cacheKey, fallback);
      resolve(fallback);
    };
    img.src = src;
  });
}

/**
 * Memproses gambar banner carousel promo ke rasio bingkai 1120 x 256 px (auto center-crop,
 * tanpa stretch) dan mengompres otomatis agar ukurannya maksimal 300 KB.
 */
export function processBannerImage(file, targetW = 1120, targetH = 256, maxKb = 300) {
  return new Promise((resolve, reject) => {
    if (!file || !file.type.startsWith('image/')) {
      return reject(new Error('File harus berupa gambar (JPG, PNG, atau WebP)'));
    }

    const reader = new FileReader();
    reader.onerror = () => reject(new Error('Gagal membaca file gambar'));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error('Format gambar tidak didukung'));
      img.onload = () => {
        const targetRatio = targetW / targetH;
        const imgRatio = img.width / img.height;

        let sx = 0;
        let sy = 0;
        let sw = img.width;
        let sh = img.height;

        if (imgRatio > targetRatio) {
          // Gambar lebih lebar -> crop kiri & kanan
          sw = Math.round(img.height * targetRatio);
          sx = Math.floor((img.width - sw) / 2);
        } else if (imgRatio < targetRatio) {
          // Gambar lebih tinggi -> crop atas & bawah
          sh = Math.round(img.width / targetRatio);
          sy = Math.floor((img.height - sh) / 2);
        }

        const maxBytes = maxKb * 1024;
        const scales = [1, 0.85, 0.7];
        const qualities = [0.88, 0.75, 0.62, 0.5, 0.38];
        const canvas = document.createElement('canvas');
        const ctx = canvas.getContext('2d');

        for (const scale of scales) {
          const w = Math.min(sw, Math.round(targetW * scale));
          const h = Math.max(1, Math.round(w / targetRatio));
          canvas.width = w;
          canvas.height = h;
          ctx.fillStyle = '#FFFFFF';
          ctx.fillRect(0, 0, w, h);
          ctx.drawImage(img, sx, sy, sw, sh, 0, 0, w, h);

          for (const q of qualities) {
            const dataUrl = canvas.toDataURL('image/jpeg', q);
            const sizeBytes = dataUrlByteSize(dataUrl);
            if (sizeBytes <= maxBytes) {
              return resolve({ dataUrl, sizeBytes, width: w, height: h });
            }
          }
        }

        const fallback = canvas.toDataURL('image/jpeg', 0.3);
        resolve({
          dataUrl: fallback,
          sizeBytes: dataUrlByteSize(fallback),
          width: canvas.width,
          height: canvas.height,
        });
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}

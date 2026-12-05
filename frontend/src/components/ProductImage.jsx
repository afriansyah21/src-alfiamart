import { useEffect, useState } from 'react';
import { compressImageForDisplay } from '../utils/imageProcessor.js';

export default function ProductImage({ src, alt, fallback, maxKb = 50, className = 'h-full w-full object-cover' }) {
  const [displaySrc, setDisplaySrc] = useState('');

  useEffect(() => {
    let active = true;
    if (!src) {
      setDisplaySrc('');
      return;
    }
    compressImageForDisplay(src, maxKb).then((res) => {
      if (active) setDisplaySrc(res);
    });
    return () => { active = false; };
  }, [src, maxKb]);

  if (!src || !displaySrc) {
    return fallback ?? null;
  }

  return <img src={displaySrc} alt={alt} className={className} />;
}

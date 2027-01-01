import { useEffect, useRef, useState } from 'react';
import JsBarcode from 'jsbarcode';
import { isCode128Compatible } from '../utils/barcode.js';

export default function BarcodeGraphic({ value, compact = false }) {
  const svgRef = useRef(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!value || !isCode128Compatible(value)) {
      setError('Nilai SKU tidak dapat dicetak sebagai barcode Code 128.');
      return;
    }

    try {
      JsBarcode(svgRef.current, value, {
        format: 'CODE128',
        displayValue: true,
        font: 'monospace',
        fontSize: compact ? 9 : 12,
        height: compact ? 28 : 38,
        margin: 2,
        width: compact ? 1.2 : 1.6,
      });
      setError('');
    } catch (renderError) {
      setError(`Gagal membuat barcode: ${renderError.message}`);
    }
  }, [value, compact]);

  if (error) {
    return <p role="alert" className="text-xs font-medium text-[#B91C1C]">{error}</p>;
  }

  return <svg ref={svgRef} aria-label={`Barcode ${value}`} className="barcode-graphic" />;
}

import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { Barcode, Printer } from 'lucide-react';
import { rupiah } from '../format.js';
import { isCode128Compatible } from '../utils/barcode.js';
import { expandProductTagCopies, getProductTagPriceLines } from '../utils/productTags.js';
import BarcodeGraphic from './BarcodeGraphic.jsx';
import Modal from './Modal.jsx';

const DEFAULT_DIMENSIONS = {
  product: { width: '50', height: '40' },
  shelf: { width: '70', height: '40' },
};

function ProductTag({ product, type, width, height }) {
  const [basePrice, packPrice] = getProductTagPriceLines(product);
  return (
    <article
      className={`product-tag-card product-tag-card--${type}`}
      style={{ width: `${width}mm`, height: `${height}mm` }}
    >
      {type === 'product' && <BarcodeGraphic value={product.sku} compact />}
      <h3 className="product-tag-name">{product.name}</h3>
      <div className="product-tag-base-price">
        <strong>{rupiah(basePrice.price)}</strong>
        <span>/ {basePrice.unit}</span>
      </div>
      {packPrice && (
        <p className="product-tag-pack-price">
          {rupiah(packPrice.price)} / {packPrice.unit}
          <span> ({packPrice.detail})</span>
        </p>
      )}
    </article>
  );
}

function getPrintStyles(config) {
  const isA4 = config.media === 'a4';
  const pageSize = isA4 ? 'A4 portrait' : `${config.width}mm ${config.height}mm`;
  const pageMargin = isA4 ? '8mm' : '0';
  const pageWidth = isA4 ? '210mm' : `${config.width}mm`;
  const layout = isA4
    ? `display:grid;grid-template-columns:repeat(auto-fill,${config.width}mm);grid-auto-rows:${config.height}mm;gap:3mm;justify-content:center;`
    : 'display:block;';

  return `
    @media print {
      @page { size:${pageSize}; margin:${pageMargin}; }
      html, body { width:${pageWidth} !important; height:auto !important; margin:0 !important; padding:0 !important; }
      body.printing-product-tags > #root { display:none !important; }
      body.printing-product-tags > #product-tag-print { display:block !important; }
      body.printing-product-tags > #product-tag-print .tag-sheet { ${layout} }
      body.printing-product-tags .product-tag-card {
        display:flex !important;
        width:${config.width}mm !important;
        height:${config.height}mm !important;
        box-sizing:border-box;
        overflow:hidden;
        break-inside:avoid;
        page-break-inside:avoid;
        ${isA4 ? '' : 'break-after:page;page-break-after:always;'}
      }
      body.printing-product-tags .product-tag-card:last-child {
        break-after:auto;
        page-break-after:auto;
      }
      body.printing-product-tags .barcode-graphic { max-width:100%; }
    }
  `;
}

export default function BarcodeTagPrintDialog({ products, initialType = 'product', onClose }) {
  const [type, setType] = useState(initialType);
  const [media, setMedia] = useState('a4');
  const [dimensions, setDimensions] = useState(DEFAULT_DIMENSIONS);
  const [quantities, setQuantities] = useState(() =>
    Object.fromEntries(products.map((product) => [product.id, '1'])),
  );
  const [error, setError] = useState('');
  const [printConfig, setPrintConfig] = useState(null);

  useEffect(() => {
    if (!printConfig) return undefined;

    const style = document.createElement('style');
    style.dataset.productTagPrint = 'true';
    style.textContent = getPrintStyles(printConfig);
    document.head.append(style);

    const cleanup = () => {
      document.body.classList.remove('printing-product-tags');
      style.remove();
      setPrintConfig(null);
    };
    const onAfterPrint = () => cleanup();
    window.addEventListener('afterprint', onAfterPrint, { once: true });
    document.body.classList.add('printing-product-tags');
    const timer = window.setTimeout(() => window.print(), 150);

    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('afterprint', onAfterPrint);
      document.body.classList.remove('printing-product-tags');
      style.remove();
    };
  }, [printConfig]);

  const setDimension = (field) => (event) => {
    setDimensions((current) => ({
      ...current,
      [type]: { ...current[type], [field]: event.target.value },
    }));
    setError('');
  };

  const startPrint = () => {
    const width = Number(dimensions[type].width);
    const height = Number(dimensions[type].height);
    if (!Number.isFinite(width) || !Number.isFinite(height) || width < 20 || height < 15 || width > 500 || height > 500) {
      setError('Ukuran label harus berupa angka: lebar 20–500 mm dan tinggi 15–500 mm.');
      return;
    }
    if (media === 'a4' && (width > 194 || height > 281)) {
      setError('Ukuran label terlalu besar untuk dicetak pada kertas A4 dengan margin.');
      return;
    }
    if (type === 'product' && products.some((product) => !isCode128Compatible(product.sku))) {
      setError('Salah satu SKU berisi karakter yang tidak didukung Code 128. Ubah SKU menjadi karakter ASCII sebelum mencetak.');
      return;
    }

    try {
      const copies = expandProductTagCopies(products, quantities);
      setError('');
      setPrintConfig({ type, media, width, height, copies });
    } catch (validationError) {
      setError(validationError.message);
    }
  };

  const dimensionsForType = dimensions[type];
  const previewWidth = Number(dimensionsForType.width) || 50;
  const previewHeight = Number(dimensionsForType.height) || 40;
  const printCopies = printConfig?.copies ?? [];

  return (
    <>
      <Modal title="Cetak barcode dan price tag" onClose={onClose} wide>
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-sm font-semibold text-[#334155]">
              Jenis tag
              <select className="field" value={type} onChange={(event) => { setType(event.target.value); setError(''); }}>
                <option value="product">Label produk (dengan barcode)</option>
                <option value="shelf">Label etalase (tanpa barcode)</option>
              </select>
            </label>
            <label className="space-y-1 text-sm font-semibold text-[#334155]">
              Media cetak
              <select className="field" value={media} onChange={(event) => { setMedia(event.target.value); setError(''); }}>
                <option value="a4">Kertas label A4</option>
                <option value="thermal">Printer label thermal</option>
              </select>
            </label>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-sm font-semibold text-[#334155]">
              Lebar label (mm)
              <input className="field" type="number" min="20" max="500" step="1" value={dimensionsForType.width} onChange={setDimension('width')} />
            </label>
            <label className="space-y-1 text-sm font-semibold text-[#334155]">
              Tinggi label (mm)
              <input className="field" type="number" min="15" max="500" step="1" value={dimensionsForType.height} onChange={setDimension('height')} />
            </label>
          </div>
          <p className="hint">Ukuran dapat diatur setiap kali mencetak. Untuk A4, label harus muat di area kertas setelah margin.</p>

          <div className="max-h-52 space-y-2 overflow-y-auto rounded-lg border border-[#E2E8F0] p-3">
            {products.map((product) => (
              <div key={product.id} className="flex items-center justify-between gap-3 text-sm">
                <div className="min-w-0">
                  <p className="truncate font-semibold text-[#0F172A]">{product.name}</p>
                  <p className="truncate font-mono text-xs text-[#64748B]">{product.sku}</p>
                </div>
                <label className="flex shrink-0 items-center gap-2 text-xs text-[#475569]">
                  Jumlah
                  <input
                    className="field w-20"
                    aria-label={`Jumlah label ${product.name}`}
                    type="number"
                    min="1"
                    max="999"
                    step="1"
                    value={quantities[product.id] ?? '1'}
                    onChange={(event) => {
                      setQuantities((current) => ({ ...current, [product.id]: event.target.value }));
                      setError('');
                    }}
                  />
                </label>
              </div>
            ))}
          </div>

          {error && <p role="alert" className="error-text">{error}</p>}

          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-[#0F172A]">Pratinjau</h2>
              <span className="text-xs text-[#64748B]">{previewWidth} × {previewHeight} mm</span>
            </div>
            <div className="flex max-h-72 flex-wrap gap-3 overflow-auto rounded-lg bg-[#F1F5F9] p-3">
              {products.map((product) => (
                <ProductTag key={product.id} product={product} type={type} width={previewWidth} height={previewHeight} />
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-[#E2E8F0] pt-3">
            <button type="button" className="btn btn-secondary" onClick={onClose}>Tutup</button>
            <button type="button" className="btn btn-primary" onClick={startPrint} disabled={Boolean(printConfig)}>
              {type === 'product' ? <Barcode size={16} /> : <Printer size={16} />}
              <span>{printConfig ? 'Menyiapkan cetak…' : 'Cetak label'}</span>
            </button>
          </div>
        </div>
      </Modal>

      {createPortal(
        <div id="product-tag-print" aria-hidden="true">
          <div className={`tag-sheet ${printConfig?.media === 'thermal' ? 'tag-sheet--thermal' : 'tag-sheet--a4'}`}>
            {printCopies.map((product, index) => (
              <ProductTag
                key={`${product.id}-${index}`}
                product={product}
                type={printConfig?.type ?? type}
                width={printConfig?.width ?? previewWidth}
                height={printConfig?.height ?? previewHeight}
              />
            ))}
          </div>
        </div>,
        document.body,
      )}
    </>
  );
}

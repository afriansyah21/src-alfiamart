import { useRef, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import { parsePrice, rupiah } from '../format.js';
import { createInternalBarcode } from '../utils/barcode.js';
import { formatProductStock } from '../utils/productUnits.js';
import { processProductImage } from '../utils/imageProcessor.js';
import BarcodeGraphic from './BarcodeGraphic.jsx';
import Modal from './Modal.jsx';
import { useToast } from './Toast.jsx';
import { ArrowRight, Barcode, ImagePlus, Trash2 } from 'lucide-react';

const LABELS = {
  sku: 'SKU / Barcode',
  name: 'Nama',
  category: 'Kategori',
  unit: 'Satuan',
  price: 'Harga',
  cost_price: 'HPP per satuan dasar',
  cost_pack_price: 'Modal beli per pack',
  pack_unit: 'Satuan pack',
  pack_size: 'Isi per pack',
  pack_price: 'Harga per pack',
  stock_alfiamart1: 'Stok Alfiamart 1',
  stock_alfiamart2: 'Stok Alfiamart 2',
  image_url: 'Gambar Produk',
  description: 'Deskripsi Produk',
};

function parseOptionalPrice(value) {
  const parsed = parsePrice(value);
  return parsed === '' ? null : parsed;
}

export default function ProductForm({ product, categories = [], units = [], onClose, onSaved }) {
  const editing = Boolean(product);
  const toast   = useToast();
  const fileRef = useRef(null);
  const [form, setForm]       = useState({
    sku:              product?.sku              ?? '',
    name:             product?.name             ?? '',
    category:         product?.category         ?? 'Sembako',
    unit:             product?.unit             ?? 'pcs',
    price:            product ? String(product.price) : '',
    cost_price:       !product?.pack_unit && product?.cost_price != null ? String(product.cost_price) : '',
    cost_pack_price:  product?.pack_unit && product?.cost_pack_price != null ? String(product.cost_pack_price) : '',
    pack_unit:        product?.pack_unit        ?? 'pack',
    pack_size:        product?.pack_size != null ? String(product.pack_size) : '12',
    pack_price:       product?.pack_price != null ? String(product.pack_price) : '',
    stock_alfiamart1: product?.stock_alfiamart1 !== undefined ? String(product.stock_alfiamart1) : '1',
    stock_alfiamart2: product?.stock_alfiamart2 !== undefined ? String(product.stock_alfiamart2) : '1',
    image_url:        product?.image_url        ?? '',
    description:      product?.description      ?? '',
  });
  const [generatedSku, setGeneratedSku] = useState(false);
  const [hasPackUnit, setHasPackUnit] = useState(Boolean(product?.pack_unit));
  const [imgInfo, setImgInfo]   = useState('');
  const [imgBusy, setImgBusy]   = useState(false);
  const [errors, setErrors]     = useState({});
  const [reviewing, setReviewing] = useState(false);
  const [busy, setBusy]         = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const generateBarcode = () => {
    try {
      setForm((current) => ({ ...current, sku: createInternalBarcode() }));
      setGeneratedSku(true);
      setErrors((current) => ({ ...current, sku: undefined }));
    } catch (err) {
      toast.error(err.message || 'Gagal membuat kode barcode');
    }
  };
  const getStockParts = (field) => {
    const size = Math.max(2, parseInt(form.pack_size, 10) || 2);
    const quantity = Math.max(0, parseInt(form[field], 10) || 0);
    return { packs: Math.floor(quantity / size), units: quantity % size };
  };
  const setStockPart = (field, part) => (e) => {
    const value = Math.max(0, parseInt(e.target.value, 10) || 0);
    const size = Math.max(2, parseInt(form.pack_size, 10) || 2);
    const current = getStockParts(field);
    const packs = part === 'packs' ? value : current.packs;
    const units = part === 'units' ? value : current.units;
    setForm((f) => ({ ...f, [field]: String(packs * size + units) }));
  };

  const packConfig = {
    unit: form.unit,
    pack_unit: hasPackUnit ? form.pack_unit : null,
    pack_size: hasPackUnit ? Number(form.pack_size) : null,
  };
  const totalStockPreview = formatProductStock(
    (parseInt(form.stock_alfiamart1, 10) || 0) + (parseInt(form.stock_alfiamart2, 10) || 0),
    packConfig,
  );

  const validate = () => {
    const e = {};
    if (!form.sku.trim()) e.sku = 'SKU wajib diisi';
    if (!form.name.trim()) e.name = 'Nama produk wajib diisi';
    if (parsePrice(form.price) === '') e.price = 'Harga wajib diisi dengan angka';
    const costField = hasPackUnit ? 'cost_pack_price' : 'cost_price';
    if (form[costField].trim() !== '' && parsePrice(form[costField]) === '') {
      e[costField] = 'Harga modal harus berupa angka';
    }
    if (hasPackUnit) {
      if (!form.pack_unit.trim()) e.pack_unit = 'Satuan pack wajib diisi';
      if (!Number.isInteger(Number(form.pack_size)) || Number(form.pack_size) < 2) e.pack_size = 'Isi pack minimal 2 pcs';
      if (parsePrice(form.pack_price) === '') e.pack_price = 'Harga per pack wajib diisi dengan angka';
      if (form.pack_unit.trim().toLocaleLowerCase() === form.unit.trim().toLocaleLowerCase()) {
        e.pack_unit = 'Satuan pack harus berbeda dari satuan dasar';
      }
    }
    if (form.stock_alfiamart1.trim() === '' || isNaN(Number(form.stock_alfiamart1)) || Number(form.stock_alfiamart1) < 0) {
      e.stock_alfiamart1 = 'Stok Alfiamart 1 minimal 0';
    }
    if (form.stock_alfiamart2.trim() === '' || isNaN(Number(form.stock_alfiamart2)) || Number(form.stock_alfiamart2) < 0) {
      e.stock_alfiamart2 = 'Stok Alfiamart 2 minimal 0';
    }
    setErrors(e);
    return Object.keys(e).length === 0;
  };

  const handleImageChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImgBusy(true);
    try {
      const { dataUrl, sizeBytes } = await processProductImage(file);
      setForm((f) => ({ ...f, image_url: dataUrl }));
      setImgInfo(`${Math.round(sizeBytes / 1024)} KB (3x3)`);
    } catch (err) {
      toast.error(err.message || 'Gagal memproses gambar');
    } finally {
      setImgBusy(false);
      e.target.value = '';
    }
  };

  const changes = editing
    ? Object.keys(LABELS).filter((k) => {
        if (k === 'price') return String(parsePrice(form.price)) !== String(product.price);
        if (k === 'cost_price') {
          if (hasPackUnit) return product.cost_price != null;
          return parseOptionalPrice(form.cost_price) !== (product.cost_price ?? null);
        }
        if (k === 'cost_pack_price') {
          if (!hasPackUnit) return product.cost_pack_price != null;
          return parseOptionalPrice(form.cost_pack_price) !== (product.cost_pack_price ?? null);
        }
        if (k === 'pack_unit') return (hasPackUnit ? form.pack_unit.trim() : null) !== (product.pack_unit || null);
        if (k === 'pack_size') return (hasPackUnit ? Number(form.pack_size) : null) !== (product.pack_size ?? null);
        if (k === 'pack_price') return (hasPackUnit ? parsePrice(form.pack_price) : null) !== (product.pack_price ?? null);
        if (k === 'stock_alfiamart1') return String(Number(form.stock_alfiamart1)) !== String(product.stock_alfiamart1 ?? 1);
        if (k === 'stock_alfiamart2') return String(Number(form.stock_alfiamart2)) !== String(product.stock_alfiamart2 ?? 1);
        if (k === 'image_url') return (form.image_url || '') !== (product.image_url || '');
        if (k === 'description') return form.description.trim() !== (product.description || '');
        return String(form[k].trim()) !== String(product[k]);
      })
    : [];

  const save = async (printAfterSave = false) => {
    setBusy(true);
    try {
      const s1 = Math.max(0, parseInt(form.stock_alfiamart1, 10) || 0);
      const s2 = Math.max(0, parseInt(form.stock_alfiamart2, 10) || 0);
      const totalStock = s1 + s2;
      const body = {
        sku:              form.sku.trim(),
        name:             form.name.trim(),
        category:         form.category.trim() || 'Lainnya',
        unit:             form.unit.trim() || 'pcs',
        price:            parsePrice(form.price),
        cost_price:       hasPackUnit ? null : parseOptionalPrice(form.cost_price),
        cost_pack_price:  hasPackUnit ? parseOptionalPrice(form.cost_pack_price) : null,
        pack_unit:        hasPackUnit ? form.pack_unit.trim() : null,
        pack_size:        hasPackUnit ? Number(form.pack_size) : null,
        pack_price:       hasPackUnit ? parsePrice(form.pack_price) : null,
        stock_alfiamart1: s1,
        stock_alfiamart2: s2,
        stock:            totalStock,
        image_url:        form.image_url || null,
        description:      form.description.trim() || null,
        // Jika total stok > 0 saat edit, aktifkan kembali produk
        ...(editing && totalStock > 0 && !product.is_active ? { is_active: true } : {})
      };
      let savedProduct;
      if (editing) {
        const response = await api.patch(`/products/${product.id}`, body);
        savedProduct = response.data.data;
        toast.success('Perubahan produk disimpan');
      } else {
        const response = await api.post('/products', { sku: form.sku.trim(), ...body });
        savedProduct = response.data.data;
        toast.success('Produk ditambahkan');
      }
      onSaved(savedProduct, printAfterSave);
    } catch (err) {
      toast.error(errorMessage(err));
      setReviewing(false);
    } finally { setBusy(false); }
  };

  const removeProduct = async () => {
    if (!editing || !window.confirm(`Hapus produk "${product.name}"? Riwayat transaksi lama tetap tersimpan, namun produk akan dihapus dari katalog.`)) return;
    setBusy(true);
    try {
      await api.delete(`/products/${product.id}`);
      toast.success('Produk dihapus dari katalog');
      onSaved();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const submit = (e) => {
    e.preventDefault();
    if (!validate()) return;
    if (editing) {
      if (changes.length === 0) return onClose();
      return setReviewing(true);
    }
    save();
  };

  const showCurrentValue = (k) => {
    if (k === 'pack_unit') return hasPackUnit ? form.pack_unit.trim() : 'Tidak dijual per pack';
    if (k === 'pack_size') return hasPackUnit ? form.pack_size : '-';
    if (k === 'pack_price') return hasPackUnit ? rupiah(parsePrice(form.pack_price)) : '-';
    if (k === 'stock_alfiamart1' || k === 'stock_alfiamart2') {
      return formatProductStock(Number(form[k]), packConfig);
    }
    if (k === 'price') return rupiah(parsePrice(form.price));
    if (k === 'cost_price') {
      if (hasPackUnit) return 'Tidak dipakai untuk produk pack';
      return form.cost_price.trim() ? rupiah(parsePrice(form.cost_price)) : 'Belum diisi';
    }
    if (k === 'cost_pack_price') {
      if (!hasPackUnit) return 'Tidak dipakai tanpa satuan pack';
      return form.cost_pack_price.trim() ? rupiah(parsePrice(form.cost_pack_price)) : 'Belum diisi';
    }
    return String(form[k] ?? '').trim();
  };
  const showPreviousValue = (k) => {
    if (k === 'pack_unit') return product.pack_unit || 'Tidak dijual per pack';
    if (k === 'pack_size') return product.pack_size ?? '-';
    if (k === 'pack_price') return product.pack_price == null ? '-' : rupiah(product.pack_price);
    if (k === 'stock_alfiamart1' || k === 'stock_alfiamart2') {
      return formatProductStock(product[k], product);
    }
    if (k === 'price') return rupiah(product.price);
    if (k === 'cost_price') return product.cost_price == null ? 'Belum diisi' : rupiah(product.cost_price);
    if (k === 'cost_pack_price') return product.cost_pack_price == null ? 'Belum diisi' : rupiah(product.cost_pack_price);
    return String(product[k] ?? '').trim();
  };
  const costField = hasPackUnit ? 'cost_pack_price' : 'cost_price';

  return (
    <Modal title={editing ? 'Ubah produk' : 'Tambah produk'} onClose={onClose}>
      {reviewing ? (
        /* ── Pratinjau perubahan ── */
        <div>
          <p className="mb-4 text-sm text-[#5F6670]">
            Periksa perubahan berikut sebelum disimpan. Harga jual baru langsung dipakai kasir dan katalog; harga modal
            baru digunakan untuk transaksi berikutnya.
          </p>
          <ul className="divide-y divide-[#E3E5E8] rounded-lg border border-[#E3E5E8]">
            {changes.map((k) => (
              <li key={k} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                <span className="text-sm font-semibold">{LABELS[k]}</span>
                <span className="flex items-center gap-2 text-sm">
                  {k === 'image_url' ? (
                    <>
                      {product[k]
                        ? <img src={product[k]} alt="Lama" className="h-9 w-9 rounded object-cover border border-[#E2E8F0]" />
                        : <span className="text-xs text-[#94A3B8]">Kosong</span>}
                      <ArrowRight size={14} className="text-[#5F6670]" />
                      {form[k]
                        ? <img src={form[k]} alt="Baru" className="h-9 w-9 rounded object-cover border border-[#E2E8F0]" />
                        : <span className="text-xs text-[#DC2626]">Dihapus</span>}
                    </>
                  ) : (
                    <>
                      <span className="text-[#5F6670] line-through">{showPreviousValue(k)}</span>
                      <ArrowRight size={14} className="text-[#5F6670]" />
                      {k === 'price' || k === 'pack_price'
                        ? <span className="price-tag text-lg">{showCurrentValue(k)}</span>
                        : <strong>{showCurrentValue(k)}</strong>}
                    </>
                  )}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn btn-secondary" onClick={() => setReviewing(false)} disabled={busy}>
              Kembali
            </button>
            <button type="button" className="btn btn-primary" onClick={save} disabled={busy}>
              {busy ? 'Menyimpan…' : 'Simpan perubahan'}
            </button>
          </div>
        </div>
      ) : (
        /* ── Form isi data ── */
        <form onSubmit={submit} className="space-y-4" noValidate>
          {/* Upload / Edit Gambar Produk 3x3 (maks 150 KB) */}
          <div>
            <span className="label">Gambar Produk (3x3, maks. 150 KB)</span>
            <div className="mt-1 flex items-center gap-4">
              <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-[#CBD5E1] bg-[#F8FAFC]">
                {form.image_url ? (
                  <img src={form.image_url} alt="Pratinjau produk" className="h-full w-full object-cover" />
                ) : (
                  <ImagePlus size={22} className="text-[#94A3B8]" />
                )}
              </div>
              <div className="flex flex-col gap-1.5">
                <div className="flex items-center gap-2">
                  <input
                    ref={fileRef}
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={handleImageChange}
                  />
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    disabled={imgBusy}
                    onClick={() => fileRef.current?.click()}
                  >
                    <ImagePlus size={14} />
                    <span>{imgBusy ? 'Memproses…' : form.image_url ? 'Edit Gambar' : 'Tambah Gambar'}</span>
                  </button>
                  {form.image_url && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm text-[#DC2626] hover:bg-[#FEF2F2]"
                      onClick={() => { setForm((f) => ({ ...f, image_url: '' })); setImgInfo(''); }}
                    >
                      <Trash2 size={14} />
                      <span>Hapus</span>
                    </button>
                  )}
                </div>
                <p className="hint text-[11px]">
                  {imgInfo
                    ? `Ukuran hasil: ${imgInfo}`
                    : 'Otomatis crop 3x3 & kompres ke ≤ 150 KB.'}
                </p>
              </div>
            </div>
          </div>
          <div>
            <label htmlFor="sku" className="label">SKU / barcode produk</label>
            <input
              id="sku"
              className="field"
              value={form.sku}
              onChange={(event) => {
                setForm((current) => ({ ...current, sku: event.target.value }));
                setGeneratedSku(false);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !editing) {
                  e.preventDefault();
                  document.getElementById('pname')?.focus();
                }
              }}
              autoFocus={!editing}
              autoComplete="off"
              placeholder="Scan barcode atau masukkan SKU"
            />
            {!editing && (
              <div className="mt-2 space-y-2">
                <p className="hint">Scan barcode yang sudah ada atau gunakan SKU sebagai isi barcode Code 128.</p>
                {!form.sku.trim() || generatedSku ? (
                  <button type="button" className="btn btn-secondary btn-sm" onClick={generateBarcode}>
                    <Barcode size={14} />
                    <span>{generatedSku ? 'Buat ulang kode internal' : 'Buat kode barcode internal'}</span>
                  </button>
                ) : null}
                {form.sku.trim() && <BarcodeGraphic value={form.sku.trim()} compact />}
                {generatedSku && <p className="hint">Kode internal disimpan sebagai SKU dan dapat dipindai kasir.</p>}
              </div>
            )}
            {errors.sku && <p className="error-text mt-1">{errors.sku}</p>}
          </div>
          <div>
            <label htmlFor="pname" className="label">Nama produk</label>
            <input id="pname" className="field" value={form.name} onChange={set('name')} autoFocus={editing} />
            {errors.name && <p className="error-text mt-1">{errors.name}</p>}
          </div>
          <div>
            <label htmlFor="description" className="label">Deskripsi produk (opsional)</label>
            <textarea
              id="description"
              rows={2}
              className="field py-2 text-sm"
              value={form.description}
              onChange={set('description')}
              placeholder="Contoh: Beras pulen kualitas premium kemasan 5 kg..."
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="category" className="label">Kategori</label>
              <input id="category" className="field" list="category-list" value={form.category} onChange={set('category')} />
              <datalist id="category-list">{categories.map((c) => <option key={c} value={c} />)}</datalist>
            </div>
            <div>
              <label htmlFor="unit" className="label">{hasPackUnit ? 'Satuan kedua / eceran' : 'Satuan'}</label>
              <input id="unit" className="field" list="unit-list" value={form.unit} onChange={set('unit')} />
              <datalist id="unit-list">{units.map((unit) => <option key={unit} value={unit} />)}</datalist>
            </div>
          </div>
          <div>
            <label htmlFor="price" className="label">Harga per {form.unit || 'satuan'} (rupiah)</label>
            <input id="price" className="field" inputMode="numeric" value={form.price} onChange={set('price')} placeholder="cth: 68000" />
            {errors.price
              ? <p className="error-text mt-1">{errors.price}</p>
              : <p className="hint mt-1">Hanya angka.</p>}
          </div>
          <div>
            <label htmlFor={costField} className="label">
              {hasPackUnit ? `Modal beli per ${form.pack_unit || 'pack'} (rupiah)` : `Harga modal per ${form.unit || 'satuan'} (rupiah)`}
            </label>
            <input
              id={costField}
              className="field"
              inputMode="numeric"
              value={form[costField]}
              onChange={set(costField)}
              placeholder={hasPackUnit ? 'Opsional, harga beli satu pack' : 'Opsional, harga beli satu satuan'}
            />
            {errors[costField]
              ? <p className="error-text mt-1">{errors[costField]}</p>
              : <p className="hint mt-1">
                {hasPackUnit
                  ? `Masukkan harga beli satu pack isi ${form.pack_size || '…'} ${form.unit || 'satuan'}. HPP per satuan dihitung otomatis.`
                  : 'Kosong berarti HPP transaksi belum diketahui.'}
              </p>}
          </div>
          <div className="space-y-3 rounded-lg border border-[#E2E8F0] p-3">
            <label className="flex items-center gap-2 text-sm font-semibold text-[#334155]">
              <input
                type="checkbox"
                checked={hasPackUnit}
                onChange={(event) => setHasPackUnit(event.target.checked)}
                className="h-4 w-4 accent-[#D6212A]"
              />
              Produk ini juga dijual per pack
            </label>
            {hasPackUnit && (
              <div className="grid grid-cols-2 gap-3">
                <p className="col-span-2 hint">Contoh: 1 pack berisi 12 pcs, dengan harga pack dan harga pcs yang berbeda.</p>
                <div>
                  <label htmlFor="pack_unit" className="label">Satuan pertama</label>
                  <input id="pack_unit" className="field" value={form.pack_unit} onChange={set('pack_unit')} placeholder="pack" />
                  {errors.pack_unit && <p className="error-text mt-1">{errors.pack_unit}</p>}
                </div>
                <div>
                  <label htmlFor="pack_size" className="label">Isi per pack (pcs)</label>
                  <input id="pack_size" className="field" type="number" min="2" step="1" value={form.pack_size} onChange={set('pack_size')} />
                  {errors.pack_size && <p className="error-text mt-1">{errors.pack_size}</p>}
                </div>
                <div className="col-span-2">
                  <label htmlFor="pack_price" className="label">Harga per {form.pack_unit || 'pack'} (rupiah)</label>
                  <input id="pack_price" className="field" inputMode="numeric" value={form.pack_price} onChange={set('pack_price')} placeholder="cth: 25000" />
                  {errors.pack_price && <p className="error-text mt-1">{errors.pack_price}</p>}
                </div>
              </div>
            )}
          </div>
          <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-[#475569]">Stok per Cabang Toko</span>
              <span className="text-xs font-semibold text-[#0F172A] bg-white border border-[#CBD5E1] px-2 py-0.5 rounded">
                Total: {totalStockPreview}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {['stock_alfiamart1', 'stock_alfiamart2'].map((field, index) => {
                const branch = index === 0 ? 'Alfiamart 1' : 'Alfiamart 2';
                const parts = getStockParts(field);
                return (
                  <div key={field}>
                    <label className="label text-xs" htmlFor={field}>Stok {branch}</label>
                    {hasPackUnit ? (
                      <div className="grid grid-cols-2 gap-2">
                        <input
                          id={`${field}-packs`}
                          aria-label={`Jumlah pack ${branch}`}
                          className="field bg-white"
                          type="number"
                          min="0"
                          value={parts.packs}
                          onChange={setStockPart(field, 'packs')}
                        />
                        <input
                          id={field}
                          aria-label={`Jumlah pcs ${branch}`}
                          className="field bg-white"
                          type="number"
                          min="0"
                          value={parts.units}
                          onChange={setStockPart(field, 'units')}
                        />
                      </div>
                    ) : (
                      <input
                        id={field}
                        className="field bg-white"
                        type="number"
                        min="0"
                        value={form[field]}
                        onChange={set(field)}
                        placeholder="1"
                      />
                    )}
                    {hasPackUnit && (
                      <p className="hint mt-1 text-[11px]">Pack · {form.unit}</p>
                    )}
                    {errors[field] && <p className="error-text mt-1">{errors[field]}</p>}
                  </div>
                );
              })}
            </div>
            <p className="hint text-[11px]">
              {hasPackUnit
                ? `Stok dikelola sebagai pack utuh + sisa ${form.unit}.`
                : 'Total stok otomatis dijumlahkan dari kedua cabang.'}
            </p>
          </div>
          <div className="flex flex-col gap-2 pt-1">
            <button type="button" className="btn btn-secondary w-full" onClick={onClose}>Batal</button>
            {editing && (
              <button
                type="button"
                className="btn btn-secondary w-full text-[#DC2626] hover:bg-[#FEF2F2]"
                onClick={removeProduct}
                disabled={busy}
              >
                <Trash2 size={15} />
                <span>Hapus Produk</span>
              </button>
            )}
            <button type="submit" className="btn btn-primary w-full" disabled={busy}>
              {editing ? 'Tinjau perubahan' : busy ? 'Menyimpan…' : 'Tambah produk'}
            </button>
            {!editing && (
              <button
                type="button"
                className="btn btn-secondary w-full"
                disabled={busy}
                onClick={() => { if (validate()) save(true); }}
              >
                {busy ? 'Menyimpan…' : 'Simpan & cetak label'}
              </button>
            )}
          </div>
        </form>
      )}
    </Modal>
  );
}

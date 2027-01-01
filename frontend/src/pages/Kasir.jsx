import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import { dateTime, rupiah } from '../format.js';
import { formatProductStock, getProductSaleUnit } from '../utils/productUnits.js';
import { deleteOutbox, getMeta, getOutbox, getProducts, putOutbox, replaceProducts } from '../offline/db.js';
import { refreshProducts, syncOutbox } from '../offline/sync.js';
import { findProductByBarcode } from '../utils/barcode.js';
import { useToast } from '../components/Toast.jsx';
import { useAuth } from '../auth.jsx';
import Select from '../components/Select.jsx';
import ReceiptPrint from '../components/ReceiptPrint.jsx';
import ProductImage from '../components/ProductImage.jsx';
import KelolaTransaksiModal from '../components/KelolaTransaksiModal.jsx';
import {
  Search, ShoppingCart, Wifi, WifiOff, RefreshCw, Send,
  Plus, Minus, Trash2, AlertCircle, Package, X, CheckCircle2,
  Clock, XCircle, CreditCard, Banknote, QrCode, Tag, Settings, Landmark
} from 'lucide-react';

const PAYMENTS = [
  { id: 'tunai', label: 'Tunai', icon: Banknote },
  { id: 'qris', label: 'QRIS', icon: QrCode },
  { id: 'transfer', label: 'Transfer', icon: CreditCard }
];

const STATUS = {
  tertunda: { label: 'Menunggu Kirim', cls: 'badge-pending' },
  berhasil: { label: 'Terkirim',       cls: 'badge-ok'      },
  gagal:    { label: 'Gagal',          cls: 'badge-fail'    },
};
const SHOW_MAX = 60;
const cartLineKey = (productId, sellUnit) => `${productId}:${sellUnit}`;

const uuid = () =>
  crypto.randomUUID
    ? crypto.randomUUID()
    : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
        const r = (Math.random() * 16) | 0;
        return (c === 'x' ? r : (r & 3) | 8).toString(16);
      });

function initials(name) {
  const words = name.trim().split(/\s+/);
  return words.length === 1 ? words[0].slice(0, 2).toUpperCase() : (words[0][0] + words[1][0]).toUpperCase();
}

export default function Kasir() {
  const { user } = useAuth();
  const toast = useToast();
  const [products, setProducts]     = useState([]);
  const [updatedAt, setUpdatedAt]   = useState(null);
  const [q, setQ]                   = useState('');
  const [cart, setCart]             = useState({});
  const [payment, setPayment]       = useState('tunai');
  const [selectedBranch, setSelectedBranch] = useState(user?.role === 'owner' ? '' : user?.branch || '');
  const [outbox, setOutbox]         = useState([]);
  const [online, setOnline]         = useState(navigator.onLine);
  const [syncing, setSyncing]       = useState(false);
  const [serverDown, setServerDown] = useState(false);
  const [receipt, setReceipt]       = useState(null);
  const [cashReceived, setCashReceived] = useState('');
  const [selectedBankId, setSelectedBankId] = useState('');
  const [kelolaOpen, setKelolaOpen] = useState(false);
  const [qrisZoomed, setQrisZoomed] = useState(false);
  const [paymentSettings, setPaymentSettings] = useState(() => {
    try {
      const cached = localStorage.getItem('src_payment_settings');
      return cached ? JSON.parse(cached) : { qris_image: '', banks: [] };
    } catch {
      return { qris_image: '', banks: [] };
    }
  });
  const printedReceiptId = useRef(null);

  useEffect(() => {
    api.get('/payment-settings')
      .then((res) => {
        const data = res.data?.data;
        if (data) {
          setPaymentSettings(data);
          try { localStorage.setItem('src_payment_settings', JSON.stringify(data)); } catch {}
        }
      })
      .catch(() => {});
  }, []);

  const reloadOutbox = useCallback(async () => setOutbox(await getOutbox()), []);

  const loadLocal = useCallback(async () => {
    const list = await getProducts();
    setProducts(list.sort((a, b) => a.name.localeCompare(b.name, 'id')));
    setUpdatedAt(await getMeta('products_updated_at'));
    await reloadOutbox();
  }, [reloadOutbox]);

  const fetchPrices = useCallback(async (manual = false) => {
    try {
      const { rows, at } = await refreshProducts();
      setProducts(rows.sort((a, b) => a.name.localeCompare(b.name, 'id')));
      setUpdatedAt(at);
      setServerDown(false);
      if (manual) toast.success('Harga terbaru berhasil dimuat');
    } catch (err) {
      if (!err.response) setServerDown(true);
      if (manual) toast.error(errorMessage(err));
    }
  }, [toast]);

  const doSync = useCallback(async () => {
    setSyncing(true);
    try {
      const r = await syncOutbox();
      if (r.skipped) return;
      setServerDown(r.networkError);
      if (r.synced) { toast.success(`${r.synced} transaksi berhasil disinkronisasi`); fetchPrices(); }
      if (r.failed) toast.error(`${r.failed} transaksi ditolak. Periksa daftar antrean.`);
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSyncing(false);
      await reloadOutbox();
    }
  }, [toast, fetchPrices, reloadOutbox]);

  useEffect(() => {
    (async () => {
      await loadLocal();
      if (navigator.onLine) { await fetchPrices(); await doSync(); }
    })();
  }, [loadLocal, fetchPrices, doSync]);

  useEffect(() => {
    const goOnline  = () => { setOnline(true); doSync(); fetchPrices(); };
    const goOffline = () => setOnline(false);
    window.addEventListener('online', goOnline);
    window.addEventListener('offline', goOffline);
    return () => { window.removeEventListener('online', goOnline); window.removeEventListener('offline', goOffline); };
  }, [doSync, fetchPrices]);

  const pending = outbox.filter((t) => t.status === 'tertunda').length;
  useEffect(() => {
    if (!pending || !online) return undefined;
    const id = setInterval(doSync, 20000);
    return () => clearInterval(id);
  }, [pending, online, doSync]);

  useEffect(() => {
    if (!receipt || printedReceiptId.current === receipt.client_id) return;
    printedReceiptId.current = receipt.client_id;
    const clearReceipt = () => {
      setReceipt((current) => current?.client_id === receipt.client_id ? null : current);
    };
    window.addEventListener('afterprint', clearReceipt, { once: true });
    try {
      window.print();
    } catch (err) {
      window.removeEventListener('afterprint', clearReceipt);
      setReceipt(null);
      toast.error(`Dialog cetak gagal dibuka: ${err.message}`);
    }
  }, [receipt, toast]);

  /* ---- Kalkulasi Keranjang ---- */
  const byId  = useMemo(() => new Map(products.map((p) => [p.id, p])), [products]);
  const isOwner = user?.role === 'owner';
  const activeBranch = isOwner
    ? selectedBranch
    : (user?.branch || (user?.username === 'alfiamartdua' ? 'alfiamart2' : 'alfiamart1'));
  const branchStockKey = activeBranch ? `stock_${activeBranch}` : null;
  const branchName = activeBranch === 'alfiamart2' ? 'Alfiamart 2' : activeBranch === 'alfiamart1' ? 'Alfiamart 1' : '';
  const ownerNeedsBranch = isOwner && !activeBranch;

  const getAvailableStock = useCallback((p) => {
    if (!p || !branchStockKey) return 0;
    const stockVal = p[branchStockKey];
    return Math.max(0, Number(stockVal) || 0);
  }, [branchStockKey]);

  const lines = Object.values(cart).map((l) => {
    const product = byId.get(l.id);
    const saleUnit = getProductSaleUnit(product, l.sell_unit);
    return {
      ...l,
      price: saleUnit.price ?? l.price,
      unit_name: saleUnit.unit_name,
      multiplier: saleUnit.multiplier,
    };
  });
  const total = lines.reduce((s, l) => s + l.price * l.qty, 0);
  const count = lines.reduce((s, l) => s + l.qty, 0);

  const cartStockForProduct = (entries, productId, exceptKey) =>
    Object.values(entries)
      .filter((line) => line.id === productId && line.key !== exceptKey)
      .reduce((sum, line) => sum + line.qty * getProductSaleUnit(byId.get(productId), line.sell_unit).multiplier, 0);

  const add = (p, sellUnit = 'unit') => {
    const maxStock = getAvailableStock(p);
    const saleUnit = getProductSaleUnit(p, sellUnit);
    if (maxStock < saleUnit.multiplier) {
      toast.error(`Stok ${p.name} di toko ini habis`);
      return;
    }
    setCart((c) => {
      const key = cartLineKey(p.id, saleUnit.sell_unit);
      const curQty = c[key]?.qty || 0;
      const usedByOtherLines = cartStockForProduct(c, p.id, key);
      if (usedByOtherLines + (curQty + 1) * saleUnit.multiplier > maxStock) {
        toast.error(`Stok ${p.name} tidak cukup untuk menambah ${saleUnit.unit_name}`);
        return c;
      }
      return {
        ...c,
        [key]: {
          key, id: p.id, name: p.name, sell_unit: saleUnit.sell_unit,
          qty: curQty + 1, price: saleUnit.price,
        },
      };
    });
  };

  const setQty = (key, qty) => {
    const line = cart[key];
    const p = byId.get(line?.id);
    const maxStock = getAvailableStock(p);
    setCart((c) => {
      if (!Number.isFinite(qty) || qty < 1) return c;
      const targetQty = Math.floor(qty);
      const current = c[key];
      if (!current || !p) return c;
      const saleUnit = getProductSaleUnit(p, current.sell_unit);
      const usedByOtherLines = cartStockForProduct(c, p.id, key);
      const maxQty = Math.floor(Math.max(0, maxStock - usedByOtherLines) / saleUnit.multiplier);
      if (targetQty > maxQty) {
        toast.error(`Stok ${p.name} tidak mencukupi. Tersedia: ${formatProductStock(maxStock, p)}`);
        if (maxQty < 1) return c;
        return { ...c, [key]: { ...current, qty: maxQty } };
      }
      return { ...c, [key]: { ...current, qty: targetQty } };
    });
  };

  const setSaleUnit = (key, sellUnit) => {
    const line = cart[key];
    const product = byId.get(line?.id);
    if (!line || !product) return;
    const selected = getProductSaleUnit(product, sellUnit);
    const targetKey = cartLineKey(product.id, selected.sell_unit);
    if (targetKey === key) return;
    setCart((current) => {
      const currentLine = current[key];
      if (!currentLine) return current;
      const targetLine = current[targetKey];
      const usedByOtherLines = cartStockForProduct(current, product.id, key);
      const combinedQty = currentLine.qty + (targetLine?.qty || 0);
      const maxQty = Math.floor(Math.max(0, getAvailableStock(product) - usedByOtherLines) / selected.multiplier);
      if (combinedQty > maxQty) {
        toast.error(`Stok ${product.name} tidak cukup untuk satuan ${selected.unit_name}`);
        return current;
      }
      const { [key]: removed, ...rest } = current;
      return {
        ...rest,
        [targetKey]: {
          ...removed,
          ...targetLine,
          key: targetKey,
          sell_unit: selected.sell_unit,
          qty: combinedQty,
          price: selected.price,
        },
      };
    });
  };

  const remove = (key) => setCart((c) => { const { [key]: _, ...rest } = c; return rest; });

  const submit = async () => {
    if (lines.length === 0) return;
    if (ownerNeedsBranch) {
      toast.error('Pilih cabang sebelum menyimpan transaksi.');
      return;
    }
    if (payment === 'tunai') {
      const cashNum = cashReceived === '' ? 0 : Number(cashReceived);
      if (cashReceived === '' || !Number.isFinite(cashNum) || cashNum < total) {
        toast.error(`Uang diterima minimal ${rupiah(total)} untuk pembayaran tunai.`);
        return;
      }
    }
    // Validasi stok sebelum submit
    const stockUsedByProduct = new Map();
    for (const line of lines) {
      stockUsedByProduct.set(line.id, (stockUsedByProduct.get(line.id) || 0) + line.qty * line.multiplier);
    }
    for (const [productId, stockUsed] of stockUsedByProduct) {
      const product = byId.get(productId);
      const maxStock = getAvailableStock(product);
      if (stockUsed > maxStock) {
        toast.error(`Stok ${product.name} tidak mencukupi. Tersedia: ${formatProductStock(maxStock, product)}`);
        return;
      }
    }
    const now = new Date().toISOString();
    const cashNum = payment === 'tunai' && cashReceived !== '' ? Number(cashReceived) : null;
    const changeNum = cashNum !== null ? Math.max(0, cashNum - total) : null;
    const chosenBank = payment === 'transfer'
      ? (paymentSettings?.banks || []).find((b) => b.id === selectedBankId) || null
      : null;
    const transaction = {
      client_id: uuid(), payment_method: payment, occurred_at: now, created_at: now, status: 'tertunda', total,
      ...(cashNum !== null ? { cash_received: cashNum, change_amount: changeNum } : {}),
      ...(chosenBank ? { bank_name: `${chosenBank.bank_name} (${chosenBank.account_number})` } : {}),
      ...(isOwner ? { branch: selectedBranch } : {}),
      items: lines.map((line) => ({
        product_id: line.id,
        name: line.name,
        qty: line.qty,
        sell_unit: line.sell_unit,
        unit_name: line.unit_name,
        unit_price: line.price,
      })),
    };
    await putOutbox(transaction);
    // Kurangi stok lokal (state & IndexedDB) agar saat mode offline stok langsung berkurang
    const stockQtyById = new Map();
    for (const line of lines) {
      stockQtyById.set(line.id, (stockQtyById.get(line.id) || 0) + line.qty * line.multiplier);
    }
    const nextProducts = products.map((p) => {
      const bought = stockQtyById.get(p.id);
      if (!bought) return p;
      const curBranch = branchStockKey ? Math.max(0, Number(p[branchStockKey]) || 0) : 0;
      const nextBranch = Math.max(0, curBranch - bought);
      const nextTotal = Math.max(0, (Number(p.stock) || 0) - bought);
      return {
        ...p,
        ...(branchStockKey ? { [branchStockKey]: nextBranch } : {}),
        stock: nextTotal,
      };
    });
    setProducts(nextProducts);
    await replaceProducts(nextProducts);
    setCart({});
    await reloadOutbox();
    setReceipt({
      ...transaction,
      cashier: user?.name || user?.username || 'Kasir',
      branch_name: branchName || 'SRC Alfiamart',
    });
    toast.success(online ? 'Transaksi berhasil disimpan' : 'Tersimpan di perangkat (offline)');
    if (navigator.onLine) doSync();
  };

  // Global barcode scanner listener: tanpa perlu klik input apa pun, scan langsung masuk ke keranjang
  useEffect(() => {
    let buffer = '';
    let timer = null;

    const onKeyDown = (e) => {
      const tag = e.target?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.target?.isContentEditable) {
        return;
      }
      if (e.ctrlKey || e.altKey || e.metaKey) return;

      if (e.key === 'Enter') {
        const code = buffer.trim();
        buffer = '';
        if (timer) clearTimeout(timer);
        if (code.length >= 2) {
          e.preventDefault();
          const product = findProductByBarcode(products, code);
          if (product) add(product);
          else toast.error(`Barcode "${code}" tidak ditemukan di katalog.`);
        }
        return;
      }

      if (e.key.length === 1) {
        buffer += e.key;
        if (timer) clearTimeout(timer);
        timer = setTimeout(() => { buffer = ''; }, 150);
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      if (timer) clearTimeout(timer);
    };
  }, [products, toast]);

  const retry   = async (t) => { await putOutbox({ ...t, status: 'tertunda', error: undefined }); await reloadOutbox(); doSync(); };
  const discard = async (t) => {
    if (!window.confirm('Buang transaksi ini dari perangkat? Data tidak dapat dikembalikan.')) return;
    await deleteOutbox(t.client_id); await reloadOutbox();
  };
  const changeBranch = (branch) => {
    if (branch === selectedBranch) return;
    if (Object.keys(cart).length && !window.confirm('Mengganti cabang akan mengosongkan keranjang. Lanjutkan?')) return;
    setCart({});
    setSelectedBranch(branch);
  };

  const needle   = q.trim().toLowerCase();
  const filtered = (needle ? products.filter((p) => p.name.toLowerCase().includes(needle) || p.sku.toLowerCase().includes(needle)) : products)
    .slice()
    .sort((a, b) => {
      const aOut = getAvailableStock(a) <= 0 ? 1 : 0;
      const bOut = getAvailableStock(b) <= 0 ? 1 : 0;
      return aOut - bOut;
    });
  const shown    = filtered.slice(0, SHOW_MAX);

  return (
    <>
    <ReceiptPrint receipt={receipt} />
    <KelolaTransaksiModal
      open={kelolaOpen}
      onClose={() => setKelolaOpen(false)}
      settings={paymentSettings}
      onSaved={(data) => {
        setPaymentSettings(data);
        try { localStorage.setItem('src_payment_settings', JSON.stringify(data)); } catch {}
      }}
    />
    <div className="space-y-6 pb-12">
      {user?.role === 'owner' && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3.5 shadow-xs">
          <div>
            <p className="text-sm font-bold text-[#991B1B]">Kelola Transaksi (Owner)</p>
            <p className="text-xs text-[#B91C1C]">Atur foto QRIS dan daftar rekening bank untuk metode pembayaran.</p>
          </div>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => setKelolaOpen(true)}
          >
            <Settings size={15} />
            Kelola Transaksi
          </button>
        </div>
      )}
      {/* ── Status Bar Kasir & Sinkronisasi ── */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white p-3.5 shadow-xs">
        <div className="flex items-center gap-3">
          <span className="rounded-full border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1 text-xs font-semibold text-[#334155]">
            {branchName ? `Cabang: ${branchName}` : 'Pilih cabang'}
          </span>
          <div className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${
            online ? 'bg-[#ECFDF5] text-[#047857] border border-[#A7F3D0]' : 'bg-[#FEF2F2] text-[#B91C1C] border border-[#FECACA]'
          }`}>
            {online ? <Wifi size={14} className="animate-pulse" /> : <WifiOff size={14} />}
            <span>{online ? 'Mode Online' : 'Mode Offline'}</span>
          </div>

          {updatedAt && (
            <span className="hidden text-xs text-[#64748B] sm:inline">
              Sync harga: <strong className="text-[#334155]">{dateTime(updatedAt)}</strong>
            </span>
          )}

          {pending > 0 && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#FFFBEB] px-2.5 py-1 text-xs font-semibold text-[#B45309] border border-[#FDE68A]">
              <Clock size={13} />
              <span>{pending} antrean transaksi</span>
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => fetchPrices(true)}
            disabled={!online}
          >
            <RefreshCw size={14} />
            <span className="hidden sm:inline">Perbarui Katalog</span>
          </button>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={doSync}
            disabled={!online || syncing || pending === 0}
          >
            <Send size={14} />
            <span>{syncing ? 'Sinkronisasi...' : `Kirim Antrean (${pending})`}</span>
          </button>
        </div>
      </div>

      {isOwner && (
        <section className="flex flex-col gap-3 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <label htmlFor="pos-branch" className="font-semibold text-[#78350F]">Cabang transaksi owner</label>
            <p className="mt-0.5 text-xs text-[#92400E]">Stok dan transaksi akan menggunakan cabang yang dipilih.</p>
          </div>
          <Select
            id="pos-branch"
            className="sm:w-56"
            value={selectedBranch}
            onChange={(event) => changeBranch(event.target.value)}
          >
            <option value="">Pilih cabang…</option>
            <option value="alfiamart1">Alfiamart 1</option>
            <option value="alfiamart2">Alfiamart 2</option>
          </Select>
        </section>
      )}

      {/* ── Grid Utama Kasir: Panel Produk & Keranjang Desktop ── */}
      <div className="grid gap-6 lg:grid-cols-[1fr_24rem]">

        {/* ---- Bagian Kiri: Pencarian & Grid Produk ---- */}
        <section aria-label="Daftar produk" className="space-y-4">
          <div className="relative">
            <Search size={18} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#94A3B8]" />
            <label htmlFor="cari" className="sr-only">Cari produk kasir</label>
            <input
              id="cari"
              type="search"
              className="field !pl-11 h-12 text-sm shadow-xs placeholder:text-[#94A3B8]"
              placeholder="Ketik nama produk atau scan SKU..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>

          {ownerNeedsBranch ? (
            <div className="rounded-xl border border-dashed border-[#FCD34D] bg-white p-8 text-center text-sm text-[#92400E]">
              Pilih cabang terlebih dahulu untuk melihat stok yang tersedia.
            </div>
          ) : products.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#CBD5E1] bg-white py-16 text-center">
              <Package size={44} className="mb-2 text-[#CBD5E1]" />
              <p className="font-semibold text-[#0F172A]">
                {online ? 'Sedang memuat katalog toko...' : 'Belum ada data produk tersimpan.'}
              </p>
              {!online && <p className="text-xs text-[#64748B] mt-1">Sambungkan koneksi internet sekali untuk mengambil data harga.</p>}
            </div>
          ) : filtered.length === 0 ? (
            <div className="rounded-xl border border-[#E2E8F0] bg-white p-8 text-center text-[#64748B]">
              Produk dengan kata kunci &quot;{q}&quot; tidak ditemukan.
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 xl:grid-cols-4">
              {shown.map((p) => {
                const avail = getAvailableStock(p);
                const productLines = lines.filter((line) => line.id === p.id);
                const inCart = productLines.reduce((sum, line) => sum + line.qty, 0);
                const stockInCart = productLines.reduce((sum, line) => sum + line.qty * line.multiplier, 0);
                const isOutOfStock = avail <= 0;
                const isMaxInCart = stockInCart >= avail;
                return (
                  <button
                    key={p.id}
                    type="button"
                    disabled={isOutOfStock || isMaxInCart}
                    className={`product-card group text-left transition-all ${
                      isOutOfStock || isMaxInCart
                        ? 'opacity-60 cursor-not-allowed border-dashed bg-[#F8FAFC]'
                        : 'cursor-pointer focus:outline-none focus:ring-2 focus:ring-[#D6212A]'
                    }`}
                    onClick={() => add(p)}
                    aria-label={`Tambah ${p.name}, ${rupiah(p.price)} per ${p.unit}`}
                  >
                    {/* Placeholder Gambar Produk Modern */}
                    <div className="img-placeholder bg-gradient-to-br from-[#F8FAFC] to-[#F1F5F9] border-b border-[#E2E8F0]">
                      <ProductImage
                        src={p.image_url}
                        alt={p.name}
                        maxKb={50}
                        fallback={
                          <span className="font-bold text-xl tracking-wider text-[#94A3B8] group-hover:text-[#D6212A] transition-colors">
                            {initials(p.name)}
                          </span>
                        }
                      />
                      {inCart ? (
                        <div className="absolute top-2 right-2 flex h-6 w-6 items-center justify-center rounded-full bg-[#D6212A] text-[11px] font-bold text-white shadow-xs">
                          {inCart}
                        </div>
                      ) : null}
                      {/* Badge Stok Tersedia */}
                      <div className="absolute bottom-2 left-2">
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-bold font-mono ${
                            isOutOfStock
                              ? 'bg-[#FEF2F2] text-[#DC2626] border border-[#FECACA]'
                              : 'bg-white/90 text-[#334155] border border-[#E2E8F0] shadow-2xs'
                          }`}
                        >
                          Stok: {formatProductStock(avail, p)}
                        </span>
                      </div>
                    </div>

                    {/* Informasi Produk & Harga Bersih */}
                    <div className="flex flex-1 flex-col p-3.5">
                      <p className="line-clamp-2 text-sm font-semibold text-[#1E293B] group-hover:text-[#D6212A] transition-colors">
                        {p.name}
                      </p>
                      <span className="mt-0.5 text-xs text-[#94A3B8]">
                        per {p.unit} &middot; {p.sku}
                      </span>
                      {p.pack_unit && (
                        <span className="mt-1 text-[11px] font-semibold text-[#64748B]">
                          {rupiah(p.pack_price)} / {p.pack_unit}
                        </span>
                      )}

                      <div className="mt-3 flex items-center justify-between border-t border-[#F1F5F9] pt-2">
                        {/* Harga Toko Bersih Tanpa Background Norak */}
                        <span className="text-base font-bold font-mono text-[#D6212A]">
                          {rupiah(p.price)} / {p.unit}
                        </span>
                        <div
                          className={`flex h-7 w-7 items-center justify-center rounded-full transition-all ${
                            isOutOfStock || isMaxInCart
                              ? 'bg-[#E2E8F0] text-[#94A3B8]'
                              : 'bg-[#F1F5F9] text-[#475569] group-hover:bg-[#D6212A] group-hover:text-white'
                          }`}
                        >
                          <Plus size={15} />
                        </div>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          {filtered.length > SHOW_MAX && (
            <p className="text-center text-xs text-[#64748B]">
              Menampilkan {SHOW_MAX} dari {filtered.length} produk. Gunakan kolom pencarian untuk hasil lebih spesifik.
            </p>
          )}
        </section>

        {/* ---- Bagian Kanan: Keranjang Kasir POS ---- */}
        <section
          id="keranjang"
          aria-label="Keranjang"
          className="flex flex-col rounded-2xl border border-[#E2E8F0] bg-white shadow-xs sticky top-20 h-fit max-h-[calc(100vh-6rem)] overflow-hidden"
        >
          {/* Header Keranjang */}
          <div className="flex items-center justify-between border-b border-[#E2E8F0] px-5 py-4 bg-[#F8FAFC]">
            <div className="flex items-center gap-2">
              <ShoppingCart size={19} className="text-[#D6212A]" />
              <h2 className="font-bold text-base text-[#0F172A]">Keranjang Transaksi</h2>
            </div>
            {count > 0 && (
              <span className="rounded-full bg-[#D6212A] px-2.5 py-0.5 text-xs font-bold text-white">
                {count} item
              </span>
            )}
          </div>

          {/* List Item Keranjang */}
          <div className="flex-1 overflow-y-auto p-4 divide-y divide-[#F1F5F9] max-h-72">
            {lines.length === 0 ? (
              <div className="py-10 text-center">
                <ShoppingCart size={32} className="mx-auto mb-2 text-[#CBD5E1]" />
                <p className="text-sm font-medium text-[#64748B]">Keranjang belanja kosong</p>
                <p className="text-xs text-[#94A3B8] mt-0.5">Pilih produk di sebelah kiri untuk menambah.</p>
              </div>
            ) : (
              lines.map((l) => {
                const p = byId.get(l.id);
                const avail = getAvailableStock(p);
                const otherStock = cartStockForProduct(cart, l.id, l.key);
                const maxQty = Math.floor(Math.max(0, avail - otherStock) / l.multiplier);
                const isMax = l.qty >= maxQty;
                return (
                  <div key={l.key} className="py-3 first:pt-0 last:pb-0">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-sm text-[#1E293B] line-clamp-1">{l.name}</p>
                        <span className="text-[11px] text-[#64748B]">Sisa stok: {formatProductStock(avail, p)}</span>
                      </div>
                      <span className="font-mono font-bold text-sm text-[#0F172A] shrink-0">
                        {rupiah(l.price * l.qty)}
                      </span>
                    </div>

                    {p?.pack_unit && (
                      <div className="mt-2">
                        <label htmlFor={`sale-unit-${l.key}`} className="sr-only">Satuan {l.name}</label>
                        <Select
                          id={`sale-unit-${l.key}`}
                          className="max-w-40"
                          value={l.sell_unit}
                          onChange={(event) => setSaleUnit(l.key, event.target.value)}
                        >
                          <option value="unit">{p.unit}</option>
                          <option value="pack">{p.pack_unit}</option>
                        </Select>
                      </div>
                    )}
                    <div className="mt-2 flex items-center justify-between">
                      <div className="flex items-center gap-1.5 border border-[#E2E8F0] rounded-lg p-0.5 bg-[#F8FAFC]">
                        <button
                          type="button"
                          className="flex h-6 w-6 items-center justify-center rounded-md bg-white hover:bg-[#F1F5F9] text-[#475569] shadow-xs"
                          aria-label={`Kurangi ${l.name}`}
                          onClick={() => (l.qty > 1 ? setQty(l.key, l.qty - 1) : remove(l.key))}
                        >
                          {l.qty > 1 ? <Minus size={13} /> : <Trash2 size={13} className="text-[#DC2626]" />}
                        </button>
                        <input
                          aria-label={`Jumlah ${l.name}`}
                          className="w-10 text-center font-semibold text-xs bg-transparent border-0 focus:outline-none"
                          inputMode="numeric"
                          value={l.qty}
                          onChange={(e) => setQty(l.key, Number(e.target.value))}
                        />
                        <button
                          type="button"
                          disabled={isMax}
                          className={`flex h-6 w-6 items-center justify-center rounded-md shadow-xs ${
                            isMax
                              ? 'bg-[#E2E8F0] text-[#94A3B8] cursor-not-allowed'
                              : 'bg-white hover:bg-[#F1F5F9] text-[#475569] cursor-pointer'
                          }`}
                          aria-label={`Tambah ${l.name}`}
                          onClick={() => setQty(l.key, l.qty + 1)}
                        >
                          <Plus size={13} />
                        </button>
                      </div>

                      <span className="text-xs text-[#64748B]">
                        {l.qty} {l.unit_name} × {rupiah(l.price)}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Footer Pembayaran & Total */}
          <div className="border-t border-[#E2E8F0] bg-[#F8FAFC] p-5 space-y-4">
            <div className="flex items-baseline justify-between">
              <span className="text-sm font-semibold text-[#475569]">Total Pembayaran</span>
              <span className="text-2xl font-black font-mono text-[#D6212A]" data-testid="total">
                {rupiah(total)}
              </span>
            </div>

            {/* Pilihan Metode Bayar */}
            <div>
              <span className="block text-xs font-semibold text-[#475569] uppercase tracking-wider mb-2">
                Metode Pembayaran
              </span>
              <div className="grid grid-cols-3 gap-2">
                {PAYMENTS.map(({ id, label, icon: Icon }) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setPayment(id)}
                    className={`flex flex-col items-center justify-center gap-1 py-2 px-2 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
                      payment === id
                        ? 'bg-[#D6212A] text-white border-[#D6212A] shadow-xs'
                        : 'bg-white text-[#475569] border-[#CBD5E1] hover:bg-[#F1F5F9]'
                    }`}
                  >
                    <Icon size={16} />
                    <span>{label}</span>
                  </button>
                ))}
              </div>
            </div>

            {/* Detail Pembayaran Sesuai Metode */}
            {payment === 'tunai' && (
              <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 space-y-3">
                <div className="flex items-center justify-between text-xs text-[#475569]">
                  <span className="font-semibold">Total Harga Belanja</span>
                  <span className="font-mono font-bold text-[#0F172A]">{rupiah(total)}</span>
                </div>
                <div>
                  <label htmlFor="cash-received" className="block text-xs font-semibold text-[#475569] mb-1">
                    Uang Diterima
                  </label>
                  <input
                    id="cash-received"
                    type="number"
                    min="0"
                    inputMode="numeric"
                    placeholder="Masukkan nominal uang..."
                    className="field text-sm font-mono"
                    value={cashReceived}
                    onChange={(e) => setCashReceived(e.target.value)}
                  />
                </div>
                <div className="flex items-center justify-between border-t border-[#F1F5F9] pt-2 text-sm">
                  <span className="font-semibold text-[#475569]">Kembalian</span>
                  {(() => {
                    const receivedNum = Number(cashReceived) || 0;
                    const diff = receivedNum - total;
                    if (!cashReceived) {
                      return <span className="font-mono font-bold text-[#64748B]">Rp 0</span>;
                    }
                    if (diff < 0) {
                      return <span className="font-mono font-bold text-[#DC2626]">Kurang {rupiah(Math.abs(diff))}</span>;
                    }
                    return <span className="font-mono font-bold text-[#059669]">{rupiah(diff)}</span>;
                  })()}
                </div>
              </div>
            )}

            {payment === 'qris' && (
              <div className="rounded-xl border border-[#E2E8F0] bg-white p-2.5 text-center">
                {paymentSettings?.qris_image ? (
                  <button
                    type="button"
                    onClick={() => setQrisZoomed(true)}
                    className="mx-auto block cursor-zoom-in"
                    title="Klik untuk memperbesar QRIS"
                  >
                    <img
                      src={paymentSettings.qris_image}
                      alt="QRIS Pembayaran"
                      className="mx-auto max-h-36 object-contain"
                    />
                  </button>
                ) : (
                  <p className="text-xs text-[#64748B] py-4">
                    Gambar QRIS belum diunggah oleh Owner.
                  </p>
                )}
              </div>
            )}

            {payment === 'transfer' && (
              <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5 space-y-2.5">
                {Array.isArray(paymentSettings?.banks) && paymentSettings.banks.length > 0 ? (
                  paymentSettings.banks.map((b) => {
                    const active = selectedBankId === b.id;
                    return (
                      <button
                        key={b.id}
                        type="button"
                        onClick={() => setSelectedBankId(active ? '' : b.id)}
                        className={`w-full text-left flex items-center gap-3 rounded-lg border p-2.5 transition-all cursor-pointer ${
                          active
                            ? 'border-[#D6212A] bg-[#FEF2F2] ring-1 ring-[#D6212A]'
                            : 'border-[#F1F5F9] bg-[#F8FAFC] hover:border-[#CBD5E1]'
                        }`}
                      >
                        {b.logo_url ? (
                          <img src={b.logo_url} alt={b.bank_name} className="h-9 w-9 shrink-0 object-contain rounded border border-[#E2E8F0] bg-white p-0.5" />
                        ) : (
                          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded bg-[#E2E8F0] text-[#475569]">
                            <Landmark size={16} />
                          </div>
                        )}
                        <div className="min-w-0 flex-1">
                          <p className="text-xs font-bold text-[#0F172A]">{b.bank_name}</p>
                          <p className="text-xs font-mono font-semibold text-[#D6212A]">{b.account_number}</p>
                          <p className="text-[11px] text-[#475569] truncate">a.n. {b.account_name}</p>
                        </div>
                        {active && (
                          <span className="shrink-0 rounded-full bg-[#D6212A] px-2 py-0.5 text-[10px] font-bold text-white">
                            Dipilih
                          </span>
                        )}
                      </button>
                    );
                  })
                ) : (
                  <p className="text-xs text-[#64748B] text-center py-3">
                    Rekening bank transfer belum ditambahkan oleh Owner.
                  </p>
                )}
              </div>
            )}

            <button
              type="button"
              className="btn btn-primary w-full h-12 text-base font-bold shadow-sm"
              disabled={lines.length === 0 || ownerNeedsBranch}
              onClick={async () => {
                if (payment === 'tunai' && (cashReceived === '' || Number(cashReceived) < total)) {
                  await submit();
                  return;
                }
                await submit();
                setCashReceived('');
                setSelectedBankId('');
              }}
            >
              Simpan Transaksi
            </button>
          </div>
        </section>
      </div>

      {/* ── Riwayat Transaksi Offline di Perangkat ── */}
      <section className="rounded-2xl border border-[#E2E8F0] bg-white p-5 shadow-xs space-y-4">
        <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
          <div>
            <h2 className="font-bold text-base text-[#0F172A]">Antrean Transaksi Perangkat</h2>
            <p className="text-xs text-[#64748B]">
              Semua transaksi kasir di perangkat ini disimpan lokal secara aman.
            </p>
          </div>
          <span className="text-xs font-semibold text-[#64748B]">
            {outbox.length} tercatat
          </span>
        </div>

        {outbox.length === 0 ? (
          <p className="py-6 text-center text-sm text-[#94A3B8]">
            Belum ada transaksi yang dibuat pada sesi perangkat ini.
          </p>
        ) : (
          <div className="divide-y divide-[#E2E8F0] overflow-hidden rounded-xl border border-[#E2E8F0]">
            {outbox.slice(0, 10).map((t) => (
              <div key={t.client_id} className="flex flex-wrap items-center justify-between gap-3 p-3.5 hover:bg-[#F8FAFC]">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold font-mono text-sm text-[#0F172A]">{rupiah(t.total)}</span>
                    <span className="text-xs text-[#64748B]">&middot; {t.items.reduce((s, i) => s + i.qty, 0)} item</span>
                    <span className="rounded bg-[#F1F5F9] px-2 py-0.5 text-[11px] font-semibold uppercase text-[#475569]">
                      {t.payment_method}
                    </span>
                  </div>
                  <span className="text-xs text-[#94A3B8]">{dateTime(t.occurred_at)}</span>
                  {t.status === 'gagal' && (
                    <p className="mt-1 flex items-center gap-1 text-xs text-[#DC2626]">
                      <XCircle size={13} /> {t.error}
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <span className={`badge ${STATUS[t.status].cls}`}>
                    {STATUS[t.status].label}
                  </span>
                  {t.status === 'gagal' && (
                    <div className="flex gap-1.5">
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => retry(t)}>Coba Lagi</button>
                      <button type="button" className="btn btn-danger btn-sm" onClick={() => discard(t)}>Buang</button>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
    {qrisZoomed && paymentSettings?.qris_image && (
      <div
        className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4"
        onClick={() => setQrisZoomed(false)}
      >
        <div
          className="relative max-h-[90vh] max-w-[90vw] bg-white p-3 shadow-2xl"
          onClick={(e) => e.stopPropagation()}
        >
          <button
            type="button"
            onClick={() => setQrisZoomed(false)}
            aria-label="Tutup QRIS"
            className="absolute -right-3 -top-3 flex h-8 w-8 items-center justify-center rounded-full bg-white text-[#0F172A] shadow-md border border-[#E2E8F0] hover:bg-[#F1F5F9] cursor-pointer"
          >
            <X size={16} />
          </button>
          <img
            src={paymentSettings.qris_image}
            alt="QRIS Pembayaran"
            className="max-h-[82vh] max-w-[85vw] object-contain"
          />
        </div>
      </div>
    )}
    </>
  );
}

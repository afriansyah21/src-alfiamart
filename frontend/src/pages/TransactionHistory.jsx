import { useCallback, useEffect, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import { dateTime, rupiah } from '../format.js';
import { getProductSaleUnit } from '../utils/productUnits.js';
import Modal from '../components/Modal.jsx';
import Select from '../components/Select.jsx';
import DatePicker from '../components/DatePicker.jsx';
import ReceiptPrint from '../components/ReceiptPrint.jsx';
import { useToast } from '../components/Toast.jsx';
import { useAuth } from '../auth.jsx';
import { ChevronLeft, ChevronRight, Download, Eye, FileText, Pencil, Plus, Printer, Trash2 } from 'lucide-react';

const LIMIT = 20;
const BRANCH_NAMES = { alfiamart1: 'Alfiamart 1', alfiamart2: 'Alfiamart 2' };

function dateBoundary(value, endOfDay = false) {
  if (!value) return undefined;
  return new Date(`${value}T${endOfDay ? '23:59:59.999' : '00:00:00'}`).toISOString();
}

function localDateTime(value) {
  const date = new Date(value);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

function makeEditForm(transaction) {
  return {
    payment_method: transaction.payment_method,
    occurred_at: localDateTime(transaction.occurred_at),
    items: transaction.items.map((item, index) => ({
      ...item,
      key: `${transaction.id}-${index}`,
    })),
  };
}

export default function TransactionHistory() {
  const { user } = useAuth();
  const toast = useToast();
  const isOwner = user.role === 'owner';
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [branch, setBranch] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ rows: [], meta: { total: 0 } });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [selected, setSelected] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState(null);
  const [products, setProducts] = useState([]);
  const [productsLoading, setProductsLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [newProductId, setNewProductId] = useState('');
  const [paymentMethod, setPaymentMethod] = useState('');
  const [printReceipt, setPrintReceipt] = useState(null);

  const handlePrintReceipt = (tx) => {
    if (!tx) return;
    setPrintReceipt({
      client_id: tx.client_id || tx.id,
      occurred_at: tx.occurred_at,
      cashier_name: tx.cashier_name,
      branch: tx.branch,
      payment_method: tx.payment_method,
      cash_received: tx.cash_received,
      change_amount: tx.change_amount,
      bank_name: tx.bank_name,
      total: tx.total,
      items: (tx.items || []).map((item) => ({
        product_id: item.product_id,
        name: item.product_name,
        qty: item.qty,
        sell_unit: item.sell_unit,
        unit_name: item.unit_name,
        unit_price: item.unit_price,
      })),
    });
    setTimeout(() => window.print(), 120);
  };
  const [exporting, setExporting] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError('');
    try {
      const response = await api.get('/transactions', {
        params: {
          from: dateBoundary(from),
          to: dateBoundary(to, true),
          branch: isOwner ? branch || undefined : undefined,
          payment_method: paymentMethod || undefined,
          page,
          limit: LIMIT,
        },
      });
      setData({ rows: response.data.data, meta: response.data.meta });
    } catch (error) {
      setLoadError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [from, to, branch, page, isOwner]);

  useEffect(() => { load(); }, [load]);

  const closeDetails = () => {
    setSelected(null);
    setEditing(false);
    setEditForm(null);
  };

  const openDetails = async (transaction) => {
    setSelected(transaction);
    setDetailLoading(true);
    setEditing(false);
    setEditForm(null);
    try {
      const response = await api.get(`/transactions/${transaction.id}`);
      setSelected(response.data.data);
    } catch (error) {
      toast.error(errorMessage(error));
      setSelected(null);
    } finally {
      setDetailLoading(false);
    }
  };

  const startEditing = async () => {
    if (!selected) return;
    if (products.length === 0) {
      setProductsLoading(true);
      try {
        const response = await api.get('/products', { params: { page: 1, limit: 200 } });
        setProducts(response.data.data);
      } catch (error) {
        toast.error(errorMessage(error));
        setProductsLoading(false);
        return;
      }
      setProductsLoading(false);
    }
    setEditForm(makeEditForm(selected));
    setEditing(true);
    setNewProductId('');
  };

  const changeItem = (key, changes) => {
    setEditForm((current) => ({
      ...current,
      items: current.items.map((item) => item.key === key ? { ...item, ...changes } : item),
    }));
  };

  const selectItemProduct = (key, productId) => {
    const product = products.find((entry) => entry.id === productId);
    if (product) changeItem(key, {
      product_id: product.id,
      product_name: product.name,
      sell_unit: 'unit',
      unit_name: product.unit,
      unit_price: product.price,
    });
  };

  const selectItemUnit = (key, sellUnit) => {
    const item = editForm?.items.find((entry) => entry.key === key);
    const product = products.find((entry) => entry.id === item?.product_id);
    if (!item || !product) return;
    const saleUnit = getProductSaleUnit(product, sellUnit);
    changeItem(key, {
      sell_unit: saleUnit.sell_unit,
      unit_name: saleUnit.unit_name,
      unit_price: saleUnit.price,
    });
  };

  const addItem = () => {
    const product = products.find((entry) => entry.id === newProductId);
    if (!product) return;
    setEditForm((current) => ({
      ...current,
      items: [...current.items, {
        key: `${Date.now()}-${Math.random()}`,
        product_id: product.id,
        product_name: product.name,
        qty: 1,
        sell_unit: 'unit',
        unit_name: product.unit,
        unit_price: product.price,
      }],
    }));
    setNewProductId('');
  };

  const saveEdit = async (event) => {
    event.preventDefault();
    if (!selected || !editForm) return;
    const occurredAt = new Date(editForm.occurred_at);
    const items = editForm.items.map((item) => ({
      product_id: item.product_id,
      qty: Number(item.qty),
      sell_unit: item.sell_unit || 'unit',
      unit_price: Number(item.unit_price),
    }));
    if (Number.isNaN(occurredAt.getTime()) || items.length === 0 ||
      items.some((item) => !Number.isInteger(item.qty) || item.qty < 1 ||
        !Number.isInteger(item.unit_price) || item.unit_price < 0)) {
      toast.error('Periksa waktu, jumlah, dan harga setiap barang.');
      return;
    }

    setBusy(true);
    try {
      const response = await api.put(`/transactions/${selected.id}`, {
        payment_method: editForm.payment_method,
        occurred_at: occurredAt.toISOString(),
        items,
      });
      setSelected(response.data.data);
      setEditing(false);
      setEditForm(null);
      toast.success('Perubahan transaksi berhasil disimpan.');
      await load();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const cancelTransaction = async () => {
    if (!selected || !window.confirm('Batalkan transaksi ini? Stok barang akan dikembalikan dan transaksi tetap tersimpan di riwayat.')) return;
    setBusy(true);
    try {
      const response = await api.delete(`/transactions/${selected.id}`);
      setSelected(response.data.data);
      setEditing(false);
      setEditForm(null);
      toast.success('Transaksi dibatalkan dan stok dikembalikan.');
      await load();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const exportTransactions = async (format) => {
    setExporting(format);
    try {
      const filters = {
        from: from || undefined,
        to: to || undefined,
        branch: branch || undefined,
        payment_method: paymentMethod || undefined,
      };
      const transactions = [];
      let total = Infinity;
      for (let exportPage = 1; transactions.length < total; exportPage += 1) {
        const response = await api.get('/transactions/export', {
          params: {
            ...filters,
            from: dateBoundary(from),
            to: dateBoundary(to, true),
            page: exportPage,
            limit: 500,
          },
        });
        transactions.push(...response.data.data);
        total = response.data.meta.total;
        if (response.data.data.length === 0) break;
      }

      if (transactions.length === 0) {
        toast.error('Tidak ada transaksi untuk diekspor pada filter ini.');
        return;
      }

      const { buildTransactionsCsv, buildTransactionsPdf, downloadExport, exportFilename } = await import('../utils/export.js');
      if (format === 'csv') {
        downloadExport(buildTransactionsCsv(transactions), exportFilename('transaksi', 'csv'), 'text/csv;charset=utf-8');
      } else {
        downloadExport(await buildTransactionsPdf(transactions, filters), exportFilename('transaksi', 'pdf'), 'application/pdf');
      }
      toast.success(`${transactions.length} transaksi berhasil diekspor.`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setExporting('');
    }
  };

  const totalPages = Math.max(1, Math.ceil(data.meta.total / LIMIT));
  const editTotal = editForm?.items.reduce(
    (total, item) => total + Number(item.qty || 0) * Number(item.unit_price || 0),
    0
  ) || 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-[#E2E8F0] pb-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Riwayat Transaksi</h1>
          <p className="mt-1 text-sm text-[#64748B]">
            {isOwner
              ? 'Lihat, ubah, atau batalkan transaksi dari kedua cabang.'
              : `Riwayat transaksi ${BRANCH_NAMES[user.branch] || 'cabang Anda'} (hanya baca).`}
          </p>
        </div>
        {isOwner && (
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-secondary btn-sm" disabled={!!exporting || loading} onClick={() => exportTransactions('csv')}>
              <Download size={15} />
              {exporting === 'csv' ? 'Menyiapkan CSV…' : 'Ekspor CSV'}
            </button>
            <button type="button" className="btn btn-secondary btn-sm" disabled={!!exporting || loading} onClick={() => exportTransactions('pdf')}>
              <FileText size={15} />
              {exporting === 'pdf' ? 'Menyiapkan PDF…' : 'Ekspor PDF'}
            </button>
          </div>
        )}
      </div>

      <section className="rounded-xl border border-[#E2E8F0] bg-white p-4 shadow-xs" aria-label="Filter riwayat transaksi">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="history-from" className="label">Dari tanggal</label>
            <DatePicker id="history-from" value={from} onChange={(event) => { setFrom(event.target.value); setPage(1); }} placeholder="Dari tanggal…" />
          </div>
          <div>
            <label htmlFor="history-to" className="label">Sampai tanggal</label>
            <DatePicker id="history-to" value={to} onChange={(event) => { setTo(event.target.value); setPage(1); }} placeholder="Sampai tanggal…" />
          </div>
          <div>
            <label htmlFor="history-payment" className="label">Metode pembayaran</label>
            <Select id="history-payment" value={paymentMethod} onChange={(event) => { setPaymentMethod(event.target.value); setPage(1); }}>
              <option value="">Semua metode</option>
              <option value="tunai">Tunai</option>
              <option value="qris">QRIS</option>
              <option value="transfer">Transfer</option>
            </Select>
          </div>
          {isOwner && (
            <div>
              <label htmlFor="history-branch" className="label">Cabang</label>
              <Select id="history-branch" value={branch} onChange={(event) => { setBranch(event.target.value); setPage(1); }}>
                <option value="">Semua cabang</option>
                <option value="alfiamart1">Alfiamart 1</option>
                <option value="alfiamart2">Alfiamart 2</option>
              </Select>
            </div>
          )}
          <div className="flex items-end">
            <button type="button" className="btn btn-secondary w-full" onClick={() => { setFrom(''); setTo(''); setBranch(''); setPaymentMethod(''); setPage(1); }}>
              Hapus filter
            </button>
          </div>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-[#E2E8F0] bg-white shadow-xs">
        {loading ? (
          <p className="p-8 text-center text-sm text-[#64748B]">Memuat riwayat transaksi…</p>
        ) : loadError ? (
          <div className="p-8 text-center" role="alert">
            <p className="text-sm text-[#B91C1C]">{loadError}</p>
            <button type="button" className="btn btn-secondary btn-sm mt-3" onClick={load}>Coba lagi</button>
          </div>
        ) : data.rows.length === 0 ? (
          <p className="p-8 text-center text-sm text-[#64748B]">Belum ada transaksi pada filter ini.</p>
        ) : (
          <>
          <div className="space-y-3 p-3 sm:hidden" aria-label="Daftar kartu riwayat transaksi">
            {data.rows.map((transaction) => (
              <article key={transaction.id} className="rounded-xl border border-[#E2E8F0] bg-white p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-bold text-[#0F172A]">{dateTime(transaction.occurred_at)}</p>
                    <p className="mt-1 text-xs text-[#64748B]">{BRANCH_NAMES[transaction.branch] || transaction.branch}</p>
                  </div>
                  {transaction.cancelled_at ? (
                    <span className="rounded-full border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-1 text-xs font-semibold text-[#B91C1C]">Dibatalkan</span>
                  ) : (
                    <span className="rounded-full border border-[#A7F3D0] bg-[#ECFDF5] px-2.5 py-1 text-xs font-semibold text-[#047857]">Selesai</span>
                  )}
                </div>
                <div className="mt-3 grid grid-cols-2 gap-3 rounded-lg bg-[#F8FAFC] p-3">
                  <div>
                    <p className="text-[11px] text-[#64748B]">Kasir</p>
                    <p className="text-sm font-semibold text-[#334155]">{transaction.cashier_name}</p>
                  </div>
                  <div>
                    <p className="text-[11px] text-[#64748B]">Pembayaran</p>
                    <p className="text-sm font-semibold capitalize text-[#334155]">{transaction.payment_method}</p>
                  </div>
                </div>
                <div className="mt-3 flex items-center justify-between gap-3">
                  <p className="text-lg font-black text-[#D6212A]">{rupiah(transaction.total)}</p>
                  <button type="button" className="btn btn-secondary btn-sm min-h-10" onClick={() => openDetails(transaction)}>
                    <Eye size={14} />
                    Detail
                  </button>
                </div>
              </article>
            ))}
          </div>
          <div className="hidden overflow-x-auto sm:block">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="bg-[#F8FAFC] text-xs uppercase tracking-wide text-[#64748B]">
                <tr>
                  <th className="px-4 py-3 font-semibold">Waktu</th>
                  <th className="px-4 py-3 font-semibold">Cabang</th>
                  <th className="px-4 py-3 font-semibold">Kasir</th>
                  <th className="px-4 py-3 font-semibold">Pembayaran</th>
                  <th className="px-4 py-3 text-right font-semibold">Total</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 text-right font-semibold">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {data.rows.map((transaction) => (
                  <tr key={transaction.id} className="hover:bg-[#F8FAFC]">
                    <td className="whitespace-nowrap px-4 py-3">{dateTime(transaction.occurred_at)}</td>
                    <td className="px-4 py-3">{BRANCH_NAMES[transaction.branch] || transaction.branch}</td>
                    <td className="px-4 py-3">{transaction.cashier_name}</td>
                    <td className="px-4 py-3 capitalize">{transaction.payment_method}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-right font-semibold">{rupiah(transaction.total)}</td>
                    <td className="px-4 py-3">
                      {transaction.cancelled_at ? (
                        <span className="rounded-full border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-1 text-xs font-semibold text-[#B91C1C]">Dibatalkan</span>
                      ) : (
                        <span className="rounded-full border border-[#A7F3D0] bg-[#ECFDF5] px-2.5 py-1 text-xs font-semibold text-[#047857]">Selesai</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => openDetails(transaction)}>
                        <Eye size={14} />
                        Detail
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </>
        )}
      </section>

      {data.meta.total > LIMIT && (
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between px-1">
          <p className="text-xs text-[#64748B]">
            {data.meta.total} transaksi · Halaman {page} dari {totalPages}
          </p>
          <div className="flex items-center gap-1.5">
            <button type="button" className="btn btn-secondary btn-sm" disabled={page <= 1} onClick={() => setPage((current) => current - 1)}>
              <ChevronLeft size={15} /> Sebelumnya
            </button>
            <button type="button" className="btn btn-secondary btn-sm" disabled={page >= totalPages} onClick={() => setPage((current) => current + 1)}>
              Berikutnya <ChevronRight size={15} />
            </button>
          </div>
        </div>
      )}

      {selected && (
        <Modal
          title={editing ? 'Ubah transaksi' : `Detail transaksi · ${BRANCH_NAMES[selected.branch] || selected.branch}`}
          onClose={closeDetails}
          wide
        >
          {detailLoading ? (
            <p className="py-8 text-center text-sm text-[#64748B]">Memuat detail transaksi…</p>
          ) : editing && editForm ? (
            <form className="space-y-5" onSubmit={saveEdit}>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="edit-payment" className="label">Metode pembayaran</label>
                  <Select id="edit-payment" value={editForm.payment_method} onChange={(event) => setEditForm((current) => ({ ...current, payment_method: event.target.value }))}>
                    <option value="tunai">Tunai</option>
                    <option value="qris">QRIS</option>
                    <option value="transfer">Transfer</option>
                  </Select>
                </div>
                <div>
                  <label htmlFor="edit-occurred" className="label">Waktu transaksi</label>
                  <input id="edit-occurred" type="datetime-local" className="field" value={editForm.occurred_at} onChange={(event) => setEditForm((current) => ({ ...current, occurred_at: event.target.value }))} required />
                </div>
              </div>

              <div>
                <div className="mb-2 flex items-center justify-between gap-3">
                  <h3 className="font-semibold text-[#0F172A]">Barang transaksi</h3>
                  <span className="text-sm font-semibold text-[#0F172A]">{rupiah(editTotal)}</span>
                </div>
                <div className="space-y-3">
                  {editForm.items.map((item) => (
                    <div key={item.key} className="grid gap-2 rounded-lg border border-[#E2E8F0] p-3 sm:grid-cols-[minmax(0,1fr)_7rem_6rem_8rem_auto] sm:items-end">
                      <div>
                        <label htmlFor={`product-${item.key}`} className="label">Produk</label>
                        <Select id={`product-${item.key}`} value={item.product_id} onChange={(event) => selectItemProduct(item.key, event.target.value)}>
                          {!products.some((product) => product.id === item.product_id) && (
                            <option value={item.product_id}>{item.product_name} (produk lama)</option>
                          )}
                          {products.map((product) => (
                            <option key={product.id} value={product.id}>{product.name} · {product.sku}</option>
                          ))}
                        </Select>
                      </div>
                      <div>
                        <label htmlFor={`unit-${item.key}`} className="label">Satuan</label>
                        <Select
                          id={`unit-${item.key}`}
                          value={item.sell_unit || 'unit'}
                          onChange={(event) => selectItemUnit(item.key, event.target.value)}
                        >
                          <option value="unit">{products.find((product) => product.id === item.product_id)?.unit || item.unit_name || 'pcs'}</option>
                          {products.find((product) => product.id === item.product_id)?.pack_unit && (
                            <option value="pack">{products.find((product) => product.id === item.product_id).pack_unit}</option>
                          )}
                        </Select>
                      </div>
                      <div>
                        <label htmlFor={`qty-${item.key}`} className="label">Jumlah</label>
                        <input id={`qty-${item.key}`} className="field" type="number" min="1" step="1" value={item.qty} onChange={(event) => changeItem(item.key, { qty: event.target.value })} required />
                      </div>
                      <div>
                        <label htmlFor={`price-${item.key}`} className="label">Harga satuan</label>
                        <input id={`price-${item.key}`} className="field" type="number" min="0" step="1" value={item.unit_price} onChange={(event) => changeItem(item.key, { unit_price: event.target.value })} required />
                      </div>
                      <button type="button" className="btn-icon text-[#B91C1C]" aria-label={`Hapus ${item.product_name}`} disabled={editForm.items.length === 1} onClick={() => setEditForm((current) => ({ ...current, items: current.items.filter((entry) => entry.key !== item.key) }))}>
                        <Trash2 size={16} />
                      </button>
                    </div>
                  ))}
                </div>
                <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                  <Select className="flex-1" aria-label="Pilih produk untuk ditambahkan" value={newProductId} onChange={(event) => setNewProductId(event.target.value)} disabled={productsLoading}>
                    <option value="">Pilih produk untuk ditambahkan</option>
                    {products.map((product) => <option key={product.id} value={product.id}>{product.name} · {product.sku}</option>)}
                  </Select>
                  <button type="button" className="btn btn-secondary" disabled={!newProductId || productsLoading} onClick={addItem}>
                    <Plus size={15} /> Tambah barang
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap justify-end gap-2 border-t border-[#E2E8F0] pt-4">
                <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => { setEditing(false); setEditForm(null); }}>Batal</button>
                <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Menyimpan…' : 'Simpan perubahan'}</button>
              </div>
            </form>
          ) : (
            <div className="space-y-5">
              <dl className="grid gap-3 rounded-lg bg-[#F8FAFC] p-4 sm:grid-cols-2">
                <div><dt className="text-xs text-[#64748B]">Waktu</dt><dd className="font-medium">{dateTime(selected.occurred_at)}</dd></div>
                <div><dt className="text-xs text-[#64748B]">Kasir</dt><dd className="font-medium">{selected.cashier_name}</dd></div>
                <div><dt className="text-xs text-[#64748B]">Metode pembayaran</dt><dd className="font-medium capitalize">{selected.payment_method}</dd></div>
                {selected.payment_method === 'tunai' && (
                  <>
                    <div><dt className="text-xs text-[#64748B]">Uang diterima</dt><dd className="font-medium font-mono">{selected.cash_received != null ? rupiah(selected.cash_received) : '-'}</dd></div>
                    <div><dt className="text-xs text-[#64748B]">Kembalian</dt><dd className="font-medium font-mono">{selected.cash_received != null ? rupiah(selected.change_amount ?? Math.max(0, Number(selected.cash_received) - Number(selected.total))) : '-'}</dd></div>
                  </>
                )}
                {selected.payment_method === 'transfer' && (
                  <div><dt className="text-xs text-[#64748B]">Transfer ke</dt><dd className="font-medium">{selected.bank_name || '-'}</dd></div>
                )}
                <div><dt className="text-xs text-[#64748B]">Status</dt><dd className="font-medium">{selected.cancelled_at ? `Dibatalkan ${dateTime(selected.cancelled_at)}` : 'Selesai'}</dd></div>
                {selected.cancelled_by && <div><dt className="text-xs text-[#64748B]">Dibatalkan oleh</dt><dd className="font-medium">{selected.cancelled_by}</dd></div>}
              </dl>
              <div className="overflow-x-auto rounded-lg border border-[#E2E8F0]">
                <table className="w-full min-w-[480px] text-left text-sm">
                  <thead className="bg-[#F8FAFC] text-xs uppercase text-[#64748B]">
                    <tr><th className="px-3 py-2">Produk</th><th className="px-3 py-2 text-right">Harga</th><th className="px-3 py-2 text-right">Jumlah</th><th className="px-3 py-2 text-right">Subtotal</th></tr>
                  </thead>
                  <tbody className="divide-y divide-[#E2E8F0]">
                    {selected.items?.map((item, index) => (
                      <tr key={`${item.product_id}-${index}`}>
                        <td className="px-3 py-2">{item.product_name}</td>
                        <td className="px-3 py-2 text-right">{rupiah(item.unit_price)}</td>
                        <td className="px-3 py-2 text-right">{item.qty} {item.unit_name || 'pcs'}</td>
                        <td className="px-3 py-2 text-right font-medium">{rupiah(item.subtotal)}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot className="border-t border-[#E2E8F0] bg-[#F8FAFC]">
                    <tr><th colSpan="3" className="px-3 py-3 text-right">Total</th><th className="px-3 py-3 text-right">{rupiah(selected.total)}</th></tr>
                  </tfoot>
                </table>
              </div>
              <div className="flex flex-col gap-2 border-t border-[#E2E8F0] pt-4">
                <button type="button" className="btn btn-secondary w-full" onClick={() => handlePrintReceipt(selected)}>
                  <Printer size={15} />
                  <span>Cetak Struk</span>
                </button>
                {isOwner && !selected.cancelled_at && (
                  <>
                    <button type="button" className="btn btn-danger w-full" disabled={busy} onClick={cancelTransaction}>Batalkan transaksi</button>
                    <button type="button" className="btn btn-primary w-full" disabled={busy || productsLoading} onClick={startEditing}>
                      <Pencil size={15} /> {productsLoading ? 'Memuat produk…' : 'Ubah transaksi'}
                    </button>
                  </>
                )}
              </div>
            </div>
          )}
        </Modal>
      )}
      <ReceiptPrint receipt={printReceipt} />
    </div>
  );
}

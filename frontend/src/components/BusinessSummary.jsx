import { useCallback, useEffect, useRef, useState } from 'react';
import Select from './Select.jsx';
import { AlertCircle, BarChart3, RefreshCw, TrendingUp } from 'lucide-react';
import { getSummary } from '../api/ai.js';
import { errorMessage } from '../api/client.js';
import { dateTime, rupiah } from '../format.js';

const PERIODS = [
  ['hari_ini', 'Hari ini'],
  ['kemarin', 'Kemarin'],
  ['7_hari_terakhir', '7 hari terakhir'],
  ['minggu_ini', 'Minggu ini'],
  ['minggu_lalu', 'Minggu lalu'],
  ['bulan_ini', 'Bulan ini'],
  ['bulan_lalu', 'Bulan lalu'],
];

function Metric({ label, value, detail }) {
  return (
    <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-3">
      <p className="text-[11px] font-semibold text-slate-500 leading-tight">{label}</p>
      <div>
        <p className="mt-1 text-lg font-bold text-slate-900 whitespace-nowrap">{value}</p>
        {detail ? <p className="mt-0.5 text-[11px] text-slate-500">{detail}</p> : null}
      </div>
    </div>
  );
}

function SalesFacts({ facts }) {
  if (!facts) return null;

  const metrics = [
    ['Jumlah transaksi', facts.transactions],
    ['Total item', facts.total_items],
    ['Omzet', Number.isFinite(facts.revenue) ? rupiah(facts.revenue) : null],
    ['Perubahan omzet', Number.isFinite(facts.revenue_change_pct) ? `${facts.revenue_change_pct}%` : null],
  ].filter(([, value]) => value !== null && value !== undefined);

  return (
    <div className="space-y-4">
      {metrics.length > 0 ? (
        <div className="grid grid-cols-2 gap-2.5">
          {metrics.map(([label, value]) => <Metric key={label} label={label} value={value} />)}
        </div>
      ) : null}

      {Array.isArray(facts.top_products) && facts.top_products.length > 0 ? (
        <div>
          <h3 className="mb-2 text-sm font-semibold text-slate-800">Produk teratas</h3>
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
            {facts.top_products.map((product) => (
              <li key={product.sku} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                <span className="truncate text-slate-700">{product.name}</span>
                <span className="shrink-0 font-semibold text-slate-900">{product.qty} item</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {facts.by_branch && Object.keys(facts.by_branch).length > 0 ? (
        <div>
          <h3 className="mb-2 text-sm font-semibold text-slate-800">Per cabang</h3>
          <div className="grid gap-2 sm:grid-cols-2">
            {Object.entries(facts.by_branch).map(([branch, values]) => (
              <Metric
                key={branch}
                label={branch === 'alfiamart1' ? 'Alfiamart 1' : branch === 'alfiamart2' ? 'Alfiamart 2' : branch}
                value={Number.isFinite(values?.revenue) ? rupiah(values.revenue) : '—'}
                detail={Number.isFinite(values?.total_items) ? `${values.total_items} item terjual` : null}
              />
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

function PriceChangeFacts({ facts }) {
  if (!facts) return null;
  const items = Array.isArray(facts.items) ? facts.items : [];

  return (
    <div className="space-y-3">
      {Number.isFinite(facts.changes_count) ? (
        <Metric label="Jumlah perubahan harga" value={facts.changes_count} />
      ) : null}
      {items.length > 0 ? (
        <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {items.map((item, index) => (
            <li key={`${item.sku}-${item.changed_at || index}`} className="px-3 py-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-semibold text-slate-800">{item.name}</p>
                  <p className="text-xs text-slate-500">{item.sku}</p>
                </div>
                {item.changed_at ? <time className="text-xs text-slate-500">{dateTime(item.changed_at)}</time> : null}
              </div>
              <p className="mt-2 text-sm text-slate-700">
                {item.old_price === null || item.old_price === undefined ? 'Produk baru' : rupiah(item.old_price)}
                {' → '}
                <span className="font-semibold text-brand">{rupiah(item.new_price)}</span>
              </p>
            </li>
          ))}
        </ul>
      ) : facts.changes_count === 0 ? (
        <p className="rounded-lg bg-slate-50 px-3 py-3 text-sm text-slate-600">Tidak ada perubahan harga pada periode ini.</p>
      ) : null}
    </div>
  );
}

export default function BusinessSummary() {
  const [type, setType] = useState('sales');
  const [period, setPeriod] = useState('kemarin');
  const [data, setData] = useState(null);
  const [dataQuery, setDataQuery] = useState(null);
  const [loading, setLoading] = useState(false);
  const [hasLoaded, setHasLoaded] = useState(false);
  const [error, setError] = useState('');
  const requestId = useRef(0);

  const loadSummary = useCallback(async () => {
    const currentRequestId = ++requestId.current;
    setLoading(true);
    setError('');
    try {
      const result = await getSummary({ type, period });
      if (currentRequestId !== requestId.current) return;
      setData(result);
      setDataQuery({ type, period });
      setHasLoaded(true);
    } catch (err) {
      if (currentRequestId === requestId.current) setError(errorMessage(err));
    } finally {
      if (currentRequestId === requestId.current) setLoading(false);
    }
  }, [period, type]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  const currentData = dataQuery?.type === type && dataQuery?.period === period ? data : null;
  const hasFacts = currentData?.facts !== null && currentData?.facts !== undefined;

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5" aria-labelledby="summary-title">
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#FFFBEB] text-amber-700">
          <BarChart3 size={20} />
        </span>
        <div className="min-w-0 flex-1">
          <h2 id="summary-title" className="font-bold text-slate-900">Ringkasan Bisnis</h2>
          <p className="mt-0.5 text-xs text-slate-500">Lihat penjualan dan perubahan harga.</p>
        </div>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-start">
        <div className="min-w-0">
          <label htmlFor="summary-type" className="label">Jenis ringkasan</label>
          <Select id="summary-type" value={type} onChange={(event) => setType(event.target.value)}>
            <option value="sales">Penjualan</option>
            <option value="price_changes">Perubahan harga</option>
          </Select>
        </div>
        <div className="min-w-0">
          <label htmlFor="summary-period" className="label">Periode</label>
          <Select id="summary-period" value={period} onChange={(event) => setPeriod(event.target.value)}>
            {PERIODS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </Select>
        </div>
        <button type="button" className="btn btn-secondary sm:mt-[25px]" onClick={loadSummary} disabled={loading}>
          <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
          <span>{loading ? 'Memuat' : 'Segarkan'}</span>
        </button>
      </div>

      {error ? (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">
          <AlertCircle size={17} className="mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      <div className="mt-4 space-y-4" aria-live="polite">
        {loading && !currentData ? (
          <p className="py-6 text-center text-sm text-slate-500" role="status">Memuat ringkasan…</p>
        ) : null}
        {!loading && !hasLoaded && !error ? (
          <p className="py-6 text-center text-sm text-slate-500">Pilih ringkasan untuk melihat data.</p>
        ) : null}
        {currentData ? (
          <>
            <div className="rounded-lg bg-slate-50 p-3">
              <p className="text-sm leading-relaxed text-slate-700">{currentData.text || 'Ringkasan belum tersedia.'}</p>
              {currentData.fallback ? <p className="mt-2 text-xs font-semibold text-amber-700">Jawaban cadangan · fakta belum tentu lengkap</p> : null}
              {currentData.generated_at ? (
                <p className="mt-2 text-xs text-slate-500">Diperbarui {dateTime(currentData.generated_at)}</p>
              ) : null}
            </div>
            {loading ? <p className="text-xs text-slate-500" role="status">Memperbarui ringkasan…</p> : null}
            {!hasFacts ? (
              <p className="rounded-lg border border-dashed border-slate-300 px-3 py-4 text-center text-sm text-slate-500">
                Data angka belum tersedia untuk ringkasan ini.
              </p>
            ) : type === 'sales' ? (
              <SalesFacts facts={currentData.facts} />
            ) : (
              <PriceChangeFacts facts={currentData.facts} />
            )}
          </>
        ) : null}
      </div>
      <p className="mt-4 flex items-start gap-1.5 text-xs text-slate-500">
        <TrendingUp size={14} className="mt-0.5 shrink-0" />
        Ringkasan ditampilkan sesuai data yang tersedia dari layanan.
      </p>
    </section>
  );
}

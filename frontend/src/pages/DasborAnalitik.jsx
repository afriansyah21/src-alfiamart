import { useEffect, useMemo, useState } from 'react';
import { ArrowUpRight, ChartColumn, RefreshCw, ShoppingCart, Wallet } from 'lucide-react';
import api, { errorMessage } from '../api/client.js';
import { rupiah } from '../format.js';

const DASBOR_URL = (import.meta.env.VITE_DASBOR_URL || 'https://src-alfiamart-dasbor.streamlit.app').replace(/\/+$/, '');
const BRANCH_NAMES = { alfiamart1: 'Alfiamart 1', alfiamart2: 'Alfiamart 2' };
const JAKARTA_DATE = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Jakarta',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});

function todayInJakarta() {
  const parts = Object.fromEntries(JAKARTA_DATE.formatToParts(new Date()).map(({ type, value }) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
}

function shiftDate(date, days) {
  const shifted = new Date(`${date}T00:00:00.000Z`);
  shifted.setUTCDate(shifted.getUTCDate() + days);
  return shifted.toISOString().slice(0, 10);
}

function dateLabel(date, options = { day: 'numeric', month: 'short' }) {
  return new Intl.DateTimeFormat('id-ID', { ...options, timeZone: 'UTC' })
    .format(new Date(`${date}T00:00:00.000Z`));
}

function shortRupiah(value) {
  if (value >= 1_000_000) return `Rp${new Intl.NumberFormat('id-ID', { maximumFractionDigits: 1 }).format(value / 1_000_000)} jt`;
  if (value >= 1_000) return `Rp${new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 }).format(value / 1_000)} rb`;
  return `Rp${value}`;
}

function makeDailySeries(from, to, trend) {
  const values = new Map(trend.map((item) => [item.date, item]));
  const count = (Date.parse(`${to}T00:00:00.000Z`) - Date.parse(`${from}T00:00:00.000Z`)) / 86_400_000 + 1;
  return Array.from({ length: count }, (_, index) => {
    const date = shiftDate(from, index);
    return values.get(date) || { date, transactions: 0, revenue: 0 };
  });
}

function SalesChart({ from, to, trend }) {
  const series = useMemo(() => makeDailySeries(from, to, trend), [from, to, trend]);
  const width = 800;
  const height = 260;
  const left = 64;
  const right = 12;
  const top = 14;
  const bottom = 38;
  const chartWidth = width - left - right;
  const chartHeight = height - top - bottom;
  const max = Math.max(1, ...series.map((item) => item.revenue));
  const step = chartWidth / Math.max(series.length, 1);
  const tickIndexes = [...new Set([0, Math.floor((series.length - 1) / 2), series.length - 1])];

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      className="h-64 w-full overflow-visible"
      role="img"
      aria-label={`Grafik omzet harian dari ${dateLabel(from, { day: 'numeric', month: 'long', year: 'numeric' })} sampai ${dateLabel(to, { day: 'numeric', month: 'long', year: 'numeric' })}`}
    >
      {[0, 1, 2, 3].map((line) => {
        const y = top + (chartHeight * line) / 3;
        const value = max * (1 - line / 3);
        return (
          <g key={line}>
            <line x1={left} x2={width - right} y1={y} y2={y} stroke="#E2E8F0" strokeDasharray={line === 3 ? undefined : '3 5'} />
            <text x={left - 8} y={y + 4} textAnchor="end" fill="#64748B" fontSize="11">{shortRupiah(value)}</text>
          </g>
        );
      })}
      {series.map((item, index) => {
        const barHeight = (item.revenue / max) * chartHeight;
        const barWidth = Math.max(1, step * 0.68);
        const x = left + index * step + (step - barWidth) / 2;
        const y = top + chartHeight - barHeight;
        return (
          <rect
            key={item.date}
            x={x}
            y={y}
            width={barWidth}
            height={Math.max(item.revenue > 0 ? 1 : 0, barHeight)}
            rx={Math.min(4, barWidth / 2)}
            fill="#D6212A"
            opacity="0.82"
          >
            <title>{`${dateLabel(item.date, { day: 'numeric', month: 'long', year: 'numeric' })}: ${rupiah(item.revenue)} · ${item.transactions} transaksi`}</title>
          </rect>
        );
      })}
      {tickIndexes.map((index) => {
        const x = left + index * step + step / 2;
        return (
          <text key={index} x={x} y={height - 10} textAnchor={index === 0 ? 'start' : index === series.length - 1 ? 'end' : 'middle'} fill="#64748B" fontSize="11">
            {dateLabel(series[index].date)}
          </text>
        );
      })}
    </svg>
  );
}

function MetricCard({ label, value, note, Icon }) {
  return (
    <article className="rounded-2xl border border-[#E2E8F0] bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-[#64748B]">{label}</p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-[#0F172A]">{value}</p>
        </div>
        <span className="rounded-xl bg-[#FDECEC] p-2.5 text-[#D6212A]"><Icon size={20} /></span>
      </div>
      <p className="mt-3 text-xs text-[#64748B]">{note}</p>
    </article>
  );
}

export default function DasborAnalitik() {
  const today = useMemo(todayInJakarta, []);
  const [from, setFrom] = useState(() => shiftDate(today, -29));
  const [to, setTo] = useState(today);
  const [branch, setBranch] = useState('');
  const [preset, setPreset] = useState(30);
  const [refresh, setRefresh] = useState(0);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!from || !to || from > to) {
      setLoading(false);
      setError('Tanggal awal harus sama dengan atau lebih awal dari tanggal akhir.');
      setData(null);
      return undefined;
    }

    const controller = new AbortController();
    setLoading(true);
    setError('');
    setData(null);
    api.get('/analytics/sales', {
      params: { from, to, branch: branch || undefined },
      signal: controller.signal,
    }).then((response) => {
      setData(response.data.data);
    }).catch((requestError) => {
      if (requestError.code !== 'ERR_CANCELED') setError(errorMessage(requestError));
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });

    return () => controller.abort();
  }, [from, to, branch, refresh]);

  const setRange = (days) => {
    setFrom(shiftDate(today, -(days - 1)));
    setTo(today);
    setPreset(days);
  };

  const summary = data?.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-[#E2E8F0] pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Analitik Penjualan</h1>
            <span className="inline-flex items-center rounded-full border border-[#A7F3D0] bg-[#ECFDF5] px-2.5 py-0.5 text-xs font-semibold text-[#065F46]">
              Data transaksi
            </span>
          </div>
          <p className="mt-1 text-sm text-[#64748B]">Omzet, transaksi, dan laba kotor dari database dengan pengelompokan tanggal WIB.</p>
        </div>
        <button type="button" onClick={() => setRefresh((value) => value + 1)} disabled={loading} className="btn btn-secondary self-start text-sm sm:self-auto">
          <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
          Muat ulang
        </button>
      </div>

      <section className="flex flex-col gap-4 rounded-2xl border border-[#E2E8F0] bg-white p-4 shadow-sm sm:flex-row sm:flex-wrap sm:items-end">
        <div className="flex flex-wrap gap-2" aria-label="Rentang cepat">
          {[7, 30, 90].map((days) => (
            <button
              type="button"
              key={days}
              onClick={() => setRange(days)}
              aria-pressed={preset === days}
              className={`rounded-lg border px-3 py-2 text-sm font-semibold transition-colors ${
                preset === days ? 'border-[#D6212A] bg-[#FDECEC] text-[#B51A22]' : 'border-[#E2E8F0] text-[#475569] hover:bg-[#F8FAFC]'
              }`}
            >
              {days} hari
            </button>
          ))}
        </div>
        <label className="min-w-[150px] flex-1 text-xs font-semibold text-[#475569]">
          Dari tanggal
          <input type="date" value={from} max={to || undefined} onChange={(event) => { setFrom(event.target.value); setPreset(null); }} className="field mt-1" />
        </label>
        <label className="min-w-[150px] flex-1 text-xs font-semibold text-[#475569]">
          Sampai tanggal
          <input type="date" value={to} max={today} min={from || undefined} onChange={(event) => { setTo(event.target.value); setPreset(null); }} className="field mt-1" />
        </label>
        <label className="min-w-[160px] flex-1 text-xs font-semibold text-[#475569]">
          Cabang
          <select value={branch} onChange={(event) => setBranch(event.target.value)} className="field mt-1">
            <option value="">Semua cabang</option>
            <option value="alfiamart1">{BRANCH_NAMES.alfiamart1}</option>
            <option value="alfiamart2">{BRANCH_NAMES.alfiamart2}</option>
          </select>
        </label>
      </section>

      {error && (
        <div role="alert" className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#991B1B]">
          {error}
        </div>
      )}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" aria-live="polite">
        <MetricCard
          label="Total omzet"
          value={loading ? 'Memuat…' : error ? '—' : rupiah(summary?.revenue ?? 0)}
          note={branch ? BRANCH_NAMES[branch] : 'Semua cabang'}
          Icon={Wallet}
        />
        <MetricCard
          label="Jumlah transaksi"
          value={loading ? 'Memuat…' : error ? '—' : new Intl.NumberFormat('id-ID').format(summary?.transactions ?? 0)}
          note="Transaksi yang tidak dibatalkan"
          Icon={ShoppingCart}
        />
        <MetricCard
          label="Rata-rata per transaksi"
          value={loading ? 'Memuat…' : error ? '—' : rupiah(summary?.average_ticket ?? 0)}
          note="Omzet dibagi jumlah transaksi"
          Icon={ChartColumn}
        />
        <MetricCard
          label="Laba kotor"
          value={loading ? 'Memuat…' : error ? '—' : summary?.gross_profit == null ? 'Belum tersedia' : rupiah(summary.gross_profit)}
          note={loading ? 'Menghitung HPP transaksi…' : error ? 'Data laba gagal dimuat.' : summary?.cost_missing_items
            ? `${new Intl.NumberFormat('id-ID').format(summary.cost_missing_items)} item belum memiliki snapshot HPP; laba belum ditampilkan.`
            : 'Omzet dikurangi HPP per item; pack dikonversi ke satuan dasar.'}
          Icon={Wallet}
        />
      </section>

      <section className="rounded-2xl border border-[#E2E8F0] bg-white p-5 shadow-sm">
        <div className="mb-4">
          <h2 className="font-bold text-[#0F172A]">Tren omzet harian</h2>
          <p className="mt-1 text-xs text-[#64748B]">
            {from && to ? `${dateLabel(from, { day: 'numeric', month: 'long', year: 'numeric' })} – ${dateLabel(to, { day: 'numeric', month: 'long', year: 'numeric' })}` : ''}
            {branch ? ` · ${BRANCH_NAMES[branch]}` : ' · Semua cabang'}
          </p>
        </div>
        {loading ? (
          <div className="flex h-64 items-center justify-center text-sm text-[#64748B]">Memuat data analitik…</div>
        ) : error ? (
          <div className="flex h-48 items-center justify-center rounded-xl bg-[#F8FAFC] px-4 text-center text-sm text-[#64748B]">
            Grafik tidak ditampilkan karena data gagal dimuat.
          </div>
        ) : data?.trend?.length ? (
          <SalesChart from={from} to={to} trend={data.trend} />
        ) : (
          <div className="flex h-48 items-center justify-center rounded-xl bg-[#F8FAFC] px-4 text-center text-sm text-[#64748B]">
            Belum ada transaksi pada rentang tanggal ini.
          </div>
        )}
      </section>

      <aside className="flex flex-col gap-3 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-sm font-semibold text-[#78350F]">Butuh eksplorasi analitik lebih lanjut?</p>
          <p className="mt-1 text-xs text-[#92400E]">Dasbor Streamlit tetap tersedia untuk analisis lanjutan dan saat ini menggunakan data simulasi.</p>
        </div>
        <a href={DASBOR_URL} target="_blank" rel="noopener noreferrer" className="btn btn-secondary shrink-0 text-sm">
          Buka dasbor eksplorasi <ArrowUpRight size={16} />
        </a>
      </aside>
    </div>
  );
}

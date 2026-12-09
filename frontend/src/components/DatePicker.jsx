import { useEffect, useMemo, useRef, useState } from 'react';
import { Calendar, ChevronLeft, ChevronRight, X } from 'lucide-react';

const MONTHS = [
  'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
  'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember',
];
const DAYS = ['Min', 'Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab'];

function formatDisplay(iso) {
  if (!iso) return '';
  const [y, m, d] = iso.split('-').map(Number);
  if (!y || !m || !d) return iso;
  return `${d} ${MONTHS[m - 1].slice(0, 3)} ${y}`;
}

function toIso(year, month, day) {
  return `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

export default function DatePicker({ id, value, onChange, placeholder = 'Pilih tanggal…' }) {
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState('day'); // 'day' | 'month' | 'year'
  const rootRef = useRef(null);

  const initialDate = useMemo(() => {
    if (value) {
      const [y, m] = value.split('-').map(Number);
      if (y && m) return { year: y, month: m - 1 };
    }
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() };
  }, [value]);

  const [view, setView] = useState(initialDate);

  useEffect(() => {
    if (open) {
      setView(initialDate);
      setMode('day');
    }
  }, [open, initialDate]);

  useEffect(() => {
    if (!open) return;
    const onDown = (e) => {
      if (rootRef.current && !rootRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const cells = useMemo(() => {
    const firstDay = new Date(view.year, view.month, 1).getDay();
    const daysInMonth = new Date(view.year, view.month + 1, 0).getDate();
    const list = [];
    for (let i = 0; i < firstDay; i += 1) list.push(null);
    for (let d = 1; d <= daysInMonth; d += 1) list.push(d);
    return list;
  }, [view.year, view.month]);

  const prevMonth = () => setView((v) => (v.month === 0 ? { year: v.year - 1, month: 11 } : { year: v.year, month: v.month - 1 }));
  const nextMonth = () => setView((v) => (v.month === 11 ? { year: v.year + 1, month: 0 } : { year: v.year, month: v.month + 1 }));

  const todayIso = toIso(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());

  const selectDate = (iso) => {
    setOpen(false);
    if (onChange) onChange({ target: { value: iso } });
  };

  return (
    <div ref={rootRef} className="relative w-full min-w-0">
      <button
        id={id}
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={`field flex w-full items-center justify-between gap-2 text-left text-xs sm:text-sm cursor-pointer ${
          open ? 'border-[#D6212A] ring-3 ring-[#D6212A]/12' : 'hover:border-[#CBD5E1] hover:bg-[#F8FAFC]'
        }`}
      >
        <span className={`truncate ${value ? 'font-medium text-[#0F172A]' : 'text-[#94A3B8]'}`}>
          {value ? formatDisplay(value) : placeholder}
        </span>
        <span className="flex items-center gap-1 shrink-0">
          {value && (
            <span
              role="button"
              tabIndex={0}
              aria-label="Hapus tanggal"
              onClick={(e) => { e.stopPropagation(); selectDate(''); }}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.stopPropagation(); selectDate(''); } }}
              className="rounded p-0.5 text-[#94A3B8] hover:bg-[#F1F5F9] hover:text-[#DC2626]"
            >
              <X size={13} />
            </span>
          )}
          <Calendar size={15} className={open ? 'text-[#D6212A]' : 'text-[#64748B]'} />
        </span>
      </button>

      {open && (
        <div className="absolute left-0 z-50 mt-1.5 w-72 rounded-2xl border border-[#E2E8F0] bg-white p-3.5 shadow-xl ring-1 ring-black/5">
          <div className="mb-3 flex items-center justify-between">
            <button
              type="button"
              onClick={() => {
                if (mode === 'year') setView((v) => ({ ...v, year: v.year - 12 }));
                else prevMonth();
              }}
              className="flex h-7 w-7 items-center justify-center rounded-lg border border-[#E2E8F0] text-[#475569] hover:bg-[#F8FAFC] cursor-pointer"
              aria-label="Sebelumnya"
            >
              <ChevronLeft size={15} />
            </button>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setMode((m) => (m === 'month' ? 'day' : 'month'))}
                className={`rounded-md px-2 py-0.5 text-sm font-bold transition-colors cursor-pointer ${
                  mode === 'month' ? 'bg-[#FEF2F2] text-[#D6212A]' : 'text-[#0F172A] hover:bg-[#F1F5F9]'
                }`}
              >
                {MONTHS[view.month]}
              </button>
              <button
                type="button"
                onClick={() => setMode((m) => (m === 'year' ? 'day' : 'year'))}
                className={`rounded-md px-2 py-0.5 text-sm font-bold transition-colors cursor-pointer ${
                  mode === 'year' ? 'bg-[#FEF2F2] text-[#D6212A]' : 'text-[#0F172A] hover:bg-[#F1F5F9]'
                }`}
              >
                {view.year}
              </button>
            </div>
            <button
              type="button"
              onClick={() => {
                if (mode === 'year') setView((v) => ({ ...v, year: v.year + 12 }));
                else nextMonth();
              }}
              className="flex h-7 w-7 items-center justify-center rounded-lg border border-[#E2E8F0] text-[#475569] hover:bg-[#F8FAFC] cursor-pointer"
              aria-label="Berikutnya"
            >
              <ChevronRight size={15} />
            </button>
          </div>

          {mode === 'year' ? (
            <div className="grid grid-cols-3 gap-1.5 py-1 text-center text-xs">
              {Array.from({ length: 12 }, (_, i) => view.year - 5 + i).map((yr) => (
                <button
                  key={yr}
                  type="button"
                  onClick={() => { setView((v) => ({ ...v, year: yr })); setMode('day'); }}
                  className={`rounded-lg py-2 font-semibold transition-colors cursor-pointer ${
                    yr === view.year
                      ? 'bg-[#D6212A] text-white'
                      : 'text-[#1E293B] hover:bg-[#F1F5F9]'
                  }`}
                >
                  {yr}
                </button>
              ))}
            </div>
          ) : mode === 'month' ? (
            <div className="grid grid-cols-3 gap-1.5 py-1 text-center text-xs">
              {MONTHS.map((mName, idx) => (
                <button
                  key={mName}
                  type="button"
                  onClick={() => { setView((v) => ({ ...v, month: idx })); setMode('day'); }}
                  className={`rounded-lg py-2 font-semibold transition-colors cursor-pointer ${
                    idx === view.month
                      ? 'bg-[#D6212A] text-white'
                      : 'text-[#1E293B] hover:bg-[#F1F5F9]'
                  }`}
                >
                  {mName.slice(0, 3)}
                </button>
              ))}
            </div>
          ) : (
            <>
              <div className="grid grid-cols-7 gap-1 text-center text-[11px] font-semibold text-[#94A3B8] mb-1">
                {DAYS.map((d) => <div key={d}>{d}</div>)}
              </div>

              <div className="grid grid-cols-7 gap-1 text-center text-xs">
                {cells.map((day, idx) => {
                  if (!day) return <div key={`empty-${idx}`} />;
                  const iso = toIso(view.year, view.month, day);
                  const isSelected = value === iso;
                  const isToday = todayIso === iso;
                  return (
                    <button
                      key={iso}
                      type="button"
                      onClick={() => selectDate(iso)}
                      className={`flex h-8 w-full items-center justify-center rounded-lg font-medium transition-colors cursor-pointer ${
                        isSelected
                          ? 'bg-[#D6212A] font-bold text-white shadow-xs'
                          : isToday
                            ? 'bg-[#FEF2F2] font-bold text-[#D6212A] border border-[#FECACA]'
                            : 'text-[#1E293B] hover:bg-[#F1F5F9]'
                      }`}
                    >
                      {day}
                    </button>
                  );
                })}
              </div>
            </>
          )}

          <div className="mt-3 flex items-center justify-between border-t border-[#F1F5F9] pt-2.5 text-xs">
            <button
              type="button"
              onClick={() => selectDate(todayIso)}
              className="font-semibold text-[#D6212A] hover:underline cursor-pointer"
            >
              Hari ini
            </button>
            <button
              type="button"
              onClick={() => selectDate('')}
              className="text-[#64748B] hover:text-[#0F172A] cursor-pointer"
            >
              Kosongkan
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

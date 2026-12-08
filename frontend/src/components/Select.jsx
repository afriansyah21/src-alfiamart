import { Children, useEffect, useMemo, useRef, useState } from 'react';
import { Check, ChevronDown } from 'lucide-react';

export default function Select({
  id,
  value,
  onChange,
  disabled = false,
  className = '',
  children,
  options: optionsProp,
  'aria-label': ariaLabel,
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef(null);

  const options = useMemo(() => {
    if (Array.isArray(optionsProp)) return optionsProp;
    return Children.toArray(children)
      .filter((child) => child && child.type === 'option')
      .map((child) => ({
        value: String(child.props.value ?? ''),
        label: child.props.children,
        disabled: Boolean(child.props.disabled),
      }));
  }, [children, optionsProp]);

  const selected = options.find((o) => String(o.value) === String(value ?? '')) || options[0];
  const labelText = selected ? String(selected.label ?? '') : 'Pilih...';
  const isLongLabel = labelText.length > 12;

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

  const handleSelect = (val) => {
    setOpen(false);
    if (onChange && String(val) !== String(value ?? '')) {
      onChange({ target: { value: val } });
    }
  };

  return (
    <div ref={rootRef} className={`relative w-full min-w-0 ${className}`}>
      <button
        id={id}
        type="button"
        disabled={disabled}
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => !disabled && setOpen((prev) => !prev)}
        className={`field flex w-full min-w-0 items-center justify-between gap-1.5 text-left cursor-pointer ${
          isLongLabel ? '!px-2.5 text-[11px] leading-tight' : 'text-xs sm:text-sm'
        } ${
          open ? 'border-[#D6212A] ring-3 ring-[#D6212A]/12' : ''
        } ${disabled ? 'cursor-not-allowed opacity-60' : 'hover:border-[#CBD5E1] hover:bg-[#F8FAFC]'}`}
      >
        <span className="min-w-0 flex-1 font-medium text-[#0F172A]">
          {selected ? selected.label : 'Pilih...'}
        </span>
        <ChevronDown
          size={16}
          className={`shrink-0 transition-transform duration-150 ${
            open ? 'rotate-180 text-[#D6212A]' : 'text-[#64748B]'
          }`}
        />
      </button>

      {open && (
        <ul
          role="listbox"
          className="absolute left-0 right-0 z-50 mt-1.5 max-h-60 overflow-auto rounded-xl border border-[#E2E8F0] bg-white p-1.5 shadow-xl ring-1 ring-black/5"
        >
          {options.map((opt) => {
            const isSelected = String(opt.value) === String(value ?? '');
            return (
              <li key={opt.value}>
                <button
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  disabled={opt.disabled}
                  onClick={() => !opt.disabled && handleSelect(opt.value)}
                  className={`flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors cursor-pointer ${
                    isSelected
                      ? 'bg-[#FEF2F2] font-semibold text-[#D6212A]'
                      : 'text-[#1E293B] hover:bg-[#F8FAFC]'
                  } ${opt.disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
                >
                  <span className="truncate">{opt.label}</span>
                  {isSelected && <Check size={15} className="shrink-0 text-[#D6212A]" />}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

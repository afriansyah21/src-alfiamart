import { useCallback, useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';

export default function Modal({ title, onClose, children, wide = false }) {
  const [visible, setVisible] = useState(false);
  const closingRef = useRef(false);

  const handleClose = useCallback(() => {
    if (closingRef.current) return;
    closingRef.current = true;
    setVisible(false);
    setTimeout(() => {
      onClose();
    }, 220);
  }, [onClose]);

  useEffect(() => {
    const id = requestAnimationFrame(() => setVisible(true));
    const onKey = (e) => e.key === 'Escape' && handleClose();
    document.addEventListener('keydown', onKey);
    return () => {
      cancelAnimationFrame(id);
      document.removeEventListener('keydown', onKey);
    };
  }, [handleClose]);

  return (
    <div
      className={`fixed inset-0 z-40 flex items-end justify-center lg:items-center lg:p-4 transition-opacity duration-200 ${
        visible ? 'opacity-100' : 'opacity-0'
      }`}
      style={{ background: 'rgba(31,35,40,0.55)' }}
      onMouseDown={(e) => e.target === e.currentTarget && handleClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`max-h-[92vh] w-full overflow-y-auto rounded-t-2xl bg-white lg:rounded-xl shadow-2xl transition-all duration-200 ease-out ${
          wide ? 'lg:max-w-3xl' : 'lg:max-w-lg'
        } ${
          visible
            ? 'translate-y-0 lg:scale-100 opacity-100'
            : 'translate-y-full lg:translate-y-0 lg:scale-90 opacity-0'
        }`}
      >
        {/* Header modal */}
        <div className="flex items-center justify-between gap-4 border-b border-[#E3E5E8] px-5 py-4">
          <h2 className="text-base font-semibold">{title}</h2>
          <button
            type="button"
            onClick={handleClose}
            aria-label="Tutup"
            className="btn-icon"
          >
            <X size={18} />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

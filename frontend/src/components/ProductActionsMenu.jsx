import { createPortal } from 'react-dom';
import { useEffect, useRef, useState } from 'react';
import { Barcode, History, MoreHorizontal, Pencil, Power, PowerOff, Trash2 } from 'lucide-react';

const MENU_WIDTH = 224;
const MENU_HEIGHT = 240;

export default function ProductActionsMenu({
  product,
  disabled = false,
  onPrint,
  onEdit,
  onHistory,
  onToggleActive,
  onDelete,
}) {
  const buttonRef = useRef(null);
  const menuRef = useRef(null);
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState({ top: 0, left: 0 });

  useEffect(() => {
    if (!open) return undefined;

    const closeOnOutside = (event) => {
      if (!buttonRef.current?.contains(event.target) && !menuRef.current?.contains(event.target)) {
        setOpen(false);
      }
    };
    const closeOnEscape = (event) => {
      if (event.key === 'Escape') setOpen(false);
    };
    const closeOnViewportChange = () => setOpen(false);

    document.addEventListener('pointerdown', closeOnOutside);
    document.addEventListener('keydown', closeOnEscape);
    window.addEventListener('resize', closeOnViewportChange);
    window.addEventListener('scroll', closeOnViewportChange, true);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutside);
      document.removeEventListener('keydown', closeOnEscape);
      window.removeEventListener('resize', closeOnViewportChange);
      window.removeEventListener('scroll', closeOnViewportChange, true);
    };
  }, [open]);

  const toggleMenu = () => {
    if (open) {
      setOpen(false);
      return;
    }

    const rect = buttonRef.current.getBoundingClientRect();
    const below = window.innerHeight - rect.bottom;
    const top = below >= MENU_HEIGHT
      ? rect.bottom + 6
      : Math.max(8, rect.top - MENU_HEIGHT - 6);
    const left = Math.max(8, Math.min(window.innerWidth - MENU_WIDTH - 8, rect.right - MENU_WIDTH));
    setPosition({ top, left });
    setOpen(true);
  };

  const runAction = (action) => () => {
    setOpen(false);
    action();
  };

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        className="btn-icon h-10 w-10"
        aria-label={`Aksi produk ${product.name}`}
        aria-haspopup="menu"
        aria-expanded={open}
        disabled={disabled}
        onClick={toggleMenu}
      >
        <MoreHorizontal size={19} />
      </button>
      {open && createPortal(
        <div
          ref={menuRef}
          role="menu"
          aria-label={`Aksi produk ${product.name}`}
          className="fixed z-[100] w-56 max-h-60 overflow-y-auto rounded-xl border border-[#E2E8F0] bg-white p-1.5 shadow-xl ring-1 ring-black/5"
          style={{ top: position.top, left: position.left }}
        >
          <button type="button" role="menuitem"           className="flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm text-[#334155] hover:bg-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D6212A]" onClick={runAction(onPrint)}>
            <Barcode size={16} />
            <span>Cetak barcode dan label</span>
          </button>
          <button type="button" role="menuitem"           className="flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm text-[#334155] hover:bg-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D6212A]" onClick={runAction(onEdit)}>
            <Pencil size={16} />
            <span>Ubah produk</span>
          </button>
          <button type="button" role="menuitem"           className="flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm text-[#334155] hover:bg-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D6212A]" onClick={runAction(onHistory)}>
            <History size={16} />
            <span>Riwayat perubahan harga</span>
          </button>
          <button
            type="button"
            role="menuitem"
            className={`flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm hover:bg-[#F8FAFC] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D6212A] ${product.is_active ? 'text-[#B45309]' : 'text-[#047857]'}`}
            onClick={runAction(onToggleActive)}
          >
            {product.is_active ? <PowerOff size={16} /> : <Power size={16} />}
            <span>{product.is_active ? 'Nonaktifkan produk' : 'Aktifkan kembali'}</span>
          </button>
          <button
            type="button"
            role="menuitem"
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm text-[#DC2626] hover:bg-[#FEF2F2] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D6212A]"
            onClick={runAction(onDelete)}
          >
            <Trash2 size={16} />
            <span>Hapus produk</span>
          </button>
        </div>,
        document.body,
      )}
    </>
  );
}

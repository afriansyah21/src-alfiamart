import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth.jsx';
import { LayoutGrid, ShoppingCart, LogOut, BookOpen, ShieldCheck, Boxes, Sparkles, History, UserCog, ChartColumn } from 'lucide-react';

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const desktopNavClass = ({ isActive }) =>
    `flex shrink-0 items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-semibold transition-all ${
      isActive
        ? 'bg-white/20 text-white shadow-xs'
        : 'text-white/80 hover:text-white hover:bg-white/10'
    }`;

  return (
    <div className="min-h-screen bg-transparent">
      {/* ── Header Merah Solid dengan Garis Aksen Kuning Emas Elegan ── */}
      <header className="top-bar">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-3 sm:gap-4 sm:px-6 py-3">

          {/* Logo & Brand Identity */}
          <div className="flex min-w-0 items-center gap-3">
            <img src="/putih.png" alt="Logo SRC Alfiamart" className="h-9 w-auto max-w-[120px] object-contain -translate-y-0.5" />
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <span className="text-base font-extrabold tracking-tight text-white leading-none">SRC Alfiamart</span>
                <span className="hidden sm:inline-flex rounded-md bg-[#FFC72C] px-1.5 py-0.2 text-[10px] font-black uppercase text-[#3A2A00]">
                  POS
                </span>
              </div>
              <p className="mt-1 text-[11px] text-white/75 font-medium leading-none">Minimarket POS &amp; Inventory</p>
            </div>
          </div>

          {/* Navigasi Header Modern (Katalog Owner, Kelola Katalog, Kasir POS, Ketersediaan Stok) */}
          <nav className="flex min-w-0 flex-1 items-center gap-1.5 overflow-x-auto" aria-label="Menu utama">
            {user.role === 'owner' ? (
              <>
                <NavLink to="/produk" className={desktopNavClass}>
                  <LayoutGrid size={17} />
                  <span>Katalog Owner</span>
                </NavLink>
                <NavLink to="/kelola-katalog" className={desktopNavClass}>
                  <BookOpen size={17} />
                  <span>Kelola Katalog</span>
                </NavLink>
                <NavLink to="/asisten" className={desktopNavClass}>
                  <Sparkles size={17} />
                  <span>Asisten AI</span>
                </NavLink>
                <NavLink to="/dasbor-analitik" className={desktopNavClass}>
                  <ChartColumn size={17} />
                  <span>Analitik</span>
                </NavLink>
                <NavLink to="/kasir" className={desktopNavClass}>
                  <ShoppingCart size={17} />
                  <span>Kasir POS</span>
                </NavLink>
                <NavLink to="/riwayat-transaksi" className={desktopNavClass}>
                  <History size={17} />
                  <span>Riwayat Transaksi</span>
                </NavLink>
              </>
            ) : (
              <>
                <NavLink to="/kasir" className={desktopNavClass}>
                  <ShoppingCart size={17} />
                  <span>Kasir POS</span>
                </NavLink>
                <NavLink to="/stok-cabang" className={desktopNavClass}>
                  <Boxes size={17} />
                  <span>Ketersediaan Stok</span>
                </NavLink>
                <NavLink to="/riwayat-transaksi" className={desktopNavClass}>
                  <History size={17} />
                  <span>Riwayat Transaksi</span>
                </NavLink>
              </>
            )}
          </nav>

          {/* User Profile & Logout */}
          <div className="flex items-center gap-3">
            {user.role !== 'owner' && (
              <div className="hidden lg:flex flex-col text-right">
                <span className="text-xs font-bold text-white leading-tight">{user.name}</span>
                <span className="text-[11px] text-white/80 capitalize flex items-center justify-end gap-1">
                  <ShieldCheck size={12} className="text-[#FFC72C]" />
                  Petugas Kasir
                </span>
              </div>
            )}

            {user.role === 'owner' && (
              <NavLink to="/akun" className={desktopNavClass}>
                <UserCog size={17} />
                <span>Akun</span>
              </NavLink>
            )}

            <button
              type="button"
              onClick={handleLogout}
              className="flex h-10 items-center gap-1.5 rounded-lg border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-bold text-white transition-all hover:bg-white/20 cursor-pointer"
              aria-label="Keluar"
            >
              <LogOut size={15} />
              <span className="hidden sm:inline">Keluar</span>
            </button>
          </div>
        </div>
      </header>

      {/* ── Main Konten ── */}
      <main className="mx-auto max-w-7xl px-3 sm:px-6 py-4 sm:py-6">
        <Outlet />
      </main>
    </div>
  );
}

import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './auth.jsx';
import Layout from './components/Layout.jsx';
import Login from './pages/Login.jsx';
import Products from './pages/Products.jsx';
import Kasir from './pages/Kasir.jsx';
import StokCabang from './pages/StokCabang.jsx';
import Katalog from './pages/Katalog.jsx';
import KelolaKatalog from './pages/KelolaKatalog.jsx';
import Asisten from './pages/Asisten.jsx';
import DasborAnalitik from './pages/DasborAnalitik.jsx';
import Akun from './pages/Akun.jsx';
import TransactionHistory from './pages/TransactionHistory.jsx';

function Protected({ roles, children }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="p-8 text-slate">Memuat…</p>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/kasir" replace />;
  return children;
}

export default function App() {
  const { user } = useAuth();
  return (
    <>
      <div className="pointer-events-none fixed bottom-0 left-0 z-0 overflow-hidden select-none" aria-hidden="true">
        <img
          src="/merah.png"
          alt=""
          className="w-96 sm:w-[460px] lg:w-[540px] -translate-x-1/4 translate-y-1/4 opacity-[0.08]"
        />
      </div>
      <div className="relative z-10">
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<Protected><Layout /></Protected>}>
            <Route path="/produk" element={<Protected roles={['owner']}><Products /></Protected>} />
            <Route path="/kelola-katalog" element={<Protected roles={['owner']}><KelolaKatalog /></Protected>} />
            <Route path="/asisten" element={<Protected roles={['owner']}><Asisten /></Protected>} />
            <Route path="/dasbor-analitik" element={<Protected roles={['owner']}><DasborAnalitik /></Protected>} />
            <Route path="/akun" element={<Protected roles={['owner']}><Akun /></Protected>} />
            <Route path="/kasir" element={<Kasir />} />
            <Route path="/stok-cabang" element={<StokCabang />} />
            <Route path="/riwayat-transaksi" element={<Protected roles={['owner', 'kasir']}><TransactionHistory /></Protected>} />
          </Route>
          <Route path="/katalog" element={<Katalog />} />
          <Route path="*" element={<Navigate to={user ? (user.role === 'owner' ? '/produk' : '/kasir') : '/login'} replace />} />
        </Routes>
      </div>
    </>
  );
}

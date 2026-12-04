import { Sparkles } from 'lucide-react';
import { useAuth } from '../auth.jsx';
import BusinessSummary from '../components/BusinessSummary.jsx';
import OwnerChat from '../components/OwnerChat.jsx';

export default function Asisten() {
  const { user } = useAuth();

  return (
    <div className="space-y-5">
      <header className="rounded-xl border border-[#FDE68A] bg-gradient-to-r from-[#FFFBEB] to-white p-5 sm:p-6">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white text-amber-700 shadow-sm">
            <Sparkles size={22} />
          </span>
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-amber-800">Ruang kerja owner</p>
            <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">Asisten AI</h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-600">
              Halo{user?.name ? `, ${user.name}` : ''}. Tanyakan informasi toko atau lihat ringkasan bisnis dari satu halaman.
            </p>
          </div>
        </div>
      </header>

      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(20rem,0.9fr)]">
        <OwnerChat ownerId={user.id} />
        <BusinessSummary />
      </div>
      <p className="text-xs text-slate-500">
        Jawaban AI dapat berupa informasi sementara. Periksa sumber dan konfirmasi perubahan harga secara manual sebelum menyimpan.
      </p>
    </div>
  );
}

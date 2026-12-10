import { useState } from 'react';
import { RefreshCw } from 'lucide-react';

// Dasbor Streamlit tim Data Science (data-science/dashboard/), ditampilkan lewat iframe.
// Alamat bisa diganti lewat VITE_DASBOR_URL tanpa mengubah kode.
const DASBOR_URL = (import.meta.env.VITE_DASBOR_URL || 'https://src-alfiamart-dasbor.streamlit.app').replace(/\/+$/, '');

// Mode embed resmi Streamlit: tanpa menu, ikon GitHub, dan badge pembuat app. Bila app sedang tidur, halaman ini
// menampilkan tombol untuk membangunkannya di dalam iframe.
const EMBED_URL = `${DASBOR_URL}/?embed=true`;

// sandbox tanpa allow-popups dan allow-top-navigation: link "Fullscreen" dan "Built with Streamlit" di footer embed
// (target=_blank) diblokir browser, jadi owner tidak dibawa ke halaman Streamlit lengkap yang memuat profil pembuat.
// Script, cookie, form (upload file), dan unduhan tetap diizinkan supaya dasbor berjalan normal.
const SANDBOX = 'allow-scripts allow-same-origin allow-forms allow-downloads';

export default function DasborAnalitik() {
  const [muatUlang, setMuatUlang] = useState(0);

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-[#E2E8F0] pb-5">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Dasbor Analitik</h1>
            <span className="inline-flex items-center rounded-full bg-[#FFFBEB] px-2.5 py-0.5 text-xs font-semibold text-[#B45309] border border-[#FDE68A]">
              Owner Portal
            </span>
          </div>
          <p className="mt-1 text-sm text-[#64748B]">
            Tren penjualan, produk terlaris, stok, prediksi 7 hari, dan saran dari tim Data Science.
          </p>
        </div>

        <button type="button" onClick={() => setMuatUlang((n) => n + 1)} className="btn btn-secondary text-sm font-semibold">
          <RefreshCw size={16} />
          <span>Muat ulang dasbor</span>
        </button>
      </div>

      <iframe
        key={muatUlang}
        src={EMBED_URL}
        sandbox={SANDBOX}
        title="Dasbor penjualan SRC Alfiamart"
        className="h-[calc(100vh-16rem)] min-h-[560px] w-full rounded-xl border border-[#E2E8F0] bg-white"
      />
      <p className="text-xs text-[#64748B]">
        Muncul pesan bahwa app sedang tidur? Klik tombol untuk membangunkannya di kotak di atas, tunggu sekitar satu menit,
        lalu klik Muat ulang dasbor bila dasbor belum tampil.
      </p>
    </div>
  );
}

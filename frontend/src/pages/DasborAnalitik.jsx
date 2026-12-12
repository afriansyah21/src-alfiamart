import { useCallback, useEffect, useRef, useState } from 'react';
import { AlarmClock, CircleCheck, Info, RefreshCw } from 'lucide-react';

// Dasbor Streamlit tim Data Science (data-science/dashboard/), ditampilkan lewat iframe.
// Alamat bisa diganti lewat VITE_DASBOR_URL tanpa mengubah kode.
const DASBOR_URL = (import.meta.env.VITE_DASBOR_URL || 'https://src-alfiamart-dasbor.streamlit.app').replace(/\/+$/, '');

// Mode embed resmi Streamlit: tanpa menu, ikon GitHub, dan badge pembuat app.
const EMBED_URL = `${DASBOR_URL}/?embed=true`;

// sandbox tanpa allow-popups dan allow-top-navigation: link "Fullscreen" dan "Built with Streamlit" di footer embed
// (target=_blank) diblokir browser, jadi owner tidak dibawa ke halaman Streamlit lengkap yang memuat profil pembuat.
// Script, cookie, form (upload file), dan unduhan tetap diizinkan supaya dasbor berjalan normal.
const SANDBOX = 'allow-scripts allow-same-origin allow-forms allow-downloads';

// --- Membangunkan app yang tidur -------------------------------------------------------------------------------
// App Streamlit Cloud gratis tidur setelah 12 jam tanpa pengunjung. Tombol biru di halaman tidurnya TIDAK berfungsi
// di dalam iframe: cookie keamanannya (SameSite=Lax) diblokir browser di iframe milik situs lain, sehingga permintaan
// bangun ditolak (403). Karena itu app dibangunkan lewat jendela kecil (bukan iframe).
//
// Status app dicek lewat ikon app di jalur internal Streamlit Cloud (/~/+/favicon.png): gambar termuat = app menyala,
// gagal = app tidur atau sedang bangun. Gambar boleh dimuat lintas situs tanpa cookie, jadi pengecekan ini jalan dari
// web app. Dengan begitu jendela kecil hanya dibuka saat app tidur, dan langsung ditutup begitu app menyala, sebelum
// owner sempat memakai link "Fullscreen" di jendela itu. Jalur /~/+/ bukan API resmi: bila suatu saat berubah,
// pengecekan selalu "tidur" dan jendela kecil tertutup setelah BATAS_TUNGGU_MS.
const CEK_URL = `${DASBOR_URL}/~/+/favicon.png`;
const JEDA_CEK_LATAR_MS = 20000; // pengecekan berkala selama app belum menyala
const JEDA_CEK_BANGUN_MS = 1500; // pengecekan cepat saat sedang dibangunkan
const BATAS_TUNGGU_MS = 150000;  // bangun dari tidur biasanya ±30 detik; beri ruang untuk server yang lambat

const TOMBOL_ABU = {
  background: '#F1F5F9', color: '#94A3B8', borderColor: '#E2E8F0', boxShadow: 'none', opacity: 1, cursor: 'not-allowed',
};
const TOOLTIP_BANGUN = {
  menyala: 'Dasbor sudah menyala, tidak perlu dibangunkan',
  cek: 'Sedang mengecek status dasbor…',
};

function cekMenyala() {
  return new Promise((selesai) => {
    const img = new Image();
    const batas = setTimeout(() => selesai(false), 5000);
    img.onload = () => { clearTimeout(batas); selesai(img.naturalWidth > 0); };
    img.onerror = () => { clearTimeout(batas); selesai(false); };
    img.referrerPolicy = 'no-referrer';
    img.src = `${CEK_URL}?cek=${Date.now()}`;
  });
}

export default function DasborAnalitik() {
  const [muatUlang, setMuatUlang] = useState(0);
  const [status, setStatus] = useState('cek');  // cek | menyala | tidur
  const [bangun, setBangun] = useState('diam'); // diam | jendela | selesai | diblokir | gagal
  const [detik, setDetik] = useState(0);
  const statusRef = useRef('cek');
  const jendela = useRef(null);
  const pewaktu = useRef(null);
  const mulai = useRef(0);
  const sedangCek = useRef(false);

  const tutupJendela = () => {
    clearInterval(pewaktu.current);
    pewaktu.current = null;
    if (jendela.current && !jendela.current.closed) jendela.current.close();
    jendela.current = null;
  };

  // Cek status; bila app baru saja menyala (sebelumnya tidur), dasbor di iframe dimuat ulang.
  const perbaruiStatus = useCallback(async () => {
    if (sedangCek.current) return statusRef.current === 'menyala';
    sedangCek.current = true;
    const menyala = await cekMenyala();
    sedangCek.current = false;
    const lama = statusRef.current;
    statusRef.current = menyala ? 'menyala' : 'tidur';
    setStatus(statusRef.current);
    if (menyala && lama === 'tidur') setMuatUlang((n) => n + 1);
    if (!menyala) setBangun((b) => (b === 'selesai' ? 'diam' : b)); // app tertidur lagi: hapus pesan "sudah menyala"
    return menyala;
  }, []);

  useEffect(() => {
    perbaruiStatus();
    const latar = setInterval(() => {
      if (statusRef.current !== 'menyala' && !pewaktu.current) perbaruiStatus();
    }, JEDA_CEK_LATAR_MS);
    return () => {
      clearInterval(latar);
      clearInterval(pewaktu.current);
      if (jendela.current && !jendela.current.closed) jendela.current.close();
    };
  }, [perbaruiStatus]);

  const bangunkan = () => {
    tutupJendela();
    if (statusRef.current === 'menyala') {
      setMuatUlang((n) => n + 1);
      setBangun('selesai');
      return;
    }
    const lebar = 560;
    const tinggi = 460;
    const kiri = Math.round(window.screenX + (window.outerWidth - lebar) / 2);
    const atas = Math.round(window.screenY + (window.outerHeight - tinggi) / 2);
    const w = window.open('', 'bangunkan-dasbor', `popup,width=${lebar},height=${tinggi},left=${kiri},top=${atas}`);
    if (!w) {
      setBangun('diblokir');
      return;
    }
    // Putuskan akses balik dari jendela kecil ke halaman ini, lalu buka halaman Streamlit di dalamnya. Bila jendela
    // bernama sama masih terbuka dari percobaan sebelumnya (sudah berisi Streamlit), opener tidak bisa diubah: lewati.
    try {
      w.opener = null;
    } catch {
      /* jendela lama dari percobaan sebelumnya */
    }
    w.location.href = EMBED_URL;
    jendela.current = w;
    mulai.current = Date.now();
    setDetik(0);
    setBangun('jendela');

    pewaktu.current = setInterval(async () => {
      setDetik(Math.round((Date.now() - mulai.current) / 1000));
      if (await perbaruiStatus()) {
        tutupJendela();
        setMuatUlang((n) => n + 1);
        setBangun('selesai');
      } else if (Date.now() - mulai.current > BATAS_TUNGGU_MS) {
        tutupJendela();
        setBangun('gagal');
      }
    }, JEDA_CEK_BANGUN_MS);
  };

  const pesan = {
    jendela: (
      <>
        Jendela kecil sudah terbuka. Klik tombol biru <b>Yes, get this app back up!</b> di jendela itu. Dasbor menyala
        dalam sekitar 30 detik; jendela kecil akan tertutup sendiri dan dasbor di bawah dimuat ulang otomatis
        ({detik} detik).
      </>
    ),
    selesai: <>Dasbor sudah menyala.</>,
    diblokir: (
      <>
        Browser memblokir jendela kecil. Izinkan pop-up untuk situs ini (ikon di ujung kanan kolom alamat), lalu klik{' '}
        <b>Bangunkan dasbor</b> lagi.
      </>
    ),
    gagal: (
      <>
        Dasbor belum menyala setelah {Math.round(BATAS_TUNGGU_MS / 60000)} menit. Klik <b>Bangunkan dasbor</b> lagi dan
        pastikan tombol biru di jendela kecil sudah diklik.
      </>
    ),
  };
  let isiPesan = pesan[bangun];
  if (!isiPesan && status === 'tidur') {
    isiPesan = (
      <>
        Dasbor sedang tidur karena lebih dari 12 jam tidak dibuka. Klik <b>Bangunkan dasbor</b>, lalu klik tombol biru di
        jendela kecil yang terbuka. Tombol biru di kotak dasbor di bawah tidak bisa dipakai dari halaman ini.
      </>
    );
  }
  const gayaPesan = {
    selesai: 'border-[#A7F3D0] bg-[#ECFDF5] text-[#065F46]',
    diblokir: 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]',
    gagal: 'border-[#FECACA] bg-[#FEF2F2] text-[#991B1B]',
  }[bangun] || 'border-[#BFDBFE] bg-[#EFF6FF] text-[#1E3A8A]';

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
            Tren penjualan, produk terlaris, stok, prediksi 7 hari.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {/* Tombol selalu tampil. Hanya aktif (merah) saat dasbor tidur; saat menyala atau masih dicek: abu-abu dan
              tidak bisa diklik. Gaya abu-abu ditulis inline karena .btn:disabled di index.css memudarkan tombol. */}
          <span title={TOOLTIP_BANGUN[status] || undefined}>
            <button
              type="button"
              onClick={bangunkan}
              disabled={status !== 'tidur' || bangun === 'jendela'}
              className={`btn text-sm font-semibold ${status === 'tidur' ? 'btn-primary' : ''}`}
              style={status === 'tidur' ? undefined : TOMBOL_ABU}
            >
              <AlarmClock size={16} />
              <span>{bangun === 'jendela' ? 'Membangunkan…' : 'Bangunkan dasbor'}</span>
            </button>
          </span>
          <button type="button" onClick={() => setMuatUlang((n) => n + 1)} className="btn btn-secondary text-sm font-semibold">
            <RefreshCw size={16} />
            <span>Muat ulang dasbor</span>
          </button>
        </div>
      </div>

      {isiPesan && (
        <div role="status" className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-sm ${gayaPesan}`}>
          {bangun === 'selesai' ? <CircleCheck size={18} className="mt-0.5 shrink-0" /> : <Info size={18} className="mt-0.5 shrink-0" />}
          <p>{isiPesan}</p>
        </div>
      )}

      <iframe
        key={muatUlang}
        src={EMBED_URL}
        sandbox={SANDBOX}
        title="Dasbor penjualan SRC Alfiamart"
        className="h-[calc(100vh-16rem)] min-h-[560px] w-full rounded-xl border border-[#E2E8F0] bg-white"
      />
    </div>
  );
}

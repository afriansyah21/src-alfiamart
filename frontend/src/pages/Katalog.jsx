import { useEffect, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import { rupiah } from '../format.js';
import { formatProductStock } from '../utils/productUnits.js';
import { fetchBanners, getStoredBanners } from '../banners.js';
import ProductImage from '../components/ProductImage.jsx';
import Modal from '../components/Modal.jsx';
import { Search, Package, AlertCircle, ChevronLeft, ChevronRight, Tag, ShoppingBag, Sparkles, Store, MapPin, ExternalLink } from 'lucide-react';

const LIMIT = 24;

function initials(name) {
  const words = name.trim().split(/\s+/);
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return (words[0][0] + words[1][0]).toUpperCase();
}

export default function Katalog() {
  const [banners, setBanners] = useState(getStoredBanners);
  const [q, setQ] = useState('');
  const [debounced, setDebounced] = useState('');
  const [category, setCategory] = useState('');
  const [categories, setCategories] = useState([]);
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ rows: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // State untuk Carousel Iklan
  const [activeBanner, setActiveBanner] = useState(0);
  // Pilihan cabang toko (Alfiamart 1 / Alfiamart 2) untuk melihat stok
  const [branch, setBranch] = useState('alfiamart1');
  // Produk yang diklik untuk melihat detail
  const [selectedProduct, setSelectedProduct] = useState(null);

  // Dengarkan perubahan banner dari menu Kelola Katalog Owner & muat dari database
  useEffect(() => {
    fetchBanners().then(setBanners);
    const handleUpdate = () => setBanners(getStoredBanners());
    window.addEventListener('banners:updated', handleUpdate);
    return () => window.removeEventListener('banners:updated', handleUpdate);
  }, []);

  // Auto-play Carousel tiap 4.5 detik
  useEffect(() => {
    const timer = setInterval(() => {
      setActiveBanner((prev) => (prev + 1) % banners.length);
    }, 4500);
    return () => clearInterval(timer);
  }, [banners.length]);

  useEffect(() => {
    const t = setTimeout(() => { setDebounced(q); setPage(1); }, 300);
    return () => clearTimeout(t);
  }, [q]);

  useEffect(() => {
    api.get('/catalog/categories')
      .then((r) => setCategories(r.data.data.map((c) => c.category)))
      .catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true); setError('');
    api.get('/catalog', { params: { q: debounced || undefined, category: category || undefined, page, limit: LIMIT } })
      .then((r) => setData({ rows: r.data.data, total: r.data.meta.total }))
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [debounced, category, page]);

  const pages = Math.max(1, Math.ceil(data.total / LIMIT));

  return (
    <div className="min-h-screen bg-transparent">
      {/* ── Bilah Atas Merah & Pencarian ── */}
      <header className="top-bar">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pb-3.5 pt-3">
          <div className="mb-3.5 flex items-center justify-between">
            <div className="flex items-center gap-2.5 text-white">
              <img src="/putih.png" alt="Logo SRC Alfiamart" className="h-8 w-auto max-w-[110px] object-contain -translate-y-0.5" />
              <span className="text-base font-extrabold tracking-tight leading-none">SRC Alfiamart</span>
            </div>
            <button
              type="button"
              onClick={() => document.getElementById('lokasi-toko')?.scrollIntoView({ behavior: 'smooth' })}
              className="flex items-center gap-2 rounded-xl border border-white/40 bg-black/25 px-4 py-2 text-sm font-bold text-white shadow-xs transition-all hover:bg-black/40 cursor-pointer"
            >
              <MapPin size={18} className="text-white shrink-0" />
              <span className="text-white">Lokasi Toko</span>
            </button>
          </div>

          {/* Kolom Cari Putih Bersih */}
          <label htmlFor="q-katalog" className="sr-only">Cari produk</label>
          <div className="relative">
            <Search size={18} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#94A3B8]" />
            <input
              id="q-katalog"
              type="search"
              className="h-11 w-full rounded-xl border-0 bg-white !pl-11 pr-4 text-sm text-[#0F172A] shadow-sm placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-white/80"
              placeholder="Cari produk kebutuhan Anda di sini..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
        </div>
      </header>

      {/* ── Konten Utama ── */}
      <main className="mx-auto max-w-7xl px-4 sm:px-6 py-6 space-y-6">

        {/* ── Pilihan Cabang Toko (Alfiamart 1 & Alfiamart 2) ── */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white px-4 py-3 shadow-2xs">
          <div className="flex items-center gap-2 text-sm font-semibold text-[#0F172A]">
            <Store size={17} className="text-[#D6212A]" />
            <span>Pilih Cabang Toko:</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setBranch('alfiamart1')}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-bold transition-all cursor-pointer ${
                branch === 'alfiamart1'
                  ? 'bg-[#D6212A] text-white shadow-xs'
                  : 'bg-[#F1F5F9] text-[#475569] hover:bg-[#E2E8F0]'
              }`}
            >
              Alfiamart 1
            </button>
            <button
              type="button"
              onClick={() => setBranch('alfiamart2')}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-bold transition-all cursor-pointer ${
                branch === 'alfiamart2'
                  ? 'bg-[#D6212A] text-white shadow-xs'
                  : 'bg-[#F1F5F9] text-[#475569] hover:bg-[#E2E8F0]'
              }`}
            >
              Alfiamart 2
            </button>
          </div>
        </div>

        {/* ── CAROUSEL IKLAN PROMO (5 Slide Mirip Contoh) ── */}
        <section aria-label="Iklan dan Promo" className="space-y-3">
          <div className="relative overflow-hidden rounded-2xl border border-[#E2E8F0] shadow-xs">
            {/* Slide Container */}
            <div
              className="flex transition-transform duration-500 ease-out"
              style={{ transform: `translateX(-${activeBanner * 100}%)` }}
            >
              {banners.map((b) => (
                <div
                  key={b.id}
                  className={`w-full shrink-0 h-44 sm:h-56 md:h-64 bg-gradient-to-r ${b.bg} relative p-6 sm:p-8 flex items-center text-white overflow-hidden`}
                >
                  {/* Background Ilustrasi Abstrak Toko */}
                  <div className="absolute right-0 top-0 bottom-0 w-1/2 opacity-15 pointer-events-none flex items-center justify-center">
                    <Sparkles size={180} />
                  </div>

                  {/* Jika ada gambar iklan PNG/JPG sungguhan */}
                  {b.imgUrl ? (
                    <img src={b.imgUrl} alt={b.title || `Banner #${b.id}`} className="absolute inset-0 h-full w-full object-cover" />
                  ) : (
                    /* Tampilan Default Merah Polos */
                    <div className="absolute inset-0 flex items-center justify-center bg-[#D6212A] px-6 text-center">
                      <p className="text-sm sm:text-base font-bold text-white">
                        Belum ada gambar, silahkan tambah gambar
                      </p>
                    </div>
                  )}
                </div>
              ))}
            </div>

            {/* Tombol Navigasi Panah Kiri/Kanan */}
            <button
              type="button"
              onClick={() => setActiveBanner((prev) => (prev === 0 ? banners.length - 1 : prev - 1))}
              className="absolute left-3 top-1/2 -translate-y-1/2 flex h-9 w-9 items-center justify-center rounded-full bg-black/30 hover:bg-black/50 text-white transition-all cursor-pointer shadow-sm"
              aria-label="Slide sebelumnya"
            >
              <ChevronLeft size={20} />
            </button>
            <button
              type="button"
              onClick={() => setActiveBanner((prev) => (prev + 1) % banners.length)}
              className="absolute right-3 top-1/2 -translate-y-1/2 flex h-9 w-9 items-center justify-center rounded-full bg-black/30 hover:bg-black/50 text-white transition-all cursor-pointer shadow-sm"
              aria-label="Slide berikutnya"
            >
              <ChevronRight size={20} />
            </button>
          </div>

          {/* Indikator Titik (Dots Slider ala Minimarket) */}
          <div className="flex items-center justify-center gap-1.5 pt-1">
            {banners.map((_, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => setActiveBanner(idx)}
                className={`h-2 rounded-full transition-all cursor-pointer ${
                  activeBanner === idx
                    ? 'w-6 bg-[#0284C7]'
                    : 'w-2 bg-[#CBD5E1] hover:bg-[#94A3B8]'
                }`}
                aria-label={`Pilih slide ${idx + 1}`}
              />
            ))}
          </div>
        </section>

        {/* ── KATEGORI BELANJA (Mirip Gambar Acuan) ── */}
        <section aria-label="Kategori Belanja" className="space-y-3.5">
          <div className="flex items-center gap-2">
            <div className="flex h-6 w-6 items-center justify-center rounded-full bg-[#E0F2FE] text-[#0284C7]">
              <ShoppingBag size={14} />
            </div>
            <h2 className="text-base font-bold text-[#0F172A] tracking-tight">Kategori Belanja</h2>
          </div>

          {/* Grid/Scroll Card Kategori Mirip Alfagift */}
          <div className="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-8 gap-2.5">
            <button
              type="button"
              onClick={() => { setCategory(''); setPage(1); }}
              className={`flex items-center justify-center p-3 rounded-xl border text-center transition-all cursor-pointer min-h-[52px] ${
                category === ''
                  ? 'border-[#D6212A] bg-[#FEF2F2] shadow-xs'
                  : 'border-[#E2E8F0] bg-white hover:border-[#CBD5E1] hover:bg-[#F8FAFC]'
              }`}
            >
              <span className={`text-xs font-bold leading-tight ${category === '' ? 'text-[#D6212A]' : 'text-[#334155]'}`}>
                Semua
              </span>
            </button>

            {categories.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => { setCategory(c); setPage(1); }}
                className={`flex items-center justify-center p-3 rounded-xl border text-center transition-all cursor-pointer min-h-[52px] ${
                  category === c
                    ? 'border-[#D6212A] bg-[#FEF2F2] shadow-xs'
                    : 'border-[#E2E8F0] bg-white hover:border-[#CBD5E1] hover:bg-[#F8FAFC]'
                }`}
              >
                <span className={`text-xs font-bold leading-tight line-clamp-2 ${category === c ? 'text-[#D6212A]' : 'text-[#334155]'}`}>
                  {c}
                </span>
              </button>
            ))}
          </div>
        </section>

        {/* ── DAFTAR PRODUK SESUAI KATEGORI ── */}
        <section aria-label="Daftar Produk" className="space-y-4 pt-2">
          {!loading && !error && data.total > 0 && (
            <div className="flex items-center justify-between text-xs text-[#64748B] border-b border-[#E2E8F0] pb-2">
              <span>
                Menampilkan <strong className="text-[#0F172A]">{data.total}</strong> produk
                {category && <span> dalam kategori <strong className="text-[#0F172A]">{category}</strong></span>}
              </span>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#991B1B]"
            >
              <AlertCircle size={18} className="mt-0.5 shrink-0 text-[#DC2626]" />
              <span>{error}</span>
            </div>
          )}

          {loading && data.rows.length === 0 && (
            <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {Array.from({ length: 10 }).map((_, i) => (
                <div key={i} className="product-card animate-pulse">
                  <div className="img-placeholder bg-[#E2E8F0]" />
                  <div className="p-3.5 space-y-2">
                    <div className="h-3.5 w-4/5 rounded bg-[#E2E8F0]" />
                    <div className="h-3 w-1/2 rounded bg-[#E2E8F0]" />
                    <div className="h-5 w-2/3 rounded bg-[#E2E8F0] mt-3" />
                  </div>
                </div>
              ))}
            </div>
          )}

          {!loading && data.rows.length === 0 && !error && (
            <div className="flex flex-col items-center py-16 text-center">
              <Package size={52} className="mb-3 text-[#CBD5E1]" />
              <p className="font-bold text-base text-[#0F172A]">Produk Tidak Ditemukan</p>
              <p className="mt-1 text-xs text-[#64748B]">Coba periksa ejaan atau pilih kategori lainnya.</p>
            </div>
          )}

          {data.rows.length > 0 && (() => {
            const getBranchStock = (p) => (branch === 'alfiamart1' ? (p.stock_alfiamart1 ?? 0) : (p.stock_alfiamart2 ?? 0));
            const availableProducts = data.rows.filter((p) => getBranchStock(p) > 0);
            const outOfStockProducts = data.rows.filter((p) => getBranchStock(p) <= 0);

            const renderCard = (p, isOut) => (
              <article
                key={p.id}
                onClick={() => setSelectedProduct(p)}
                className={`product-card cursor-pointer transition-transform hover:-translate-y-0.5 hover:shadow-md ${
                  isOut ? 'bg-[#F8FAFC]' : ''
                }`}
              >
                {/* Gambar Placeholder Bersih */}
                <div className="img-placeholder bg-gradient-to-br from-[#F8FAFC] to-[#F1F5F9] border-b border-[#E2E8F0]">
                  <ProductImage
                    src={p.image_url}
                    alt={p.name}
                    maxKb={50}
                    className={`h-full w-full object-cover ${isOut ? 'grayscale blur-[1.5px] opacity-60' : ''}`}
                    fallback={
                      <span className={`font-bold text-xl tracking-wider text-[#94A3B8] ${isOut ? 'grayscale blur-[1px] opacity-60' : ''}`}>
                        {initials(p.name)}
                      </span>
                    }
                  />
                  {isOut && (
                    <div className="absolute inset-0 flex items-center justify-center bg-black/15">
                      <span className="rounded-md bg-[#DC2626] px-3 py-1 text-xs font-extrabold uppercase tracking-wider text-white shadow-sm">
                        Habis
                      </span>
                    </div>
                  )}
                  <div className={`absolute bottom-2 left-2 rounded-md bg-white/90 px-1.5 py-0.5 text-[10px] font-semibold text-[#64748B] border border-[#E2E8F0] ${isOut ? 'opacity-70' : ''}`}>
                    {p.category}
                  </div>
                </div>

                <div className={`flex flex-1 flex-col p-3.5 ${isOut ? 'opacity-60 grayscale' : ''}`}>
                  <p className="line-clamp-2 text-sm font-semibold text-[#1E293B] leading-snug">
                    {p.name}
                  </p>
                  <span className="mt-0.5 text-xs text-[#94A3B8]">
                    {p.pack_unit ? `${p.pack_unit} / ${p.unit}` : `per ${p.unit}`}
                  </span>

                  <div className="mt-auto pt-3 border-t border-[#F1F5F9]">
                    <span className="text-base font-bold font-mono text-[#D6212A]">
                      {rupiah(p.price)} / {p.unit}
                    </span>
                    {p.pack_unit && (
                      <span className="text-xs font-semibold font-mono text-[#64748B]">
                        {rupiah(p.pack_price)} / {p.pack_unit}
                      </span>
                    )}
                  </div>
                </div>
              </article>
            );

            return (
              <div className="space-y-8" aria-busy={loading}>
                {availableProducts.length > 0 && (
                  <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
                    {availableProducts.map((p) => renderCard(p, false))}
                  </div>
                )}

                {outOfStockProducts.length > 0 && (
                  <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
                    <h3 className="text-sm font-bold text-[#64748B]">
                      Produk yang sudah habis:
                    </h3>
                    <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
                      {outOfStockProducts.map((p) => renderCard(p, true))}
                    </div>
                  </div>
                )}
              </div>
            );
          })()}

          {/* Paginasi */}
          {data.total > LIMIT && (
            <div className="mt-8 flex items-center justify-between border-t border-[#E2E8F0] pt-4">
              <p className="text-xs text-[#64748B]">
                Halaman {page} dari {pages}
              </p>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  <ChevronLeft size={15} />
                  <span>Sebelumnya</span>
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={page >= pages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  <span>Berikutnya</span>
                  <ChevronRight size={15} />
                </button>
              </div>
            </div>
          )}
        </section>

        {/* ── Lokasi Toko (Maps sesuai cabang terpilih) ── */}
        <section id="lokasi-toko" className="rounded-2xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#FEF2F2] text-[#D6212A]">
                <MapPin size={20} />
              </div>
              <div>
                <h2 className="text-base font-bold text-[#0F172A]">
                  Lokasi {branch === 'alfiamart1' ? 'SRC Alfiamart 1' : 'SRC Alfiamart 2'}
                </h2>
                <p className="text-xs text-[#64748B]">Kec. Adipala, Kab. Cilacap</p>
              </div>
            </div>
            <a
              href={branch === 'alfiamart1' ? 'https://maps.app.goo.gl/cYGRvTjzypDuBV7Q9' : 'https://maps.app.goo.gl/7SRTrP5dr6An99wY6'}
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-primary btn-sm self-start sm:self-auto"
            >
              <ExternalLink size={14} />
              <span>Buka di Google Maps</span>
            </a>
          </div>
          <div className="overflow-hidden rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] h-64 sm:h-72">
            <iframe
              title={`Peta Lokasi ${branch === 'alfiamart1' ? 'Alfiamart 1' : 'Alfiamart 2'}`}
              src={
                branch === 'alfiamart1'
                  ? 'https://www.google.com/maps?q=Src+alfia%2Fnur,+Jl.+Diponegoro+No.21,+Glempangpasir,+Adipala,+Cilacap+53271&output=embed'
                  : 'https://www.google.com/maps?q=Alfiamart+2+@-7.6817574,109.2426295&ll=-7.6817574,109.2426295&z=17&output=embed'
              }
              className="h-full w-full border-0"
              loading="lazy"
              referrerPolicy="no-referrer-when-downgrade"
            />
          </div>
        </section>
      </main>

      {/* ── Modal Detail Produk (Gambar 150 KB, Deskripsi, Stok Cabang) ── */}
      {selectedProduct && (
        <Modal title="Detail Produk" onClose={() => setSelectedProduct(null)}>
          {(() => {
            const branchLabel = branch === 'alfiamart1' ? 'Alfiamart 1' : 'Alfiamart 2';
            const branchStock = branch === 'alfiamart1'
              ? (selectedProduct.stock_alfiamart1 ?? 0)
              : (selectedProduct.stock_alfiamart2 ?? 0);
            return (
              <div className="space-y-4">
                {/* Gambar 3x3 ukuran hingga 150 KB */}
                <div className="mx-auto aspect-square w-full max-w-[260px] overflow-hidden rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] flex items-center justify-center">
                  <ProductImage
                    src={selectedProduct.image_url}
                    alt={selectedProduct.name}
                    maxKb={150}
                    fallback={
                      <span className="font-bold text-3xl tracking-wider text-[#94A3B8]">
                        {initials(selectedProduct.name)}
                      </span>
                    }
                  />
                </div>

                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-md bg-[#F1F5F9] px-2 py-0.5 text-xs font-semibold text-[#475569]">
                      {selectedProduct.category}
                    </span>
                    <span className="rounded-md bg-[#F8FAFC] border border-[#E2E8F0] px-2 py-0.5 text-xs text-[#64748B]">
                      Satuan: {selectedProduct.pack_unit
                        ? `${selectedProduct.pack_unit} (${selectedProduct.pack_size} ${selectedProduct.unit}) / ${selectedProduct.unit}`
                        : selectedProduct.unit}
                    </span>
                  </div>

                  <h3 className="text-lg font-bold text-[#0F172A]">{selectedProduct.name}</h3>

                  <div className="flex items-center justify-between rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] px-4 py-3">
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">Harga per {selectedProduct.unit}</p>
                      <p className="text-xl font-black font-mono text-[#D6212A]">{rupiah(selectedProduct.price)}</p>
                      {selectedProduct.pack_unit && (
                        <p className="mt-1 text-sm font-bold font-mono text-[#334155]">
                          {rupiah(selectedProduct.pack_price)} / {selectedProduct.pack_unit}
                        </p>
                      )}
                    </div>
                    <div className="text-right">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                        Stok {branchLabel}
                      </p>
                      {branchStock > 0 ? (
                        <span className="inline-flex items-center rounded-md bg-[#ECFDF5] px-2.5 py-1 text-xs font-bold text-[#047857] border border-[#A7F3D0]">
                          Tersedia: {formatProductStock(branchStock, selectedProduct)}
                        </span>
                      ) : (
                        <span className="inline-flex items-center rounded-md bg-[#FEF2F2] px-2.5 py-1 text-xs font-bold text-[#DC2626] border border-[#FECACA]">
                          Habis (0)
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="rounded-xl border border-[#E2E8F0] bg-white p-3.5">
                    <p className="text-xs font-semibold uppercase tracking-wider text-[#64748B] mb-1">
                      Deskripsi Produk
                    </p>
                    <p className="text-sm text-[#334155] leading-relaxed whitespace-pre-line">
                      {selectedProduct.description || 'Belum ada deskripsi produk.'}
                    </p>
                  </div>
                </div>
              </div>
            );
          })()}
        </Modal>
      )}
    </div>
  );
}

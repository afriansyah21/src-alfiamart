import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, Package } from 'lucide-react';
import api, { errorMessage } from '../api/client.js';
import { rupiah } from '../format.js';

export default function DetailKatalog() {
  const { id } = useParams();
  const location = useLocation();
  const backTo = location.state?.from === '/kelola-katalog' ? '/kelola-katalog' : '/katalog';
  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    api.get(`/catalog/${id}`)
      .then((response) => {
        if (!cancelled) setProduct(response.data.data);
      })
      .catch((err) => {
        if (!cancelled) setError(errorMessage(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [id]);

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      <header className="top-bar">
        <div className="mx-auto flex max-w-6xl items-center gap-2.5 px-4 py-3 text-white">
          <img src="/putih.png" alt="Logo SRC Alfiamart" className="h-8 w-auto max-w-[110px] object-contain" />
          <span className="text-base font-extrabold tracking-tight leading-none">SRC Alfiamart</span>
        </div>
      </header>

      <main className="mx-auto max-w-4xl space-y-5 px-4 py-6">
        <Link to={backTo} className="inline-flex items-center gap-2 text-sm font-semibold text-[#334155] hover:text-[#D6212A]">
          <ArrowLeft size={17} />
          Kembali ke katalog
        </Link>

        {loading && (
          <div className="rounded-2xl border border-[#E2E8F0] bg-white p-8 text-center text-sm text-[#64748B]" role="status">
            Memuat detail produk…
          </div>
        )}

        {!loading && error && (
          <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#991B1B]">
            <AlertCircle size={18} className="mt-0.5 shrink-0 text-[#DC2626]" />
            <span>{error}</span>
          </div>
        )}

        {!loading && !error && product && (
          <article className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-sm">
            <div className="flex aspect-[16/7] items-center justify-center bg-gradient-to-br from-[#F8FAFC] to-[#F1F5F9] text-[#94A3B8]">
              <Package size={64} strokeWidth={1.4} />
            </div>
            <div className="space-y-5 p-5 sm:p-7">
              <div>
                <p className="font-mono text-xs font-semibold text-[#64748B]">SKU: {product.sku}</p>
                <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-[#0F172A]">{product.name}</h1>
                <p className="mt-1 text-sm text-[#64748B]">{product.category} · per {product.unit}</p>
              </div>

              <p className="text-2xl font-bold font-mono text-[#D6212A]">{rupiah(product.price)}</p>

              <section className="border-t border-[#E2E8F0] pt-4" aria-labelledby="product-availability">
                <h2 id="product-availability" className="text-sm font-bold text-[#0F172A]">Tersedia di</h2>
                <div className="mt-2 flex flex-wrap gap-2">
                  {product.available_at?.length ? product.available_at.map((location) => (
                    <span key={location} className="rounded-full bg-[#ECFDF5] px-3 py-1 text-xs font-semibold text-[#047857]">
                      {location}
                    </span>
                  )) : (
                    <p className="text-sm text-[#64748B]">Stok tidak tersedia di toko saat ini.</p>
                  )}
                </div>
              </section>

              <section className="border-t border-[#E2E8F0] pt-4" aria-labelledby="product-description">
                <h2 id="product-description" className="text-sm font-bold text-[#0F172A]">Deskripsi produk</h2>
                <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-[#475569]">
                  {product.description?.trim() ? product.description : 'Deskripsi belum ditambahkan.'}
                </p>
              </section>
            </div>
          </article>
        )}
      </main>
    </div>
  );
}

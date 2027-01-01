import { createPortal } from 'react-dom';
import { dateTime, rupiah } from '../format.js';

export default function ReceiptPrint({ receipt }) {
  if (!receipt) return null;

  const branchLabel = receipt.branch === 'alfiamart2' ? 'SRC Alfiamart 2' : 'SRC Alfiamart 1';
  const totalQty = (receipt.items || []).reduce((s, item) => s + (item.qty || 0), 0);

  return createPortal(
    <div
      id="receipt-print"
      className="hidden print:block w-full max-w-[44mm] bg-white px-1 py-2 text-[10px] leading-snug text-black font-sans break-words"
    >
      {/* Header Logo di Pojok Kiri Atas & Info Toko */}
      <div className="flex items-center gap-2 border-b border-dashed border-black pb-2 mb-2">
        <img
          src="/merah.png"
          alt="Logo SRC Alfiamart"
          loading="eager"
          className="h-8 w-auto shrink-0 object-contain grayscale contrast-150"
        />
        <div className="min-w-0 text-left">
          <p className="text-[10px] font-bold tracking-tight uppercase whitespace-nowrap">{branchLabel}</p>
          <p className="text-[8px]">Kec. Adipala, Kab. Cilacap</p>
        </div>
      </div>

      {/* Info Transaksi */}
      <div className="space-y-0.5 border-b border-dashed border-black pb-2 mb-2 text-[10px]">
        <div className="flex justify-between">
          <span>No.</span>
          <span>{String(receipt.client_id || '').slice(0, 8).toUpperCase()}</span>
        </div>
        <div className="flex justify-between">
          <span>Waktu</span>
          <span>{dateTime(receipt.occurred_at)}</span>
        </div>
        <div className="flex justify-between">
          <span>Bayar</span>
          <span className="uppercase font-bold">{receipt.payment_method}</span>
        </div>
      </div>

      {/* Daftar Item */}
      <div className="space-y-1.5 border-b border-dashed border-black pb-2 mb-2">
        {(receipt.items || []).map((item, idx) => (
          <div key={`${item.product_id || 'item'}-${item.sell_unit || idx}`}>
            <p className="font-bold leading-tight">{item.name}</p>
            <div className="flex justify-between text-[10px]">
              <span>
                {item.qty} {item.unit_name || 'pcs'} × {rupiah(item.unit_price)}
              </span>
              <span className="font-bold">{rupiah(item.qty * item.unit_price)}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Total */}
      <div className="space-y-1 border-b border-dashed border-black pb-2 mb-2">
        <div className="flex justify-between text-[10px]">
          <span>Total Item</span>
          <span>{totalQty} item</span>
        </div>
        <div className="flex justify-between text-xs font-bold">
          <span>TOTAL</span>
          <span>{rupiah(receipt.total)}</span>
        </div>
        {receipt.payment_method === 'tunai' && receipt.cash_received != null && (
          <>
            <div className="flex justify-between text-[10px]">
              <span>Uang Diterima</span>
              <span>{rupiah(receipt.cash_received)}</span>
            </div>
            <div className="flex justify-between text-[10px]">
              <span>Kembalian</span>
              <span>{rupiah(receipt.change_amount ?? Math.max(0, Number(receipt.cash_received) - Number(receipt.total)))}</span>
            </div>
          </>
        )}
        {receipt.payment_method === 'transfer' && receipt.bank_name && (
          <div className="flex justify-between text-[10px] gap-2">
            <span className="shrink-0">Transfer ke</span>
            <span className="text-right">{receipt.bank_name}</span>
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="text-center text-[10px] space-y-0.5 pt-1">
        <p className="font-bold">Terima kasih telah berbelanja!</p>
        <p>Barang yang sudah dibeli</p>
        <p>tidak dapat ditukar/dikembalikan.</p>
      </div>
    </div>,
    document.body,
  );
}

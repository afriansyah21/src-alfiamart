import Papa from 'papaparse';
import { dateTime, rupiah } from '../format.js';

const BRANCH_NAMES = { alfiamart1: 'Alfiamart 1', alfiamart2: 'Alfiamart 2' };
const PAYMENT_NAMES = { tunai: 'Tunai', qris: 'QRIS', transfer: 'Transfer' };

function safeCsvValue(value) {
  if (typeof value !== 'string') return value;
  return /^[\s]*[=+\-@]/.test(value) ? `'${value}` : value;
}

function csv(fields, rows) {
  const safeRows = rows.map((row) => row.map(safeCsvValue));
  return `\uFEFF${Papa.unparse({ fields, data: safeRows }, { delimiter: ';', newline: '\r\n', quotes: true })}`;
}

function transactionItems(transaction) {
  return Array.isArray(transaction.items) && transaction.items.length
    ? transaction.items
    : [{ product_name: '', qty: '', unit_price: '', subtotal: '' }];
}

function transactionRows(transactions) {
  return transactions.flatMap((transaction) => transactionItems(transaction).map((item) => [
    transaction.id,
    dateTime(transaction.occurred_at),
    BRANCH_NAMES[transaction.branch] || transaction.branch,
    transaction.cashier_name || '',
    PAYMENT_NAMES[transaction.payment_method] || transaction.payment_method,
    item.product_name || '',
    item.qty,
    item.unit_name || '',
    item.unit_price,
    item.subtotal ?? (Number(item.qty) * Number(item.unit_price)),
    transaction.total,
    transaction.cancelled_at ? 'Dibatalkan' : 'Selesai',
  ]));
}

const TRANSACTION_FIELDS = [
  'ID Transaksi', 'Waktu', 'Cabang', 'Kasir', 'Metode Pembayaran',
  'Nama Barang', 'Jumlah', 'Satuan', 'Harga Satuan (Rp)', 'Subtotal (Rp)', 'Total Transaksi (Rp)', 'Status',
];

const STOCK_FIELDS = [
  'SKU', 'Nama Produk', 'Kategori', 'Satuan', 'Harga (Rp)', 'Satuan Pack', 'Isi Pack', 'Harga Pack (Rp)',
  'Stok Alfiamart 1', 'Stok Alfiamart 2', 'Total Stok', 'Status',
  'Gambar', 'Deskripsi',
];

function stockRows(products) {
  return products.map((product) => [
    product.sku,
    product.name,
    product.category,
    product.unit,
    product.price,
    product.pack_unit ?? '',
    product.pack_size ?? '',
    product.pack_price ?? '',
    product.stock_alfiamart1 ?? 0,
    product.stock_alfiamart2 ?? 0,
    product.stock ?? ((product.stock_alfiamart1 ?? 0) + (product.stock_alfiamart2 ?? 0)),
    product.is_active ? 'Aktif' : 'Nonaktif',
    product.image_url ?? '',
    product.description ?? '',
  ]);
}

export function buildTransactionsCsv(transactions) {
  return csv(TRANSACTION_FIELDS, transactionRows(transactions));
}

export function buildStockCsv(products) {
  return csv(STOCK_FIELDS, stockRows(products));
}

async function makePdf(title, subtitle, landscape = true) {
  const [{ jsPDF }, { default: autoTable }] = await Promise.all([
    import('jspdf'),
    import('jspdf-autotable'),
  ]);
  const doc = new jsPDF({ orientation: landscape ? 'landscape' : 'portrait', unit: 'mm', format: 'a4' });
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(15);
  doc.text(title, 10, 13);
  doc.setFont('helvetica', 'normal');
  doc.setFontSize(8);
  doc.text(subtitle, 10, 19, { maxWidth: doc.internal.pageSize.getWidth() - 20 });
  return { doc, autoTable };
}

function finishPdf(doc) {
  const pageCount = doc.internal.getNumberOfPages();
  for (let page = 1; page <= pageCount; page += 1) {
    doc.setPage(page);
    doc.setFontSize(8);
    doc.text(
      `Dibuat ${dateTime(new Date().toISOString())} - Halaman ${page}/${pageCount}`,
      doc.internal.pageSize.getWidth() - 10,
      doc.internal.pageSize.getHeight() - 6,
      { align: 'right' },
    );
  }
  return doc.output('arraybuffer');
}

function transactionSubtitle(filters) {
  const parts = [];
  if (filters.from) parts.push(`Dari ${filters.from}`);
  if (filters.to) parts.push(`Sampai ${filters.to}`);
  if (filters.branch) parts.push(BRANCH_NAMES[filters.branch] || filters.branch);
  if (filters.payment_method) parts.push(PAYMENT_NAMES[filters.payment_method] || filters.payment_method);
  return `Riwayat transaksi${parts.length ? ` - Filter: ${parts.join(', ')}` : ' - Semua filter'}`;
}

export async function buildTransactionsPdf(transactions, filters = {}) {
  const { doc, autoTable } = await makePdf('Ekspor Riwayat Transaksi', transactionSubtitle(filters));
  const rows = transactions.map((transaction) => {
    const items = transactionItems(transaction).map((item) => {
      if (!item.product_name) return '';
      const subtotal = item.subtotal ?? (Number(item.qty) * Number(item.unit_price));
      return `${item.qty} ${item.unit_name || ''} x ${item.product_name} @ ${rupiah(item.unit_price)} = ${rupiah(subtotal)}`;
    }).filter(Boolean).join('\n');
    return [
      transaction.id,
      dateTime(transaction.occurred_at),
      BRANCH_NAMES[transaction.branch] || transaction.branch,
      transaction.cashier_name || '',
      PAYMENT_NAMES[transaction.payment_method] || transaction.payment_method,
      items,
      rupiah(transaction.total),
      transaction.cancelled_at ? 'Dibatalkan' : 'Selesai',
    ];
  });
  autoTable(doc, {
    head: [['ID Transaksi', 'Waktu', 'Cabang', 'Kasir', 'Pembayaran', 'Rincian Barang', 'Total', 'Status']],
    body: rows,
    startY: 24,
    margin: { top: 24, right: 8, bottom: 12, left: 8 },
    styles: { font: 'helvetica', fontSize: 7, cellPadding: 1.5, overflow: 'linebreak' },
    headStyles: { fillColor: [214, 33, 42] },
  });
  return finishPdf(doc);
}

export async function buildStockPdf(products, filters = {}) {
  const parts = [];
  if (filters.q) parts.push(`Pencarian: ${filters.q}`);
  if (filters.category) parts.push(`Kategori: ${filters.category}`);
  const { doc, autoTable } = await makePdf('Ekspor Stok Produk', `Katalog owner${parts.length ? ` - ${parts.join(', ')}` : ' - Semua produk'}`);
  autoTable(doc, {
    head: [['SKU', 'Produk', 'Kategori', 'Satuan', 'Harga', 'Stok Alfiamart 1', 'Stok Alfiamart 2', 'Total Stok', 'Status']],
    body: stockRows(products).map((row) => row.slice(0, 9)),
    startY: 24,
    margin: { top: 24, right: 10, bottom: 12, left: 10 },
    styles: { font: 'helvetica', fontSize: 8, cellPadding: 2, overflow: 'linebreak' },
    headStyles: { fillColor: [214, 33, 42] },
  });
  return finishPdf(doc);
}

export function downloadExport(contents, filename, mimeType) {
  const blob = new Blob([contents], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function exportFilename(prefix, extension) {
  return `${prefix}-${new Date().toISOString().slice(0, 10)}.${extension}`;
}

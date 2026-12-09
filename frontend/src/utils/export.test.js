import { test } from 'node:test';
import assert from 'node:assert/strict';
import Papa from 'papaparse';
import {
  buildStockCsv,
  buildStockPdf,
  buildTransactionsCsv,
  buildTransactionsPdf,
} from './export.js';

const transactions = [{
  id: 'tx-123',
  occurred_at: '2026-12-09T10:00:00.000Z',
  branch: 'alfiamart1',
  cashier_name: 'Kasir',
  payment_method: 'qris',
  total: 25000,
  cancelled_at: null,
  items: [
    { product_name: '=FORMULA()', qty: 1, unit_price: 15000, subtotal: 15000 },
    { product_name: 'Mi instan', qty: 2, unit_price: 5000, subtotal: 10000 },
  ],
}];

test('transaction CSV includes every item row and neutralizes spreadsheet formulas', () => {
  const csv = buildTransactionsCsv(transactions);
  assert.ok(csv.startsWith('\uFEFF'));
  assert.ok(csv.includes('ID Transaksi'));
  assert.ok(csv.includes("'=FORMULA()"));
  assert.ok(csv.includes('Mi instan'));
  assert.equal(csv.split('\r\n').length, 3);
});

test('stock CSV includes per-branch and total stock, including inactive products', () => {
  const csv = buildStockCsv([{
    sku: 'SKU-1',
    name: 'Produk lama',
    category: 'Sembako',
    unit: 'pcs',
    price: 2500,
    stock_alfiamart1: 2,
    stock_alfiamart2: 3,
    stock: 5,
    is_active: false,
  }]);

  assert.ok(csv.includes('Stok Alfiamart 1'));
  assert.ok(csv.includes('Stok Alfiamart 2'));
  assert.ok(csv.includes('Total Stok'));
  assert.ok(csv.includes('Nonaktif'));
  const parsed = Papa.parse(csv, { header: true, delimiter: ';' });
  assert.equal(parsed.data[0]['Stok Alfiamart 1'], '2');
  assert.equal(parsed.data[0]['Stok Alfiamart 2'], '3');
  assert.equal(parsed.data[0]['Total Stok'], '5');
  assert.equal(parsed.data[0].Status, 'Nonaktif');
});

test('transaction and stock PDF builders produce valid PDF files', async () => {
  const transactionPdf = Buffer.from(await buildTransactionsPdf(transactions));
  const stockPdf = Buffer.from(await buildStockPdf([{
    sku: 'SKU-1',
    name: 'Produk',
    category: 'Sembako',
    unit: 'pcs',
    price: 2500,
    stock_alfiamart1: 2,
    stock_alfiamart2: 3,
    stock: 5,
    is_active: true,
  }]));

  assert.equal(transactionPdf.toString('ascii', 0, 5), '%PDF-');
  assert.equal(stockPdf.toString('ascii', 0, 5), '%PDF-');
});

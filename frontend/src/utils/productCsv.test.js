import { test } from 'node:test';
import assert from 'node:assert/strict';
import Papa from 'papaparse';
import { buildStockCsv } from './export.js';
import { toProductImportRow } from './productCsv.js';

test('CSV ekspor stok bisa diimpor ulang dengan harga dan semua kolom produk', () => {
  const csv = buildStockCsv([{
    sku: 'SKU-1',
    name: 'Produk contoh',
    category: 'Sembako',
    unit: 'pcs',
    price: 17500,
    pack_unit: 'pack',
    pack_size: 12,
    pack_price: 180000,
    stock_alfiamart1: 7,
    stock_alfiamart2: 3,
    stock: 10,
    is_active: false,
    image_url: 'https://example.test/gambar,produk.png',
    description: 'Deskripsi, termasuk koma',
  }]);
  const parsed = Papa.parse(csv, {
    header: true,
    skipEmptyLines: true,
    transformHeader: (header) => header.replace(/^\uFEFF/, '').trim().toLowerCase(),
  });
  const [row] = parsed.data.map(toProductImportRow);

  assert.deepEqual(row, {
    sku: 'SKU-1',
    name: 'Produk contoh',
    category: 'Sembako',
    unit: 'pcs',
    price: 17500,
    pack_unit: 'pack',
    pack_size: 12,
    pack_price: 180000,
    stock_alfiamart1: 7,
    stock_alfiamart2: 3,
    is_active: false,
    image_url: 'https://example.test/gambar,produk.png',
    description: 'Deskripsi, termasuk koma',
  });
});

test('CSV lama tetap bisa diimpor dan kolom opsional tidak dikirim', () => {
  const row = toProductImportRow({
    sku: 'SKU-OLD',
    name: 'Produk lama',
    kategori: 'Sembako',
    satuan: 'kg',
    harga: 'Rp 12.500',
  });

  assert.deepEqual(row, {
    sku: 'SKU-OLD',
    name: 'Produk lama',
    category: 'Sembako',
    unit: 'kg',
    price: 12500,
  });
});

test('kolom kategori dan satuan yang tidak tersedia tidak ikut dikirim', () => {
  const row = toProductImportRow({
    sku: 'SKU-SPARSE',
    nama: 'Produk tanpa kolom kategori',
    harga: 'Rp 12.500',
  });

  assert.deepEqual(row, {
    sku: 'SKU-SPARSE',
    name: 'Produk tanpa kolom kategori',
    price: 12500,
  });
});

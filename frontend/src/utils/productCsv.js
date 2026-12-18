import { parsePrice } from '../format.js';

const ALIASES = {
  sku: ['sku', 'kode'],
  name: ['name', 'nama', 'nama produk'],
  category: ['category', 'kategori'],
  unit: ['unit', 'satuan'],
  price: ['price', 'harga', 'harga (rp)', 'harga toko'],
  stock_alfiamart1: ['stock_alfiamart1', 'stok alfiamart 1', 'stok alfiamart1'],
  stock_alfiamart2: ['stock_alfiamart2', 'stok alfiamart 2', 'stok alfiamart2'],
  is_active: ['is_active', 'status'],
  image_url: ['image_url', 'gambar', 'url gambar'],
  description: ['description', 'deskripsi'],
};

function normalizedHeader(value) {
  return String(value).replace(/^\uFEFF/, '').trim().toLowerCase();
}

function findValue(row, field) {
  for (const [header, value] of Object.entries(row)) {
    if (ALIASES[field].includes(normalizedHeader(header))) {
      return { found: true, value: String(value ?? '').trim() };
    }
  }
  return { found: false, value: '' };
}

function parseActive(value) {
  const normalized = value.toLowerCase();
  if (['aktif', 'active', 'true', '1', 'ya'].includes(normalized)) return true;
  if (['nonaktif', 'non-aktif', 'inactive', 'false', '0', 'tidak'].includes(normalized)) return false;
  return value;
}

export function toProductImportRow(row) {
  const sku = findValue(row, 'sku').value;
  const name = findValue(row, 'name').value;
  const category = findValue(row, 'category');
  const unit = findValue(row, 'unit');
  const price = findValue(row, 'price').value;
  const result = {
    sku,
    name,
    price: parsePrice(price),
  };
  if (category.found) result.category = category.value;
  if (unit.found) result.unit = unit.value;

  for (const field of ['stock_alfiamart1', 'stock_alfiamart2']) {
    const column = findValue(row, field);
    if (column.found) result[field] = parsePrice(column.value);
  }

  const active = findValue(row, 'is_active');
  if (active.found) result.is_active = parseActive(active.value);

  for (const field of ['image_url', 'description']) {
    const column = findValue(row, field);
    if (column.found) result[field] = column.value || null;
  }

  return result;
}

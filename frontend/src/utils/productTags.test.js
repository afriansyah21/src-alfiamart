import { test } from 'node:test';
import assert from 'node:assert/strict';
import { expandProductTagCopies, getProductTagPriceLines } from './productTags.js';

const products = [
  { id: 'a', name: 'Produk A' },
  { id: 'b', name: 'Produk B' },
];

test('builds base-unit and optional pack price lines for a tag', () => {
  assert.deepEqual(
    getProductTagPriceLines({ price: 2500, unit: 'pcs' }),
    [{ price: 2500, unit: 'pcs', detail: '' }],
  );
  assert.deepEqual(
    getProductTagPriceLines({ price: 2500, unit: 'pcs', pack_unit: 'pack', pack_price: 25000, pack_size: 12 }),
    [
      { price: 2500, unit: 'pcs', detail: '' },
      { price: 25000, unit: 'pack', detail: '12 pcs' },
    ],
  );
});

test('expands selected products into the requested print quantities', () => {
  assert.deepEqual(
    expandProductTagCopies(products, { a: 2, b: '1' }),
    [products[0], products[0], products[1]],
  );
});

test('rejects empty product selections and invalid print quantities', () => {
  assert.throws(() => expandProductTagCopies([], {}), /Pilih minimal satu produk/);
  assert.throws(() => expandProductTagCopies(products, { a: 0, b: 1 }), /Produk A/);
  assert.throws(() => expandProductTagCopies(products, { a: 1000, b: 1 }), /1 sampai 999/);
});

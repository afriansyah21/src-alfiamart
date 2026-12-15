import { test } from 'node:test';
import assert from 'node:assert/strict';
import { findProductByBarcode } from './barcode.js';

const products = [
  { id: '1', sku: '0123456789012' },
  { id: '2', sku: 'SKU-ABC' },
];

test('barcode lookup matches an exact SKU after trimming and ignoring case', () => {
  assert.equal(findProductByBarcode(products, '  sku-abc  ').id, '2');
});

test('barcode lookup does not match partial or empty codes', () => {
  assert.equal(findProductByBarcode(products, 'SKU'), undefined);
  assert.equal(findProductByBarcode(products, '  '), undefined);
});

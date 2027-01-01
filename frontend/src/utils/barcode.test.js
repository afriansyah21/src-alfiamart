import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createInternalBarcode, findProductByBarcode, isCode128Compatible } from './barcode.js';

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

test('internal barcode uses an ASCII Code 128-compatible SKU without replacing supplied codes', () => {
  const generated = createInternalBarcode({
    getRandomValues(digits) {
      digits.set([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]);
      return digits;
    },
  });

  assert.equal(generated, 'ALF012345678901');
  assert.equal(isCode128Compatible(generated), true);
  assert.equal(isCode128Compatible('0123456789012'), true);
  assert.equal(isCode128Compatible('SKU-ABC'), true);
  assert.equal(findProductByBarcode([{ id: 'new', sku: generated }], generated).id, 'new');
});

test('Code 128 compatibility rejects empty and non-ASCII SKU values', () => {
  assert.equal(isCode128Compatible(''), false);
  assert.equal(isCode128Compatible('SKU-🍎'), false);
});

test('internal barcode generation reports unavailable secure randomness', () => {
  assert.throws(() => createInternalBarcode(null), /crypto\.getRandomValues/);
});

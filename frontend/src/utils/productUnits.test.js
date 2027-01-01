import test from 'node:test';
import assert from 'node:assert/strict';
import { formatProductStock, getProductSaleUnit } from './productUnits.js';

test('formats pack stock as full packs plus loose base units', () => {
  const product = { unit: 'pcs', pack_unit: 'pack', pack_size: 12 };
  assert.equal(formatProductStock(24, product), '2 pack 0 pcs');
  assert.equal(formatProductStock(23, product), '1 pack 11 pcs');
});

test('keeps ordinary products in their configured unit', () => {
  assert.equal(formatProductStock(3, { unit: 'botol' }), '3 botol');
});

test('uses the selected sale unit price and stock conversion', () => {
  const product = { unit: 'pcs', price: 2500, pack_unit: 'pack', pack_size: 12, pack_price: 25000 };
  assert.deepEqual(getProductSaleUnit(product), {
    sell_unit: 'unit', unit_name: 'pcs', multiplier: 1, price: 2500,
  });
  assert.deepEqual(getProductSaleUnit(product, 'pack'), {
    sell_unit: 'pack', unit_name: 'pack', multiplier: 12, price: 25000,
  });
});

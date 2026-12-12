import test from 'node:test';
import assert from 'node:assert/strict';
import { getBranchStockCard } from './responsiveLists.js';

test('Alfiamart 1 cashier card identifies own and other branch stock', () => {
  const result = getBranchStockCard(
    { stock_alfiamart1: 0, stock_alfiamart2: 7 },
    false,
  );
  assert.deepEqual(result, {
    branchName: 'Alfiamart 1',
    branchStockKey: 'stock_alfiamart1',
    otherBranchName: 'Alfiamart 2',
    ownStock: 0,
    otherStock: 7,
    inStock: false,
  });
});

test('Alfiamart 2 cashier card identifies own and other branch stock', () => {
  const result = getBranchStockCard(
    { stock_alfiamart1: 4, stock_alfiamart2: 9 },
    true,
  );
  assert.equal(result.branchName, 'Alfiamart 2');
  assert.equal(result.otherBranchName, 'Alfiamart 1');
  assert.equal(result.ownStock, 9);
  assert.equal(result.otherStock, 4);
  assert.equal(result.inStock, true);
});

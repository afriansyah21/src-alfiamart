import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import express from 'express';
import jwt from 'jsonwebtoken';
import { config } from '../src/config.js';
import { errorHandler, notFound } from '../src/errors.js';
import { createAnalyticsRouter } from '../src/routes/analytics.js';
import { productCreateSchema } from '../src/schemas.js';
import { getUnitCost } from '../src/routes/transactions.js';

let server;
let base;
let calls;
let costSummary;

const queryFn = async (sql, params) => {
  calls.push({ sql, params });
  if (sql.includes('GROUP BY')) {
    return { rows: [{ date: '2026-12-01', transactions: 2, revenue: '125000' }] };
  }
  return { rows: [{ transactions: 2, revenue: '125000', average_ticket: '62500', ...costSummary }] };
};

const tokenFor = (role) => jwt.sign({ sub: `${role}-test`, role }, config.jwtSecret);

const call = async (path, token) => {
  const response = await fetch(`${base}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  return { status: response.status, json: await response.json() };
};

before(() => {
  const app = express();
  app.use('/api/v1/analytics', createAnalyticsRouter({ queryFn }));
  app.use((_req, _res, next) => next(notFound('Endpoint tidak ditemukan')));
  app.use(errorHandler);
  server = app.listen(0);
  base = `http://localhost:${server.address().port}/api/v1`;
  calls = [];
  costSummary = { gross_profit: '105000', missing_cost_items: '0' };
});

after(() => new Promise((resolve, reject) => {
  server.close((error) => error ? reject(error) : resolve());
}));

test('product cost price is optional but must be a non-negative integer', () => {
  const product = { sku: 'TEST', name: 'Produk', price: 1000 };
  assert.equal(productCreateSchema.validate({ ...product, cost_price: null }).error, undefined);
  assert.equal(productCreateSchema.validate({
    ...product,
    pack_unit: 'pack',
    pack_size: 12,
    pack_price: 12000,
    cost_pack_price: 12001,
  }).error, undefined);
  for (const costPrice of [-1, 1000.5, 'bukan angka']) {
    assert.ok(productCreateSchema.validate({ ...product, cost_price: costPrice }).error);
  }
});

test('pack HPP is divided by pack size; standalone products use per-unit cost', () => {
  assert.equal(getUnitCost({ pack_unit: 'pack', pack_size: 12, cost_pack_price: 12001, cost_price: 500 }), 1000.0833333333);
  assert.equal(getUnitCost({ pack_unit: 'pack', pack_size: 12, cost_pack_price: null, cost_price: 500 }), null);
  assert.equal(getUnitCost({ pack_unit: null, cost_price: 500 }), 500);
});

test('sales analytics requires owner access', async () => {
  calls.length = 0;
  const path = '/analytics/sales?from=2026-12-01&to=2026-12-07';
  assert.equal((await call(path)).status, 401);
  assert.equal((await call(path, tokenFor('kasir'))).status, 403);
  assert.equal(calls.length, 0);
});

test('sales analytics returns Jakarta-day aggregates and applies branch filter', async () => {
  calls.length = 0;
  const response = await call(
    '/analytics/sales?from=2026-12-01&to=2026-12-07&branch=alfiamart1',
    tokenFor('owner')
  );

  assert.equal(response.status, 200);
  assert.deepEqual(response.json.data, {
    from: '2026-12-01',
    to: '2026-12-07',
    branch: 'alfiamart1',
    summary: { transactions: 2, revenue: 125000, average_ticket: 62500, gross_profit: 105000, cost_missing_items: 0 },
    trend: [{ date: '2026-12-01', transactions: 2, revenue: 125000 }],
  });
  assert.equal(calls.length, 2);
  for (const { sql, params } of calls) {
    assert.deepEqual(params, ['2026-12-01', '2026-12-07', 'alfiamart1']);
    assert.match(sql, /t\.cancelled_at IS NULL/);
    assert.match(sql, /Asia\/Jakarta/);
    assert.match(sql, /t\.branch = \$3/);
  }
  assert.match(calls.find(({ sql }) => sql.includes('WITH filtered_transactions')).sql, /i\.unit_cost::numeric \* i\.stock_qty/);
});

test('sales analytics rejects invalid dates and ranges longer than one year', async () => {
  calls.length = 0;
  const owner = tokenFor('owner');
  for (const path of [
    '/analytics/sales?from=2026-02-30&to=2026-03-01',
    '/analytics/sales?from=2026-12-08&to=2026-12-01',
    '/analytics/sales?from=2025-01-01&to=2026-01-02',
  ]) {
    const response = await call(path, owner);
    assert.equal(response.status, 400);
    assert.equal(response.json.error.code, 'VALIDATION_ERROR');
  }
  assert.equal(calls.length, 0);
});

test('sales analytics does not report partial gross profit when item costs are missing', async () => {
  calls.length = 0;
  costSummary = { gross_profit: null, missing_cost_items: '3' };
  const response = await call(
    '/analytics/sales?from=2026-12-01&to=2026-12-07',
    tokenFor('owner')
  );
  assert.equal(response.status, 200);
  assert.equal(response.json.data.summary.gross_profit, null);
  assert.equal(response.json.data.summary.cost_missing_items, 3);
  costSummary = { gross_profit: '105000', missing_cost_items: '0' };
});

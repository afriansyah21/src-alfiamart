import { Router } from 'express';
import { query, withTransaction } from '../db.js';
import { validate } from '../middleware/validate.js';
import { requireAuth, requireRole } from '../middleware/auth.js';
import { ApiError, badRequest, conflict, notFound } from '../errors.js';
import {
  transactionSchema,
  transactionUpdateSchema,
  transactionBatchSchema,
  dateRangeQuery,
  idParam,
} from '../schemas.js';

const MAX_TOTAL = 2_000_000_000; // batas INTEGER PostgreSQL
const BRANCHES = ['alfiamart1', 'alfiamart2'];
const stockColumn = (branch) => branch === 'alfiamart2' ? 'stock_alfiamart2' : 'stock_alfiamart1';

let paymentColsReady = false;
async function ensurePaymentColumns(clientOrPool = { query }) {
  if (paymentColsReady) return;
  await clientOrPool.query(`
    ALTER TABLE transactions
    ADD COLUMN IF NOT EXISTS cash_received NUMERIC(12,2),
    ADD COLUMN IF NOT EXISTS change_amount NUMERIC(12,2),
    ADD COLUMN IF NOT EXISTS bank_name TEXT
  `);
  paymentColsReady = true;
}

async function loadTransaction(clientOrPool, where, param, { includeUnitCost = false } = {}) {
  await ensurePaymentColumns(clientOrPool);
  const t = (await clientOrPool.query(
    `SELECT t.id, t.client_id, t.payment_method, t.total, t.occurred_at, t.created_at,
            t.cash_received, t.change_amount, t.bank_name,
            t.cashier_id, t.branch, t.cancelled_at, t.cancelled_by, u.name AS cashier_name
     FROM transactions t JOIN users u ON u.id = t.cashier_id WHERE ${where}`, [param])).rows[0];
  if (!t) return null;
  t.items = (await clientOrPool.query(
    `SELECT product_id, product_name, unit_price, qty, sell_unit, unit_name, stock_qty, subtotal${includeUnitCost ? ', unit_cost' : ''}
     FROM transaction_items WHERE transaction_id = $1 ORDER BY id`, [t.id])).rows;
  return t;
}

function getSaleUnit(product, sellUnit = 'unit') {
  if (sellUnit === 'pack') {
    if (!product.pack_unit || !product.pack_size || product.pack_price == null) {
      throw badRequest(`${product.name} tidak memiliki satuan pack`);
    }
    return { unitName: product.pack_unit, stockQty: product.pack_size, price: product.pack_price };
  }
  return { unitName: product.unit, stockQty: 1, price: product.price };
}

export function getUnitCost(product) {
  if (product.pack_unit) {
    if (product.cost_pack_price == null || !product.pack_size) return null;
    return Number((product.cost_pack_price / product.pack_size).toFixed(10));
  }
  return product.cost_price;
}

function formatStockQuantity(quantity, product) {
  if (!product.pack_unit || !product.pack_size) return `${quantity} ${product.unit}`;
  const packs = Math.floor(quantity / product.pack_size);
  const loose = quantity % product.pack_size;
  return `${packs} ${product.pack_unit} ${loose} ${product.unit}`;
}

async function setBranchStock(client, product, branch, nextBranchStock, { restoreSellability = false } = {}) {
  if (nextBranchStock < 0) {
    throw new ApiError(400, 'INSUFFICIENT_STOCK', `Stok ${product.name} di cabang tidak mencukupi`);
  }
  const stock1 = branch === 'alfiamart1' ? nextBranchStock : product.stock_alfiamart1;
  const stock2 = branch === 'alfiamart2' ? nextBranchStock : product.stock_alfiamart2;
  const total = stock1 + stock2;
  const depleted = total <= 0;
  const reactivate = restoreSellability && product.auto_disabled_by_stock && !depleted;
  const isActive = depleted ? false : reactivate ? true : product.is_active;
  const autoDisabledByStock = depleted
    ? product.auto_disabled_by_stock || product.is_active
    : reactivate ? false : product.auto_disabled_by_stock;
  await client.query(
    `UPDATE products
     SET stock_alfiamart1 = $2, stock_alfiamart2 = $3, stock = $4,
         is_active = $5, auto_disabled_by_stock = $6,
         updated_at = now()
     WHERE id = $1`,
    [product.id, stock1, stock2, total, isActive, autoDisabledByStock]
  );
  product.stock_alfiamart1 = stock1;
  product.stock_alfiamart2 = stock2;
  product.is_active = isActive;
  product.auto_disabled_by_stock = autoDisabledByStock;
}

function assertCanReadDuplicate(transaction, user, branch) {
  if (user.role === 'kasir' && transaction.branch !== branch) throw notFound('Transaksi tidak ditemukan');
}

// Menyimpan satu transaksi secara idempoten berdasarkan client_id.
// Mengembalikan { duplicate, transaction }.
export async function createTransaction(payload, user) {
  return withTransaction(async (c) => {
    const branch = user?.role === 'owner' ? payload.branch : user?.branch;
    if (!BRANCHES.includes(branch)) throw badRequest('Cabang transaksi tidak valid');

    const includeUnitCost = user.role === 'owner';
    const existing = await loadTransaction(c, 't.client_id = $1', payload.client_id, { includeUnitCost });
    if (existing) {
      assertCanReadDuplicate(existing, user, branch);
      return { duplicate: true, transaction: existing };
    }

    const ids = [...new Set(payload.items.map((item) => item.product_id))].sort();
    const { rows: products } = await c.query(
      'SELECT id, name, unit, price, cost_price, cost_pack_price, pack_unit, pack_size, pack_price, stock, stock_alfiamart1, stock_alfiamart2, is_active, auto_disabled_by_stock FROM products WHERE id = ANY($1::uuid[]) ORDER BY id FOR UPDATE',
      [ids]
    );
    const byId = new Map(products.map((product) => [product.id, product]));
    const requested = new Map();
    for (const item of payload.items) {
      const product = byId.get(item.product_id);
      if (!product) throw new ApiError(422, 'PRODUCT_NOT_FOUND', `Produk ${item.product_id} tidak ditemukan`);
      const saleUnit = getSaleUnit(product, item.sell_unit);
      requested.set(item.product_id, (requested.get(item.product_id) || 0) + item.qty * saleUnit.stockQty);
    }

    for (const [productId, qty] of requested) {
      const product = byId.get(productId);
      const available = product[stockColumn(branch)] ?? 0;
      if (qty > available) {
        throw new ApiError(400, 'INSUFFICIENT_STOCK', `Stok ${product.name} di cabang tidak mencukupi (tersedia: ${formatStockQuantity(available, product)}, diminta: ${formatStockQuantity(qty, product)})`);
      }
    }

    const lines = payload.items.map((item) => {
      const product = byId.get(item.product_id);
      const saleUnit = getSaleUnit(product, item.sell_unit);
      const unitPrice = item.unit_price ?? saleUnit.price;
      return {
        product_id: product.id,
        name: product.name,
        unit_price: unitPrice,
        qty: item.qty,
        sell_unit: item.sell_unit,
        unit_name: saleUnit.unitName,
        stock_qty: item.qty * saleUnit.stockQty,
        unit_cost: getUnitCost(product),
        subtotal: unitPrice * item.qty,
      };
    });
    const total = lines.reduce((sum, line) => sum + line.subtotal, 0);
    if (total > MAX_TOTAL) throw badRequest('Total transaksi melebihi batas yang diizinkan');

    await ensurePaymentColumns(c);
    const ins = await c.query(
      `INSERT INTO transactions (client_id, cashier_id, branch, payment_method, total, occurred_at, cash_received, change_amount, bank_name)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) ON CONFLICT (client_id) DO NOTHING RETURNING id`,
      [
        payload.client_id,
        user.id,
        branch,
        payload.payment_method,
        total,
        payload.occurred_at,
        payload.cash_received ?? null,
        payload.change_amount ?? null,
        payload.bank_name || null,
      ]);
    if (!ins.rows[0]) {
      const duplicate = await loadTransaction(c, 't.client_id = $1', payload.client_id, { includeUnitCost });
      assertCanReadDuplicate(duplicate, user, branch);
      return { duplicate: true, transaction: duplicate };
    }

    for (const line of lines) {
      await c.query(
        'INSERT INTO transaction_items (transaction_id, product_id, product_name, unit_price, qty, sell_unit, unit_name, stock_qty, unit_cost, subtotal) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)',
        [ins.rows[0].id, line.product_id, line.name, line.unit_price, line.qty, line.sell_unit, line.unit_name, line.stock_qty, line.unit_cost, line.subtotal]);
    }
    for (const [productId, qty] of requested) {
      const product = byId.get(productId);
      await setBranchStock(c, product, branch, product[stockColumn(branch)] - qty);
    }
    return { duplicate: false, transaction: await loadTransaction(c, 't.id = $1', ins.rows[0].id, { includeUnitCost }) };
  });
}

async function editTransaction(id, payload) {
  return withTransaction(async (c) => {
    const lockedTransaction = await c.query('SELECT id FROM transactions WHERE id = $1 FOR UPDATE', [id]);
    if (!lockedTransaction.rows[0]) throw notFound('Transaksi tidak ditemukan');
    const transaction = await loadTransaction(c, 't.id = $1', id, { includeUnitCost: true });
    if (transaction.cancelled_at) throw conflict('Transaksi yang dibatalkan tidak dapat diedit');

    const oldQuantities = new Map();
    const oldUnitCosts = new Map();
    for (const item of transaction.items) {
      oldQuantities.set(item.product_id, (oldQuantities.get(item.product_id) || 0) + (item.stock_qty ?? item.qty));
      if (!oldUnitCosts.has(item.product_id)) oldUnitCosts.set(item.product_id, item.unit_cost);
    }
    const ids = [...new Set([...oldQuantities.keys(), ...payload.items.map((item) => item.product_id)])].sort();
    const { rows: products } = await c.query(
      'SELECT id, name, unit, price, cost_price, cost_pack_price, pack_unit, pack_size, pack_price, stock, stock_alfiamart1, stock_alfiamart2, is_active, auto_disabled_by_stock FROM products WHERE id = ANY($1::uuid[]) ORDER BY id FOR UPDATE',
      [ids]
    );
    const byId = new Map(products.map((product) => [product.id, product]));
    for (const productId of ids) {
      if (!byId.has(productId)) {
        throw new ApiError(422, 'PRODUCT_NOT_FOUND', `Produk ${productId} tidak ditemukan`);
      }
    }

    const newQuantities = new Map();
    for (const item of payload.items) {
      const product = byId.get(item.product_id);
      const saleUnit = getSaleUnit(product, item.sell_unit);
      newQuantities.set(item.product_id, (newQuantities.get(item.product_id) || 0) + item.qty * saleUnit.stockQty);
    }
    const lines = payload.items.map((item) => {
      const product = byId.get(item.product_id);
      const saleUnit = getSaleUnit(product, item.sell_unit);
      return {
        product_id: product.id,
        name: product.name,
        unit_price: item.unit_price,
        qty: item.qty,
        sell_unit: item.sell_unit,
        unit_name: saleUnit.unitName,
        stock_qty: item.qty * saleUnit.stockQty,
        unit_cost: oldUnitCosts.has(product.id) ? oldUnitCosts.get(product.id) : getUnitCost(product),
        subtotal: item.unit_price * item.qty,
      };
    });
    const total = lines.reduce((sum, line) => sum + line.subtotal, 0);
    if (total > MAX_TOTAL) throw badRequest('Total transaksi melebihi batas yang diizinkan');

    const branchStock = stockColumn(transaction.branch);
    for (const [productId, qty] of newQuantities) {
      const product = byId.get(productId);
      const available = product[branchStock] + (oldQuantities.get(productId) || 0);
      if (qty > available) {
        throw new ApiError(400, 'INSUFFICIENT_STOCK', `Stok ${product.name} di cabang tidak mencukupi (tersedia: ${formatStockQuantity(available, product)}, diminta: ${formatStockQuantity(qty, product)})`);
      }
    }

    await c.query('DELETE FROM transaction_items WHERE transaction_id = $1', [id]);
    for (const line of lines) {
      await c.query(
        'INSERT INTO transaction_items (transaction_id, product_id, product_name, unit_price, qty, sell_unit, unit_name, stock_qty, unit_cost, subtotal) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)',
        [id, line.product_id, line.name, line.unit_price, line.qty, line.sell_unit, line.unit_name, line.stock_qty, line.unit_cost, line.subtotal]);
    }
    for (const productId of ids) {
      const product = byId.get(productId);
      const nextStock = product[branchStock] +
        (oldQuantities.get(productId) || 0) -
        (newQuantities.get(productId) || 0);
      await setBranchStock(c, product, transaction.branch, nextStock, { restoreSellability: true });
    }
    await c.query(
      'UPDATE transactions SET payment_method = $2, total = $3, occurred_at = $4 WHERE id = $1',
      [id, payload.payment_method, total, payload.occurred_at]
    );
    return loadTransaction(c, 't.id = $1', id, { includeUnitCost: true });
  });
}

async function cancelTransaction(id, ownerId) {
  return withTransaction(async (c) => {
    const lockedTransaction = await c.query('SELECT id FROM transactions WHERE id = $1 FOR UPDATE', [id]);
    if (!lockedTransaction.rows[0]) throw notFound('Transaksi tidak ditemukan');
    const transaction = await loadTransaction(c, 't.id = $1', id, { includeUnitCost: true });
    if (transaction.cancelled_at) return transaction;

    const quantities = new Map();
    for (const item of transaction.items) {
      quantities.set(item.product_id, (quantities.get(item.product_id) || 0) + (item.stock_qty ?? item.qty));
    }
    const ids = [...quantities.keys()].sort();
    const { rows: products } = await c.query(
      'SELECT id, name, stock_alfiamart1, stock_alfiamart2, is_active, auto_disabled_by_stock FROM products WHERE id = ANY($1::uuid[]) ORDER BY id FOR UPDATE',
      [ids]
    );
    const byId = new Map(products.map((product) => [product.id, product]));
    const branchStock = stockColumn(transaction.branch);
    for (const [productId, qty] of quantities) {
      const product = byId.get(productId);
      if (!product) throw new ApiError(422, 'PRODUCT_NOT_FOUND', `Produk ${productId} tidak ditemukan`);
      await setBranchStock(c, product, transaction.branch, product[branchStock] + qty, { restoreSellability: true });
    }
    await c.query(
      'UPDATE transactions SET cancelled_at = now(), cancelled_by = $2 WHERE id = $1',
      [id, ownerId]
    );
    return loadTransaction(c, 't.id = $1', id, { includeUnitCost: true });
  });
}

const router = Router();
router.use(requireAuth, requireRole('kasir', 'owner'));

router.post('/', validate(transactionSchema), async (req, res, next) => {
  try {
    const { duplicate, transaction } = await createTransaction(req.valid.body, req.user);
    res.status(duplicate ? 200 : 201).json({ success: true, data: transaction, meta: { duplicate } });
  } catch (err) { next(err); }
});

// Sinkronisasi offline: kirim banyak transaksi sekaligus. Hasil dilaporkan per transaksi
// agar kasir tahu mana yang berhasil, duplikat (sudah pernah masuk), atau gagal.
router.post('/batch', validate(transactionBatchSchema), async (req, res, next) => {
  try {
    const results = [];
    for (const raw of req.valid.body.transactions) {
      const { value, error } = transactionSchema.validate(raw, { abortEarly: false, stripUnknown: true, convert: true });
      const clientId = raw?.client_id ?? null;
      if (error) {
        results.push({ client_id: clientId, status: 'failed', error: { code: 'VALIDATION_ERROR', message: error.details.map((d) => d.message).join('; ') } });
        continue;
      }
      try {
        const { duplicate } = await createTransaction(value, req.user);
        results.push({ client_id: value.client_id, status: duplicate ? 'duplicate' : 'synced' });
      } catch (err) {
        if (!(err instanceof ApiError)) throw err;
        results.push({ client_id: value.client_id, status: 'failed', error: { code: err.code, message: err.message } });
      }
    }
    const summary = results.reduce((s, r) => ({ ...s, [r.status]: (s[r.status] || 0) + 1 }), { synced: 0, duplicate: 0, failed: 0 });
    res.json({ success: true, data: { results, summary } });
  } catch (err) { next(err); }
});

router.get('/export', requireRole('owner'), validate(dateRangeQuery, 'query'), async (req, res, next) => {
  try {
    const { from, to, page, limit, branch, payment_method: paymentMethod } = req.valid.query;
    const where = [];
    const params = [];
    if (branch) {
      params.push(branch);
      where.push(`t.branch = $${params.length}`);
    }
    if (from) { params.push(from); where.push(`t.occurred_at >= $${params.length}`); }
    if (to) { params.push(to); where.push(`t.occurred_at <= $${params.length}`); }
    if (paymentMethod) {
      params.push(paymentMethod);
      where.push(`t.payment_method = $${params.length}`);
    }
    const clause = where.length ? `WHERE ${where.join(' AND ')}` : '';
    const total = Number((await query(`SELECT count(*) FROM transactions t ${clause}`, params)).rows[0].count);
    params.push(limit, (page - 1) * limit);
    const { rows } = await query(
      `SELECT t.id, t.payment_method, t.total, t.occurred_at, t.created_at,
              t.cashier_id, t.branch, t.cancelled_at, t.cancelled_by, u.name AS cashier_name,
              COALESCE(
                json_agg(json_build_object(
                  'product_id', i.product_id,
                  'product_name', i.product_name,
                  'unit_price', i.unit_price,
                  'qty', i.qty,
                  'sell_unit', i.sell_unit,
                  'unit_name', i.unit_name,
                  'stock_qty', i.stock_qty,
                  'subtotal', i.subtotal
                ) ORDER BY i.id) FILTER (WHERE i.id IS NOT NULL),
                '[]'::json
              ) AS items
       FROM transactions t
       JOIN users u ON u.id = t.cashier_id
       LEFT JOIN transaction_items i ON i.transaction_id = t.id
       ${clause}
       GROUP BY t.id, u.name
       ORDER BY t.occurred_at DESC, t.id DESC
       LIMIT $${params.length - 1} OFFSET $${params.length}`, params);
    res.json({ success: true, data: rows, meta: { page, limit, total } });
  } catch (err) { next(err); }
});

router.get('/', validate(dateRangeQuery, 'query'), async (req, res, next) => {
  try {
    const { from, to, page, limit, branch, payment_method: paymentMethod } = req.valid.query;
    const where = [];
    const params = [];
    if (req.user.role === 'kasir') {
      params.push(req.user.branch);
      where.push(`t.branch = $${params.length}`);
    } else if (branch) {
      params.push(branch);
      where.push(`t.branch = $${params.length}`);
    }
    if (from) { params.push(from); where.push(`t.occurred_at >= $${params.length}`); }
    if (to) { params.push(to); where.push(`t.occurred_at <= $${params.length}`); }
    if (paymentMethod) {
      params.push(paymentMethod);
      where.push(`t.payment_method = $${params.length}`);
    }
    const clause = where.length ? `WHERE ${where.join(' AND ')}` : '';
    const total = Number((await query(`SELECT count(*) FROM transactions t ${clause}`, params)).rows[0].count);
    params.push(limit, (page - 1) * limit);
    await ensurePaymentColumns();
    const { rows } = await query(
      `SELECT t.id, t.client_id, t.payment_method, t.total, t.occurred_at, t.created_at,
              t.cash_received, t.change_amount, t.bank_name,
              t.cashier_id, t.branch, t.cancelled_at, t.cancelled_by, u.name AS cashier_name
       FROM transactions t JOIN users u ON u.id = t.cashier_id ${clause}
       ORDER BY t.occurred_at DESC LIMIT $${params.length - 1} OFFSET $${params.length}`, params);
    res.json({ success: true, data: rows, meta: { page, limit, total } });
  } catch (err) { next(err); }
});

router.put('/:id', requireRole('owner'), validate(idParam, 'params'), validate(transactionUpdateSchema), async (req, res, next) => {
  try {
    const transaction = await editTransaction(req.valid.params.id, req.valid.body);
    res.json({ success: true, data: transaction });
  } catch (err) { next(err); }
});

router.delete('/:id', requireRole('owner'), validate(idParam, 'params'), async (req, res, next) => {
  try {
    const transaction = await cancelTransaction(req.valid.params.id, req.user.id);
    res.json({ success: true, data: transaction });
  } catch (err) { next(err); }
});

router.get('/:id', validate(idParam, 'params'), async (req, res, next) => {
  try {
    const transaction = await loadTransaction({ query }, 't.id = $1', req.valid.params.id, {
      includeUnitCost: req.user.role === 'owner',
    });
    if (!transaction || (req.user.role === 'kasir' && transaction.branch !== req.user.branch)) {
      throw notFound('Transaksi tidak ditemukan');
    }
    res.json({ success: true, data: transaction });
  } catch (err) { next(err); }
});

export default router;

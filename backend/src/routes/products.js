import { Router } from 'express';
import { query, withTransaction } from '../db.js';
import { validate } from '../middleware/validate.js';
import { requireAuth, requireRole } from '../middleware/auth.js';
import { badRequest, conflict, notFound } from '../errors.js';
import {
  productCreateSchema, productUpdateSchema, productListQuery, idParam, historyIdParam, importSchema, importRowSchema,
} from '../schemas.js';

const FIELDS = 'id, sku, name, category, unit, price, pack_unit, pack_size, pack_price, stock, stock_alfiamart1, stock_alfiamart2, image_url, description, is_active, created_at, updated_at';
const OWNER_FIELDS = `${FIELDS}, cost_price, cost_pack_price`;

function assertPackConfig(product) {
  const hasPack = product.pack_unit != null;
  if (!hasPack) {
    if (product.pack_size != null || product.pack_price != null) {
      throw badRequest('Satuan pack, isi pack, dan harga pack harus diisi bersama');
    }
    if (product.cost_pack_price != null) {
      throw badRequest('Harga modal per pack hanya berlaku untuk produk yang memiliki satuan pack');
    }
    return;
  }
  if (!Number.isInteger(product.pack_size) || product.pack_size < 2 || !Number.isInteger(product.pack_price)) {
    throw badRequest('Isi pack minimal 2 satuan dan harga pack wajib berupa angka');
  }
  if (product.pack_unit.toLocaleLowerCase() === product.unit.toLocaleLowerCase()) {
    throw badRequest('Satuan pack harus berbeda dari satuan dasar');
  }
}

async function searchProducts({ q, category, page, limit }, { onlyActive, includeCost = false }) {
  const where = ['deleted_at IS NULL'];
  const params = [];
  if (onlyActive) where.push('is_active = TRUE');
  if (q) { params.push(`%${q.toLowerCase()}%`); where.push(`(lower(name) LIKE $${params.length} OR lower(sku) LIKE $${params.length})`); }
  if (category) { params.push(category); where.push(`category = $${params.length}`); }
  const clause = where.length ? `WHERE ${where.join(' AND ')}` : '';
  const total = Number((await query(`SELECT count(*) FROM products ${clause}`, params)).rows[0].count);
  params.push(limit, (page - 1) * limit);
  const { rows } = await query(
    `SELECT ${includeCost ? OWNER_FIELDS : FIELDS} FROM products ${clause} ORDER BY name ASC LIMIT $${params.length - 1} OFFSET $${params.length}`, params);
  return { rows, meta: { page, limit, total } };
}

// ---------- Katalog publik (pelanggan, tanpa login) ----------
export const catalogRouter = Router();

catalogRouter.get('/', validate(productListQuery, 'query'), async (req, res, next) => {
  try {
    const { rows, meta } = await searchProducts(req.valid.query, { onlyActive: true });
    res.json({ success: true, data: rows.map(({ is_active, created_at, ...p }) => p), meta });
  } catch (err) { next(err); }
});

catalogRouter.get('/categories', async (_req, res, next) => {
  try {
    const { rows } = await query('SELECT category, count(*)::int AS total FROM products WHERE is_active = TRUE AND deleted_at IS NULL GROUP BY category ORDER BY category');
    res.json({ success: true, data: rows });
  } catch (err) { next(err); }
});

// ---------- Produk (owner & kasir) ----------
const router = Router();
router.use(requireAuth);

router.get('/options', requireRole('owner'), async (_req, res, next) => {
  try {
    const { rows: [options] } = await query(
      `SELECT
         ARRAY(SELECT DISTINCT category FROM products WHERE deleted_at IS NULL ORDER BY category) AS categories,
         ARRAY(
           SELECT DISTINCT unit FROM (
             SELECT unit FROM products WHERE deleted_at IS NULL
             UNION
             SELECT pack_unit AS unit FROM products WHERE deleted_at IS NULL AND pack_unit IS NOT NULL
           ) product_units ORDER BY unit
         ) AS units`
    );
    res.json({ success: true, data: options });
  } catch (err) { next(err); }
});

router.get('/', validate(productListQuery, 'query'), async (req, res, next) => {
  try {
    // Kasir hanya melihat produk aktif; owner melihat semua
    const { rows, meta } = await searchProducts(req.valid.query, {
      onlyActive: req.user.role !== 'owner',
      includeCost: req.user.role === 'owner',
    });
    res.json({ success: true, data: rows, meta });
  } catch (err) { next(err); }
});

router.get('/:id', validate(idParam, 'params'), async (req, res, next) => {
  try {
    const { rows } = await query(
      `SELECT ${req.user.role === 'owner' ? OWNER_FIELDS : FIELDS} FROM products WHERE id = $1`,
      [req.valid.params.id]
    );
    if (!rows[0] || (!rows[0].is_active && req.user.role !== 'owner')) throw notFound('Produk tidak ditemukan');
    res.json({ success: true, data: rows[0] });
  } catch (err) { next(err); }
});

router.post('/', requireRole('owner'), validate(productCreateSchema), async (req, res, next) => {
  try {
    const p = req.valid.body;
    assertPackConfig(p);
    const product = await withTransaction(async (c) => {
      // Total stok selalu dihitung dari stok cabang (nilai `stock` dari klien diabaikan)
      const s1 = p.stock_alfiamart1;
      const s2 = p.stock_alfiamart2;
      const totalStock = s1 + s2;
      const { rows } = await c.query(
        `INSERT INTO products (sku, name, category, unit, price, cost_price, cost_pack_price, pack_unit, pack_size, pack_price, stock, stock_alfiamart1, stock_alfiamart2, image_url, description)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15) RETURNING ${OWNER_FIELDS}`,
        [p.sku, p.name, p.category, p.unit, p.price, p.cost_price, p.cost_pack_price, p.pack_unit, p.pack_size, p.pack_price, totalStock, s1, s2, p.image_url || null, p.description || null]);
      await c.query(`INSERT INTO price_history (product_id, old_price, new_price, changed_by, source) VALUES ($1, NULL, $2, $3, 'manual')`,
        [rows[0].id, p.price, req.user.id]);
      return rows[0];
    }).catch((err) => { throw err.code === '23505' ? conflict(`SKU "${p.sku}" sudah dipakai produk lain`, 'SKU_EXISTS') : err; });
    res.status(201).json({ success: true, data: product });
  } catch (err) { next(err); }
});

router.patch('/:id', requireRole('owner'), validate(idParam, 'params'), validate(productUpdateSchema), async (req, res, next) => {
  try {
    const { id } = req.valid.params;
    const changes = req.valid.body;
    const product = await withTransaction(async (c) => {
      const cur = (await c.query('SELECT * FROM products WHERE id = $1 FOR UPDATE', [id])).rows[0];
      if (!cur) throw notFound('Produk tidak ditemukan');
      const next = { ...cur, ...changes };
      if (changes.pack_unit === null) {
        next.pack_size = null;
        next.pack_price = null;
      }
      assertPackConfig(next);
      
      // Hitung ulang total stok jika cabang diubah
      if (changes.stock_alfiamart1 !== undefined || changes.stock_alfiamart2 !== undefined) {
        const s1 = next.stock_alfiamart1 ?? 0;
        const s2 = next.stock_alfiamart2 ?? 0;
        next.stock = s1 + s2;
      } else if (changes.stock !== undefined && changes.stock_alfiamart1 === undefined && changes.stock_alfiamart2 === undefined) {
        // Jika hanya total stock yang diubah manual, sesuaikan s1 & s2 proporsional atau simpan langsung
        next.stock = changes.stock;
      }

      // Bila total stock diset 0, otomatis nonaktifkan jika tidak diset secara eksplisit
      if (next.stock === 0 && changes.is_active === undefined) {
        next.is_active = false;
      }
      const stockChanged = changes.stock !== undefined ||
        changes.stock_alfiamart1 !== undefined ||
        changes.stock_alfiamart2 !== undefined;
      if (changes.is_active !== undefined || stockChanged) next.auto_disabled_by_stock = false;
      const { rows } = await c.query(
        `UPDATE products 
         SET sku=$2, name=$3, category=$4, unit=$5, price=$6, pack_unit=$7, pack_size=$8, pack_price=$9, stock=$10, stock_alfiamart1=$11, stock_alfiamart2=$12, image_url=$13, description=$14, is_active=$15, auto_disabled_by_stock=$16, cost_price=$17, cost_pack_price=$18, updated_at=now()
         WHERE id=$1 RETURNING ${OWNER_FIELDS}`,
        [id, next.sku, next.name, next.category, next.unit, next.price, next.pack_unit, next.pack_size, next.pack_price, next.stock, next.stock_alfiamart1, next.stock_alfiamart2, next.image_url || null, next.description || null, next.is_active, next.auto_disabled_by_stock, next.cost_price ?? null, next.cost_pack_price ?? null]);
      if (changes.price !== undefined && changes.price !== cur.price) {
        await c.query(`INSERT INTO price_history (product_id, old_price, new_price, changed_by, source) VALUES ($1,$2,$3,$4,'manual')`,
          [id, cur.price, changes.price, req.user.id]);
      }
      return rows[0];
    }).catch((err) => { throw err.code === '23505' ? conflict(`SKU "${changes.sku}" sudah dipakai produk lain`, 'SKU_EXISTS') : err; });
    res.json({ success: true, data: product });
  } catch (err) { next(err); }
});

// Hapus produk permanen (atau nonaktifkan bila sudah memiliki transaksi)
router.delete('/:id', requireRole('owner'), validate(idParam, 'params'), async (req, res, next) => {
  try {
    const { id } = req.valid.params;
    await withTransaction(async (c) => {
      // Cek apakah produk pernah digunakan dalam transaksi
      const hasTx = (await c.query('SELECT 1 FROM transaction_items WHERE product_id = $1 LIMIT 1', [id])).rows.length > 0;
      if (hasTx) {
        // Jika ada transaksi, simpan data lama untuk riwayat transaksi namun sembunyikan dari katalog owner, kasir, dan publik
        await c.query('UPDATE products SET deleted_at = now(), is_active = FALSE, auto_disabled_by_stock = FALSE, updated_at = now() WHERE id = $1', [id]);
      } else {
        // Jika belum pernah ditransaksikan, hapus fisik sepenuhnya dari database
        await c.query('DELETE FROM price_history WHERE product_id = $1', [id]);
        const del = await c.query('DELETE FROM products WHERE id = $1 RETURNING id', [id]);
        if (!del.rows[0]) throw notFound('Produk tidak ditemukan');
      }
    });
    res.status(204).end();
  } catch (err) { next(err); }
});

router.get('/:id/price-history', requireRole('owner'), validate(idParam, 'params'), async (req, res, next) => {
  try {
    const { rows } = await query(
      `SELECT h.id, h.product_id, h.old_price, h.new_price, h.source, h.reverted, h.changed_at, u.name AS changed_by
       FROM price_history h LEFT JOIN users u ON u.id = h.changed_by
       WHERE h.product_id = $1 ORDER BY h.changed_at DESC, h.id DESC`, [req.valid.params.id]);
    res.json({ success: true, data: rows });
  } catch (err) { next(err); }
});

// Impor massal. Baris valid diproses, baris salah dilaporkan (tidak menggagalkan seluruh impor).
router.post('/import', requireRole('owner'), validate(importSchema), async (req, res, next) => {
  try {
    const result = { total: req.valid.body.rows.length, created: 0, updated: 0, unchanged: 0, failed: 0, errors: [] };
    const valid = [];
    req.valid.body.rows.forEach((raw, i) => {
      const { value, error } = importRowSchema.validate(raw, { abortEarly: false, stripUnknown: true, convert: true });
      if (error) {
        result.failed += 1;
        result.errors.push({ row: i + 1, sku: raw?.sku ?? null, message: error.details.map((d) => d.message).join('; ') });
      } else valid.push({ row: i + 1, ...value });
    });
    const seen = new Set();
    await withTransaction(async (c) => {
      for (const r of valid) {
        if (seen.has(r.sku)) { result.failed += 1; result.errors.push({ row: r.row, sku: r.sku, message: 'SKU muncul lebih dari sekali dalam berkas' }); continue; }
        seen.add(r.sku);
        const cur = (await c.query(
          `SELECT id, name, category, unit, price, pack_unit, pack_size, pack_price,
                  stock_alfiamart1, stock_alfiamart2,
                  image_url, description, is_active
           FROM products WHERE sku = $1 FOR UPDATE`,
          [r.sku]
        )).rows[0];
        const stock1 = r.stock_alfiamart1 ?? cur?.stock_alfiamart1 ?? 0;
        const stock2 = r.stock_alfiamart2 ?? cur?.stock_alfiamart2 ?? 0;
        const imageUrl = r.image_url !== undefined ? r.image_url || null : cur?.image_url ?? null;
        const description = r.description !== undefined ? r.description || null : cur?.description ?? null;
        const category = r.category ?? cur?.category ?? 'Lainnya';
        const unit = r.unit ?? cur?.unit ?? 'pcs';
        const packUnit = r.pack_unit !== undefined ? r.pack_unit : cur?.pack_unit ?? null;
        const packSize = r.pack_size !== undefined ? r.pack_size : cur?.pack_size ?? null;
        const packPrice = r.pack_price !== undefined ? r.pack_price : cur?.pack_price ?? null;
        const isActive = r.is_active ?? cur?.is_active ?? true;
        try {
          assertPackConfig({ unit, pack_unit: packUnit, pack_size: packSize, pack_price: packPrice });
        } catch (err) {
          result.failed += 1;
          result.errors.push({ row: r.row, sku: r.sku, message: err.message });
          continue;
        }
        if (!cur) {
          const id = (await c.query(
            `INSERT INTO products
               (sku, name, category, unit, price, pack_unit, pack_size, pack_price,
                stock, stock_alfiamart1, stock_alfiamart2,
                image_url, description, is_active)
             VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14) RETURNING id`,
            [r.sku, r.name, category, unit, r.price, packUnit, packSize, packPrice,
              stock1 + stock2, stock1, stock2, imageUrl, description, isActive]
          )).rows[0].id;
          await c.query(`INSERT INTO price_history (product_id, old_price, new_price, changed_by, source) VALUES ($1,NULL,$2,$3,'import')`, [id, r.price, req.user.id]);
          result.created += 1;
        } else {
          const changed = cur.name !== r.name ||
            cur.category !== category ||
            cur.unit !== unit ||
            cur.price !== r.price ||
            cur.pack_unit !== packUnit ||
            cur.pack_size !== packSize ||
            cur.pack_price !== packPrice ||
            cur.stock_alfiamart1 !== stock1 ||
            cur.stock_alfiamart2 !== stock2 ||
            cur.image_url !== imageUrl ||
            cur.description !== description ||
            cur.is_active !== isActive;
          await c.query(
            `UPDATE products
             SET name=$2, category=$3, unit=$4, price=$5, pack_unit=$6, pack_size=$7, pack_price=$8,
                 stock=$9, stock_alfiamart1=$10, stock_alfiamart2=$11, image_url=$12,
                 description=$13, is_active=$14,
                 auto_disabled_by_stock=CASE WHEN $15 THEN FALSE ELSE auto_disabled_by_stock END,
                 updated_at=now()
             WHERE id=$1`,
            [cur.id, r.name, category, unit, r.price, packUnit, packSize, packPrice,
              stock1 + stock2, stock1, stock2, imageUrl, description, isActive, r.is_active !== undefined]
          );
          if (cur.price !== r.price) {
            await c.query(`INSERT INTO price_history (product_id, old_price, new_price, changed_by, source) VALUES ($1,$2,$3,$4,'import')`,
              [cur.id, cur.price, r.price, req.user.id]);
          }
          if (changed) result.updated += 1;
          else result.unchanged += 1;
        }
      }
    });
    res.json({ success: true, data: result });
  } catch (err) { next(err); }
});

export default router;

// ---------- Pembatalan perubahan harga ----------
export const priceHistoryRouter = Router();
priceHistoryRouter.use(requireAuth, requireRole('owner'));

// Hanya perubahan terakhir sebuah produk yang dapat dibatalkan.
priceHistoryRouter.post('/:id/revert', validate(historyIdParam, 'params'), async (req, res, next) => {
  try {
    const product = await withTransaction(async (c) => {
      const h = (await c.query('SELECT * FROM price_history WHERE id = $1 FOR UPDATE', [req.valid.params.id])).rows[0];
      if (!h) throw notFound('Riwayat harga tidak ditemukan');
      if (h.reverted) throw conflict('Perubahan ini sudah dibatalkan', 'ALREADY_REVERTED');
      if (h.old_price === null) throw conflict('Pembuatan produk tidak dapat dibatalkan dari riwayat harga', 'NOT_REVERTIBLE');
      const latest = (await c.query('SELECT id FROM price_history WHERE product_id = $1 AND reverted = FALSE ORDER BY changed_at DESC, id DESC LIMIT 1', [h.product_id])).rows[0];
      if (latest.id !== h.id) throw conflict('Hanya perubahan harga terakhir yang dapat dibatalkan', 'NOT_LATEST');
      const cur = (await c.query('SELECT price FROM products WHERE id = $1 FOR UPDATE', [h.product_id])).rows[0];
      const { rows } = await c.query(`UPDATE products SET price = $2, updated_at = now() WHERE id = $1 RETURNING ${FIELDS}`, [h.product_id, h.old_price]);
      await c.query('UPDATE price_history SET reverted = TRUE WHERE id = $1', [h.id]);
      await c.query(`INSERT INTO price_history (product_id, old_price, new_price, changed_by, source) VALUES ($1,$2,$3,$4,'revert')`,
        [h.product_id, cur.price, h.old_price, req.user.id]);
      return rows[0];
    });
    res.json({ success: true, data: product });
  } catch (err) { next(err); }
});

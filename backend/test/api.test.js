// Tes integrasi: butuh PostgreSQL. Jalankan dengan:
//   DATABASE_URL=postgres://... JWT_SECRET=x SERVICE_API_KEY=svc npm test
// Tes ini MENGHAPUS isi tabel pada database yang dipakai, jadi gunakan database uji.
import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import bcrypt from 'bcryptjs';
import { randomUUID } from 'node:crypto';

const { pool } = await import('../src/db.js');
const { createApp } = await import('../src/app.js');

let server, base, ownerToken, kasirToken, secondOwnerToken;
let askAiChatMock;
let getAiSummariesMock;

const call = async (method, path, { token, body, headers = {} } = {}) => {
  const res = await fetch(base + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...headers },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  return { status: res.status, json: text ? JSON.parse(text) : null };
};

const createTestProduct = async (label, stock1 = 10, stock2 = 10) => {
  const suffix = randomUUID().replaceAll('-', '').slice(0, 12);
  const response = await call('POST', '/products', {
    token: ownerToken,
    body: {
      sku: `${label}-${suffix}`,
      name: `${label} ${suffix}`,
      price: 5000,
      stock_alfiamart1: stock1,
      stock_alfiamart2: stock2,
    },
  });
  assert.equal(response.status, 201);
  return response.json.data;
};

const transactionPayload = (items, extra = {}) => ({
  client_id: randomUUID(),
  payment_method: 'tunai',
  occurred_at: new Date(Date.now() - 60_000).toISOString(),
  items,
  ...extra,
});

const branchStocks = async (productId) => {
  const { rows: [product] } = await pool.query(
    'SELECT stock_alfiamart1, stock_alfiamart2, stock FROM products WHERE id = $1',
    [productId]
  );
  return [product.stock_alfiamart1, product.stock_alfiamart2, product.stock];
};

before(async () => {
  await pool.query(fs.readFileSync(new URL('../../db/schema.sql', import.meta.url), 'utf8'));
  await pool.query('TRUNCATE chat_messages, chat_sessions, transaction_items, transactions, price_history, products, users RESTART IDENTITY CASCADE');
  const hash = await bcrypt.hash('rahasia123', 4);
  await pool.query(`INSERT INTO users (name,email,password_hash,role,branch) VALUES ('Owner','owner@t.id',$1,'owner',NULL),('Kasir','kasir@t.id',$1,'kasir','alfiamart1'),('Owner 2','owner2@t.id',$1,'owner',NULL)`, [hash]);
  askAiChatMock = async (body) => ({
      status: 'ok',
      data: {
        intent: 'cek_penjualan',
        confidence: 0.9,
        reply: `Jawaban aman untuk: ${body.message}`,
        action: null,
        sources: [{ type: 'guide', id: 'chat-test', title: 'Tes chat' }],
        fallback: false,
      },
      fallback: false,
      error: null,
    });
  getAiSummariesMock = async (query) => ({
    status: 'ok',
    data: {
      type: query.type,
      period: { name: query.period },
      facts: query.type === 'sales'
        ? { transactions: 87, total_items: 142, revenue: 3100000 }
        : { changes_count: 2, items: [] },
      text: 'Ringkasan tersedia.',
      fallback: false,
      generated_at: '2026-11-26T12:00:00+07:00',
    },
    fallback: false,
    error: null,
  });
  server = createApp({
    askAiChat: (body) => askAiChatMock(body),
    getAiSummaries: (query) => getAiSummariesMock(query),
  }).listen(0);
  base = `http://localhost:${server.address().port}/api/v1`;
  ownerToken = (await call('POST', '/auth/login', { body: { username: 'owner@t.id', password: 'rahasia123' } })).json.data.token;
  kasirToken = (await call('POST', '/auth/login', { body: { username: 'kasir@t.id', password: 'rahasia123' } })).json.data.token;
  secondOwnerToken = (await call('POST', '/auth/login', { body: { username: 'owner2@t.id', password: 'rahasia123' } })).json.data.token;
});
after(async () => { server.close(); await pool.end(); });

test('auth returns assigned branch for cashiers and null for owners', async () => {
  const ownerLogin = await call('POST', '/auth/login', {
    body: { username: 'owner@t.id', password: 'rahasia123' },
  });
  assert.equal(ownerLogin.json.data.user.branch, null);
  const ownerMe = await call('GET', '/auth/me', { token: ownerToken });
  assert.equal(ownerMe.json.data.branch, null);

  const cashierLogin = await call('POST', '/auth/login', {
    body: { username: 'kasir@t.id', password: 'rahasia123' },
  });
  assert.equal(cashierLogin.json.data.user.branch, 'alfiamart1');
  const cashierMe = await call('GET', '/auth/me', { token: cashierLogin.json.data.token });
  assert.equal(cashierMe.json.data.branch, 'alfiamart1');
});

test('schema rerun backfills legacy account and transaction branches', async () => {
  const branchColumn = await pool.query(
    `SELECT 1 FROM information_schema.columns
     WHERE table_schema = current_schema() AND table_name = 'users' AND column_name = 'branch'`
  );
  if (branchColumn.rows.length === 0) {
    assert.fail('schema should add users.branch before legacy branch backfill can be tested');
  }

  const hash = await bcrypt.hash('rahasia123', 4);
  const { rows: [legacyCashier] } = await pool.query(
    `INSERT INTO users (name, username, email, password_hash, role, branch)
     VALUES ('Kasir Cabang 2 Lama', 'alfiamartdua', NULL, $1, 'kasir', 'alfiamart2')
     RETURNING id`,
    [hash]
  );
  const { rows: [legacyTransaction] } = await pool.query(
    `INSERT INTO transactions (client_id, cashier_id, branch, payment_method, total, occurred_at)
     VALUES ($1, $2, 'alfiamart2', 'tunai', 0, now()) RETURNING id`,
    [randomUUID(), legacyCashier.id]
  );

  await pool.query('ALTER TABLE users ALTER COLUMN branch DROP NOT NULL');
  await pool.query('ALTER TABLE users DROP CONSTRAINT IF EXISTS users_branch_role_check');
  await pool.query('ALTER TABLE transactions ALTER COLUMN branch DROP NOT NULL');
  await pool.query('ALTER TABLE transactions DROP CONSTRAINT IF EXISTS transactions_branch_check');
  await pool.query("UPDATE users SET branch = NULL WHERE email = 'kasir@t.id'");
  await pool.query('UPDATE users SET branch = NULL WHERE id = $1', [legacyCashier.id]);
  await pool.query('UPDATE transactions SET branch = NULL WHERE id = $1', [legacyTransaction.id]);

  const schema = fs.readFileSync(new URL('../../db/schema.sql', import.meta.url), 'utf8');
  await pool.query(schema);

  const branch1 = await pool.query("SELECT branch FROM users WHERE email = 'kasir@t.id'");
  const branch2 = await pool.query('SELECT branch FROM users WHERE id = $1', [legacyCashier.id]);
  const transactionBranch = await pool.query(
    'SELECT branch FROM transactions WHERE id = $1',
    [legacyTransaction.id]
  );
  assert.equal(branch1.rows[0].branch, 'alfiamart1');
  assert.equal(branch2.rows[0].branch, 'alfiamart2');
  assert.equal(transactionBranch.rows[0].branch, 'alfiamart2');

  await pool.query(schema);
  const branchAfterRerun = await pool.query(
    'SELECT branch FROM transactions WHERE id = $1',
    [legacyTransaction.id]
  );
  assert.equal(branchAfterRerun.rows[0].branch, 'alfiamart2');
  const branch2Login = await call('POST', '/auth/login', {
    body: { username: 'alfiamartdua', password: 'rahasia123' },
  });
  assert.equal(branch2Login.json.data.user.branch, 'alfiamart2');

  await pool.query('DELETE FROM transactions WHERE id = $1', [legacyTransaction.id]);
  await pool.query('DELETE FROM users WHERE id = $1', [legacyCashier.id]);
});

test('login gagal dengan kata sandi salah', async () => {
  const r = await call('POST', '/auth/login', { body: { username: 'owner@t.id', password: 'salah' } });
  assert.equal(r.status, 401);
  assert.equal(r.json.error.code, 'UNAUTHORIZED');
});

test('validasi: harga negatif / teks ditolak dengan pesan jelas', async () => {
  for (const price of [-1, 'abc', 1500.5]) {
    const r = await call('POST', '/products', { token: ownerToken, body: { sku: 'X', name: 'X', price } });
    assert.equal(r.status, 400);
    assert.equal(r.json.error.code, 'VALIDATION_ERROR');
  }
  const empty = await call('POST', '/products', { token: ownerToken, body: { sku: 'X', name: '', price: 1000 } });
  assert.equal(empty.status, 400);
});

test('kasir tidak dapat membuat/ubah produk (peran)', async () => {
  const r = await call('POST', '/products', { token: kasirToken, body: { sku: 'K1', name: 'K', price: 1000 } });
  assert.equal(r.status, 403);
  const anon = await call('GET', '/products');
  assert.equal(anon.status, 401);
});

let beras;
test('owner membuat produk, SKU ganda ditolak, riwayat harga tercatat', async () => {
  const r = await call('POST', '/products', { token: ownerToken, body: { sku: 'BRS', name: 'Beras 5 kg', category: 'Sembako', price: 68000, cost_price: 52000 } });
  assert.equal(r.status, 201);
  beras = r.json.data;
  assert.equal(beras.cost_price, 52000);
  const ownerProduct = await call('GET', `/products/${beras.id}`, { token: ownerToken });
  assert.equal(ownerProduct.json.data.cost_price, 52000);
  const cashierProduct = await call('GET', `/products/${beras.id}`, { token: kasirToken });
  assert.equal('cost_price' in cashierProduct.json.data, false);
  assert.equal('cost_pack_price' in cashierProduct.json.data, false);
  assert.equal(beras.image_url, null);
  assert.equal(beras.description, null);
  const dup = await call('POST', '/products', { token: ownerToken, body: { sku: 'BRS', name: 'Lain', price: 1000 } });
  assert.equal(dup.status, 409);
  assert.equal(dup.json.error.code, 'SKU_EXISTS');
  const h = await call('GET', `/products/${beras.id}/price-history`, { token: ownerToken });
  assert.equal(h.json.data.length, 1);
  assert.equal(h.json.data[0].old_price, null);
});

test('penjualan satuan pack mengurangi stok pcs sesuai isi pack dan dapat dibatalkan', async () => {
  const product = await createTestProduct('PACK', 24, 0);
  const configured = await call('PATCH', `/products/${product.id}`, {
    token: ownerToken,
    body: { pack_unit: 'pack', pack_size: 12, pack_price: 25000, price: 2500, cost_pack_price: 12001 },
  });
  assert.equal(configured.status, 200);
  assert.equal(configured.json.data.cost_pack_price, 12001);

  const pieceSale = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 1, sell_unit: 'unit' }]),
  });
  assert.equal(pieceSale.status, 201);
  assert.equal((await branchStocks(product.id))[0], 23);

  const packSale = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 1, sell_unit: 'pack' }]),
  });
  assert.equal(packSale.status, 201);
  assert.equal(packSale.json.data.items[0].unit_name, 'pack');
  assert.equal(packSale.json.data.items[0].stock_qty, 12);
  assert.equal(packSale.json.data.items[0].unit_price, 25000);
  assert.equal('unit_cost' in packSale.json.data.items[0], false);
  const ownerPackSale = await call('GET', `/transactions/${packSale.json.data.id}`, { token: ownerToken });
  assert.equal(Number(ownerPackSale.json.data.items[0].unit_cost).toFixed(10), '1000.0833333333');
  assert.equal((await branchStocks(product.id))[0], 11);

  const edited = await call('PUT', `/transactions/${packSale.json.data.id}`, {
    token: ownerToken,
    body: {
      payment_method: 'tunai',
      occurred_at: new Date().toISOString(),
      items: [{ product_id: product.id, qty: 2, sell_unit: 'unit', unit_price: 2500 }],
    },
  });
  assert.equal(edited.status, 200);
  assert.equal(edited.json.data.items[0].stock_qty, 2);
  assert.equal(Number(edited.json.data.items[0].unit_cost).toFixed(10), '1000.0833333333');
  assert.equal((await branchStocks(product.id))[0], 21);

  await call('DELETE', `/transactions/${packSale.json.data.id}`, { token: ownerToken });
  assert.equal((await branchStocks(product.id))[0], 23);
  await call('DELETE', `/transactions/${pieceSale.json.data.id}`, { token: ownerToken });
  assert.equal((await branchStocks(product.id))[0], 24);
});

test('opsi kategori dan satuan produk tersedia untuk owner saja', async () => {
  const options = await call('GET', '/products/options', { token: ownerToken });
  assert.equal(options.status, 200);
  assert.ok(options.json.data.categories.includes('Sembako'));
  assert.ok(options.json.data.units.includes('pcs'));
  assert.equal((await call('GET', '/products/options', { token: kasirToken })).status, 403);
});

test('ubah harga langsung terbaca di katalog publik dan kasir (satu sumber data)', async () => {
  const up = await call('PATCH', `/products/${beras.id}`, { token: ownerToken, body: { price: 70000 } });
  assert.equal(up.json.data.price, 70000);
  const cat = await call('GET', '/catalog?q=beras');
  assert.equal(cat.status, 200);
  assert.equal(cat.json.data[0].price, 70000);
  const kasir = await call('GET', '/products?q=beras', { token: kasirToken });
  assert.equal(kasir.json.data[0].price, 70000);
});

test('pembatalan hanya untuk perubahan terakhir', async () => {
  const hist = (await call('GET', `/products/${beras.id}/price-history`, { token: ownerToken })).json.data;
  const latest = hist[0]; // 68000 -> 70000
  const oldest = hist[hist.length - 1];
  const bad = await call('POST', `/price-history/${oldest.id}/revert`, { token: ownerToken });
  assert.equal(bad.status, 409); // pembuatan produk (old_price null)
  await call('PATCH', `/products/${beras.id}`, { token: ownerToken, body: { price: 71000 } });
  const notLatest = await call('POST', `/price-history/${latest.id}/revert`, { token: ownerToken });
  assert.equal(notLatest.json.error.code, 'NOT_LATEST');
  const newest = (await call('GET', `/products/${beras.id}/price-history`, { token: ownerToken })).json.data[0];
  const ok = await call('POST', `/price-history/${newest.id}/revert`, { token: ownerToken });
  assert.equal(ok.status, 200);
  assert.equal(ok.json.data.price, 70000);
  const again = await call('POST', `/price-history/${newest.id}/revert`, { token: ownerToken });
  assert.equal(again.json.error.code, 'ALREADY_REVERTED');
});

test('impor massal: baris valid masuk, baris salah dilaporkan', async () => {
  const r = await call('POST', '/products/import', { token: ownerToken, body: { rows: [
    { sku: 'MNY', name: 'Minyak 1 L', category: 'Sembako', price: 18000 },
    { sku: 'BRS', name: 'Beras 5 kg', category: 'Sembako', price: 69000 },
    { sku: 'GLA', name: 'Gula 1 kg', price: '' },
    { sku: 'MNY', name: 'Minyak dobel', price: 19000 },
    { name: 'Tanpa SKU', price: 1000 },
  ] } });
  assert.equal(r.status, 200);
  const d = r.json.data;
  assert.deepEqual([d.created, d.updated, d.failed], [1, 1, 3]);
  assert.equal(d.errors.length, 3);
});

test('impor CSV menimpa semua kolom produk yang disediakan dan menghitung ulang total stok', async () => {
  const product = await createTestProduct('impor-timpa', 2, 3);
  const imported = {
    sku: product.sku,
    name: 'Nama hasil impor',
    category: 'Kategori hasil impor',
    unit: 'dus',
    price: 9000,
    stock_alfiamart1: 8,
    stock_alfiamart2: 4,
    is_active: false,
    image_url: 'https://example.test/produk.png',
    description: 'Deskripsi hasil impor',
  };
  const response = await call('POST', '/products/import', {
    token: ownerToken,
    body: { rows: [imported] },
  });

  assert.equal(response.status, 200);
  assert.equal(response.json.data.updated, 1);
  const loaded = await call('GET', `/products/${product.id}`, { token: ownerToken });
  assert.deepEqual({
    name: loaded.json.data.name,
    category: loaded.json.data.category,
    unit: loaded.json.data.unit,
    price: loaded.json.data.price,
    stock_alfiamart1: loaded.json.data.stock_alfiamart1,
    stock_alfiamart2: loaded.json.data.stock_alfiamart2,
    stock: loaded.json.data.stock,
    is_active: loaded.json.data.is_active,
    image_url: loaded.json.data.image_url,
    description: loaded.json.data.description,
  }, {
    name: 'Nama hasil impor',
    category: 'Kategori hasil impor',
    unit: 'dus',
    price: 9000,
    stock_alfiamart1: 8,
    stock_alfiamart2: 4,
    stock: 12,
    is_active: false,
    image_url: 'https://example.test/produk.png',
    description: 'Deskripsi hasil impor',
  });

  const unchanged = await call('POST', '/products/import', {
    token: ownerToken,
    body: { rows: [imported] },
  });
  assert.equal(unchanged.json.data.unchanged, 1);
  await pool.query('UPDATE products SET auto_disabled_by_stock = TRUE WHERE id = $1', [product.id]);

  const partial = await call('POST', '/products/import', {
    token: ownerToken,
    body: { rows: [{ sku: product.sku, name: 'Nama diperbarui saja', price: 9500 }] },
  });
  assert.equal(partial.json.data.updated, 1);
  const preserved = (await call('GET', `/products/${product.id}`, { token: ownerToken })).json.data;
  assert.deepEqual({
    name: preserved.name,
    category: preserved.category,
    unit: preserved.unit,
    price: preserved.price,
    stock_alfiamart1: preserved.stock_alfiamart1,
    stock_alfiamart2: preserved.stock_alfiamart2,
    is_active: preserved.is_active,
    image_url: preserved.image_url,
    description: preserved.description,
  }, {
    name: 'Nama diperbarui saja',
    category: 'Kategori hasil impor',
    unit: 'dus',
    price: 9500,
    stock_alfiamart1: 8,
    stock_alfiamart2: 4,
    is_active: false,
    image_url: 'https://example.test/produk.png',
    description: 'Deskripsi hasil impor',
  });
  const marker = await pool.query('SELECT auto_disabled_by_stock FROM products WHERE id = $1', [product.id]);
  assert.equal(marker.rows[0].auto_disabled_by_stock, true);
});

let minyak, txClientId;
test('transaksi: total dihitung server, harga snapshot tersimpan', async () => {
  minyak = (await call('GET', '/products?q=minyak', { token: kasirToken })).json.data[0];
  // Produk hasil impor mulai dari stok 0; isi stok cabang 1 (kasir@t.id tanpa username = cabang 1)
  await call('PATCH', `/products/${minyak.id}`, { token: ownerToken, body: { stock_alfiamart1: 10 } });
  const bras = (await call('GET', '/products?q=beras', { token: kasirToken })).json.data[0];
  txClientId = randomUUID();
  const r = await call('POST', '/transactions', { token: kasirToken, body: {
    client_id: txClientId, payment_method: 'qris', occurred_at: new Date(Date.now() - 60000).toISOString(),
    items: [{ product_id: minyak.id, qty: 2 }, { product_id: bras.id, qty: 1, unit_price: 70000 }],
  } });
  assert.equal(r.status, 201);
  assert.equal(r.json.data.branch, 'alfiamart1');
  assert.equal(r.json.data.total, 2 * 18000 + 70000);
  assert.equal(r.json.data.items.length, 2);
});

test('idempotensi: kirim ulang transaksi yang sama tidak menggandakan data', async () => {
  const body = { client_id: txClientId, payment_method: 'qris', occurred_at: new Date(Date.now() - 60000).toISOString(), items: [{ product_id: minyak.id, qty: 2 }] };
  const r = await call('POST', '/transactions', { token: kasirToken, body });
  assert.equal(r.status, 200);
  assert.equal(r.json.meta.duplicate, true);
  const n = (await pool.query('SELECT count(*)::int AS n FROM transactions')).rows[0].n;
  assert.equal(n, 1);
});

test('sinkronisasi batch: synced, duplicate, failed dilaporkan per transaksi', async () => {
  const newId = randomUUID();
  const r = await call('POST', '/transactions/batch', { token: kasirToken, body: { transactions: [
    { client_id: newId, payment_method: 'tunai', occurred_at: new Date(Date.now() - 1000).toISOString(), items: [{ product_id: minyak.id, qty: 1 }] },
    { client_id: txClientId, payment_method: 'qris', occurred_at: new Date(Date.now() - 60000).toISOString(), items: [{ product_id: minyak.id, qty: 2 }] },
    { client_id: randomUUID(), payment_method: 'tunai', occurred_at: new Date(Date.now() - 1000).toISOString(), items: [{ product_id: randomUUID(), qty: 1 }] },
    { client_id: randomUUID(), payment_method: 'kartu', occurred_at: new Date().toISOString(), items: [] },
  ] } });
  assert.equal(r.status, 200);
  assert.deepEqual(r.json.data.results.map((x) => x.status), ['synced', 'duplicate', 'failed', 'failed']);
  assert.deepEqual(r.json.data.summary, { synced: 1, duplicate: 1, failed: 2 });
});

test('total melebihi batas ditolak, bukan error server', async () => {
  // Stok dibuat cukup agar yang diuji benar-benar batas total, bukan stok kurang
  await call('PATCH', `/products/${minyak.id}`, { token: ownerToken, body: { price: 100000000, stock_alfiamart1: 1000 } });
  const r = await call('POST', '/transactions', { token: kasirToken, body: {
    client_id: randomUUID(), payment_method: 'tunai', occurred_at: new Date(Date.now() - 1000).toISOString(),
    items: [{ product_id: minyak.id, qty: 1000 }] } });
  assert.equal(r.status, 400);
  assert.equal(r.json.error.code, 'VALIDATION_ERROR');
});

test('ekspor untuk DS/AE: butuh kunci layanan atau owner', async () => {
  assert.equal((await call('GET', '/export/products')).status, 401);
  assert.equal((await call('GET', '/export/products', { token: kasirToken })).status, 403);
  const products = await call('GET', '/export/products', { headers: { 'X-Service-Key': process.env.SERVICE_API_KEY } });
  assert.equal(products.status, 200);
  const exportedProduct = products.json.data.find((p) => p.stock_alfiamart1 !== undefined);
  assert.ok(exportedProduct);
  assert.equal(exportedProduct.stock, exportedProduct.stock_alfiamart1 + exportedProduct.stock_alfiamart2);
  const withKey = await call('GET', '/export/transactions', { headers: { 'X-Service-Key': process.env.SERVICE_API_KEY } });
  assert.equal(withKey.status, 200);
  assert.ok(withKey.json.data.length >= 3);
  assert.ok('category' in withKey.json.data[0] && 'subtotal' in withKey.json.data[0]);
  assert.ok(withKey.json.data.every((row) => row.branch === 'alfiamart1' || row.branch === 'alfiamart2'));
  assert.ok(withKey.json.data.every((row) => row.cashier_id && row.cashier_name));

  const paginated = await call('GET', '/export/transactions?page=1&limit=5000', { headers: { 'X-Service-Key': process.env.SERVICE_API_KEY } });
  assert.equal(paginated.status, 200);
  assert.equal(paginated.json.meta.limit, 5000);
  assert.equal((await call('GET', '/export/transactions?limit=5001', { headers: { 'X-Service-Key': process.env.SERVICE_API_KEY } })).status, 400);

  const history = await call('GET', '/export/price-history?page=1&limit=5000', { headers: { 'X-Service-Key': process.env.SERVICE_API_KEY } });
  assert.equal(history.status, 200);
  assert.ok(history.json.meta.limit === 5000);
  assert.ok(history.json.data.every((row) => 'old_price' in row && 'new_price' in row && 'reverted' in row));
});

test('kasir hanya melihat transaksinya sendiri; endpoint tak dikenal -> 404', async () => {
  const mine = await call('GET', '/transactions', { token: kasirToken });
  assert.equal(mine.status, 200);
  const unknown = await call('GET', '/tidak-ada');
  assert.equal(unknown.status, 404);
});

test('waktu transaksi: toleransi jam perangkat 5 menit, masa depan ditolak', async () => {
  const mk = (ms) => ({ client_id: randomUUID(), payment_method: 'tunai', occurred_at: new Date(Date.now() + ms).toISOString(), items: [{ product_id: minyak.id, qty: 1, unit_price: 1000 }] });
  const slightly = await call('POST', '/transactions', { token: kasirToken, body: mk(60 * 1000) });
  assert.equal(slightly.status, 201);
  const future = await call('POST', '/transactions', { token: kasirToken, body: mk(60 * 60 * 1000) });
  assert.equal(future.status, 400);
});

test('stok cabang: berkurang sesuai cabang kasir, stok kurang ditolak, habis = nonaktif', async () => {
  const hash = await bcrypt.hash('rahasia123', 4);
  await pool.query(`INSERT INTO users (name,username,password_hash,role,branch) VALUES ('Kasir 2','alfiamartdua',$1,'kasir','alfiamart2')`, [hash]);
  const login = await call('POST', '/auth/login', { body: { username: 'AlfiamartDua', password: 'rahasia123' } });
  assert.equal(login.status, 200);
  const cabang2Token = login.json.data.token;

  const created = await call('POST', '/products', { token: ownerToken, body: { sku: 'TEH', name: 'Teh botol', price: 5000, stock_alfiamart1: 3, stock_alfiamart2: 2 } });
  assert.equal(created.json.data.stock, 5); // total selalu = cabang 1 + cabang 2
  const id = created.json.data.id;
  const sell = (token, qty) => call('POST', '/transactions', { token, body: {
    client_id: randomUUID(), payment_method: 'tunai', occurred_at: new Date(Date.now() - 1000).toISOString(),
    items: [{ product_id: id, qty }] } });
  const stokNow = async () => {
    const p = (await call('GET', `/products/${id}`, { token: ownerToken })).json.data;
    return [p.stock_alfiamart1, p.stock_alfiamart2, p.stock, p.is_active];
  };

  assert.equal((await sell(cabang2Token, 2)).status, 201);
  assert.deepEqual(await stokNow(), [3, 0, 3, true]); // hanya stok cabang 2 yang berkurang
  assert.equal((await sell(cabang2Token, 1)).json.error.code, 'INSUFFICIENT_STOCK');
  assert.equal((await sell(kasirToken, 3)).status, 201);
  assert.deepEqual(await stokNow(), [0, 0, 0, false]);
});

test('cashier create and history are restricted to assigned branch', async () => {
  const hash = await bcrypt.hash('rahasia123', 4);
  const suffix = randomUUID();
  await pool.query(
    `INSERT INTO users (name, username, email, password_hash, role, branch)
     VALUES ('Kasir Cabang 1 Lain', $1, $2, $3, 'kasir', 'alfiamart1')`,
    [`kasir-satu-${suffix}`, `kasir-satu-${suffix}@t.id`, hash]
  );
  const peerLogin = await call('POST', '/auth/login', {
    body: { username: `kasir-satu-${suffix}`, password: 'rahasia123' },
  });
  assert.equal(peerLogin.status, 200);
  const peerToken = peerLogin.json.data.token;
  const branch2Login = await call('POST', '/auth/login', {
    body: { username: 'alfiamartdua', password: 'rahasia123' },
  });
  assert.equal(branch2Login.status, 200);
  const branch2Token = branch2Login.json.data.token;
  const product = await createTestProduct('akses-kasir', 10, 10);

  const cashierSale = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }], { branch: 'alfiamart2' }),
  });
  assert.equal(cashierSale.status, 201);
  assert.equal(cashierSale.json.data.branch, 'alfiamart1');

  const peerSale = await call('POST', '/transactions', {
    token: peerToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }]),
  });
  assert.equal(peerSale.status, 201);
  assert.equal(peerSale.json.data.branch, 'alfiamart1');

  const branch2Sale = await call('POST', '/transactions', {
    token: branch2Token,
    body: transactionPayload([{ product_id: product.id, qty: 1 }]),
  });
  assert.equal(branch2Sale.status, 201);
  assert.equal(branch2Sale.json.data.branch, 'alfiamart2');

  const history = await call('GET', '/transactions?branch=alfiamart2', { token: kasirToken });
  assert.equal(history.status, 200);
  assert.ok(history.json.data.some((transaction) => transaction.id === cashierSale.json.data.id));
  assert.ok(history.json.data.some((transaction) => transaction.id === peerSale.json.data.id));
  assert.ok(history.json.data.every((transaction) => transaction.branch === 'alfiamart1'));
  assert.equal((await call('GET', `/transactions/${peerSale.json.data.id}`, { token: kasirToken })).status, 200);
  assert.equal((await call('GET', `/transactions/${branch2Sale.json.data.id}`, { token: kasirToken })).status, 404);
  assert.equal((await call('GET', `/transactions/${cashierSale.json.data.id}`, { token: branch2Token })).status, 404);

  const replay = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }], {
      client_id: branch2Sale.json.data.client_id,
    }),
  });
  assert.equal(replay.status, 404);
  assert.equal((await call('PUT', `/transactions/${cashierSale.json.data.id}`, {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }]),
  })).status, 403);
  assert.equal((await call('DELETE', `/transactions/${cashierSale.json.data.id}`, {
    token: kasirToken,
  })).status, 403);
  assert.deepEqual(await branchStocks(product.id), [8, 9, 17]);
});

test('owner can filter history and read either branch', async () => {
  const product = await createTestProduct('riwayat-owner');
  const branch1Sale = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }]),
  });
  const branch2Login = await call('POST', '/auth/login', {
    body: { username: 'alfiamartdua', password: 'rahasia123' },
  });
  const branch2Sale = await call('POST', '/transactions', {
    token: branch2Login.json.data.token,
    body: transactionPayload([{ product_id: product.id, qty: 1 }]),
  });
  assert.equal(branch1Sale.status, 201);
  assert.equal(branch2Sale.status, 201);

  const filtered = await call('GET', '/transactions?branch=alfiamart2', { token: ownerToken });
  assert.equal(filtered.status, 200);
  assert.ok(filtered.json.data.some((transaction) => transaction.id === branch2Sale.json.data.id));
  assert.ok(filtered.json.data.every((transaction) => transaction.branch === 'alfiamart2'));
  for (const sale of [branch1Sale, branch2Sale]) {
    const detail = await call('GET', `/transactions/${sale.json.data.id}`, { token: ownerToken });
    assert.equal(detail.status, 200);
    assert.equal(detail.json.data.branch, sale.json.data.branch);
  }
});

test('owner edit adjusts stock and recalculates total', async () => {
  const rice = await createTestProduct('edit-beras', 10, 10);
  const oil = await createTestProduct('edit-minyak', 10, 10);
  const sugar = await createTestProduct('edit-gula', 10, 10);
  const created = await call('POST', '/transactions', {
    token: ownerToken,
    body: transactionPayload([
      { product_id: rice.id, qty: 2, unit_price: 3000 },
      { product_id: oil.id, qty: 1, unit_price: 2000 },
    ], { branch: 'alfiamart1' }),
  });
  assert.equal(created.status, 201);

  const occurredAt = new Date(Date.now() - 120_000).toISOString();
  const edited = await call('PUT', `/transactions/${created.json.data.id}`, {
    token: ownerToken,
    body: {
      payment_method: 'qris',
      occurred_at: occurredAt,
      items: [
        { product_id: rice.id, qty: 3, unit_price: 4000 },
        { product_id: sugar.id, qty: 2, unit_price: 1000 },
      ],
      branch: 'alfiamart2',
    },
  });
  assert.equal(edited.status, 200);
  assert.equal(edited.json.data.branch, 'alfiamart1');
  assert.equal(edited.json.data.payment_method, 'qris');
  assert.equal(edited.json.data.total, 14_000);
  assert.equal(new Date(edited.json.data.occurred_at).toISOString(), occurredAt);
  assert.deepEqual(
    edited.json.data.items.map((item) => [item.product_id, item.qty, item.unit_price, item.subtotal]),
    [[rice.id, 3, 4000, 12000], [sugar.id, 2, 1000, 2000]]
  );
  assert.deepEqual(await branchStocks(rice.id), [7, 10, 17]);
  assert.deepEqual(await branchStocks(oil.id), [10, 10, 20]);
  assert.deepEqual(await branchStocks(sugar.id), [8, 10, 18]);
});

test('insufficient stock rolls back edit', async () => {
  const rice = await createTestProduct('rollback-beras', 2, 10);
  const oil = await createTestProduct('rollback-minyak', 1, 10);
  const created = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([
      { product_id: rice.id, qty: 1, unit_price: 3000 },
      { product_id: oil.id, qty: 1, unit_price: 2000 },
    ]),
  });
  assert.equal(created.status, 201);
  const original = created.json.data;
  const attempted = await call('PUT', `/transactions/${original.id}`, {
    token: ownerToken,
    body: {
      payment_method: 'transfer',
      occurred_at: new Date(Date.now() - 180_000).toISOString(),
      items: [
        { product_id: rice.id, qty: 2, unit_price: 4000 },
        { product_id: oil.id, qty: 2, unit_price: 1000 },
      ],
    },
  });
  assert.equal(attempted.status, 400);
  assert.deepEqual(await branchStocks(rice.id), [1, 10, 11]);
  assert.deepEqual(await branchStocks(oil.id), [0, 10, 10]);
  const unchanged = await call('GET', `/transactions/${original.id}`, { token: ownerToken });
  assert.deepEqual(unchanged.json.data, original);
});

test('cancellation restores stock once and blocks later edits', async () => {
  const product = await createTestProduct('cancel-stok', 5, 10);
  const created = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 2 }]),
  });
  assert.equal(created.status, 201);
  assert.deepEqual(await branchStocks(product.id), [3, 10, 13]);

  const cancelled = await call('DELETE', `/transactions/${created.json.data.id}`, { token: ownerToken });
  assert.equal(cancelled.status, 200);
  assert.ok(cancelled.json.data.cancelled_at);
  assert.ok(cancelled.json.data.cancelled_by);
  assert.deepEqual(await branchStocks(product.id), [5, 10, 15]);

  const repeated = await call('DELETE', `/transactions/${created.json.data.id}`, { token: ownerToken });
  assert.equal(repeated.status, 200);
  assert.equal(repeated.json.data.cancelled_at, cancelled.json.data.cancelled_at);
  assert.deepEqual(await branchStocks(product.id), [5, 10, 15]);

  const edit = await call('PUT', `/transactions/${created.json.data.id}`, {
    token: ownerToken,
    body: {
      payment_method: 'tunai',
      occurred_at: new Date(Date.now() - 120_000).toISOString(),
      items: [{ product_id: product.id, qty: 1, unit_price: 5000 }],
    },
  });
  assert.equal(edit.status, 409);
  const detail = await call('GET', `/transactions/${created.json.data.id}`, { token: ownerToken });
  assert.equal(detail.json.data.cancelled_at, cancelled.json.data.cancelled_at);
  assert.deepEqual(await branchStocks(product.id), [5, 10, 15]);
});

test('cancellation reactivates a product disabled by its last sale', async () => {
  const product = await createTestProduct('cancel-stok-terakhir', 1, 0);
  const created = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }]),
  });
  assert.equal(created.status, 201);
  const soldOut = await call('GET', `/products/${product.id}`, { token: ownerToken });
  assert.equal(soldOut.json.data.is_active, false);

  const cancelled = await call('DELETE', `/transactions/${created.json.data.id}`, { token: ownerToken });
  assert.equal(cancelled.status, 200);
  const restored = await call('GET', `/products/${product.id}`, { token: ownerToken });
  assert.deepEqual(
    [restored.json.data.stock_alfiamart1, restored.json.data.stock_alfiamart2, restored.json.data.is_active],
    [1, 0, true]
  );
});

test('cancellation does not reactivate a product manually disabled by owner', async () => {
  const product = await createTestProduct('cancel-nonaktif-manual', 1, 0);
  const created = await call('POST', '/transactions', {
    token: kasirToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }]),
  });
  assert.equal(created.status, 201);
  const disabled = await call('PATCH', `/products/${product.id}`, {
    token: ownerToken,
    body: { is_active: false },
  });
  assert.equal(disabled.status, 200);

  const cancelled = await call('DELETE', `/transactions/${created.json.data.id}`, { token: ownerToken });
  assert.equal(cancelled.status, 200);
  const restored = await call('GET', `/products/${product.id}`, { token: ownerToken });
  assert.deepEqual(
    [restored.json.data.stock_alfiamart1, restored.json.data.stock_alfiamart2, restored.json.data.is_active],
    [1, 0, false]
  );
});

test('exports omit cancelled transactions by default and expose them for audit', async () => {
  const product = await createTestProduct('export-batal');
  const created = await call('POST', '/transactions', {
    token: ownerToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }], { branch: 'alfiamart2' }),
  });
  assert.equal(created.status, 201);
  const cancelled = await call('DELETE', `/transactions/${created.json.data.id}`, { token: ownerToken });
  assert.equal(cancelled.status, 200);

  const headers = { 'X-Service-Key': process.env.SERVICE_API_KEY };
  const regular = await call('GET', '/export/transactions', { headers });
  assert.equal(regular.status, 200);
  assert.ok(regular.json.data.every((row) => row.transaction_id !== created.json.data.id));

  const audit = await call('GET', '/export/transactions?include_cancelled=true', { headers });
  assert.equal(audit.status, 200);
  const rows = audit.json.data.filter((row) => row.transaction_id === created.json.data.id);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].branch, 'alfiamart2');
  assert.ok(rows[0].cancelled_at);
  assert.ok(rows[0].cancelled_by);
});

test('owner transaction export is paginated, filtered, includes items, and is owner-only', async () => {
  const product = await createTestProduct('export-owner');
  const recent = await call('POST', '/transactions', {
    token: ownerToken,
    body: transactionPayload([{ product_id: product.id, qty: 2 }], {
      branch: 'alfiamart1',
      payment_method: 'qris',
      occurred_at: '2001-01-01T10:01:00.000Z',
    }),
  });
  const older = await call('POST', '/transactions', {
    token: ownerToken,
    body: transactionPayload([{ product_id: product.id, qty: 1 }], {
      branch: 'alfiamart2',
      payment_method: 'transfer',
      occurred_at: '2001-01-01T10:00:00.000Z',
    }),
  });
  assert.equal(recent.status, 201);
  assert.equal(older.status, 201);

  const unauthenticated = await call('GET', '/transactions/export');
  assert.equal(unauthenticated.status, 401);
  const cashier = await call('GET', '/transactions/export', { token: kasirToken });
  assert.equal(cashier.status, 403);

  const dateFilter = 'from=2001-01-01T00%3A00%3A00.000Z&to=2001-01-02T00%3A00%3A00.000Z';
  const pageOne = await call('GET', `/transactions/export?${dateFilter}&page=1&limit=1`, { token: ownerToken });
  const pageTwo = await call('GET', `/transactions/export?${dateFilter}&page=2&limit=1`, { token: ownerToken });
  assert.equal(pageOne.status, 200);
  assert.equal(pageOne.json.meta.total, 2);
  assert.equal(pageOne.json.data.length, 1);
  assert.equal(pageTwo.json.data.length, 1);
  assert.ok(pageOne.json.data[0].items[0].product_name);

  const filtered = await call(
    'GET',
    `/transactions/export?${dateFilter}&branch=alfiamart2&payment_method=transfer`,
    { token: ownerToken }
  );
  assert.equal(filtered.status, 200);
  assert.equal(filtered.json.meta.total, 1);
  assert.equal(filtered.json.data[0].id, older.json.data.id);
  assert.equal(filtered.json.data[0].branch, 'alfiamart2');
  assert.equal(filtered.json.data[0].items[0].qty, 1);
});

test('owner batch accepts per-transaction branches while cashier batch ignores spoofed branches', async () => {
  const product = await createTestProduct('batch-cabang', 5, 5);
  const ownerClientIds = [randomUUID(), randomUUID()];
  const ownerBatch = await call('POST', '/transactions/batch', {
    token: ownerToken,
    body: {
      transactions: ownerClientIds.map((client_id, index) => transactionPayload(
        [{ product_id: product.id, qty: 1 }],
        { client_id, branch: index === 0 ? 'alfiamart1' : 'alfiamart2' }
      )),
    },
  });
  assert.deepEqual(ownerBatch.json.data.summary, { synced: 2, duplicate: 0, failed: 0 });
  const ownerBranches = await pool.query(
    'SELECT client_id, branch FROM transactions WHERE client_id = ANY($1::uuid[])',
    [ownerClientIds]
  );
  const branchesById = new Map(ownerBranches.rows.map((row) => [row.client_id, row.branch]));
  assert.deepEqual(
    ownerClientIds.map((clientId) => branchesById.get(clientId)),
    ['alfiamart1', 'alfiamart2']
  );

  const cashierClientId = randomUUID();
  const cashierBatch = await call('POST', '/transactions/batch', {
    token: kasirToken,
    body: {
      transactions: [transactionPayload(
        [{ product_id: product.id, qty: 1 }],
        { client_id: cashierClientId, branch: 'alfiamart2' }
      )],
    },
  });
  assert.deepEqual(cashierBatch.json.data.summary, { synced: 1, duplicate: 0, failed: 0 });
  const cashierBranch = await pool.query('SELECT branch FROM transactions WHERE client_id = $1', [cashierClientId]);
  assert.equal(cashierBranch.rows[0].branch, 'alfiamart1');
  assert.deepEqual(await branchStocks(product.id), [3, 4, 7]);
});

let chatSessionId;

test('chat owner sukses, pesan dan jawaban tersimpan, history dapat dibaca', async () => {
  chatSessionId = randomUUID();
  const sent = await call('POST', '/chat', {
    token: ownerToken,
    body: { message: 'Omzet kemarin berapa?', session_id: chatSessionId, channel: 'web' },
  });

  assert.equal(sent.status, 200);
  assert.equal(sent.json.data.session_id, chatSessionId);
  assert.equal(sent.json.data.reply, 'Jawaban aman untuk: Omzet kemarin berapa?');
  assert.equal(sent.json.data.fallback, false);

  const history = await call('GET', `/chat/sessions/${chatSessionId}`, { token: ownerToken });
  assert.equal(history.status, 200);
  assert.equal(history.json.data.session_id, chatSessionId);
  assert.equal(history.json.data.messages.length, 2);
  assert.deepEqual(history.json.data.messages.map((message) => message.role), ['user', 'assistant']);
  assert.equal(history.json.data.messages[0].content, 'Omzet kemarin berapa?');
  assert.equal(history.json.data.messages[1].intent, 'cek_penjualan');
});

test('chat membatasi role dan validasi input', async () => {
  const noToken = await call('POST', '/chat', {
    body: { message: 'Halo', session_id: randomUUID(), channel: 'web' },
  });
  assert.equal(noToken.status, 401);

  const cashier = await call('POST', '/chat', {
    token: kasirToken,
    body: { message: 'Halo', session_id: randomUUID(), channel: 'web' },
  });
  assert.equal(cashier.status, 403);

  const invalidMessage = await call('POST', '/chat', {
    token: ownerToken,
    body: { message: '   ', session_id: randomUUID(), channel: 'web' },
  });
  assert.equal(invalidMessage.status, 400);
  assert.equal(invalidMessage.json.error.code, 'VALIDATION_ERROR');

  const invalidSession = await call('POST', '/chat', {
    token: ownerToken,
    body: { message: 'Halo', session_id: 'bukan-uuid', channel: 'web' },
  });
  assert.equal(invalidSession.status, 400);

  const invalidChannel = await call('POST', '/chat', {
    token: ownerToken,
    body: { message: 'Halo', session_id: randomUUID(), channel: 'sms' },
  });
  assert.equal(invalidChannel.status, 400);
});

test('owner tidak dapat membaca session milik owner lain', async () => {
  const forbidden = await call('GET', `/chat/sessions/${chatSessionId}`, { token: secondOwnerToken });
  assert.equal(forbidden.status, 404);
  assert.equal(forbidden.json.error.code, 'NOT_FOUND');
});

test('fallback AI tersimpan dan pesan owner tetap tersimpan', async () => {
  const fallbackSession = randomUUID();
  const previousMock = askAiChatMock;
  askAiChatMock = async () => ({
    status: 'lambat',
    data: {
      intent: 'di_luar_konteks',
      confidence: 0,
      reply: 'Jawaban membutuhkan waktu lebih lama dari biasanya.',
      action: null,
      sources: [],
      fallback: true,
    },
    fallback: true,
    error: { code: 'AI_TIMEOUT' },
  });

  try {
    const sent = await call('POST', '/chat', {
      token: ownerToken,
      body: { message: 'Pesan sebelum timeout', session_id: fallbackSession, channel: 'web' },
    });
    assert.equal(sent.status, 200);
    assert.equal(sent.json.data.fallback, true);

    const history = await call('GET', `/chat/sessions/${fallbackSession}`, { token: ownerToken });
    assert.equal(history.status, 200);
    assert.equal(history.json.data.messages.length, 2);
    assert.equal(history.json.data.messages[0].content, 'Pesan sebelum timeout');
    assert.equal(history.json.data.messages[1].fallback, true);
  } finally {
    askAiChatMock = previousMock;
  }
});

test('ringkasan owner sukses dan dikonfigurasi untuk cache', async () => {
  const sent = await call('GET', '/summaries?type=sales&period=kemarin', { token: ownerToken });
  assert.equal(sent.status, 200);
  assert.equal(sent.json.data.type, 'sales');
  assert.equal(sent.json.data.period.name, 'kemarin');
  assert.equal(sent.json.data.facts.revenue, 3100000);
  assert.equal(sent.json.meta.cached, false);

  const cached = await call('GET', '/summaries?type=sales&period=kemarin', { token: ownerToken });
  assert.equal(cached.status, 200);
  assert.equal(cached.json.meta.cached, true);
  assert.equal(cached.json.data.facts.revenue, 3100000);
});

test('ringkasan membatasi role dan memvalidasi query', async () => {
  const noToken = await call('GET', '/summaries?type=sales&period=kemarin');
  assert.equal(noToken.status, 401);

  const cashier = await call('GET', '/summaries?type=sales&period=kemarin', { token: kasirToken });
  assert.equal(cashier.status, 403);

  const invalidType = await call('GET', '/summaries?type=stok&period=kemarin', { token: ownerToken });
  assert.equal(invalidType.status, 400);
  assert.equal(invalidType.json.error.code, 'VALIDATION_ERROR');

  const invalidPeriod = await call('GET', '/summaries?type=sales&period=besok', { token: ownerToken });
  assert.equal(invalidPeriod.status, 400);

  const missingType = await call('GET', '/summaries?period=kemarin', { token: ownerToken });
  assert.equal(missingType.status, 400);
});

test('period default dan nilai lain diteruskan ke klien AI', async () => {
  let received;
  const previousMock = getAiSummariesMock;
  getAiSummariesMock = async (query) => {
    received = query;
    return {
      status: 'ok',
      data: {
        type: query.type,
        period: { name: query.period },
        facts: { changes_count: 2, items: [] },
        text: 'Ringkasan perubahan harga tersedia.',
        fallback: false,
        generated_at: null,
      },
      fallback: false,
      error: null,
    };
  };

  try {
    const defaultPeriod = await call('GET', '/summaries?type=price_changes', { token: ownerToken });
    assert.equal(defaultPeriod.status, 200);
    assert.deepEqual(received, { type: 'price_changes', period: 'kemarin' });

    const today = await call('GET', '/summaries?type=price_changes&period=hari_ini', { token: ownerToken });
    assert.equal(today.status, 200);
    assert.deepEqual(received, { type: 'price_changes', period: 'hari_ini' });
  } finally {
    getAiSummariesMock = previousMock;
  }
});

test('fallback dan no_data tidak dicache serta fakta null dipertahankan', async () => {
  let calls = 0;
  const previousMock = getAiSummariesMock;
  getAiSummariesMock = async () => {
    calls++;
    return {
      status: 'bersiap',
      data: {
        type: 'sales',
        period: null,
        facts: null,
        text: 'Layanan AI belum siap.',
        fallback: true,
        generated_at: null,
      },
      fallback: true,
      error: { code: 'AI_UNAVAILABLE' },
    };
  };

  try {
    const first = await call('GET', '/summaries?type=sales&period=7_hari_terakhir', { token: ownerToken });
    const second = await call('GET', '/summaries?type=sales&period=7_hari_terakhir', { token: ownerToken });
    assert.equal(first.status, 200);
    assert.equal(second.status, 200);
    assert.equal(first.json.data.facts, null);
    assert.equal(first.json.data.fallback, true);
    assert.equal(first.json.meta.cached, false);
    assert.equal(second.json.meta.cached, false);
    assert.equal(calls, 2);
  } finally {
    getAiSummariesMock = previousMock;
  }
});

// Memuat data demo (folder ini) ke database web app yang tertulis di backend/.env.
//
// Jalankan dari folder backend (memakai koneksi dan modul pg milik backend):
//   node --env-file=.env ../data-science/data/demo/muat_ke_database.mjs            # muat sampai jam sekarang
//   node --env-file=.env ../data-science/data/demo/muat_ke_database.mjs --cek      # periksa isi database, tidak ada yang diubah
//   node --env-file=.env ../data-science/data/demo/muat_ke_database.mjs --batal    # kembalikan database ke kondisi sebelum dimuat
// Opsi tambahan:
//   --tanpa-perubahan-harga   perubahan harga di riwayat_harga.csv tidak dimuat (misalnya mau dimasukkan manual lewat dasbor saat demo)
//   --paksa                   tetap muat walau database sudah berisi banyak transaksi lain sejak tanggal awal data demo
//
// Yang dilakukan:
// - Pertama kali: 10 produk seed diganti nama, satuan, kategori, dan stoknya sesuai produk.csv, 18 produk lain ditambahkan,
//   lalu transaksi sampai jam sekarang dimuat. Transaksi "masa depan" tidak pernah dimuat.
// - Dijalankan lagi (mode lanjut): menambah transaksi dan perubahan harga yang belum ada sampai jam sekarang, dan
//   menyamakan nama, kategori, dan satuan produk (juga nama produk di transaksi demo) dengan versi terbaru data demo.
//   Data demo versi 9 Des memakai ID transaksi yang sama dengan versi sekarang, jadi database yang dimuat dengan versi
//   lama ikut diperbarui. Jalankan ulang setiap hari supaya "hari ini" di chat dan kartu ringkasan tidak kosong.
// - Semua dalam satu transaksi database: kalau ada yang gagal, tidak ada yang tersimpan.
// - Sebelum pemuatan pertama, isi produk dan riwayat harga disimpan di cadangan_db/ (tidak di-commit) untuk --batal.
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import zlib from 'node:zlib';
import { pool } from '../../../backend/src/db.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CADANGAN = path.join(HERE, 'cadangan_db');
const argv = new Set(process.argv.slice(2));
const MODE_CEK = argv.has('--cek');
const MODE_BATAL = argv.has('--batal');
const TANPA_PERUBAHAN = argv.has('--tanpa-perubahan-harga');
const PAKSA = argv.has('--paksa');
const BATAS_TRANSAKSI_LAIN = 100;   // lebih dari ini: kemungkinan data demo pernah dimuat dengan cara lain
const batas = Date.now();

function bacaCsv(nama) {
  const isi = nama.endsWith('.gz')
    ? zlib.gunzipSync(fs.readFileSync(path.join(HERE, nama))).toString('utf8')
    : fs.readFileSync(path.join(HERE, nama), 'utf8');
  if (isi.includes('"')) throw new Error(`${nama} memuat tanda kutip; pembaca CSV sederhana ini tidak mendukungnya`);
  const [kepala, ...baris] = isi.split(/\r?\n/).filter(Boolean);
  const kolom = kepala.split(',');
  return baris.map((b) => Object.fromEntries(b.split(',').map((v, i) => [kolom[i], v])));
}

const waktu = (s) => new Date(s).getTime();
const produk = bacaCsv('produk.csv');
const riwayat = bacaCsv('riwayat_harga.csv');
const semuaItem = bacaCsv('transaksi.csv.gz');
const hargaAwal = Object.fromEntries(riwayat.filter((r) => r.source === 'import').map((r) => [r.sku, r]));
const perubahan = TANPA_PERUBAHAN ? [] : riwayat
  .filter((r) => r.source !== 'import' && waktu(r.changed_at) <= batas)
  .sort((a, b) => waktu(a.changed_at) - waktu(b.changed_at));
const item = semuaItem.filter((r) => waktu(r.occurred_at) <= batas);
const transaksi = new Map();
for (const r of item) {
  const t = transaksi.get(r.transaction_id)
    ?? { id: r.transaction_id, occurred_at: r.occurred_at, branch: r.branch, payment_method: r.payment_method,
      cancelled_at: r.cancelled_at || null, total: 0 };
  t.total += Number(r.subtotal);
  transaksi.set(r.transaction_id, t);
}
const semuaIdTransaksi = [...new Set(semuaItem.map((r) => r.transaction_id))];

const fmt = (ms) => new Date(ms).toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' });
console.log(`Data demo sampai ${fmt(batas)} WIB: ${transaksi.size} transaksi, ${item.length} item, ` +
  `${perubahan.length} perubahan harga${TANPA_PERUBAHAN ? ' (dilewati: --tanpa-perubahan-harga)' : ''}.`);

const c = await pool.connect();
try {
  if (MODE_BATAL) {
    await batalkan();
  } else {
    const kondisi = await periksa();
    if (MODE_CEK) console.log('Mode --cek: tidak ada yang diubah.');
    else await muat(kondisi);
  }
} catch (e) {
  if (c) await c.query('ROLLBACK').catch(() => {});
  console.error('GAGAL, tidak ada yang tersimpan:', e.message);
  process.exitCode = 1;
} finally {
  c?.release();
  await pool.end();
}

// Hanya SELECT: kondisi database dibandingkan dengan data demo versi sekarang.
async function periksa() {
  const sku = produk.map((p) => p.sku);
  const nama = produk.map((p) => p.name);
  const sudahAda = new Set((await c.query('SELECT id::text FROM transactions WHERE id = ANY($1::uuid[])',
    [semuaIdTransaksi])).rows.map((r) => r.id));
  const awalDemo = new Date(Math.min(...semuaItem.map((r) => waktu(r.occurred_at)))).toISOString();
  const lain = (await c.query(
    'SELECT count(*)::int AS n FROM transactions WHERE occurred_at >= $1::timestamptz AND NOT (id = ANY($2::uuid[]))',
    [awalDemo, semuaIdTransaksi])).rows[0].n;
  const produkLama = (await c.query(
    `SELECT count(*)::int AS n FROM products p JOIN unnest($1::text[], $2::text[], $3::text[], $4::text[]) AS v(sku, name, category, unit)
       ON v.sku = p.sku WHERE (p.name, p.category, p.unit) IS DISTINCT FROM (v.name, v.category, v.unit)`,
    [sku, nama, produk.map((p) => p.category), produk.map((p) => p.unit)])).rows[0].n;
  const produkAda = (await c.query('SELECT count(*)::int AS n FROM products WHERE sku = ANY($1::text[])', [sku])).rows[0].n;
  const itemLama = (await c.query(
    `SELECT count(*)::int AS n FROM transaction_items i JOIN products p ON p.id = i.product_id
       JOIN unnest($1::text[], $2::text[]) AS v(sku, name) ON v.sku = p.sku
     WHERE i.transaction_id = ANY($3::uuid[]) AND i.product_name <> v.name`, [sku, nama, semuaIdTransaksi])).rows[0].n;
  const terakhir = (await c.query('SELECT max(occurred_at) AS t FROM transactions WHERE id = ANY($1::uuid[])',
    [semuaIdTransaksi])).rows[0].t;
  const kondisi = { sudahAda, lain, produkLama, produkAda, itemLama, awalDemo };
  console.log(`Isi database: ${sudahAda.size} dari ${semuaIdTransaksi.length} transaksi demo sudah ada` +
    (terakhir ? ` (terakhir ${fmt(terakhir)} WIB)` : '') + `; ${produkAda} dari ${produk.length} produk demo ada; ` +
    `${produkLama} produk dan ${itemLama} item transaksi masih memakai nama/kategori/satuan lama; ` +
    `${lain} transaksi lain sejak ${fmt(waktu(awalDemo))} WIB (misalnya dari Kasir POS).`);
  if (sudahAda.size === 0) {
    console.log(lain > BATAS_TRANSAKSI_LAIN && !PAKSA
      ? `Rencana: BERHENTI. Ada ${lain} transaksi lain di rentang data demo; kemungkinan data demo pernah dimuat dengan cara ` +
        'lain (ID berbeda), jadi pemuatan bisa membuat data dobel. Periksa dulu, atau pakai --paksa bila memang mau dimuat.'
      : 'Rencana: pemuatan pertama (produk diperbarui dan ditambah, lalu transaksi dimuat).');
  } else {
    console.log(`Rencana: mode lanjut (tambah ${[...transaksi.keys()].filter((id) => !sudahAda.has(id)).length} transaksi baru` +
      (produkLama || itemLama ? ', samakan nama produk dengan data demo terbaru' : '') + ').');
  }
  return kondisi;
}

async function muat(kondisi) {
  const { sudahAda } = kondisi;
  const lanjut = sudahAda.size > 0;
  if (!lanjut && kondisi.lain > BATAS_TRANSAKSI_LAIN && !PAKSA) {
    throw new Error(`database sudah berisi ${kondisi.lain} transaksi lain sejak ${fmt(waktu(kondisi.awalDemo))} WIB. ` +
      'Data demo kemungkinan pernah dimuat dengan cara lain; memuat lagi bisa membuat data dobel. Pakai --paksa bila yakin.');
  }
  const kasir = (await c.query(`SELECT id, branch FROM users WHERE role = 'kasir' ORDER BY created_at, name`)).rows;
  const owner = (await c.query(`SELECT id FROM users WHERE role = 'owner' ORDER BY created_at LIMIT 1`)).rows[0];
  const kasirCabang = {};
  for (const k of kasir) kasirCabang[k.branch] ??= k.id;
  if (!kasirCabang.alfiamart1 || !kasirCabang.alfiamart2 || !owner) {
    throw new Error('Butuh akun owner dan akun kasir untuk alfiamart1 dan alfiamart2 (jalankan npm run db:seed dulu)');
  }

  if (!lanjut) {
    fs.mkdirSync(CADANGAN, { recursive: true });
    const cadangan = {
      waktu: new Date().toISOString(),
      products: (await c.query('SELECT * FROM products ORDER BY sku')).rows,
      price_history: (await c.query('SELECT * FROM price_history ORDER BY id')).rows,
    };
    const berkas = path.join(CADANGAN, `cadangan_${new Date().toISOString().replace(/[:.]/g, '-')}.json`);
    fs.writeFileSync(berkas, JSON.stringify(cadangan, null, 1));
    console.log(`Cadangan disimpan: ${path.relative(process.cwd(), berkas)}`);
  }

  await c.query('BEGIN');
  const idSku = {};
  let produkBaru = 0;
  if (lanjut) {
    for (const r of (await c.query('SELECT id, sku FROM products WHERE sku = ANY($1::text[])', [produk.map((p) => p.sku)])).rows) {
      idSku[r.sku] = r.id;
    }
    const hilang = produk.filter((p) => !idSku[p.sku]).map((p) => p.sku);
    if (hilang.length) throw new Error(`Produk demo hilang dari database: ${hilang.join(', ')}. Jalankan --batal lalu muat ulang.`);
    // Samakan nama, kategori, dan satuan dengan data demo terbaru (harga dan stok tidak disentuh, karena bisa sudah
    // diubah saat demo). Nama produk di transaksi demo ikut disamakan, karena export transaksi memakai nama salinan itu.
    const sku = produk.map((p) => p.sku);
    const nama = produk.map((p) => p.name);
    const prod = await c.query(
      `UPDATE products p SET name = v.name, category = v.category, unit = v.unit, updated_at = now()
       FROM unnest($1::text[], $2::text[], $3::text[], $4::text[]) AS v(sku, name, category, unit)
       WHERE p.sku = v.sku AND (p.name, p.category, p.unit) IS DISTINCT FROM (v.name, v.category, v.unit)`,
      [sku, nama, produk.map((p) => p.category), produk.map((p) => p.unit)]);
    const it = await c.query(
      `UPDATE transaction_items i SET product_name = v.name
       FROM products p JOIN unnest($1::text[], $2::text[]) AS v(sku, name) ON v.sku = p.sku
       WHERE i.product_id = p.id AND i.transaction_id = ANY($3::uuid[]) AND i.product_name <> v.name`,
      [sku, nama, semuaIdTransaksi]);
    if (prod.rowCount || it.rowCount) {
      console.log(`Nama disamakan dengan data demo terbaru: ${prod.rowCount} produk, ${it.rowCount} item transaksi.`);
    }
  } else {
    for (const p of produk) {
      const awal = hargaAwal[p.sku];
      const nilai = [p.sku, p.name, p.category, p.unit, Number(awal.new_price), Number(p.stock_alfiamart1), Number(p.stock_alfiamart2)];
      const upd = await c.query(
        `UPDATE products SET name=$2, category=$3, unit=$4, price=$5::int, stock_alfiamart1=$6::int, stock_alfiamart2=$7::int,
                stock=$6::int + $7::int, is_active=TRUE, auto_disabled_by_stock=FALSE, updated_at=now()
         WHERE sku=$1::text RETURNING id`, nilai);
      if (upd.rowCount) { idSku[p.sku] = upd.rows[0].id; continue; }
      const ins = await c.query(
        `INSERT INTO products (id, sku, name, category, unit, price, stock_alfiamart1, stock_alfiamart2, stock, created_at, updated_at)
         VALUES ($8::uuid, $1, $2, $3, $4, $5::int, $6::int, $7::int, $6::int + $7::int, $9::timestamptz, now()) RETURNING id`,
        [...nilai, p.id, awal.changed_at]);
      idSku[p.sku] = ins.rows[0].id;
      produkBaru += 1;
      await c.query(
        `INSERT INTO price_history (product_id, old_price, new_price, source, changed_at)
         VALUES ($1::uuid, NULL, $2::int, 'import', $3::timestamptz)`, [idSku[p.sku], Number(awal.new_price), awal.changed_at]);
    }
  }

  let perubahanBaru = 0;
  for (const r of perubahan) {
    const ada = await c.query(
      `SELECT 1 FROM price_history WHERE product_id=$1::uuid AND source='manual' AND new_price=$2::int AND changed_at=$3::timestamptz`,
      [idSku[r.sku], Number(r.new_price), r.changed_at]);
    if (ada.rowCount) continue;
    await c.query(
      `INSERT INTO price_history (product_id, old_price, new_price, changed_by, source, changed_at)
       VALUES ($1::uuid, $2::int, $3::int, $4::uuid, 'manual', $5::timestamptz)`,
      [idSku[r.sku], Number(r.old_price), Number(r.new_price), owner.id, r.changed_at]);
    await c.query('UPDATE products SET price=$2::int, updated_at=now() WHERE id=$1::uuid', [idSku[r.sku], Number(r.new_price)]);
    perubahanBaru += 1;
  }

  const txBaru = [...transaksi.values()].filter((t) => !sudahAda.has(t.id));
  const idBaru = new Set(txBaru.map((t) => t.id));
  const sisip = async (tabel, kolom, baris, ukuran = 500) => {
    for (let i = 0; i < baris.length; i += ukuran) {
      const bagian = baris.slice(i, i + ukuran);
      const lebar = bagian[0].length;
      const tempat = bagian.map((_, j) => `(${Array.from({ length: lebar }, (_, k) => `$${j * lebar + k + 1}`).join(',')})`);
      await c.query(`INSERT INTO ${tabel} (${kolom}) VALUES ${tempat.join(',')}`, bagian.flat());
    }
  };
  if (txBaru.length) {
    await sisip('transactions',
      'id, client_id, cashier_id, branch, payment_method, total, occurred_at, created_at, cancelled_at, cancelled_by',
      txBaru.map((t) => [t.id, crypto.randomUUID(), kasirCabang[t.branch], t.branch, t.payment_method, t.total,
        t.occurred_at, t.occurred_at, t.cancelled_at, t.cancelled_at ? owner.id : null]));
    await sisip('transaction_items', 'transaction_id, product_id, product_name, unit_price, qty, subtotal',
      item.filter((r) => idBaru.has(r.transaction_id))
        .map((r) => [r.transaction_id, idSku[r.sku], r.product_name, Number(r.unit_price), Number(r.qty), Number(r.subtotal)]));
  }
  await c.query('COMMIT');

  const n = (await c.query(`SELECT (SELECT count(*) FROM products)::int AS produk, (SELECT count(*) FROM transactions)::int AS transaksi,
      (SELECT max(occurred_at) FROM transactions) AS transaksi_terakhir`)).rows[0];
  console.log(lanjut
    ? `Selesai (mode lanjut). Transaksi baru ${txBaru.length}, perubahan harga baru ${perubahanBaru}.`
    : `Selesai. Produk baru ${produkBaru}, produk diperbarui ${produk.length - produkBaru}, transaksi ${txBaru.length}, ` +
      `perubahan harga ${perubahanBaru}.`);
  console.log(`Isi database sekarang: ${n.produk} produk, ${n.transaksi} transaksi, terakhir ${fmt(n.transaksi_terakhir)} WIB.`);
}

async function batalkan() {
  const berkas = fs.existsSync(CADANGAN) ? fs.readdirSync(CADANGAN).filter((f) => f.endsWith('.json')).sort() : [];
  if (!berkas.length) throw new Error(`Tidak ada cadangan di ${CADANGAN}. Pembatalan butuh cadangan dari pemuatan pertama.`);
  const cad = JSON.parse(fs.readFileSync(path.join(CADANGAN, berkas[0]), 'utf8'));
  await c.query('BEGIN');
  const tx = await c.query('DELETE FROM transactions WHERE id = ANY($1::uuid[])', [semuaIdTransaksi]);
  const ph = await c.query(
    `DELETE FROM price_history h USING products p
     WHERE h.product_id = p.id AND h.source = 'manual' AND (p.sku, h.new_price, h.changed_at) IN
       (SELECT * FROM unnest($1::text[], $2::int[], $3::timestamptz[]))`,
    [riwayat.filter((r) => r.source !== 'import').map((r) => r.sku), riwayat.filter((r) => r.source !== 'import').map((r) => Number(r.new_price)),
      riwayat.filter((r) => r.source !== 'import').map((r) => r.changed_at)]);
  const skuAwal = cad.products.map((p) => p.sku);
  const pr = await c.query('DELETE FROM products WHERE NOT (sku = ANY($1::text[])) AND sku = ANY($2::text[])',
    [skuAwal, produk.map((p) => p.sku)]);
  for (const p of cad.products) {
    await c.query(
      `UPDATE products SET name=$2, category=$3, unit=$4, price=$5::int, stock_alfiamart1=$6::int, stock_alfiamart2=$7::int,
              stock=$8::int, is_active=$9::boolean, auto_disabled_by_stock=$10::boolean, updated_at=$11::timestamptz WHERE sku=$1::text`,
      [p.sku, p.name, p.category, p.unit, p.price, p.stock_alfiamart1, p.stock_alfiamart2, p.stock, p.is_active,
        p.auto_disabled_by_stock, p.updated_at]);
  }
  await c.query('COMMIT');
  console.log(`Dibatalkan: ${tx.rowCount} transaksi, ${ph.rowCount} perubahan harga, dan ${pr.rowCount} produk tambahan dihapus; ` +
    `${cad.products.length} produk awal dikembalikan dari ${berkas[0]}.`);
}

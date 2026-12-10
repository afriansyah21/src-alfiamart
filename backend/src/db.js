import pg from 'pg';
import { attachDatabasePool } from '@vercel/functions';
import { config } from './config.js';

// Harga disimpan sebagai INTEGER (rupiah), jadi tidak perlu parsing khusus.
export const pool = new pg.Pool({
  connectionString: config.databaseUrl,
  ssl: config.databaseSsl ? { rejectUnauthorized: false } : false,
});
attachDatabasePool(pool);

const TRANSIENT_CODES = new Set(['ECONNRESET', 'ETIMEDOUT', 'EPIPE', '57P01', '57P02', '57P03']);

export async function query(text, params) {
  try {
    return await pool.query(text, params);
  } catch (err) {
    const msg = String(err?.message || '');
    if (TRANSIENT_CODES.has(err?.code) || msg.includes('Connection terminated')) {
      return await pool.query(text, params);
    }
    throw err;
  }
}

export async function withTransaction(fn) {
  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const result = await fn(client);
    await client.query('COMMIT');
    return result;
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}

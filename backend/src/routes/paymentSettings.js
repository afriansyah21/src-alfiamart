import { Router } from 'express';
import Joi from 'joi';
import { query } from '../db.js';
import { requireAuth, requireRole } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';

const router = Router();

let tableReady = false;
async function ensurePaymentSettingsTable() {
  if (tableReady) return;
  await query(`
    CREATE TABLE IF NOT EXISTS payment_settings (
      id INTEGER PRIMARY KEY DEFAULT 1,
      qris_image TEXT NOT NULL DEFAULT '',
      banks JSONB NOT NULL DEFAULT '[]'::jsonb,
      updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
  `);
  tableReady = true;
}

const bankSchema = Joi.object({
  id: Joi.string().trim().min(1).max(100).required(),
  bank_name: Joi.string().trim().min(1).max(100).required(),
  logo_url: Joi.string().allow('').max(5_000_000).default(''),
  account_name: Joi.string().trim().min(1).max(150).required(),
  account_number: Joi.string().trim().min(1).max(60).required(),
});

const putSchema = Joi.object({
  qris_image: Joi.string().allow('').max(5_000_000).default(''),
  banks: Joi.array().items(bankSchema).max(20).default([]),
});

router.get('/', requireAuth, async (_req, res, next) => {
  try {
    await ensurePaymentSettingsTable();
    const { rows } = await query(
      `SELECT qris_image, banks FROM payment_settings WHERE id = 1`
    );
    const data = rows[0] || { qris_image: '', banks: [] };
    res.json({ success: true, data });
  } catch (err) {
    next(err);
  }
});

router.put('/', requireAuth, requireRole('owner'), validate(putSchema), async (req, res, next) => {
  try {
    await ensurePaymentSettingsTable();
    const { qris_image, banks } = req.valid.body;
    const { rows } = await query(
      `INSERT INTO payment_settings (id, qris_image, banks, updated_at)
       VALUES (1, $1, $2::jsonb, NOW())
       ON CONFLICT (id) DO UPDATE SET
         qris_image = EXCLUDED.qris_image,
         banks = EXCLUDED.banks,
         updated_at = NOW()
       RETURNING qris_image, banks`,
      [qris_image, JSON.stringify(banks)]
    );
    res.json({ success: true, data: rows[0] });
  } catch (err) {
    next(err);
  }
});

export default router;

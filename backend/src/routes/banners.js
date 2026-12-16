import { Router } from 'express';
import Joi from 'joi';
import { query } from '../db.js';
import { requireAuth, requireRole } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';

const router = Router();

let tableReady = false;
async function ensureBannersTable() {
  if (tableReady) return;
  await query(`
    CREATE TABLE IF NOT EXISTS banners (
      id INTEGER PRIMARY KEY,
      title TEXT NOT NULL DEFAULT '',
      subtitle TEXT NOT NULL DEFAULT '',
      tag TEXT NOT NULL DEFAULT '',
      bg TEXT NOT NULL DEFAULT 'from-[#D6212A] to-[#B51A22]',
      accent TEXT NOT NULL DEFAULT '#FFC72C',
      img_url TEXT NOT NULL DEFAULT '',
      updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
  `);
  tableReady = true;
}

const bannerItemSchema = Joi.object({
  id: Joi.number().integer().min(1).required(),
  title: Joi.string().allow('').max(200).default(''),
  subtitle: Joi.string().allow('').max(300).default(''),
  tag: Joi.string().allow('').max(100).default(''),
  bg: Joi.string().allow('').max(150).default('from-[#D6212A] to-[#B51A22]'),
  accent: Joi.string().allow('').max(50).default('#FFC72C'),
  imgUrl: Joi.string().allow('').max(5_000_000).default(''),
});

const putBannersSchema = Joi.object({
  banners: Joi.array().items(bannerItemSchema).min(1).max(20).required(),
});

router.get('/', async (_req, res, next) => {
  try {
    await ensureBannersTable();
    const { rows } = await query(
      `SELECT id, title, subtitle, tag, bg, accent, img_url AS "imgUrl"
       FROM banners
       ORDER BY id ASC`
    );
    res.json({ success: true, data: rows });
  } catch (err) {
    next(err);
  }
});

router.put('/', requireAuth, requireRole('owner'), validate(putBannersSchema), async (req, res, next) => {
  try {
    await ensureBannersTable();
    const { banners } = req.valid.body;
    for (const b of banners) {
      await query(
        `INSERT INTO banners (id, title, subtitle, tag, bg, accent, img_url, updated_at)
         VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
         ON CONFLICT (id) DO UPDATE SET
           title = EXCLUDED.title,
           subtitle = EXCLUDED.subtitle,
           tag = EXCLUDED.tag,
           bg = EXCLUDED.bg,
           accent = EXCLUDED.accent,
           img_url = EXCLUDED.img_url,
           updated_at = NOW()`,
        [b.id, b.title, b.subtitle, b.tag, b.bg, b.accent, b.imgUrl]
      );
    }
    const { rows } = await query(
      `SELECT id, title, subtitle, tag, bg, accent, img_url AS "imgUrl"
       FROM banners
       ORDER BY id ASC`
    );
    res.json({ success: true, data: rows });
  } catch (err) {
    next(err);
  }
});

export default router;

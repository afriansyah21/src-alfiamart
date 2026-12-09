import { Router } from 'express';
import bcrypt from 'bcryptjs';
import Joi from 'joi';
import { query } from '../db.js';
import { requireAuth, requireRole } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { idParam } from '../schemas.js';
import { conflict, notFound } from '../errors.js';

const router = Router();
router.use(requireAuth, requireRole('owner'));

const updateUserSchema = Joi.object({
  username: Joi.string().trim().min(3).max(50).pattern(/^[a-zA-Z0-9_.-]+$/).messages({
    'string.pattern.base': 'Username hanya boleh berisi huruf, angka, titik, garis bawah, atau tanda hubung',
  }),
  password: Joi.string().min(6).max(100),
}).min(1);

router.get('/', async (_req, res, next) => {
  try {
    const { rows } = await query(
      `SELECT id, name, username, email, role, branch, created_at
       FROM users
       ORDER BY CASE WHEN role = 'owner' THEN 0 ELSE 1 END, branch ASC NULLS LAST, username ASC`
    );
    res.json({ success: true, data: rows });
  } catch (err) {
    next(err);
  }
});

router.patch('/:id', validate(idParam, 'params'), validate(updateUserSchema), async (req, res, next) => {
  try {
    const { id } = req.valid.params;
    const { username, password } = req.valid.body;

    const existing = (await query('SELECT id, username, role FROM users WHERE id = $1', [id])).rows[0];
    if (!existing) throw notFound('Akun tidak ditemukan');

    // Hanya paksa logout (naikkan token_version) jika yang diubah adalah akun kasir
    const sets = existing.role === 'owner' ? [] : ['token_version = token_version + 1'];
    const params = [id];

    if (username !== undefined) {
      const dup = (await query('SELECT id FROM users WHERE lower(username) = lower($1) AND id <> $2', [username, id])).rows[0];
      if (dup) throw conflict(`Username "${username}" sudah digunakan akun lain`, 'USERNAME_EXISTS');
      params.push(username);
      sets.push(`username = $${params.length}`);
    }

    if (password !== undefined) {
      const hash = await bcrypt.hash(password, 10);
      params.push(hash);
      sets.push(`password_hash = $${params.length}`);
    }

    const { rows } = await query(
      `UPDATE users SET ${sets.join(', ')} WHERE id = $1 RETURNING id, name, username, email, role, branch, token_version`,
      params
    );

    res.json({ success: true, data: rows[0] });
  } catch (err) {
    next(err);
  }
});

export default router;

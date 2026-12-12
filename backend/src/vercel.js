import { attachDatabasePool } from '@vercel/functions';
import { createApp } from './app.js';
import { pool } from './db.js';

attachDatabasePool(pool);

export default createApp();

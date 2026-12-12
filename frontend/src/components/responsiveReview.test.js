import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

test('phone product card actions wrap on narrow screens', async () => {
  const source = await readFile(new URL('../pages/Products.jsx', import.meta.url), 'utf8');
  assert.match(source, /mt-3 flex flex-wrap items-center justify-between gap-3/);
});

test('header logout has a 40px minimum touch target', async () => {
  const source = await readFile(new URL('./Layout.jsx', import.meta.url), 'utf8');
  assert.match(source, /h-10.*Keluar|Keluar.*h-10/s);
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { getResponsiveNavItems } from './responsiveNav.js';

test('owner navigation includes only owner routes', () => {
  assert.deepEqual(
    getResponsiveNavItems('owner').map((item) => item.to),
    ['/produk', '/kelola-katalog', '/asisten', '/dasbor-analitik', '/kasir', '/riwayat-transaksi', '/akun'],
  );
});

test('cashier navigation includes only cashier routes', () => {
  assert.deepEqual(
    getResponsiveNavItems('kasir').map((item) => item.to),
    ['/kasir', '/stok-cabang', '/riwayat-transaksi'],
  );
});

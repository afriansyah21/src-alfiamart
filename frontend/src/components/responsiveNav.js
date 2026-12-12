export function getResponsiveNavItems(role) {
  if (role === 'owner') {
    return [
      { to: '/produk', label: 'Katalog Owner', icon: 'catalog-owner' },
      { to: '/kelola-katalog', label: 'Kelola Katalog', icon: 'catalog' },
      { to: '/asisten', label: 'Asisten AI', icon: 'assistant' },
      { to: '/dasbor-analitik', label: 'Analitik', icon: 'analytics' },
      { to: '/kasir', label: 'Kasir POS', icon: 'cart' },
      { to: '/riwayat-transaksi', label: 'Riwayat Transaksi', icon: 'history' },
      { to: '/akun', label: 'Akun', icon: 'account' },
    ];
  }

  return [
    { to: '/kasir', label: 'Kasir POS', icon: 'cart' },
    { to: '/stok-cabang', label: 'Ketersediaan Stok', icon: 'stock' },
    { to: '/riwayat-transaksi', label: 'Riwayat Transaksi', icon: 'history' },
  ];
}

export function formatProductStock(stock, product) {
  const quantity = Math.max(0, Number(stock) || 0);
  if (!product?.pack_unit || !Number.isInteger(Number(product.pack_size)) || Number(product.pack_size) <= 1) {
    return `${quantity} ${product?.unit || 'pcs'}`;
  }
  const packSize = Number(product.pack_size);
  const packs = Math.floor(quantity / packSize);
  const loose = quantity % packSize;
  return `${packs} ${product.pack_unit} ${loose} ${product.unit}`;
}

export function getProductSaleUnit(product, sellUnit = 'unit') {
  const isPack = sellUnit === 'pack' && Boolean(product?.pack_unit);
  return {
    sell_unit: isPack ? 'pack' : 'unit',
    unit_name: isPack ? product.pack_unit : product?.unit || 'pcs',
    multiplier: isPack ? Number(product.pack_size) : 1,
    price: isPack ? Number(product.pack_price ?? 0) : Number(product?.price ?? 0),
  };
}

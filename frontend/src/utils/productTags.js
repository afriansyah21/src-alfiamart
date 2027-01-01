export function getProductTagPriceLines(product) {
  const lines = [{ price: product.price, unit: product.unit, detail: '' }];
  if (product.pack_unit) {
    lines.push({
      price: product.pack_price,
      unit: product.pack_unit,
      detail: `${product.pack_size} ${product.unit}`,
    });
  }
  return lines;
}

export function expandProductTagCopies(products, quantities) {
  if (!products.length) throw new Error('Pilih minimal satu produk untuk dicetak.');

  return products.flatMap((product) => {
    const quantity = Number(quantities[product.id]);
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 999) {
      throw new Error(`Jumlah cetak untuk "${product.name}" harus 1 sampai 999.`);
    }
    return Array.from({ length: quantity }, () => product);
  });
}

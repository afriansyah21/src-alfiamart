export function findProductByBarcode(products, barcode) {
  const code = barcode.trim().toLowerCase();
  if (!code) return undefined;
  return products.find((product) => product.sku.trim().toLowerCase() === code);
}

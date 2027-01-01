export function findProductByBarcode(products, barcode) {
  const code = barcode.trim().toLowerCase();
  if (!code) return undefined;
  return products.find((product) => product.sku.trim().toLowerCase() === code);
}

export function createInternalBarcode(cryptoProvider = globalThis.crypto) {
  if (!cryptoProvider?.getRandomValues) {
    throw new Error('Generator kode barcode memerlukan crypto.getRandomValues.');
  }

  const digits = new Uint8Array(12);
  cryptoProvider.getRandomValues(digits);
  return `ALF${Array.from(digits, (digit) => digit % 10).join('')}`;
}

export function isCode128Compatible(value) {
  return /^[\x20-\x7E]+$/.test(value);
}

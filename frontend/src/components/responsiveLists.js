export function getBranchStockCard(product, isCabang2) {
  const branchName = isCabang2 ? 'Alfiamart 2' : 'Alfiamart 1';
  const branchStockKey = isCabang2 ? 'stock_alfiamart2' : 'stock_alfiamart1';
  const ownStock = Number(product[branchStockKey] ?? 0);
  const otherStock = Number(isCabang2
    ? (product.stock_alfiamart1 ?? 0)
    : (product.stock_alfiamart2 ?? 0));

  return {
    branchName,
    branchStockKey,
    otherBranchName: isCabang2 ? 'Alfiamart 1' : 'Alfiamart 2',
    ownStock,
    otherStock,
    inStock: ownStock > 0,
  };
}

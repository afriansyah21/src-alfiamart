# Sold-Out Product Catalog Design

## Intent

Help consumers recognize products available at each branch and quickly see which products are sold out, without hiding those products from the catalog.

## Goals

- Keep all active products visible in every catalog mode.
- With `Semua toko`, sort products available at either branch first and products with zero stock at both branches last.
- With a branch selected, sort products with positive stock at that branch first and products with zero stock there last.
- Put a visible `Habis` label over the product image/placeholder when the product has no stock in the selected branch; in `Semua toko`, show it only when both branches have zero stock.
- Continue showing the branch availability labels; a product may show `Habis` for the selected branch and an availability label for the other branch.
- Use varied branch stocks for the existing demo seed products: branch 1 only, branch 2 only, both, and neither.

## Non-goals

- Hiding sold-out products from branch-specific catalog views.
- Changing real owner-managed stock quantities or cashier stock behavior.
- Showing exact stock counts to consumers.
- Adding a new product availability field separate from branch stock.

## Approaches

1. **Keep all products and rank by selected-branch availability (selected):** branch availability is sorted before pagination; sold-out items remain visible at the bottom with an explicit label. This matches the request to show sold-out goods.
2. **Keep strict branch filtering and show sold-out only in “Semua toko”:** rejected because consumers could not see what is sold out in a selected branch.
3. **Mark sold-out state only in the browser:** rejected because page pagination can put sold-out entries before available products on later pages and results may be incomplete.

## Design

- Keep the validated branch values `alfiamart1` and `alfiamart2`, but use them as a server-side sort preference rather than an exclusion predicate.
- Apply availability ordering after existing search/category filters and before `LIMIT/OFFSET`; retain all active matching products and update `meta.total` accordingly.
- For no branch preference, rank a product as available if either branch has positive stock. For a selected branch, rank by positive stock at that branch. Keep name ascending within each availability group.
- Render a `Habis` overlay on each catalog product image placeholder when unavailable in the current mode. Preserve the existing `available_at` labels to indicate another branch may still have stock.
- Update only the existing demo seed SKUs to use varied branch stock values. Do not modify non-seed products or product prices.

## Constraints and verification

- No branch-specific mode may hide active sold-out products.
- Search, category filters, pagination, and public active-product rules remain intact.
- Verify ordering and labels for in-stock and sold-out products with one branch selected and with `Semua toko`; verify non-seed rows are not changed by demo-data updates.

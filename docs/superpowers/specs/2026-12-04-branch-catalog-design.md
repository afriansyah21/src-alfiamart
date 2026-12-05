# Branch-Aware Product Catalog Design

> **Status: Superseded.** The current sold-out display and branch-priority behavior is defined in [2026-12-04-sold-out-catalog-design.md](2026-12-04-sold-out-catalog-design.md).

## Intent

Let consumers see which Alfiamart branch has each product and filter the catalog by branch, using the branch stock quantities the owner already maintains.

## Goals

- Treat a product as available at a branch only when its stock there is greater than zero.
- Offer `Semua toko`, `Alfiamart 1`, and `Alfiamart 2` filters on the consumer catalog and the owner's catalog preview.
- Apply branch filtering on the public catalog API before pagination, while preserving search, category filters, and page metadata.
- Show branch availability on product cards and product detail pages without adding purchase or checkout behavior.
- Keep owner branch stock as the single source of availability; no new product-location state.

## Non-goals

- Changing stock entry or stock synchronization.
- Showing exact stock counts to consumers.
- Adding branch-specific prices, images, orders, or checkout.
- Including zero-stock products in a specific branch filter.

## Approaches

1. **Filter server-side from current branch stocks (selected):** use `stock_alfiamart1 > 0` or `stock_alfiamart2 > 0`, so counts and pagination remain correct. No database migration or duplicated location state is needed.
2. **Filter only in the browser:** rejected because paginated results can omit matching products and totals become misleading.
3. **Add separate branch-assignment flags:** rejected because it duplicates the existing branch stock source and could disagree with actual availability.

## Design

- Add an optional validated branch filter to the public catalog list endpoint. Omitted branch returns all active products; a selected branch returns active products with positive stock at that branch.
- Return branch-availability indicators with catalog and detail product data; the UI renders branch labels, not stock quantities.
- Add the three-way branch selector to both `/katalog` and the owner `/kelola-katalog` preview. Changing branch resets pagination and composes with existing search and category filters.
- Keep `/katalog/:id` public and display the same branch availability there.
- Owner branch stock controls and cashier stock behavior remain unchanged.

## Constraints and verification

- Preserve default catalog behavior when no branch filter is selected.
- Validate unknown branch values as a 400 response.
- Verify branch-specific results, zero-stock exclusion, active-only filtering, pagination totals, and frontend production build.

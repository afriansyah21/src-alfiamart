# Sold-Out Product Catalog Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep active products visible while sorting unavailable items to the bottom and marking them `Habis`.

**Architecture:** Derive sold-out status from the existing branch stock values. The public catalog API ranks availability before pagination; both catalog screens render the status from the same `available_at` response. Demo seed products receive mixed stock values without changing the existing safe-on-rerun behavior.

**Tech Stack:** PostgreSQL, Express, Joi, React, Vite, Node test runner.

**Spec:** `docs/superpowers/specs/2026-12-04-sold-out-catalog-design.md`

## Global Constraints

- Keep all active products visible in every catalog mode.
- With `Semua toko`, products with positive stock at either branch come first; products with zero stock at both branches come last.
- With a branch selected, products with positive stock there come first; products with zero stock there come last.
- Show `Habis` in `Semua toko` only when both branches have zero stock; in a selected branch, show it when that branch has zero stock.
- Preserve `available_at`, search/category filters, pagination totals, active-product visibility, owner stock entry, and cashier behavior.
- Change stock values only for the known demo seed SKUs; do not change product prices or non-demo products.
- Stay on the current workspace and branch; do not commit, create a branch, or push.

## Review Focus

- A selected-branch sold-out product may still be available at the other branch — test its `Habis` state and preserved other-branch label.
- In `Semua toko`, a product with stock at either branch is not sold out — test it ranks before products with no stock at either branch.
- Availability ranking must happen before pagination and must not remove sold-out rows — test first/last pages and `meta.total`.
- Search, category, invalid branch values, and inactive products must retain their current behavior — cover these in the catalog integration test.
- Demo stock changes must not affect other products or prices — verify exact seed SKU scope and stock totals on the development database before/after update.

---

### Task 1: Rank Products in the Public Catalog API

**Files:**
- Modify: `backend/src/routes/products.js`
- Test: `backend/test/api.test.js`
- Modify: `docs/openapi.yaml`
- Update status: `docs/superpowers/specs/2026-12-04-branch-catalog-design.md`
- Update status: `docs/superpowers/plans/2026-12-04-branch-catalog.md`

**Interfaces:**
- Consumes: Existing `GET /catalog` query parameters `branch`, `q`, `category`, `page`, and `limit`; existing `available_at: string[]`.
- Produces: The same response shape, with active matching products ordered by availability before pagination. `branch` becomes a sort preference, not an exclusion filter.

- [ ] **Step 1: Update the branch catalog integration test**

Update the existing test `katalog publik memfilter cabang berdasarkan stok sebelum paginasi` to assert that all four active stock combinations remain visible in both branch modes; positive stock at the selected branch sorts first, zero stock there sorts last, and the zero-stock product at both branches sorts last in all-store mode. Assert `meta.total` includes sold-out active products, page 1 starts with an available product, the last page contains a sold-out product, inactive products stay hidden, `available_at` remains accurate, and invalid branch values still return 400.

- [ ] **Step 2: Run the updated test and verify the expected failure**

Run: `node --test test/api.test.js` from `backend` with `DATABASE_URL` set to the isolated `src_alfiamart_test` database.

Expected: FAIL because the current implementation excludes products with zero stock at the selected branch and does not rank all-store sold-out products last.

- [ ] **Step 3: Implement availability-first ordering**

In `searchProducts` in `backend/src/routes/products.js`, remove the public branch-specific stock exclusion. Add a SQL `CASE` ordering expression: for `alfiamart1` or `alfiamart2`, rank positive stock at that branch before zero; without a branch, rank positive stock at either branch before zero at both. Keep `name ASC` as the tie-breaker, and apply the ordering before `LIMIT/OFFSET`. Leave owner and cashier product-list behavior unchanged.

- [ ] **Step 4: Document the new query semantics**

Update `docs/openapi.yaml` to describe `branch` as an availability-priority preference and state that sold-out active products remain in results. Mark the earlier branch-catalog spec and plan as superseded by the sold-out catalog spec and plan so historical strict-filter instructions are not mistaken for current behavior.

- [ ] **Step 5: Run backend regression tests**

Run: `npm.cmd test` from `backend` with `DATABASE_URL` set to the isolated `src_alfiamart_test` database.

Expected: all backend tests pass, including the updated catalog ordering and existing stock/cashier tests.

### Task 2: Show Sold-Out Status in Both Catalog Screens

**Files:**
- Modify: `frontend/src/pages/Katalog.jsx`
- Modify: `frontend/src/pages/KelolaKatalog.jsx`
- Modify: `README.md`

**Interfaces:**
- Consumes: `branch` sort preference and `available_at` labels from `GET /catalog`.
- Produces: Matching selectors and `Habis` overlays in the consumer catalog and owner catalog preview.

- [ ] **Step 1: Make the selector text describe availability priority**

In both catalog screens, change the label to `Prioritaskan produk di:` and label the branch choices so it is clear that products available there are shown first; retain `Semua toko` as the no-preference option. Keep the existing branch query and page reset behavior.

- [ ] **Step 2: Render the `Habis` overlay**

For each product card in both screens, show an overlay on the image placeholder when `available_at` does not include the selected branch, or when it is empty and no branch is selected. Preserve the existing availability badges, including an other-branch badge when a product is sold out in the selected branch.

- [ ] **Step 3: Update the README**

Replace the strict-filter description with the availability-priority behavior, including the rule for `Habis` in all-store and branch-specific views.

- [ ] **Step 4: Verify the frontend build**

Run: `npm.cmd run build` from `frontend`.

Expected: Vite build succeeds.

### Task 3: Populate Varied Availability for Demo Products

**Files:**
- Modify: `backend/scripts/seed.js`

**Interfaces:**
- Consumes: Existing demo product SKUs and the branch stock columns.
- Produces: Fresh demo seeds covering branch 1 only, branch 2 only, both branches, and neither branch, while keeping `stock` equal to the sum of branch stocks and preserving `ON CONFLICT DO NOTHING`.

- [ ] **Step 1: Assign branch stock values to the demo seed products**

Replace the shared `STOK_AWAL_PER_CABANG` assignment with per-product branch stock values. Use the existing SKUs only: `BRS-5KG` (10/0), `MNY-1L` (0/10), `GLA-1KG` (10/10), `TLR-1KG` (0/0), `MIE-GRG` (10/10), `KPI-SCT` (0/10), `TEH-BTL` (10/0), `SBN-BTG` (0/0), `RKK-A` (10/10), and `RKK-B` (0/0). Insert total stock as the sum; keep the existing conflict behavior so rerunning seed does not overwrite existing products.

- [ ] **Step 2: Update only the current development database demo rows**

Inspect the configured database hostname/name without printing credentials. Proceed only if it is a local/development database and the exact SKU/name pairs match the demo seed list. Update branch stock and total stock only for those exact SKUs; do not alter prices, active flags, or other products. If the configured database is not clearly local/development or the rows do not match, stop and ask before writing.

- [ ] **Step 3: Verify demo stock scope and totals**

Read back the ten demo SKUs and verify their branch quantities match Step 1, total stock equals the branch sum, and no non-demo product or price changed.

---

## Self-Review

- **Spec coverage:** API ordering/pagination is covered in Task 1; both catalog overlays and selector wording in Task 2; varied demo stock and guarded current-database updates in Task 3; API and README documentation are updated in Tasks 1–2.
- **Step scan:** Each step specifies one test, implementation action, documentation update, or verification result; no code signatures or test names conflict across tasks.
- **Type consistency:** Existing API `branch` values and `available_at` labels remain unchanged; only the interpretation of `branch` changes from filtering to sorting preference.
- **Review focus:** All five identified failure modes map to the API integration test or the guarded database verification step.
- **Proportion:** Three tasks cover the API, UI, and demo data as separate testable concerns without adding dependencies or new abstractions.

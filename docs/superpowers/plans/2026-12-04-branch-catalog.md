# Branch-Aware Product Catalog Implementation Plan

> **Status: Historical plan.** Its strict branch-filter behavior was superseded by `docs/superpowers/specs/2026-12-04-sold-out-catalog-design.md` and `docs/superpowers/plans/2026-12-04-sold-out-catalog.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let consumers filter active products by Alfiamart branch and see which branches currently have stock.

**Architecture:** Derive branch availability from existing branch stock quantities. Filter at the public API before pagination, return branch labels with product data, and reuse that data in the consumer catalog, owner preview, and detail page.

**Tech Stack:** PostgreSQL, Express, Joi, React, React Router, Vite, Node test runner.

**Spec:** `docs/superpowers/specs/2026-12-04-branch-catalog-design.md`

## Global Constraints

- A product is available at a branch only when its stock there is greater than zero.
- No branch filter returns all active products.
- A selected branch returns active products with positive stock at that branch.
- Do not add product-location state or alter owner stock entry and cashier stock behavior.
- Show branch labels, not stock counts, in the catalog UI.
- Do not commit, create a branch, or push; leave changes in the currently open workspace.

## Review Focus

- No branch selected preserves the current active catalog results — test all-branch results.
- Zero stock at a selected branch excludes the product there — test one-branch-only products and zero-stock products.
- Positive stock at both branches appears in both filters and shows both labels — test a product stocked at both branches.
- Branch filtering occurs before pagination so `meta.total` describes matching products — test filtered pagination.
- Inactive products remain hidden in every branch filter — test branch-filtered inactive product.

---

### Task 1: Public Branch-Aware Catalog API

**Files:**
- Modify: `backend/src/schemas.js`
- Modify: `backend/src/routes/products.js`
- Test: `backend/test/api.test.js`
- Modify: `docs/openapi.yaml`

**Interfaces:**
- Consumes: Existing `productListQuery`, `searchProducts`, and `GET /catalog` response.
- Produces: `GET /api/v1/catalog?branch=alfiamart1|alfiamart2`; each public product includes `available_at: string[]` containing zero or more of `Alfiamart 1` and `Alfiamart 2`.
- Filtering: `alfiamart1` means `stock_alfiamart1 > 0`; `alfiamart2` means `stock_alfiamart2 > 0`. Missing `branch` does not filter by stock.

- [ ] **Step 1: Add a failing integration test**

Add a test named `katalog publik memfilter cabang berdasarkan stok sebelum paginasi` to `backend/test/api.test.js`. Create uniquely searchable products with stock only in branch 1, only in branch 2, both branches, neither branch, and one inactive product. Assert all-mode includes every active test product and hides the inactive product; each branch filter includes only active products with positive stock there; products with stock in both branches appear in both; response `available_at` matches stock on list and detail; `meta.total` remains the number of filtered matches when `limit=1`; an invalid branch returns 400.

- [ ] **Step 2: Run the test against the isolated test database**

Run the API test with `DATABASE_URL` overridden to `src_alfiamart_test`.

Expected: FAIL because branch filtering and `available_at` are not implemented.

- [ ] **Step 3: Implement branch query validation and filtering**

Add `catalogListQuery` as the existing product list query extended with optional `branch`, restricted to `alfiamart1` or `alfiamart2`. Update `searchProducts` to add the matching positive-stock predicate when a branch is supplied. Use `catalogListQuery` only for the public catalog route so owner and cashier product-list behavior stays unchanged.

- [ ] **Step 4: Add branch labels to public product data**

Return `available_at` on public catalog list and detail responses, derived from positive branch stock. Keep exact stock counts out of the new detail response.

- [ ] **Step 5: Update the OpenAPI contract**

Document the optional branch query parameter, accepted values, `available_at` response shape, and invalid-branch response.

- [ ] **Step 6: Run backend regression tests**

Run: `npm.cmd test` from `backend`, with `DATABASE_URL` set to the isolated `src_alfiamart_test` database.

Expected: all tests pass, including the branch filter and existing public, owner, cashier, and stock tests.

### Task 2: Branch Filters and Availability UI

**Files:**
- Modify: `frontend/src/pages/Katalog.jsx`
- Modify: `frontend/src/pages/KelolaKatalog.jsx`
- Modify: `frontend/src/pages/DetailKatalog.jsx`
- Modify: `README.md`

**Interfaces:**
- Consumes: Task 1's `branch` query parameter and product `available_at` labels.
- Produces: Three options—`Semua toko`, `Alfiamart 1`, `Alfiamart 2`—on both catalog screens; each card and detail page shows its available branch labels.

- [ ] **Step 1: Add branch filter state to both catalog screens**

In `Katalog.jsx` and `KelolaKatalog.jsx`, add a branch state defaulting to `''`; send `branch` in the existing `/catalog` request only when selected; include it in effect dependencies and reset page to 1 when it changes. Preserve existing search, category, loading, error, and pagination behavior.

- [ ] **Step 2: Render branch selector and availability labels**

Add the three-way branch selector to both screens. Render each product's `available_at` labels on its card; when the array is empty, show a neutral “Stok tidak tersedia di toko saat ini.” state.

- [ ] **Step 3: Show availability on the product detail page**

Render the same branch labels from `available_at` on `DetailKatalog.jsx`, with the neutral empty-stock state and no stock quantities.

- [ ] **Step 4: Update product documentation**

Update `README.md` to explain that public catalog branch availability is based on positive stock and can be filtered by branch.

- [ ] **Step 5: Verify the frontend build**

Run: `npm.cmd run build` from `frontend`.

Expected: Vite build succeeds.

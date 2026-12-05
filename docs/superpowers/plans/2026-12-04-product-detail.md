# Product Detail Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add owner-editable product descriptions and a public detail page opened by clicking anywhere on a catalog card.

**Architecture:** Add an idempotent PostgreSQL description column and expose it through owner product writes and a public active-product detail endpoint. Extend the existing owner form, then add a public React Router detail page and make catalog cards link to it.

**Tech Stack:** PostgreSQL, Express, Joi, React, React Router, Vite, Tailwind CSS, Node test runner.

**Spec:** `docs/superpowers/specs/2026-12-04-product-detail-design.md`

## Global Constraints

- Limit descriptions to 2,000 characters.
- Existing products start with an empty description.
- Public detail endpoint returns active products only.
- Public visitors can browse but cannot purchase; no cart, ordering, payment, or checkout.
- Preserve owner stock management and cashier offline checkout/synchronization.
- Do not add product image upload or show branch stock on the public detail page.
- Keep the public detail route at `/katalog/:id`.
- Do not display invented description text when a product description is empty.

## Review Focus

- Existing products with an empty description: API returns `''`; detail view shows a neutral empty state (Task 1 and Task 3).
- Inactive product IDs: public detail returns 404 (Task 1).
- Malformed product IDs: public detail returns 400 validation error (Task 1).
- Descriptions over 2,000 characters: create/update validation returns 400 (Task 1).
- Cashier attempts to change a description: update remains owner-only and returns 403 (Task 1).

---

### Task 1: Product Description and Public Detail API

**Files:**
- Modify: `db/schema.sql`
- Modify: `backend/src/schemas.js`
- Modify: `backend/src/routes/products.js`
- Test: `backend/test/api.test.js`

**Interfaces:**
- Consumes: Existing `query`, `validate`, `requireRole`, and `idParam` helpers.
- Produces: `POST /api/v1/products` and `PATCH /api/v1/products/:id` accept optional `description`; public `GET /api/v1/catalog/:id` returns `{ success: true, data: product }` for active products.
- Product field: `description: string`, empty by default, maximum 2,000 characters.

- [ ] **Step 1: Add failing API tests**

Add a test in `backend/test/api.test.js` that creates a product with a description, reads it through `GET /catalog/:id`, edits only its description as owner, and asserts the other product fields remain unchanged. Also assert omitted descriptions default to `''`, descriptions longer than 2,000 characters return 400, invalid UUIDs return 400, inactive products return 404, and cashier updates return 403.

- [ ] **Step 2: Run the test against an isolated test database**

Create `src_alfiamart_test` with the local PostgreSQL credentials from `backend/.env`. From `D:\Dicoding\Capstone\backend`, set `$env:DATABASE_URL` to `postgres://postgres:<local-password>@127.0.0.1:5432/src_alfiamart_test`, then run `npm.cmd test`.

Expected: the new assertions fail because the description column, validation, and public detail endpoint are not implemented. Never point this integration suite at the development database: `api.test.js` truncates its tables.

- [ ] **Step 3: Implement the schema and API**

Add `description TEXT NOT NULL DEFAULT ''` idempotently to `db/schema.sql`. Add the optional 2,000-character description to `productCreateSchema` (default `''`) and `productUpdateSchema`. Include it in product queries and create/update SQL. Add public `GET /catalog/:id` using `idParam`; return active products only and use the repository's existing not-found error for missing/inactive products.

- [ ] **Step 4: Run API tests**

Run: `npm.cmd test` from `backend` with `DATABASE_URL` still pointing at the isolated test database.

Expected: all API tests pass, including the new description, role, validation, and active-product cases.

- [ ] **Step 5: Commit the backend task**

```bash
git add db/schema.sql backend/src/schemas.js backend/src/routes/products.js backend/test/api.test.js
git commit -m "feat: add product descriptions and public detail API" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

### Task 2: Owner Description Editing

**Files:**
- Modify: `frontend/src/components/ProductForm.jsx`

**Interfaces:**
- Consumes: Task 1 product create/update API field `description`.
- Produces: Existing owner add/edit form submits a description and includes edits in its current review-before-save flow.

- [ ] **Step 1: Add description state and input**

Initialize the form from `product.description ?? ''`; add an optional multiline description input for both create and edit; include `description` in the existing change labels and submit body.

- [ ] **Step 2: Verify form integration**

Run: `npm.cmd run build` from `frontend`.

Expected: Vite build succeeds without JSX or bundling errors. Confirm through the UI that creating a product accepts a description and editing a description shows it in the existing review step while other fields remain unchanged.

- [ ] **Step 3: Commit the owner form task**

```bash
git add frontend/src/components/ProductForm.jsx
git commit -m "feat: let owners edit product descriptions" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

### Task 3: Public Detail Page and Catalog Navigation

**Files:**
- Create: `frontend/src/pages/DetailKatalog.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/pages/Katalog.jsx`
- Modify: `README.md`

**Interfaces:**
- Consumes: Task 1 `GET /catalog/:id`.
- Produces: Public route `/katalog/:id`; every product card is a semantic link to its detail page.

- [ ] **Step 1: Implement the public detail page and route**

Create `DetailKatalog` to read the product ID from React Router params and fetch `/catalog/:id`. Render loading, API error/not-found, product name, SKU, category, unit, price, description, and a link back to `/katalog`. For an empty description, show a neutral “Deskripsi belum ditambahkan.” state without inventing product copy. Add the public `/katalog/:id` route in `App.jsx`.

- [ ] **Step 2: Make whole catalog cards navigable**

In `Katalog.jsx`, wrap the existing card content in a React Router `Link` to `/katalog/${p.id}` and preserve the current card styling, search, category filtering, and pagination.

- [ ] **Step 3: Update product documentation**

Update the README catalog description to mention public product details and owner-maintained descriptions; keep the browse-only/customer versus cashier-checkout distinction clear.

- [ ] **Step 4: Verify frontend build and browser flow**

Run: `npm.cmd run build` from `frontend`.

Expected: build succeeds. With backend and frontend running, click the image placeholder, product name, and remaining card area; each opens the matching detail page. Verify back navigation, direct URL load/refresh, empty description, and not-found state. Confirm public catalog has no purchase controls.

- [ ] **Step 5: Commit the detail page task**

```bash
git add frontend/src/pages/DetailKatalog.jsx frontend/src/App.jsx frontend/src/pages/Katalog.jsx README.md
git commit -m "feat: add public product detail pages" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

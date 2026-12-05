# Transaction History Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add branch-scoped transaction history for cashiers and full transaction management for owners without breaking stock accounting or offline checkout.

**Architecture:** Persist cashier branch assignments and a branch snapshot on each transaction. Enforce all branch and role rules in the API, perform stock adjustments atomically with edits/cancellations, then add a shared history page and branch-aware POS flows.

**Tech Stack:** PostgreSQL, Express/Node.js, Joi, React, React Router, IndexedDB, Node's built-in test runner.

**Spec:** `docs/superpowers/specs/2026-12-05-transaction-history-design.md`

## Global Constraints

- Valid branch values are `alfiamart1` and `alfiamart2`; owner accounts have no assigned branch.
- Cashiers can view their assigned branch's transactions and create only for that branch; only owners can edit or cancel.
- A transaction's recorded branch is immutable.
- Editing recalculates line subtotals and total on the server and adjusts branch stock atomically; insufficient stock rejects the entire edit.
- Cancellation is terminal, restores stock once, and remains visible in history. The local default export excludes it; downstream summaries inherit that only if they consume the default export.
- Owner-created POS transactions require a selected branch, which must persist through offline synchronization.
- Regular exports exclude cancelled transactions; detailed audit exports include them only when explicitly requested.
- Do not add a dependency or account-management interface. Keep backend tests pointed at the dedicated test database, never the application database.

## Review Focus

- A legacy cashier account without a username and its old transactions must migrate to `alfiamart1`; `alfiamartdua` must migrate to `alfiamart2`. Pin this with the schema-rerun migration test in Task 1.
- A cashier forging another branch in a single or batch create request must not write a transaction or decrement that branch's stock. Pin this in Task 2.
- An edit that changes multiple products and runs out of stock partway through must preserve the original transaction and all stock. Pin this with the rollback test in Task 2.
- Repeating cancellation or editing an already cancelled transaction must not restore stock twice or change its details. Pin this in Task 2.
- An owner offline batch containing entries for both branches must preserve each branch, while default exports omit cancelled entries. Pin this in Tasks 2 and 3. The `/summaries` route delegates to an external AI service, so this repository cannot guarantee that service's aggregation unless it consumes the default export.

---

### Task 1: Persist Branch Assignments

**Files:**
- Modify: `db/schema.sql`
- Modify: `backend/scripts/seed.js`
- Modify: `backend/src/routes/auth.js`
- Modify: `backend/src/middleware/auth.js`
- Modify: `backend/src/routes/transactions.js`
- Test: `backend/test/api.test.js`

**Interfaces:**
- Produces `users.branch` (`alfiamart1`, `alfiamart2`, or `NULL` for owners), required `transactions.branch` snapshots, and nullable `cancelled_at`/`cancelled_by` metadata.
- Produces `req.user.branch` and a `branch` field in both `/auth/login` and `/auth/me` user payloads.
- Existing branch-2 cashier username `alfiamartdua` maps to `alfiamart2`; other legacy cashiers map to `alfiamart1`; legacy owner transactions map to `alfiamart1`.

- [ ] **Step 1: Write failing auth, migration, and transaction snapshot tests**

Add tests named `auth returns assigned branch for cashiers and null for owners` and `schema rerun backfills legacy account and transaction branches`. Also assert that the existing successful cashier transaction response contains its `alfiamart1` branch. Verify both branch values, the owner `null`, and that a second schema run preserves migrated branch snapshots.

- [ ] **Step 2: Run the targeted tests and verify the expected failures**

Run from `backend`: `node --test test/api.test.js`

Expected: the branch payload assertions fail because branch is not persisted or returned yet. Use only the dedicated test database configured for the backend tests.

- [ ] **Step 3: Add idempotent branch and cancellation migration and seed assignments**

Add checked branch columns and cancellation metadata, backfill existing users and transactions before enforcing cashier/transaction constraints, and give both seeded cashiers explicit branch values.

- [ ] **Step 4: Return and persist the authenticated branch**

Include branch in the JWT and user response; map it onto `req.user.branch` in `requireAuth`. Persist that branch in new cashier transactions and use it to choose the stock column. Until Task 2 adds required owner branch input, preserve the current owner POS default of `alfiamart1`.

- [ ] **Step 5: Run the targeted tests**

Run from `backend`: `node --test test/api.test.js`

Expected: branch auth, schema backfill, and existing transaction tests pass without null-branch inserts.

- [ ] **Step 6: Commit the branch identity slice**

Stage the approved design/plan and Task 1 files, then commit without a Copilot co-author trailer:

```powershell
git add db/schema.sql backend/scripts/seed.js backend/src/routes/auth.js backend/src/middleware/auth.js backend/src/routes/transactions.js backend/test/api.test.js docs/superpowers/specs/2026-12-05-transaction-history-design.md docs/superpowers/plans/2026-12-05-transaction-history.md
git commit -m "fix(branch): persist branch assignments"
```

### Task 2: Add Branch-Scoped Transaction APIs and Mutations

**Files:**
- Modify: `backend/src/schemas.js`
- Modify: `backend/src/routes/transactions.js`
- Test: `backend/test/api.test.js`

**Interfaces:**
- `GET /transactions?from=&to=&page=&limit=&branch=`: owners may filter either branch; cashiers always receive all records for `req.user.branch`.
- `GET /transactions/:id`: owner or same-branch cashier only.
- `POST /transactions` and `POST /transactions/batch`: cashier branch comes from `req.user.branch`; each owner transaction must provide a valid `branch`.
- `PUT /transactions/:id`: owner-only complete replacement of `payment_method`, `occurred_at`, and `items` (including product, quantity, and unit price); branch is immutable.
- `DELETE /transactions/:id`: owner-only terminal soft cancellation; repeated calls return the existing cancelled state without changing stock again.

- [ ] **Step 1: Write failing authorization and stock-integrity tests**

Add tests named `cashier create and history are restricted to assigned branch`, `owner can filter history and read either branch`, `owner edit adjusts stock and recalculates total`, `insufficient stock rolls back edit`, and `cancellation restores stock once and blocks later edits`. Assert no cross-branch writes, exact stock balances, unchanged transaction contents after a rejected edit, and no second stock restoration.

- [ ] **Step 2: Run the targeted tests and verify they fail for missing behavior**

Run from `backend`: `node --test test/api.test.js`

Expected: new route and branch-scope assertions fail before implementation.

- [ ] **Step 3: Add validated branch and full-edit schemas**

Validate branch values, payment method, occurred time, and item product/quantity/unit-price fields. Require the complete editable transaction shape for `PUT`; do not accept branch changes.

- [ ] **Step 4: Enforce branch access in create, list, and detail handlers**

Derive cashier branch only from `req.user.branch`; require owner branch on each single or batch transaction; scope cashier list/detail queries to the assigned branch. Keep batch results isolated per transaction.

- [ ] **Step 5: Implement atomic owner edit and cancellation**

Lock the transaction and affected product rows; restore old quantities and apply replacement quantities within the same database transaction. Recompute subtotals and total on the server, reject insufficient stock without partial writes, and persist cancellation metadata while restoring the recorded branch's stock once.

- [ ] **Step 6: Run the targeted tests**

Run from `backend`: `node --test test/api.test.js`

Expected: all new access, branch, edit, rollback, and cancellation tests pass.

- [ ] **Step 7: Commit the transaction API slice**

```powershell
git add backend/src/schemas.js backend/src/routes/transactions.js backend/test/api.test.js
git commit -m "feat(transactions): add owner history controls"
```

### Task 3: Keep Exports and Sales Measures Cancellation-Aware

**Files:**
- Modify: `backend/src/routes/exports.js`
- Test: `backend/test/api.test.js`

**Interfaces:**
- `GET /export/transactions` omits cancelled transactions by default and reports the stored transaction branch.
- `GET /export/transactions?include_cancelled=true` includes cancelled line items and cancellation status/metadata for audit.
- `/summaries` forwards to an external AI service. This repository guarantees only that its regular transaction export omits cancelled rows; downstream summary exclusion depends on that service consuming this export.

- [ ] **Step 1: Write failing export tests**

Add `exports omit cancelled transactions by default and expose them for audit`; assert the default response omits a cancelled sale and `include_cancelled=true` includes it with branch and cancellation fields.

- [ ] **Step 2: Run the targeted test and verify it fails**

Run from `backend`: `node --test test/api.test.js`

Expected: the export assertions fail because cancellation state is not represented or filtered.

- [ ] **Step 3: Add validated cancellation-aware export behavior**

Filter cancelled rows by default, include them only when explicitly requested, and select the transaction's stored branch and cancellation metadata rather than deriving branch from username.

- [ ] **Step 4: Run backend integration tests**

Run from `backend`: `npm test`

Expected: all API tests pass, including the default and audit export cases. Confirm `DATABASE_URL` targets the test database.

- [ ] **Step 5: Commit cancellation-aware exports**

```powershell
git add backend/src/routes/exports.js backend/test/api.test.js
git commit -m "fix(exports): exclude cancelled transactions"
```

### Task 4: Add Owner and Cashier Transaction History UI

**Files:**
- Create: `frontend/src/pages/TransactionHistory.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/components/Layout.jsx`

**Interfaces:**
- Route: `/riwayat-transaksi`, available to `owner` and `kasir`.
- The page consumes the Task 2 list/detail APIs. Cashiers see same-branch history read-only; owners can filter by branch, edit full transaction details, and cancel with confirmation.
- Cancelled rows remain visible with a cancellation status; edit/cancel controls are unavailable for cancelled rows.

- [ ] **Step 1: Implement the paginated history page**

Add date filters and pagination using existing API query conventions. Render transaction date, branch, cashier, payment, total, and status; open details from the detail endpoint.

- [ ] **Step 2: Add role-aware edit and cancellation controls**

Allow owners to add/remove/change items, quantities, unit prices, payment method, and occurred time; submit the complete replacement with `PUT`. Confirm cancellation before `DELETE`. Render cashier details without mutation controls.

- [ ] **Step 3: Register the route and navigation**

Expose `/riwayat-transaksi` to both roles and add a navigation item without changing existing role restrictions.

- [ ] **Step 4: Build the frontend**

Run from `frontend`: `npm run build`

Expected: Vite build succeeds without errors.

- [ ] **Step 5: Commit the history interface**

```powershell
git add frontend/src/pages/TransactionHistory.jsx frontend/src/App.jsx frontend/src/components/Layout.jsx
git commit -m "feat(ui): add transaction history page"
```

### Task 5: Make POS and Offline Sync Branch-Aware

**Files:**
- Modify: `frontend/src/pages/Kasir.jsx`
- Modify: `frontend/src/pages/StokCabang.jsx`
- Modify: `frontend/src/offline/sync.js`
- Test: `backend/test/api.test.js`

**Interfaces:**
- Cashier POS and stock views use `user.branch`, not username checks.
- Owner POS presents a branch choice; selected branch controls available stock and is saved on each outbox entry.
- `syncOutbox()` forwards each queued entry's optional `branch` to the batch API; cashier branch remains server-derived.

- [ ] **Step 1: Add a mixed-branch owner batch test**

Add `owner batch accepts per-transaction branches while cashier batch ignores spoofed branches`; assert each owner transaction snapshots its supplied branch and cashier entries remain assigned to the authenticated branch.

- [ ] **Step 2: Run the targeted test and verify it fails**

Run from `backend`: `node --test test/api.test.js`

Expected: owner batch entries cannot yet preserve per-transaction branch selection.

- [ ] **Step 3: Update POS and stock screens to use the account branch**

Use the authenticated branch for cashier stock display and checkout validation. Add an owner branch selector, require a selection before checkout, and store it with queued owner transactions.

- [ ] **Step 4: Forward queued branch values during offline synchronization**

Include the optional branch in each mapped batch entry. Preserve cashier entries without a branch so the server always derives their assigned branch.

- [ ] **Step 5: Run the backend suite and build the frontend**

Run from `backend`: `npm test`, then from `frontend`: `npm run build`.

Expected: backend tests pass, including mixed-branch batch and spoofing checks; Vite build succeeds.

- [ ] **Step 6: Manually verify role flows**

Run the app with owner, branch-1 cashier, and branch-2 cashier accounts. Verify owner branch selection works online and after queueing offline; each cashier sees and sells against only the assigned branch; both roles can open history; only owner controls are actionable.

- [ ] **Step 7: Commit branch-aware POS and sync**

```powershell
git add frontend/src/pages/Kasir.jsx frontend/src/pages/StokCabang.jsx frontend/src/offline/sync.js backend/test/api.test.js
git commit -m "fix(pos): bind sales to assigned branches"
```

## Completion Check

- Run `npm test` from `backend` against the dedicated test database.
- Run `npm run build` from `frontend`.
- Confirm owner and cashier permissions at both API and UI layers.
- Confirm every stock update, edit, and cancellation is atomic and branch-scoped.

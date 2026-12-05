# Transaction History and Branch Access Design

## Intent

Add a transaction-history workflow for owners and cashiers while enforcing
branch-scoped cashier access. Owners can review, edit, and cancel transactions.
Cashiers can create transactions only for their assigned branch and can view
all transaction history for that branch.

## Goals

- Record each cashier's branch explicitly and snapshot that branch on each
  transaction.
- Let cashiers create sales only for their assigned branch, including when
  transactions are synchronized from the offline outbox.
- Let cashiers read all transactions for their branch, without edit or cancel
  access.
- Let owners view and filter transactions across both branches, edit every
  transaction detail, and cancel transactions.
- Keep stock and transaction totals consistent after edits and cancellations.
  Exclude cancelled sales from the local default export; downstream summaries
  must consume that export to inherit the exclusion.
- Keep owner POS usable by requiring a branch choice for each owner-created
  transaction.

## Non-goals

- Adding user/account management or a general branch-management interface.
- Changing the existing cashier checkout flow beyond identifying branch for
  owner-created sales.
- Adding a new payment method or altering the existing offline-first checkout
  contract beyond preserving the selected branch for owner-created offline
  sales.

## Anti-goals

- Relying on frontend-only checks for authorization.
- Allowing a cashier to submit or alter a branch identifier to bypass their
  assigned branch.
- Permanently deleting a transaction or erasing its cancellation status.
- Including cancelled sales in revenue or sales-count aggregates.

## Current behavior and constraints

- `backend/src/routes/transactions.js` creates sales and decrements stock using
  a username check for `alfiamartdua`; other cashiers are treated as branch 1.
- Transactions do not store their branch. `backend/src/routes/exports.js`
  derives branch from the current cashier username.
- Products already store separate `stock_alfiamart1` and
  `stock_alfiamart2` balances, with `stock` representing their sum.
- Cashiers can list only their own transactions today. Owners can list all.
  There is no owner edit/cancel API or transaction-history page.
- The local `/summaries` route forwards to a separately configured AI service;
  this repository does not calculate sales summaries itself.
- `frontend/src/pages/Kasir.jsx` stores transactions in IndexedDB before
  sending them through `POST /transactions/batch`.
- Owners currently have access to the POS, so an owner-created sale needs an
  explicit branch.
- Transaction items contain product, price, quantity, and subtotal snapshots;
  transaction totals are computed by the server.

## Approaches considered

1. **Explicit branch assignment and transaction snapshot (selected).**
   Add a branch value to cashier accounts and transactions. Backfill existing
   accounts from the current username convention, preserving the existing
   branch-1 default for legacy cashiers. Server authorization uses the
   authenticated account's branch, while each transaction keeps the branch
   where it was recorded. This requires a migration and coordinated API/UI
   updates, but does not make access or historical reporting depend on mutable
   usernames.
2. **Continue inferring branch from username.**
   This is a smaller change, but does not reliably support legacy or future
   usernames and leaves historical branch reporting dependent on current
   account data. It was not selected.

## Decisions

- Use the existing two branches, represented explicitly as `alfiamart1` and
  `alfiamart2`; owner accounts have no assigned branch.
- Backfill current branch-2 cashier accounts from the existing username
  `alfiamartdua`. Existing branch-1 and legacy cashier accounts map to
  `alfiamart1`, matching current behavior.
- Cashiers can view every transaction in their assigned branch, but can only
  create transactions; owner-only APIs enforce edit and cancellation.
- Owners can view and filter both branches, edit all transaction details
  (add/remove/change products, quantities, unit prices, payment method, and
  occurred time), and cancel transactions. Branch is not an editable
  transaction detail.
- Editing recalculates subtotals and total on the server. In one database
  transaction, restore the original item quantities to the transaction's
  recorded branch and apply the edited quantities, including added or removed
  products. Reject the edit if the resulting stock would be insufficient; do
  not partially apply changes.
- The recorded branch is immutable after creation so edits cannot silently
  move sales between branches or create implicit stock transfers.
- Cancellation is a soft cancellation: preserve the transaction and its
  items, record cancellation time and owner, and restore its quantities to the
  recorded branch atomically. Show cancelled transactions in history with a
  clear status, but exclude them from sales totals and counts.
- Cancellation is terminal: cancelled transactions cannot be edited or
  cancelled a second time. Repeated cancellation requests return the existing
  cancelled state without restoring stock again.
- Owner-created POS sales require selecting a branch. Cashier sales always use
  the branch assigned to the authenticated cashier. For offline owner sales,
  persist the selected branch in the local outbox and include it when syncing;
  the server accepts a selected branch only for owner requests.
- Each owner-created transaction in a batch carries its own selected branch;
  batch results remain reported per transaction. Cashier batch entries use
  the authenticated cashier's assigned branch and ignore client-supplied
  branch values.
- The history page is available to both roles. Cashiers see their branch's
  history read-only; owners can filter by branch and edit/cancel transactions.
- Detailed exports retain cancelled transaction items with cancellation
  status and metadata for auditability when explicitly requested; regular
  exports exclude cancelled transactions by default. A downstream summary
  consumer must use the regular export to exclude cancelled sales; this
  repository cannot guarantee behavior inside the external AI service.

## Proposed implementation boundaries

- Database migration: nullable branch for owners, required branch for cashiers,
  branch snapshot for transactions, and cancellation metadata.
- Authentication responses: include the assigned branch so the frontend can
  render branch-aware controls.
- Transaction APIs: branch-scoped listing and detail access, owner-only edit
  and cancellation endpoints, server-derived cashier branch on single and
  batch create, owner-selected branch on owner create.
- Owner and cashier interface: add transaction-history navigation and page;
  show read-only details to cashiers and edit/cancel controls to owners. Use
  the authenticated branch value instead of username conventions in POS and
  branch-stock views.
- POS and offline sync: require an owner branch selection and preserve it in
  queued offline transactions.
- Aggregations and exports: use the transaction's stored branch and omit
  cancelled transactions from sales measures while retaining them in detailed
  audit exports when explicitly requested.
- Tests: verify role and branch boundaries, migration/backfill, stock effects
  for edits/cancellation, offline branch handling, and cancellation treatment
  in local exports. Confirm downstream summary consumers use the regular
  export if their behavior is in scope.

## Builder decisions

- Choose field/table naming and migration mechanics consistent with the
  existing PostgreSQL schema.
- Keep transaction mutations, stock adjustments, and cancellation metadata in
  atomic database transactions.
- Reuse existing pagination, validation, modal, toast, and offline-sync
  patterns where appropriate.

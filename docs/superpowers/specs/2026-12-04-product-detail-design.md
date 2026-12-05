# Product Detail Page Design

## Intent

Let public catalog visitors open a product detail page by clicking anywhere on its card. The detail page provides a product description maintained by the owner, while keeping the website's existing catalog, owner, and cashier roles unchanged.

## Goals

- Make each public product card, including its image placeholder and name, navigate to `/katalog/:id`.
- Show a product's name, SKU, category, unit, price, and owner-written description.
- Let the owner add products and add or edit their descriptions from the existing product form.
- Persist description changes independently so other product fields remain unchanged.
- Keep the public catalog browse-only; product details do not add a purchase flow.
- Preserve owner product and stock management.
- Preserve cashier checkout, including its offline-first behavior.

## Non-goals

- Product image upload or image URL management.
- Showing branch stock on the public detail page.
- Adding descriptions to CSV imports.
- Customer cart, ordering, payment, or checkout.
- Changes to cashier checkout or offline synchronization.
- Changes to owner stock-management behavior beyond adding the description field.

## Approaches

1. Reuse existing product fields only. This avoids schema and admin changes, but cannot provide owner-written product information because no description field exists.
2. Add a product description field and expose it on a public detail route. This requires a small database/API/admin-form change, but supports the requested editable description. **Selected:** approach 2.

## Design

- Add a `description` text field with an empty default for existing and newly created products; limit input to 2,000 characters.
- Include the field in product create/update validation and API responses. Updating it changes only the description.
- Add an optional description input to the owner product form and include changes in the existing review-before-save flow.
- Add a public `GET /catalog/:id` endpoint that returns active products only.
- Render a detail page at `/katalog/:id`; make the whole catalog card a link to it. Include a way back to the catalog.
- Existing products start with an empty description until the owner fills it. The page handles empty descriptions without showing placeholder prose.
- Public visitors can browse details only; purchases continue to be recorded by cashiers through the existing checkout flow.
- The cashier's existing offline checkout and synchronization remain unchanged.

## Constraints and verification

- Preserve the current public catalog list, filtering, and pagination.
- Use the existing React Router, Express, PostgreSQL, and styling patterns.
- Verify the schema update is safe to rerun, descriptions persist on create/update, inactive products are not publicly accessible, and the frontend builds.

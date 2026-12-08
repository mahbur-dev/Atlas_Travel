# Roles & Permissions Matrix

**Project:** Atlas — International Travel Package Marketplace
**Document ID:** RBAC-001
**Phase:** 00 — Planning & Architecture
**Status:** Approved for Phase 01 planning
**Version:** 1.1
**Last updated:** 2026-11-27
**Revision:** 1.1 — adds `PRICING_MANAGER`, costing/margin permissions, room inventory permissions, hotel capabilities
**Related:** `SECURITY.md`, `BUSINESS_RULES.md` §10, `ARCHITECTURE.md` §6, `UI_UX_SPECIFICATION.md` §9

---

## 1. Authorisation model

Atlas uses **three layers**, and every layer is required. Relying on any one alone is a
security defect.

| Layer | Question | Mechanism |
|---|---|---|
| L1 — Role | "May this kind of user do this kind of thing?" | Django `Group` + `Permission` |
| L2 — Object scope | "May this user do it to *this* row?" | Selector scoping + object permission checks |
| L3 — Field/state | "Is this action legal right now?" | Service guards (`BOOKING_WORKFLOW.md` §5) |

**No parallel `Role` table.** Roles are Django groups, defined in code
(`apps/accounts/roles.py`) and materialised by an idempotent `sync_roles` management
command. A second role table would drift from `Group`/`Permission` and is rejected
(`DECISIONS.md` ADR-009).

---

## 2. Role catalogue

### 2.1 Internal staff

| Code | Role | Intent | Scope |
|---|---|---|---|
| `SUPER_ADMIN` | Super Admin | Platform owner. Everything, including settings and role assignment. | Global |
| `ADMIN` | Admin | Full operational control except irreversible platform settings | Global |
| `CONTENT_MANAGER` | Content Manager | Destinations, CMS, blog, galleries, SEO, reviews moderation | Global content |
| `INVENTORY_MANAGER` | Inventory Manager | Suppliers, hotels, rooms, rates, meals, transport, guides, activities | Global inventory |
| `PACKAGE_MANAGER` | Package Manager | Package composition, versions, publication, availability | Global packages |
| `PRICING_MANAGER` | Pricing Manager | Cost sheets, markup, selling prices, B2B floors, margin approval | Global pricing |
| `BOOKING_MANAGER` | Booking Manager | Quotes, bookings, travellers, cancellations | Global bookings |
| `FINANCE_MANAGER` | Finance Manager | Payments, verification, refunds, invoices, ledger, agency accounts | Global finance |

### 2.2 Customer-side

| Code | Role | Intent |
|---|---|---|
| `CUSTOMER` | Customer (B2C) | Browse, book, pay, manage own trips and reviews |
| `AGENCY_OWNER` | Agency Owner | Full control of the agency account and its members |
| `AGENCY_MANAGER` | Agency Manager | Book, quote, manage agency customers; no bank or ownership changes |
| `AGENCY_AGENT` | Agency Agent | Create bookings under a per-booking limit; no financials |
| `AGENCY_FINANCE` | Agency Finance | Ledger, statements, payments; no booking creation |

A user has exactly one **primary** role group. Staff users may hold more than one staff
group (e.g. `PACKAGE_MANAGER` + `CONTENT_MANAGER`), but never a customer or agency role at
the same time.

---

## 3. Permission codenames

Django defaults are used where they fit: `<app>.view_<model>`, `<app>.add_<model>`,
`<app>.change_<model>`, `<app>.delete_<model>`.

**Custom permissions** (declared in each model's `Meta.permissions`):

| Codename | Grants |
|---|---|
| `packages.publish_package` | Publish a package version |
| `packages.archive_package` | Archive/unpublish a package |
| `packages.manage_availability` | Create/edit departures and capacity |
| `pricing.manage_price_book` | Create/edit price books and rules |
| `pricing.override_price_floor` | Allow `sell_amount < cost_amount` |
| `pricing.manage_commissions` | Create/edit commission rules |
| `pricing.manage_coupons` | Create/edit coupons |
| `pricing.view_cost_breakdown` | Read a package's component costs and margin |
| `pricing.override_component_cost` | Override a single component's cost |
| `pricing.override_total_cost` | Override the total package cost |
| `pricing.set_markup` | Set markup and margin target |
| `pricing.set_selling_price` | Set the B2C selling price and B2B floor |
| `pricing.approve_pricing` | Approve a cost sheet and price for publication |
| `pricing.view_margin` | See expected gross profit and margin |
| `pricing.approve_negative_margin` | Publish a thin or negative margin with a written reason |
| `inventory.manage_room_inventory` | Change room totals, blocks and stop-sell |
| `inventory.manage_allotment` | Create, extend and release room allotments |
| `bookings.create_hotel_booking` | Create a hotel booking on behalf of a customer |
| `bookings.override_inventory_guard` | Confirm without a room reservation (audited, staff only) |
| `bookings.override_payment_guard` | Confirm with partial payment (audited) |
| `bookings.approve_cancellation` | Approve a cancellation |
| `bookings.extend_expiry` | Extend a booking's payment window |
| `bookings.view_internal_notes` | Read internal staff notes |
| `payments.verify_manual_payment` | Verify a manual payment |
| `payments.approve_refund` | Approve a refund |
| `payments.export_financials` | Export financial data |
| `partners.approve_agency` | Approve/register an agency |
| `partners.manage_credit` | Change credit limits and terms |
| `partners.view_agency_ledger` | Read any agency ledger |
| `cms.publish_content` | Publish pages and blog posts |
| `cms.moderate_reviews` | Approve/hide reviews |
| `reviews.view_moderation_queue` | Access the moderation queue |
| `core.view_audit_log` | Read the audit trail |
| `core.manage_settings` | Edit site settings |
| `core.export_data` | Bulk exports of any business data |

> The codenames above are indicative of *capability*, not of final spelling. Phase 01 must
> freeze the exact strings in `apps/accounts/permissions.py` and generate the matrix test
> from that single source.

---

## 4. Internal staff matrix

Legend: **F** full (view/add/change/delete) · **W** write (add/change, no delete) ·
**R** read only · **A** approve/verify action · **—** no access

| Domain | SUPER_ADMIN | ADMIN | CONTENT | INVENTORY | PACKAGE | PRICING | BOOKING | FINANCE |
|---|---|---|---|---|---|---|---|---|
| Countries / regions / cities / destinations | F | F | W | R | R | R | R | R |
| Attractions | F | F | W | W | R | R | R | — |
| Suppliers | F | F | — | F | R | R | R | R |
| Hotels / room types / rates | F | F | R | F | R | R | R | R |
| Hotel facilities / amenities | F | F | R | F | R | — | R | — |
| Room inventory ledger (totals, blocks, stop-sell) | F | F | — | F | R | — | R | — |
| Room allotments | F | F | — | F | F | — | R | — |
| Meal plans / meal packages / restaurants | F | F | R | F | R | — | R | — |
| Transport / transfers / guides | F | F | — | F | R | — | R | — |
| Activities / schedules | F | F | R | F | R | — | R | — |
| Packages (compose) | F | F | R | R | F | R | R | — |
| Publish / archive package | A | A | — | — | A | A | — | — |
| Availability / departures | F | F | — | — | F | R | R | R |
| Price books / rules | F | F | — | R | R | F | R | R |
| Cost sheet / component costs | F | R | — | R | W | F | — | R |
| Cost overrides (component, total) | A | — | — | — | — | A | — | — |
| Markup / selling price / B2B floor | A | — | — | — | — | F | — | R |
| Approve pricing and margin | A | A | — | — | — | A | — | R |
| Commissions | F | F | — | — | R | R | — | A |
| Coupons | F | F | — | — | R | W | R | A |
| Tax rules | F | F | — | — | — | R | — | F |
| Quote requests / quotes | F | F | — | — | R | R | F | R |
| Bookings | F | F | — | — | R | R | F | R |
| Cancellations (approve) | A | A | — | — | — | — | A | R |
| Traveller PII (unmasked) | R | R | — | — | — | — | R | R |
| Payments (verify) | A | A | — | — | — | — | R | A |
| Refunds (approve) | A | A | — | — | — | — | R | A |
| Invoices | F | F | — | — | — | R | R | F |
| Ledger | R | R | — | — | — | — | — | F |
| Agencies (approve, credit) | A | A | — | — | — | — | R | A |
| Agency ledgers | R | R | — | — | — | — | — | F |
| CMS pages / blog / galleries | F | F | F | — | R | — | — | — |
| Menus / banners / settings | F | F | W | — | — | — | — | — |
| Reviews moderation | A | A | A | — | R | — | — | — |
| Notification templates | F | F | W | — | — | — | — | — |
| Analytics dashboards | R | R | R | R | R | R | R | R |
| Exports (PII) | A | A | — | — | — | — | R | A |
| Audit log | R | R | — | — | — | R | — | R |
| Role / user management | F | R | — | — | — | — | — | — |

### 4.1 Segregation of duties (mandatory)

| Action | Must not be performed by the same person |
|---|---|
| Refund approval vs refund request | Requester ≠ approver |
| Manual payment verification vs booking creation | Verifier ≠ the user who created the booking (where identifiable) |
| Agency approval vs agency credit-limit change | Two different users |
| Package publication vs price-book authoring | Same user may draft both, but publication requires a second pair of eyes for packages above a GMV threshold (configurable) |
| Cost override vs pricing approval | The author of a cost override above the configured GMV threshold ≠ the approver |
| Selling-price override vs margin approval | A user may not approve a margin they created by overriding the price |
| Room inventory correction vs the booking that triggered it | Where identifiable, the correcting user ≠ the booking creator |

These are enforced in services, not just in policy: `Refund.approved_by != Refund.requsted_by`
is a service guard with a test.

---

## 5. B2C customer matrix

| Capability | Guest | Customer | Notes |
|---|---|---|---|
| Browse destinations, packages, blog | ✔ | ✔ | Public, cached |
| Search and filter | ✔ | ✔ | Rate limited |
| View prices | ✔ | ✔ | Includes currency switch |
| Request a quote | ✔ | ✔ | Email verified afterwards |
| Create a booking | ✔ | ✔ | Guest booking claimable later |
| Search hotel rooms by date, guests and rooms | ✔ | ✔ | Rate limited |
| Book a standalone hotel stay | ✔ | ✔ | Guest booking claimable later; same voucher/invoice path |
| View nightly hotel price breakdown | ✔ | ✔ | Never includes cost or margin |
| Pay for a booking | ✔ | ✔ | By booking reference + email |
| View own bookings | — | ✔ | Own only, scoped queryset |
| Download own invoices/vouchers | — | ✔ | Own only |
| Cancel own booking (policy) | — | ✔ | Within policy |
| Manage traveller profiles | — | ✔ | Own only |
| Write a review | — | ✔ | Only for `COMPLETED` bookings |
| Edit own review (30 days) | — | ✔ | After that, locked |
| Manage profile / password / MFA | — | ✔ | Own only |
| Delete account (anonymize) | — | ✔ | Financial rows retained |
| Access another customer's data | — | — | 404, never 403 (no enumeration) |
| Access admin or API admin | — | — | Hard blocked |

---

## 6. B2B agency matrix

Agency roles are **within** one agency. Cross-agency access is always denied, regardless of
role.

| Capability | OWNER | MANAGER | AGENT | FINANCE |
|---|---|---|---|---|
| View agency dashboard | ✔ | ✔ | ✔ | ✔ |
| View agency net rates / price list | ✔ | ✔ | ✔ | ✔ |
| Create booking for agency customer | ✔ | ✔ | ✔ (under limit) | — |
| Create hotel booking for agency customer | ✔ | ✔ | ✔ (under limit) | — |
| View agency hotel bookings | ✔ | ✔ | ✔ (own + agency, read) | ✔ |
| View room availability and agency allotments | ✔ | ✔ | ✔ | — |
| Approve booking above agent limit | ✔ | ✔ | — | — |
| View all agency bookings | ✔ | ✔ | ✔ (own + agency, read) | ✔ |
| Cancel an agency booking | ✔ | ✔ | — | — |
| Manage agency customers (CRM) | ✔ | ✔ | ✔ | — |
| Create/edit quote requests | ✔ | ✔ | ✔ | — |
| View quotes and offers | ✔ | ✔ | ✔ | — |
| Accept a quote (commit money) | ✔ | ✔ | — | — |
| View ledger / statements | ✔ | R | — | ✔ |
| Download agency invoices | ✔ | ✔ | — | ✔ |
| Request a payment / upload proof | ✔ | ✔ | — | ✔ |
| Manage agency members | ✔ | — | — | — |
| Invite / remove agents | ✔ | — | — | — |
| Edit agency profile / bank details | ✔ | — | — | — |
| Upload KYC documents | ✔ | — | — | ✔ |
| View Atlas cost / margin | — | — | — | — |
| See another agency's anything | — | — | — | — |

**Hard rules.**

1. `AGENCY_AGENT` may only *see* bookings they created plus the agency's aggregate volume;
   they never see PII of travellers created by another agent unless they are the booking
   owner or a manager. (Configurable; default is restrictive.)
2. `AGENCY_FINANCE` can see money but cannot create or cancel a booking.
3. No agency role ever sees `cost_amount`, `margin_amount`, or Atlas internal notes.
4. Only `OWNER` can change bank details — and the change requires re-verification by Atlas
   finance before the next payment.

---

## 7. Object-level scoping (L2)

Every read path is scoped by a **selector** that receives the actor and cannot be called
without one.

```python
# apps/bookings/selectors.py  (illustrative shape, Phase 01)
def bookings_for(actor):
    qs = Booking.objects.all()
    if actor.is_superuser or actor.is_staff_member():
        return qs                      # staff scope is global
    if actor.agency_id:
        return qs.filter(agency_id=actor.agency_id)      # never from request data
    return qs.filter(customer_id=actor.id)
```

Rules:

| ID | Rule |
|---|---|
| OBJ-01 | `agency_id` is **never** taken from a request param, header or body; it is derived from `AgencyMember` |
| OBJ-02 | A missing scope raises, it never defaults to "all" |
| OBJ-03 | Object permission checks return **404** for out-of-scope rows (prevents enumeration) |
| OBJ-04 | Admin querysets for staff are unscoped; admin querysets for agency users do not exist (agencies never enter `/admin/`) |
| OBJ-05 | Bulk actions re-check scope per row, not once per request |
| OBJ-06 | Exports apply the same selector as the UI, never a raw `.all()` |
| OBJ-07 | File/document access checks ownership before issuing a signed URL |
| OBJ-08 | API list endpoints and HTML pages share the same selector (one source of truth) |

### 7.1 Test obligation

For every scoped endpoint there must be a test asserting that **agency A cannot read or
mutate agency B's row**, and that a customer cannot read another customer's booking. This is
a gate on the Phase 05 and Phase 06 acceptance criteria.

---

## 8. Sensitive actions and escalation

| Action | Who | Additional control |
|---|---|---|
| Verify manual payment | FINANCE | Proof file required; audit with `is_sensitive` |
| Approve refund | FINANCE | Requester ≠ approver |
| Confirm with partial payment | ADMIN + `bookings.override_payment_guard` | Reason required; audited |
| Override price floor | FINANCE | Reason required |
| Change agency credit limit | FINANCE + ADMIN | Two-step (request + approve) |
| Approve agency | ADMIN | KYC documents verified |
| Publish package above GMV threshold | PACKAGE + second approver | Configurable four-eyes |
| Delete/anonymize a customer | ADMIN | Reason + audited; financial rows kept |
| Export PII | FINANCE/ADMIN | Auditd; export logged with row count |
| Change site settings / roles | SUPER_ADMIN | Auditd |
| Read audit log | ADMIN/SUPER_ADMIN | Read-only, never editable |

---

## 9. Admin navigation per role (Jazzmin)

Jazzmin renders the menu from registered admins. Permissions shape what appears, but the
**landing dashboard** is role-specific:

| Role | Landing dashboard | Menu emphasis |
|---|---|---|
| SUPER_ADMIN / ADMIN | Operations overview | Everything, grouped by domain |
| CONTENT_MANAGER | Content pipeline | Destinations, CMS, blog, reviews |
| INVENTORY_MANAGER | Inventory health | Suppliers, hotels, activities, rates |
| PACKAGE_MANAGER | Catalogue pipeline | Packages, versions, departures, pricing |
| BOOKING_MANAGER | Today's queues | Quotes, bookings, cancellations |
| FINANCE_MANAGER | Money queues | Payments to verify, refunds, ledgers, invoices |
| AGENCY_* | — (portal, not admin) | n/a |

Dashboard widget specs are in `UI_UX_SPECIFICATION.md` §9.2.

---

## 10. Enforcement in Django (Phase 01 shape)

| Concern | Implementation |
|---|---|
| Role definition | `apps/accounts/roles.py` — a dict of role code → permission list |
| Role sync | `manage.py sync_roles` — idempotent create/update groups |
| Middleware role cache | `request.role_code` set by middleware from the user's groups |
| View mixin | `RoleRequiredMixin` with `required_permissions` |
| API | `DRF` permission classes: `IsStaffRole`, `IsAgencyMember`, `IsBookingOwner` |
| Templates | `{% if perms.accounts.change_booking %}` — never `{% if user.is_staff %}` |
| Admin | `has_*_permission` overrides that delegate to permissions, not to `is_superuser` checks |
| Services | Explicit `actor` argument; every sensitive service asserts the actor is allowed |

**Anti-pattern.** `if request.user.is_staff: allow` is forbidden. Staff-ness is an
authentication attribute, not an authorization.

---

## 11. Test matrix

| # | Test |
|---|---|
| P-01 | Each role's permission set matches the matrix in §4 exactly (generated test) |
| P-02 | A `CONTENT_MANAGER` cannot open a booking change page (403/302) |
| P-03 | A `FINANCE_MANAGER` cannot publish a package |
| P-04 | Agency A cannot GET agency B's booking (404) |
| P-05 | Agency A cannot POST a cancellation for agency B's booking (404) |
| P-06 | `AGENCY_AGENT` cannot view the ledger |
| P-07 | `AGENCY_AGENT` booking above limit is blocked |
| P-08 | Refund requester cannot approve their own refund |
| P-09 | Customer cannot read another customer's invoice PDF (404) |
| P-10 | Anonymous cannot reach any `/admin/` or `/partner/` URL |
| P-11 | A deactivated agency member loses access immediately (session invalidation) |
| P-12 | A suspended agency can still pay for existing bookings but cannot create new ones |

---

## 12. Open questions

| # | Question | Recommended default |
|---|---|---|
| Q-R1 | Should `AGENCY_AGENT` see all agency bookings or only their own? | Only their own, until a manager grants visibility |
| Q-R2 | Is four-eyes publication required at launch? | No; enabled by setting once volume warrants |
| Q-R3 | Can a user hold two agency memberships? | No at GA (unique constraint); revisit for groups |
| Q-R4 | Should staff roles be combinable freely? | Yes, but each action checks its own permission |
| Q-R5 | Who owns tax-rule data? | FINANCE, with ADMIN as backup |

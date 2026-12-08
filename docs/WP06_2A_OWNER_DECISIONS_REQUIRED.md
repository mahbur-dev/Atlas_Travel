# WP06.2a Owner Decisions Required

**Status:** Decision register only. No implementation authorized.

## 1. Purpose

This register records the unresolved decisions that block WP06.2a implementation. Each decision must be answered by the owner before the corresponding prerequisite or implementation work starts.

## 2. Decision register

| ID | Decision | Recommendation | Status |
|---|---|---|---|
| OD-01 | How should `ON_REQUEST` departures be handled? | Reject instant booking and route to quote request | Pending |
| OD-02 | What happens to existing pending `ON_REQUEST` bookings? | Preserve and manually review; do not auto-cancel or confirm | Pending |
| OD-03 | Should requested room counts be persisted end-to-end? | No free-form override; use discovery eligibility plus quote fallback | Pending |
| OD-04 | What is the reference timezone for package dates? | `Asia/Dhaka` business helper, UTC storage | Pending |
| OD-05 | What date-boundary rule applies to month and departure eligibility? | Use business date for "today" and calendar dates for departures | Pending |
| OD-06 | Should `start_payment` be blocked for pending `ON_REQUEST` bookings? | Yes, if OD-01 chooses enquiry-only | Pending |
| OD-07 | Should package-owned allotment be included in discovery capacity? | Yes, for the owning package version only | Pending |
| OD-08 | Should agency-owned allotment be visible in B2C discovery? | No | Pending |
| OD-09 | Should `QuoteRequest` gain a `rooms` field? | Yes, nullable | Pending |
| OD-10 | Should API contract documentation be corrected before implementation? | Yes | Pending |
| OD-11 | Should A-06-11 controls be implemented before WP06.2a? | No, separate future gate | Pending |
| OD-12 | Should rooms remain an input in WP06.2a discovery? | Yes, as an eligibility constraint | Pending |
| OD-13 | Should WP06.2a exclude packages that cannot match the requested party? | Yes | Pending |
| OD-14 | Should package variants for arbitrary room counts be opened? | No, separate work package if needed | Pending |

## 3. Detailed decisions

### OD-01: `ON_REQUEST` handling

Question: should an `ON_REQUEST` departure be bookable instantly, quote-only, or partially bookable?

Options:

1. Instant booking allowed, as the current code behaves.
2. Quote/enquiry only, as BR-AVL-06 and `PACKAGE_ENGINE.md` §9.4 require.
3. Admin-confirmed booking state with a new transition.

Recommendation: option 2 for WP06.2a. Option 3 requires a separate prerequisite and state-machine work.

### OD-02: Existing pending `ON_REQUEST` bookings

Question: what happens to bookings created under the current instant behaviour?

Options:

1. Preserve and manually review.
2. Cancel and refund.
3. Confirm through Admin after inventory check.

Recommendation: option 1. No automatic cancellation or confirmation. Any other option requires payment, refund and audit design.

### OD-03: Requested-room persistence

Question: should `rooms` become a persisted booking attribute?

Options:

1. Persist `requested_rooms` and price arbitrary room counts.
2. Use rooms as a discovery eligibility constraint and route unmatched requests to quote.
3. Remove rooms from package discovery.

Recommendation: option 2. Option 1 implies package variants and pricing changes that are not authorized by A-06-9.

### OD-04: Reference timezone

Question: which timezone should define package date eligibility and cutoffs?

Options:

1. Keep UTC globally.
2. Use a business timezone helper while retaining UTC storage.
3. Use destination time zones.

Recommendation: option 2, with `Asia/Dhaka` unless the owner specifies another business timezone.

### OD-05: Date boundary rule

Question: how should "today", month filters and departure eligibility be calculated?

Options:

1. UTC date.
2. Business date for "today"; calendar date for departures.
3. Per-destination date.

Recommendation: option 2.

### OD-06: Payment guard

Question: should payment be blocked for pending `ON_REQUEST` bookings?

Options:

1. Allow payment, as current code does.
2. Block payment until Admin confirmation.
3. Allow payment only after a quote is accepted.

Recommendation: option 2 if OD-01 chooses enquiry-only.

### OD-07: Package-owned allotment

Question: should discovery capacity include the package's own allotment?

Options:

1. Yes, add the owning package version's remaining allotment.
2. No, use only the general pool.
3. Include all package allotments.

Recommendation: option 1.

### OD-08: Agency-owned allotment in B2C discovery

Question: should B2C discovery see agency allotment?

Options:

1. No.
2. Yes, for all visitors.
3. Yes, only for authenticated agency members.

Recommendation: option 1 for public discovery.

### OD-09: Quote request rooms

Question: should `QuoteRequest` carry `rooms`?

Options:

1. Yes, nullable.
2. No, encode rooms in message text.
3. No, remove rooms from quote requests.

Recommendation: option 1 if OD-03 chooses quote fallback.

### OD-10: API contract reconciliation

Question: should unsupported package filters be corrected before implementation?

Options:

1. Correct documentation now.
2. Implement all documented filters now.
3. Remove documented filters without implementation.

Recommendation: option 1, followed by additive implementation under a separate gate.

### OD-11: A-06-11 controls

Question: should sales window, booking cutoff, minimum notice, maximum party and stop-new-booking be implemented before WP06.2a?

Options:

1. Yes, as a prerequisite.
2. No, implement as a future enhancement.
3. Implement only stop-new-booking now.

Recommendation: option 2.

### OD-12: Rooms as a discovery input

Question: should rooms remain an input?

Options:

1. Yes, as an eligibility constraint.
2. Yes, as a free-form override.
3. No.

Recommendation: option 1.

### OD-13: Package exclusion for unmatched parties

Question: should a package be excluded when the requested party cannot be represented by whole package parties?

Options:

1. Yes, exclude and offer quote.
2. Yes, exclude with no alternative.
3. No, show with a warning.

Recommendation: option 1.

### OD-14: Package variants

Question: should arbitrary room counts become package variants?

Options:

1. No.
2. Yes, as a new product capability.
3. Defer to a later owner decision.

Recommendation: option 1 for WP06.2a; option 2 only as a separate approved work package.

## 4. Decisions not required for WP06.2a

The following decisions remain pending but do not block WP06.2a unless its scope is expanded:

- A-06-2 map integration.
- A-06-3 reviews.
- A-06-4 content and SEO.
- A-06-5 retention.

## 5. Approval record

| Field | Value |
|---|---|
| Decision set approved by | Pending |
| Date | Pending |
| G2 submitted | No |
| WP06.2a authorized | No |

No implementation may start until this register is completed and G2 is explicitly approved.

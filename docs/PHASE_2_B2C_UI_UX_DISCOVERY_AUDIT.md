# Phase 2 B2C Corporate UI/UX Discovery Audit

## 1. Exact branch and HEAD
- Branch: `freebuff/phase-0-5`
- HEAD: `758c8c705c4417d44684f93eefe22a17e19ca1a2`

## 2. Complete public and customer portal page inventory

### Global and corporate pages
- `/` — Home
- `/about/` — About Atlas
- `/contact/` — Contact
- `/search/` — Unified search
- `/discover/` — Discovery
- `/dashboard/` — Customer dashboard
- `/dashboard/staff/` — Staff dashboard
- `/content-audit/` — Content audit
- Error pages: 403, 404, 500

### Public catalogue
- `/en/destinations/` and `/bn/destinations/` — Destination list
- `/en/destinations/<slug>/` — Destination detail
- `/en/packages/` — Package list
- `/en/packages/<slug>/` — Package detail
- `/en/packages/<slug>/book/` — Package booking
- `/en/hotels/` — Hotel list
- `/en/hotels/<slug>/` — Hotel detail
- `/en/hotels/<slug>/rooms/<id>/select/` — Room selection
- `/en/experiences/` namespace — Activity, experience, guide, and excursion lists and details
- `/en/guides/` — Travel guide list and detail
- `/en/transfers/` — Transfer list and detail

### Customer journey
- `/accounts/login/`, `/accounts/signup/`, `/accounts/profile/`, `/accounts/settings/`
- Password reset, verification, MFA, and WhatsApp authentication flows
- `/bookings/my/` — My Trips
- `/bookings/<reference>/` — Booking detail
- `/bookings/<reference>/pay/` — Payment
- `/quotes/request/` — Custom quotation request
- `/quotes/mine/` — My Enquiries
- `/quotes/<reference>/` — Quotation detail
- `/quotes/<reference>/accept/` — Quotation acceptance
- `/notifications/inbox/` and `/notifications/preferences/`

### Special business modules
- Modular package booking through `/packages/<slug>/book/`
- Custom quotation request and acceptance
- Multi-leg transport presentation through `/transfers/`
- Hotel room selection and stay actions
- Activity, experience, and guide booking flows

### Agency portal
- `/agencies/dashboard/`, `/agencies/bookings/`, `/agencies/kyc/`, `/agencies/statement/`

## 3. Template and CSS architecture

### Template inheritance
- `templates/base.html` is the primary layout.
- 59 templates extend a base template.
- Reusable template components are limited and mostly partials.
- Many page templates contain large, page-specific markup blocks.

### CSS architecture
- `static/css/atlas.css` (1,225 lines) defines design tokens, base typography, layout, components, and responsive rules.
- `static/css/atlas-ui.css` (708 lines) is a second design layer loaded after `atlas.css`.
- Bootstrap 5 is loaded from `static/vendor/bootstrap.min.css`.
- `static/css/atlas-fonts.css` loads local font files.
- `static/css/admin.css` is separate and not part of the public UI.

### JavaScript architecture
- `static/js/atlas.js` (672 lines) contains progressive enhancements.
- Bootstrap bundle provides dropdowns, offcanvas, alerts, and form behavior.
- HTMX is used for partial interactions.
- Alpine.js is loaded with `defer`.
- Search autocomplete and unified hero search are implemented in vanilla JavaScript.

### Assets
- Local fonts: Newsreader and Noto Sans Bengali.
- Local travel imagery in JPG and WebP.
- Favicon, Apple touch icon, and default Open Graph image.

## 4. Existing reusable components
- Header and footer in `templates/base.html`
- Mobile navigation drawer in `templates/base.html`
- Account navigation partial: `templates/partials/_account_nav.html`
- Pagination partial: `templates/partials/pagination.html`
- Plate component: `templates/partials/_plate.html`
- Destination card: `templates/destinations/_card.html`
- Hero content partial: `templates/destinations/_hero_content.html`
- Guide card: `templates/cms/partials/guide_card.html`
- Hero background partial: `templates/core/_hero_bg.html`

## 5. Page-by-page UI/UX assessment

### Home
- Strength: Clear hero, search, and editorial sections.
- Gap: The page relies on many bespoke sections. Consistency across cards and spacing can be improved.

### Destinations, packages, hotels, and experiences
- Strength: Shared card and plate concepts exist.
- Gap: Each module has its own list and detail structure. Visual hierarchy and spacing are not fully aligned.

### Detail pages
- Strength: Rich content and SEO-aware metadata.
- Gap: Detail layouts vary. Image, price, booking, and trust information are not presented in a single consistent pattern.

### Booking and payment
- Strength: Functional flows exist.
- Gap: Forms and payment screens need stronger visual grouping, progress indication, and error clarity.

### Customer dashboard and portal
- Strength: Account shell exists with navigation.
- Gap: Portal pages need more consistent card, table, and empty-state treatment.

### Authentication
- Strength: Auth shell exists.
- Gap: Social proof and trust content in the aside can feel generic. Form spacing and error states need refinement.

### Corporate pages
- Strength: About and contact pages exist.
- Gap: These pages need stronger editorial layout and brand storytelling.

## 6. Mobile and responsive assessment
- Responsive breakpoints are defined at 1599.98px, 1199.98px, 991.98px, 767.98px, 575.98px, and 479.98px.
- Mobile navigation uses a Bootstrap offcanvas drawer.
- The header adapts by hiding search and some actions on small screens.
- Account navigation becomes horizontally scrollable on small screens.
- Some layouts use fixed grids and aspect ratios that may need review on very small screens.
- The responsive system is extensive but split across two CSS files.

## 7. Accessibility and performance findings

### Accessibility
- Skip link is present.
- Focus-visible styles are defined.
- ARIA attributes are used in navigation, search, and form controls.
- Reduced-motion support is present.
- Some text contrast and heading order should be reviewed page by page.

### Performance
- Two large CSS files are loaded on every page.
- Bootstrap, HTMX, and Alpine are loaded globally.
- Local fonts are preloaded selectively.
- Images include WebP alternatives, but usage should be audited page by page.
- Autocomplete and unified search add JavaScript complexity.

## 8. Bootstrap and Tailwind compatibility findings
- Bootstrap 5 is already the component framework.
- Tailwind CSS is not installed or used.
- No Tailwind utility classes are present.
- Recommendation: Do not introduce Tailwind. Continue with Bootstrap 5 plus the existing custom CSS layer.
- Recommendation: Avoid mixing Bootstrap utility classes with custom utility classes unless the custom class is clearly named with an `atlas-` prefix.
- Recommendation: Keep design tokens in CSS custom properties so components can be restyled without framework conflicts.

## 9. Existing functionality that must be preserved
- Bilingual English and Bangla routing and language switching.
- SEO metadata, canonical URLs, hreflang, sitemaps, and structured data.
- Package booking and quotation workflows.
- Payment and booking detail flows.
- Customer dashboard, My Trips, My Enquiries, profile, and settings.
- Admin and SEO tooling.
- Package immutability and versioning.
- Existing public URLs and slugs.

## 10. UI/UX gaps and priorities

### CRITICAL
- No single, documented component library exists.
- Two CSS layers can drift and create inconsistent styles.
- Public and portal templates do not share one clear design contract.

### HIGH
- Detail pages do not use one consistent layout pattern.
- Booking, payment, and quotation flows need clearer progress and validation feedback.
- Empty, loading, and error states are not consistently implemented.
- Mobile header behavior is complex and may need simplification.

### MEDIUM
- Card grids repeat across modules with small visual differences.
- Corporate pages need stronger editorial design.
- Footer trust indicators are static and should be tied to real content or removed.
- Image handling and lazy loading should be audited.

### LOW
- Minor spacing and typography inconsistencies.
- Some component names overlap between `atlas.css` and `atlas-ui.css`.
- A few inline styles appear in templates.

## 11. Proposed corporate design system
- Brand voice: editorial travel journal with warm paper, deep pine ink, and restrained gold accents.
- Typography: Newsreader for display headings, system sans for interface text, Noto Sans Bengali for Bangla.
- Color tokens: pine, clay, gold, warm paper, card, rule, and state colors.
- Geometry: small radii, hairline rules, flat surfaces, and subtle shadows.
- Components: header, footer, hero, card, plate, badge, chip, form, summary, table, empty state, pagination, breadcrumb, and account shell.
- Motion: short transitions, hover lift, and reduced-motion support.
- Imagery: authentic travel photography with consistent aspect ratios and WebP support.
- Accessibility: contrast checks, focus states, semantic headings, and keyboard support.

## 12. Proposed implementation phases
1. Design token and component contract.
2. Global shell: header, footer, navigation, and mobile drawer.
3. Homepage and corporate pages.
4. Destination, package, hotel, and experience catalogues.
5. Detail pages and booking entry points.
6. Quotation, booking, and payment flows.
7. Customer dashboard and portal pages.
8. Authentication and account pages.
9. Accessibility, performance, and responsive audit.
10. Regression testing and design approval.

## 13. Exact files likely to require modification
- `templates/base.html`
- `templates/partials/_account_nav.html`
- `templates/partials/_plate.html`
- `templates/partials/pagination.html`
- `static/css/atlas.css`
- `static/css/atlas-ui.css`
- `static/css/atlas-fonts.css`
- `static/js/atlas.js`
- `templates/core/home.html`
- `templates/core/about.html`
- `templates/core/contact.html`
- `templates/core/search.html`
- `templates/core/discovery.html`
- `templates/core/dashboard.html`
- `templates/destinations/list.html`
- `templates/destinations/detail.html`
- `templates/packages/list.html`
- `templates/packages/detail.html`
- `templates/hotels/list.html`
- `templates/hotels/detail.html`
- `templates/hotels/select_room.html`
- `templates/experiences/activity_list.html`
- `templates/experiences/activity_detail.html`
- `templates/experiences/experience_list.html`
- `templates/experiences/experience_detail.html`
- `templates/cms/guide_list.html`
- `templates/cms/guide_detail.html`
- `templates/transport/transfer_list.html`
- `templates/transport/transfer_detail.html`
- `templates/quotes/request.html`
- `templates/quotes/my_quotes.html`
- `templates/quotes/detail.html`
- `templates/bookings/my_bookings.html`
- `templates/bookings/detail.html`
- `templates/bookings/pay.html`
- `templates/auth/*.html`
- `templates/notifications/inbox.html`
- `templates/notifications/preferences.html`

## 14. Risks and dependencies
- The existing design already has a strong custom identity. Changes must preserve it.
- Bootstrap 5 and custom CSS must not be replaced or mixed with Tailwind.
- SEO markup and bilingual behavior must remain unchanged.
- Booking, payment, and quotation flows must remain functional.
- Package immutability and versioning must not be affected.
- Template changes can affect SEO tests and customer journeys.
- Large CSS files increase the risk of visual regressions.

## Final status
READY FOR DESIGN APPROVAL
EOF
echo done
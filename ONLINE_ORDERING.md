# SuperMart Online Ordering — Requirements

Requirements for letting customers log in and order online. Living document; extend as decisions are made.

- **Status:** `Open`, `In progress`, `Done`, `Won't do`
- **Phase:** `MVP` first release (login, browse, cart, pickup / cash on delivery), `Full` later releases, `Future` after the website (mobile app)

Last reviewed: 2026-10-29

---

## Decisions

- Customers order from a **website first**; **Android and iOS apps** follow later (ONL-11).
- **Each store has its own website**, all served by one build of `supermarket-shop`: `demo-shop.mfmart.co.in` → `demo-store`, `warsi-shop.mfmart.co.in` → `warsi-store`. A store site shows only that store, with no store list or store dropdown, at `/`, `/p/<id>`, `/cart`, `/checkout`; My orders and the account page show that store only. The store's name replaces the MFMart brand (logo, tab title, footer, login page). Addresses are mapped to stores by the shop's build setting `VITE_STORE_SITES` (`address=store,...`), and `VITE_DEFAULT_STORE` is used for any other address (e.g. localhost); each address is also listed in the API's `ALLOWED_ORIGINS`. The all-stores site (`shop.mfmart.co.in`, store list `/stores`, store dropdown, `/<store>/...` pages) is retired. Logins and carts are kept per website, so a customer logs in once on each store's site. Store subdomains `<store>.mfmart.co.in` stay for the staff app.
- The POS (billing) is not needed on mobile.
- **Store label:** `<store>` is the store's subdomain label (e.g. `demo-store`). Store data API: `/api/v1/shop/stores/{store}/...` (under `stores/` so a store name can never clash with other shop paths); login API: `/api/v1/shop/auth/...`. Both used by the website and the app.
- **No separate signup:** mobile OTP login only; the name is asked after the first login.
- **One login for all stores, data per store:** the login is a `customer_accounts` row (verified mobile). Each store keeps its own `customers` row for that mobile (name on invoices, loyalty points, orders), already there from in-store billing or created at the first order at that store. Switching stores needs no new OTP. A store never sees which other stores the customer uses; "Your stores" (stores with a record) is shown only to the customer, first in the store picker. A store disabling its customer row blocks ordering at that store only.
- **Browsing needs no login**; login is asked at checkout, order history and profile. The cart is kept per store.
- **OTP SMS via StartMessaging** on its DLT-free route: no DLT registration of our own (ONL-02).
- **Home delivery only** (no store pickup). Payment: **cash on delivery** and **prepaid online** (UPI / card); online payment waits for the payment gateway (ONL-07), so launch is cash on delivery.
- **Delivery charge:** ₹30 below an items total of ₹300, free from ₹300 (per-store settings `delivery_charge`, `free_delivery_min`). No minimum order value.
- **Delivery area:** pincodes per store (setting `delivery_pincodes`); Demo Store delivers to **210431** only for now. Orders to other pincodes are refused.
- **Payment gateway:** Razorpay, built later (ONL-07); launch is cash on delivery only. **For now (decided 2026-10-31):** no gateway; online orders stay cash on delivery, and counter billing takes UPI by a plain UPI QR code to the store's UPI ID (no gateway fee, no automatic confirmation).
- **Coupons and loyalty points** are not used online for now. **Online prices and offers are always the same as in-store.** No WhatsApp (login codes or order updates) for now.
- **Online ordering is switched on per store** (`online_ordering_enabled` setting); Demo Store (`SFM001`) is the pilot.
- **Customer website:** separate `supermarket-shop/` app (Vite, React, TypeScript, MUI), mobile-first and installable (PWA), static site on DigitalOcean App Platform.
- **Stock:** online stock shown = on hand − reserved by open orders − safety buffer; reservations do not block in-store billing (staff remove or substitute short items while picking).
- **Orders become sales** when staff complete them, through the same sale code as billing (invoice, GST, loyalty, stock movements). Pricing is split from stock deduction so the cart can be priced without touching stock.

---

## Current state

- **Login is staff only.** `POST /auth/login`, `/auth/refresh`, `/auth/logout` issue JWT tokens for `users` (roles admin, supervisor, cashier). Accounts are created by an admin; there is no self-signup. The UI (`App.tsx`) is a back-office app with every page behind `ProtectedRoute`.
- **Customers cannot log in.** A `Customer` is a mobile number, name, optional GSTIN and loyalty points balance, created when the cashier enters the mobile at billing.
- **No online orders.** `POST /sales` records a completed in-store sale: stock is deducted and the tax invoice is created at once. Payments (cash, card, UPI, points) are recorded by the cashier; there is no payment gateway.

**Reusable:** product catalogue, categories, stock and batches; pricing (`price_lines`, offers, coupons, clearance, GST); loyalty points; invoice creation; audit log; per-store subdomains (`get_store_tenant_id`); JWT and password hashing in `app/core/security.py`.

---

## Summary

| ID | Requirement | Area | Phase | Status |
|----|-------------|------|-------|--------|
| ONL-01 | Customer login by mobile OTP | Auth | MVP | In progress |
| ONL-02 | SMS / WhatsApp OTP provider | Auth | MVP | In progress |
| ONL-03 | Public catalogue API | API | MVP | In progress |
| ONL-04 | Customer shopping site | UI | MVP | In progress |
| ONL-05 | Online orders and stock reservation | Orders | MVP | In progress |
| ONL-06 | Staff order queue | Orders | MVP | Done |
| ONL-07 | Online payments | Payments | Full | Open |
| ONL-08 | Delivery addresses, area, charges and slots | Delivery | MVP (addresses, charge) / Full | In progress |
| ONL-09 | Order notifications | Notifications | Full | In progress |
| ONL-10 | Security, legal pages and tests | Operations | MVP | In progress |
| ONL-11 | Customer mobile app (Android and iOS) | UI | Future | Open |

---

## Details

**ONL-01 Customer login by mobile OTP**
Customers log in with their 10-digit mobile number and a one-time code; no password. One login works at every store (see Decisions). Customer tokens are a separate token type from staff tokens (`type: customer`) so they can never reach staff endpoints. Needs: OTP expiry, resend cooldown, limits on attempts per number and per IP.
- **Built (backend):** migration `030_customer_auth.sql` (`customer_accounts`, `customer_otps`, `customer_refresh_tokens`, `online_ordering_enabled` setting); endpoints under `/api/v1/shop/auth`: `otp/request`, `otp/verify`, `refresh`, `logout`, `GET/PUT me`, `GET my-stores`. 6-digit code, only its hash stored; 5-minute expiry, 60-second resend wait, 5 wrong attempts, 5 codes per number and 20 per IP per hour (all in `.env`). Access token 30 minutes; refresh token 60 days, stored hashed, replaced on every refresh, and reuse of an old one ends all the account's sessions. A new account takes the name the stores already have; setting the name fills it on store records without one. Logins are written to the application log and `customer_accounts.last_login` (not the store audit log, as a login belongs to no store).
- **OTP providers (`OTP_PROVIDER`):** empty = customer login off; `startmessaging` = SMS (production, ONL-02); `console` = code written to the log (development); `fixed` = every number logs in with `OTP_FIXED_CODE`, nothing sent (testing only, never in production).
- **Built:** switch for `online_ordering_enabled` on the staff Settings page (Online Ordering tab, ONL-08).
- **Built (ONL-10):** the per-IP limit now uses the visitor IP from App Platform's `do-connecting-ip` header (`CLIENT_IP_HEADER`), not `X-Forwarded-For` (written by the caller, and on App Platform the proxy's own address), plus 5 code requests and 10 code checks per minute per IP.

**ONL-02 SMS / WhatsApp OTP provider**
- **Decision:** [StartMessaging](https://startmessaging.com/docs/sms/non-dlt), DLT-free OTP route. StartMessaging is itself DLT-registered and sends through its own approved sender ID and templates, so we do **not** set up DLT. One-time KYC (company document or personal government ID), prepaid wallet, about ₹0.25 per OTP. Trade-offs: shared sender ID (not `MFMART`) and fixed message text.
- **How it fits:** our app keeps generating, hashing and checking the code (ONL-01); StartMessaging only delivers it. `POST https://api.startmessaging.com/otp/send` with `phoneNumber` in E.164 (`+91` + 10 digits), `variables.otp` = our code (`variables.appName` = `MFMart`), API key in the `X-API-Key` header. Their `/otp/verify` is not used.
- **Built:** `startmessaging` sender in `app/core/otp.py` using Python's built-in `urllib` (no new package). Settings in `.env`: `OTP_PROVIDER=startmessaging`, `STARTMESSAGING_API_KEY` (secret, never committed; login is switched off while it is empty), `STARTMESSAGING_API_URL`, `STARTMESSAGING_TEMPLATE_ID` (empty = DLT-free route; set only for an own DLT template), `STARTMESSAGING_APP_NAME` (`MFMart`), `STARTMESSAGING_TIMEOUT_SECONDS` (10). Their 429 (3 codes per number per 5 minutes) is passed on to the customer as "try again in a few minutes"; any other failure or timeout answers 503 "Could not send the code" and saves no code, so the customer can retry at once. The log shows only a masked number, the HTTP status and StartMessaging's message id, never the key or the code. Tests in `tests/test_auth.py` (HTTP call captured, no SMS sent).
- **Remaining:** test with a real number, set the key on the production server, low wallet balance alert (check the dashboard until then). If a branded sender ID is wanted later, StartMessaging's DLT route (own DLT registration, about ₹0.18 per SMS) needs only `STARTMESSAGING_TEMPLATE_ID`.
- **Options considered:** DLT registration (TRAI: business, sender ID and each template on a DLT platform) is needed for every provider below except where the provider uses its own registration.

| Option | Pros | Cons |
|---|---|---|
| Indian SMS providers (MSG91, Gupshup, Fast2SMS, Exotel) | Usually cheapest for Indian numbers; help with DLT; ready-made OTP APIs | Mainly India |
| Twilio (Verify API) | Mature, global, well documented | Usually costlier in India; DLT still needed |
| Meta (WhatsApp Cloud API) | OTP in WhatsApp; no SMS DLT templates | Customer needs WhatsApp; Meta Business verification and approved templates |
| Firebase Phone Auth | Quickest to set up; free allowance | Login depends on Firebase; less control over sender ID and cost |
| AWS SNS | Fits if already on AWS | Sending only, no OTP verify; DLT still needed |
| StartMessaging (DLT-free OTP) — **chosen** | No DLT setup; ready in minutes; low price | Shared sender ID; fixed message text |

- The provider sits behind `send_otp` in `app/core/otp.py`, so it can be switched (or WhatsApp OTP added later) without changing login code.

**ONL-03 Public catalogue API**
Read-only endpoints, no staff login, scoped to the store subdomain: categories, product list and search, product detail, price after offers / clearance, in-stock flag (not exact quantity). Only `active` products. Needs product images (not stored today) and caching.
- **Built (backend):** `app/api/v1/endpoints/shop.py`, no login: `GET /shop/stores` (store picker), `GET /shop/stores/{store}` (name, address, phone, GSTIN, FSSAI licence), `.../categories` (active categories with product counts), `.../products` (search by name or brand, category filter, `on_offer` = running offer or loose markdown, `ids` = up to 50 given products, sort by name or price, pages of up to 100, in-stock first), `.../products/{id}` (with description). Only stores with online ordering on, and only active products with a price. Price = what billing would charge for one unit (one pack, or one kg / L when loose) from the stock sold first: earliest-expiry batch that is not expired, then the better of offer and near-expiry / loose markdown, as in billing. Expired batches are never priced or counted as in stock. Purchase price, barcode and exact stock are never returned. Responses can be cached for 60 seconds.
- **Built (ONL-05):** in-stock flag = sellable stock − quantity held by open online orders; `GET /shop/stores/{store}` also returns `delivery_charge` and `free_delivery_min`.
- **Built (product images):** migration `034_product_images.sql` (`products.image_key`, `image_updated_at`); `app/core/product_images.py`. Upload on the staff Products page (admin or supervisor): `POST/DELETE /products/{id}/image`, JPG / PNG / WEBP up to `PRODUCT_IMAGE_MAX_MB` (5). The file type is checked from its content, phone photos are turned upright, pictures over 40 megapixels are refused, and two WebP files are saved in the R2 bucket: 800 px (product page) and 320 px (cards, cart, staff list). Every upload gets a new name and the old files are deleted, so images are cached for good. `image_url` / `thumb_url` in product and shop responses: from `PRODUCT_IMAGE_PUBLIC_URL` (public R2 domain) when set, otherwise `/shop/images/...` served by the API with a one-year cache (only product image files can be read this way, never bills). Audited. Tests in `tests/test_products.py`.
- **Remaining:** public R2 domain for images (optional, faster; needs `mfmart.co.in` DNS on Cloudflare; images are under `products/`, bills under `bills/`), safety buffer on the in-stock flag.

**ONL-04 Customer shopping site**
Separate public app or route group, mobile-first: browse, search, cart, checkout, order history and order status, profile. Not part of the staff dashboard layout. Cart can live in the browser until checkout.
- **Built:** `supermarket-shop/` (Vite, React, TypeScript, MUI 9, React Router), runs on port 3001. One website per store (see Decisions), branded with the store's name. Store page `/`: greeting, sticky search with recent searches, category icons, "Today's offers" row, "Recently viewed" row (history kept on the device), all products with sort and "Show more", store details (address, phone, FSSAI, GSTIN) at the bottom. Product page `/p/<id>`. Pack sizes: packed products with the same item name and brand (e.g. Chana Dal 250 g / 500 g / 1 kg MF) stay separate products but are listed once, with size chips on the card and product page (the matching size in stock and cheapest is shown first; out-of-stock sizes struck through); price and cart follow the chosen size. The list API returns all sizes in `pack_sizes`; asking by `ids` (cart, recently viewed) does not group, and category counts count an item once. Sell online: products have a `sell_online` switch (default on, migration `036_product_sell_online.sql`, in the admin product form); switched-off products are left out of the catalogue, product page, category counts and checkout pricing (cart lines show as no longer sold online) but are still billed at the counter. Login page (mobile number → 6-digit code in six boxes → name on first login), account page (profile, loyalty points at the store, log out). After login the customer returns to the page they came from. Cart: kept per store on the device (`CartContext`, product id → quantity in `localStorage`, same in every tab), up to 50 products. "Add" button on product cards and the product page turns into a − quantity + stepper (1 pack steps up to 20; loose items 0.5 kg / L steps up to 10). Cart button with item count in the header opens the cart page `/cart`: today's prices, out-of-stock items flagged and left out of the total, products no longer sold online removed, bill summary (MRP total, savings, to pay; loose items charged at exact weight). Bill summary includes the delivery charge and "add ₹X more for free delivery". Checkout `/checkout` (login required): server-priced order summary, items that changed (short or no longer sold) listed with an "Update cart" button, delivery address picker with add / edit address dialog, cash on delivery (online payment shown as coming soon), delivery instructions, "Place order · ₹total". Order page `/orders/<id>`: confirmation after placing, delivery progress (placed → confirmed → packed → out for delivery → delivered), items, bill, address, cancel with optional reason until packed. My orders `/orders` (this store, newest first), linked from the account menu and account page. Fresh green / amber theme, phone-friendly header and product rows. Session tokens are kept in `localStorage` and shared by all tabs; the access token is renewed a minute before it expires and once more on a 401, and tabs take turns renewing (Web Locks) so a single-use refresh token is never sent twice.
- **Remaining:** nearest store for new customers (needs store latitude / longitude and the browser's location permission, or a pincode), suggestions from past orders and "order again", online payment at checkout (ONL-07), installable web app (PWA), deployment as a static site on App Platform, legal pages. Consider moving the refresh token to an httpOnly cookie before launch (a token in `localStorage` can be read by any script injected into the page).

**ONL-05 Online orders and stock reservation**
New `orders` / `order_items` tables. Statuses: `placed` → `confirmed` → `packed` → `out_for_delivery` → `delivered`, plus `cancelled`. Prices, offers and GST are worked out on the server with the existing pricing code. Stock is reserved when the order is placed, released on cancel, and deducted when the order is delivered by turning it into a `Sale` with its invoice and loyalty points. Must stay correct when the same item is sold in-store and online at the same time (row locks on stock).
Fulfilment: home delivery only; cash on delivery at launch, prepaid online after ONL-07.
- **Built (backend):** migration `031_online_orders.sql` (`customer_addresses`, `orders`, `order_items`, `delivery_charge` / `free_delivery_min` settings); `app/api/v1/endpoints/shop_orders.py`, `app/core/online_orders.py`.
  - `POST /shop/stores/{store}/checkout/quote` (no login): prices the cart as the catalogue does and lists lines that cannot be ordered (`unavailable`, or `short` with the quantity still available); MRP total, savings, items total, delivery charge, total.
  - `POST /shop/stores/{store}/orders` (login): cash on delivery only (`online` answers 503 until ONL-07). Locks the cart's products, prices again and refuses (409) if any line changed or the total differs from `expected_total`, so the customer always pays what they saw. Creates the store's `customers` row at the first order (name from the login) and refuses customers that store has disabled. Copies the delivery address onto the order. Order number `ON<date><0001>` per store. Audited (no staff user).
  - Reservation: open orders (placed to out for delivery) hold their quantities; the catalogue and later orders see only the rest. In-store stock and billing are not touched until delivery.
  - `GET /shop/orders` (all stores or `?store=`), `GET /shop/orders/{id}`, `POST /shop/orders/{id}/cancel` (customer, until packed; frees the stock). Customers only see their own orders.
  - Tests in `tests/test_products.py` (addresses, quote, placing, reservation, cancel, blocked customer).
- **Built (staff side):** see ONL-06. Packing replaces the held quantity with the packed quantity; delivery bills the sale and takes the stock off.
- **Remaining:** online payment (ONL-07). Loyalty points are not redeemed online (decided); points are still earned when the delivered order is billed.

**ONL-06 Staff order queue**
New staff page listing online orders by status: accept / reject, pick and pack (with substitution or item removal), mark out for delivery, mark delivered (creates the sale and invoice), cancel with reason. All actions audited.
- **Decisions:** all staff (cashier, supervisor, admin) confirm, pack, send out and mark delivered; only supervisors and admins cancel. Packing can only lower quantities or remove items (no substitutes); loose items are entered at the weighed quantity, up to 10% over the ordered weight. Cash collected on delivery counts in the open shift of the staff member who marks the order delivered. Staff are alerted as soon as an order is placed.
- **Built (backend):** migration `032_online_order_fulfilment.sql` (`order_items.packed_quantity`, step times and `updated_by` on `orders`); `app/api/v1/endpoints/online_orders.py` under `/api/v1/online-orders`, staff login, own store only:
  - `GET` (tabs by status with counts; search by order no. or mobile), `GET /{id}`, `POST /{id}/confirm`, `/pack` (packed quantity of every item; checks shelf stock; bill worked out again at the order's prices), `/dispatch`, `/deliver` (cash or UPI with optional reference), `/cancel` (supervisor / admin, reason required, shown to the customer).
  - Delivered = a normal sale through the billing code (`record_sale`, split out of `POST /sales`): GST, tax invoice, loyalty points, stock movements, payment in the open shift (`shift_required` applies). Stock is taken first-expiry-first across MRPs. The customer never pays more than the order price: if today's bill is higher, the difference is a discount marked `online`. The delivery charge is a line of an inactive store product `DELIVERY` (SAC 996813, GST 18%), created on first use, with no stock movement.
  - `GET /stream`: server-sent events with the latest order id and the number waiting, sent on change (checked every 2 seconds); the connection renews every 5 minutes.
  - Tests in `tests/test_products.py` (full flow to invoice, price cap, stock, roles, other store).
- **Built (staff app):** **Online Orders** page under *Sales* (sidebar badge = new orders), tabs New / To pack / Packed / Out for delivery / Delivered / Cancelled / All, order dialog with the next step, packing form, delivery payment, cancel (supervisor / admin), printable packing slip. New-order alert on every page while the app is open: chime, message, and a desktop notification once staff click **Turn on** (opens Online Orders when clicked). The stream is read with `fetch` so the login token stays in a header. User guide section 12.
- **Customer site:** order page shows packed quantities ("You ordered 3", "Out of stock, not charged") and the final total.
- **Remaining:** notifications when the staff app is closed (Web Push with a service worker; needs the `pywebpush` package and VAPID keys) or a mobile app for staff; substitutions; delivery staff assignment (ONL-08).

**ONL-07 Online payments**
Payment gateway (e.g. Razorpay) for UPI, cards and net banking: create payment, verify the gateway callback (webhook) signature, handle failed and abandoned payments, refunds on cancel or item removal. Gateway reference stored on `sale_payments`. Payment-mode reports must include online payments.
- **Deferred (2026-10-31):** Razorpay costs about 2.36% per payment (2% + GST). Online orders stay cash on delivery for now.
- **Built (store payment accounts):** migration `037_tenant_payment_settings.sql`, one row per store in `tenant_payment_settings` (UPI ID, payee name, Razorpay key ID, Razorpay key and webhook secrets), not in `tenant_settings`, so they never appear in the general settings list. `GET/PUT /settings/payment`: admins of that store only (supervisors and cashiers 403; other stores only ever see their own row). Razorpay secrets are encrypted with Fernet using `PAYMENT_ENCRYPTION_KEY` in `.env` (`app/core/encryption.py`; make it once with `python -m app.core.encryption`; empty = secrets cannot be saved), never returned (only `*_set`), and audited only as saved or not. Secret update: omitted = keep, `""` = remove. Staff app: Settings → **Payments** tab. Razorpay is not used yet.
- **Built (counter UPI QR, no gateway):** UPI ID and payee name from the store's payment accounts (checked as `name@bank`). `GET /settings/billing` returns only `upi_configured`. `GET /settings/upi-qr?amount=` (any staff) returns the payee name and the QR code of a `upi://pay` link (`pa`, `pn`, `am`, `cu=INR`) as a PNG, drawn with reportlab's QR encoder and Pillow (no new package; `app/core/upi.py`); the UPI ID itself is not sent to cashiers. The billing checkout shows the QR code for the UPI amount (whole bill or the UPI part of a split bill); the cashier checks the payment on the store's UPI app before completing the bill, as nothing confirms it automatically. Recorded as a normal `upi` payment. Tests in `tests/test_reports_settings_audit_barcode.py`.

**ONL-08 Delivery addresses, area, charges and slots**
Saved customer addresses; serviceable area (pincodes or distance); delivery charge and free-delivery minimum; minimum order value; delivery time slots with a limit per slot; delivery staff assignment.
- **Built:** saved addresses on the login (usable at every store, up to 10, one default): `GET/POST /shop/addresses`, `PUT/DELETE /shop/addresses/{id}`; contact name and mobile, house / street, area, landmark, city, 6-digit pincode, label (Home / Work / Other). Delivery charge ₹30 below ₹300, free from ₹300, per store. No minimum order value (decided).
- **Built (delivery area):** migration `033_delivery_pincodes.sql` (`delivery_pincodes` setting; Demo Store `SFM001` = `210431`, other stores empty = no delivery orders). Placing an order to an address outside the list is refused with "we do not deliver to pincode … yet". `GET /shop/stores/{store}` returns `delivery_pincodes`; checkout shows "We deliver to pincode 210431", greys out addresses outside the area, and the address form warns when the pincode is outside it. Staff Settings page, **Online Ordering** tab (admin): switch online ordering on or off, delivery pincodes, delivery charge, free delivery amount (`GET/PUT /settings/online`; switching on needs at least one pincode; audited). Tests in `tests/test_products.py`.
- **Remaining:** delivery slots, delivery staff assignment.

**ONL-09 Order notifications**
Tell the customer when the order is confirmed, out for delivery, delivered or cancelled (SMS / WhatsApp, using ONL-02 templates). Alert staff to new orders on the order queue page.
- **Built:** staff alert as soon as an order is placed (ONL-06): sidebar count, chime, message and desktop notification while the staff app is open.
- **Decision (customer messages):** browser notifications (Web Push) on the shop website, free and with no registration; SMS order updates would need our own DLT registration (StartMessaging's DLT-free route sends login codes only) and can be added later as another channel. Sent when staff **confirm**, send **out for delivery** (with the cash amount to keep ready), mark **delivered**, or **cancel** (with the reason). Not sent for placing, packing, or the customer's own cancel.
- **Built (customer messages):** migration `035_customer_push_subscriptions.sql` (browsers with updates on, per login; up to 10, oldest dropped); `app/core/push.py` using the `pywebpush` package. Endpoints under `/api/v1/shop/auth/push`: `GET key` (no login), `POST subscribe` (login; a browser belongs to the login that turned it on last), `POST unsubscribe` (no login, by push address, called on logout). Push addresses are accepted only on the browsers' push services (Google, Mozilla, Apple, Microsoft), so the API never posts anywhere else. Messages go out after the staff reply (background task), with high urgency and kept for up to 24 hours by the push service; addresses reported as gone are removed. Settings in `.env`: `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` (secret; made once with `python -m app.core.push`; empty = off), `VAPID_SUBJECT`, `PUSH_TIMEOUT_SECONDS`, `PUSH_TTL_SECONDS`, `RATE_LIMIT_PUSH_PER_HOUR`. Tests in `tests/test_products.py`.
- **Built (shop):** service worker `public/sw.js` shows the notification; tapping it opens the order. "Turn on" prompt on the page of an open order, and an on / off switch on the account page ("Order updates on this device"). After login, a browser that already allows notifications is linked to the new login; logging out unlinks it. The order page of an open order refreshes every 30 seconds, when the tab comes back into view, and at once when a notification arrives; on any page, a message at the top ("Your order … is on the way", **View**) appears when an order moves on (checked every minute).
- **Production:** set the VAPID keys on the API app; the shop must be served over https. On iPhone / iPad (iOS 16.4+), notifications work only once the shop is added to the Home Screen as an installed web app (PWA, ONL-04); until then iPhone customers see the order page updates only.
- **Remaining:** staff push when the app is closed; SMS order updates (optional, needs DLT).

**ONL-10 Security, legal pages and tests**
Rate limiting on public and OTP endpoints; CORS for the shopping site origin; no staff data exposed through public APIs. Terms, privacy and refund policy pages (needed by payment gateways). API tests for login, ordering, stock reservation and cancellation.
- **Built (rate limiting):** `app/core/rate_limit.py`, a sliding-window counter in each API instance's memory (no new package); `limit_by_ip` / `limit_by_account` in `app/api/deps.py`. Over the limit: 429 with `Retry-After` and "Too many requests. Please try again in N seconds." (shown by the shop). Visitor IP from `CLIENT_IP_HEADER` (`do-connecting-ip`); audit logs use the same IP. Limits in `.env` (`RATE_LIMIT_*`, switch `RATE_LIMIT_ENABLED`):

| Endpoints | Limit | Per |
|---|---|---|
| Login code request / check | 5 / 10 per minute (plus the database limits of ONL-01) | IP |
| Session refresh | 30 per minute | IP |
| Catalogue (stores, categories, products) | 120 per minute | IP |
| Product pictures | 300 per minute | IP |
| Checkout quote | 30 per minute | IP |
| Place order | 20 per hour per IP and 10 per hour per account | IP + account |
| Add / edit / delete address | 30 per hour | account |

  With several API instances each counts separately (login code limits stay exact, as they are in the database). Tests in `tests/test_products.py` and `tests/test_auth.py`.
- **Not now (decided):** cap on open orders per customer, staff login limits.
- **Remaining:** legal pages (terms, privacy, refund).

**ONL-11 Customer mobile app (Android and iOS)**
One app for all stores, built after the website on the same customer API (no app-only endpoints).
- **Technology:** React Native with Expo (TypeScript and React, like the existing UI); one codebase for Android and iOS. Shares the API client and types with the website.
- **Store selection:** the customer picks a store in the app (later by location); the store code is sent with every request, as on the website.
- **Login:** same mobile OTP as the website; Android SMS Retriever API to read the code automatically. Long-lived refresh token kept in secure device storage (Keychain / Keystore).
- **Notifications:** push notifications (Firebase Cloud Messaging, Apple Push Notification service) for order status, cheaper than SMS; needs a device token table.
- **Payments:** Razorpay Android and iOS SDKs; server-side verification as in ONL-07.
- **Store publishing:** Google Play and Apple developer accounts, privacy policy, Play data safety form and App Store privacy labels; store review on every release.
- **Compatibility:** older app versions stay installed, so the customer API must stay backward compatible (version the API, add a minimum supported app version check).

---

## Effort estimate

| Scope | Estimate (one developer) |
|---|---|
| MVP: ONL-01 to ONL-06 and ONL-10, home delivery with cash on delivery | 4–6 weeks |
| Full: adds ONL-07 to ONL-09 | 2–3 months total |

Hardest parts: keeping stock correct across in-store and online sales, and payment callbacks and refunds. DLT registration is no longer a launch blocker (StartMessaging, ONL-02).

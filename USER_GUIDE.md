# SuperMart User Guide

A practical guide to the Supermarket Management System: login, roles, and how to use every screen.

The application is a multi-tenant POS and back-office system for product procurement, inventory, barcode labels, billing, invoices, and reports.

- **Web app:** `http://localhost:3000` (sidebar brand: **SuperMart**)
- **API:** `http://localhost:8000/api/v1`
- **Default admin (seed data):** username `admin`, password `admin123`

For install and database setup, see [README.md](README.md).

---

## 1. Sign in and navigation

### Login

1. Open the web app. You are taken to **Supermarket POS — Sign in to your account**.
2. Enter **Username** and **Password**.
3. Click the eye icon to show or hide the password.
4. Click **Sign In**.

On success you land on **Dashboard**. Invalid credentials show an error. Your session is stored in the browser until you log out, and you are logged out automatically after **30 minutes of inactivity**.

### Screen layout

| Area | What it does |
|------|----------------|
| Left sidebar | Menu. Shows your store name (tenant) at the top. Hover over the sidebar and click the arrow that appears next to the store name to collapse it to icons only (hover an icon to see its name); click the menu icon to expand it again. Your choice is remembered. On smaller screens it starts collapsed until you choose otherwise. |
| Top bar | Current page title (with page actions such as refresh on the left), signed-in name, role (**Administrator**, **Supervisor** or **Cashier**), and avatar menu. |
| Avatar menu | **Logout** — ends the session and returns to login. |
| Floating button (bottom-right) | Main add action on list pages — **Add Product**, **Add Category**, **Add Location**, **Add Supplier**, **New Purchase**, **Add User**. |

Cashiers only see **Dashboard**, **Billing / POS**, **Online Orders**, **Invoices**, **Expenses** and **Customers**. Supervisors also see **Products**, **Locations** and **Barcode**. Admins see the full menu. The menu is grouped into sections — **Sales**, **Catalog**, **Stock & Purchasing**, **Promotions**, **Insights** and **Administration** — and each role sees only the sections that contain pages it can open (shown as divider lines when the sidebar is collapsed).

---

## 2. User roles

| | Admin | Supervisor | Cashier |
|---|--------|------------|---------|
| Dashboard (sales today / month) | Yes (store-wide) | Yes (own bills only) | Yes (own bills only) |
| Margin, stock value, reorder, expiry, cashier panels | Yes | No | No |
| Billing / POS | Yes | Yes | Yes |
| Products | Yes | View and edit (no add, delete, import or export) | No |
| Store locations | Yes | Yes (add, edit, delete) | No |
| Barcodes (labels, generate code) | Yes | Yes | No |
| Categories, suppliers, purchases, inventory | Yes | No | No |
| Invoices (view / print) | Yes | Yes | Yes |
| Return items | Yes (any time) | Yes (within 15 days of sale) | Yes (within 7 days of sale) |
| Void a sale | Yes (any sale without returns) | Any sale within 7 days | Own same-day sales only |
| Cash drawer shift: open, cash in, close | Yes | Yes | Yes |
| Cash drawer shift: cash out, X report, approve a difference, Shifts page | Yes | Yes | No |
| Expenses: add | Yes (approved at once) | Yes (needs approval) | Yes (needs approval) |
| Expenses: see | All | All | Own only |
| Expenses: approve, reject | Yes | No | No |
| Online orders: confirm, pack, out for delivery, delivered | Yes | Yes | Yes |
| Online orders: cancel | Yes | Yes | No |
| Reports, users, audit logs, settings | Yes | No | No |

---

## 3. Dashboard

Home screen after login. Greeting uses your full name (or username). Admins see store-wide figures (**Store-wide** chip); cashiers see only the bills they created (**My sales** chip). Click the refresh icon to reload.

**Everyone sees**

- **Today's Sales** — with % change vs the same time last week, and yesterday's sales up to the same time
- **Bills Today** — bill count and average items per bill
- **Average Bill Value** — plus discounts given today (₹ and %)
- **Month-to-Date Sales** — with % change vs last month up to the same point
- **Returns** — credit notes and amount refunded today
- **Voided Sales** — count and amount voided today
- **Sales by Hour** — today's hourly bars (current hour highlighted)
- **Payment Mix** — Cash / UPI / Card share today
- **Last 7 Days** — daily sales trend
- **Customers Today** — identified, repeat and new customers, and share of bills with a mobile number
- **Top Products Today** — top 5 by revenue

**Admins also see**

- **Gross Margin Today (est.)** — net sales without GST minus cost, using the purchase price saved on each bill line
- **Stock Value (at cost)** — plus active product and category counts
- **Stock Alerts** — out-of-stock and low-stock counts
- **Cashier Performance Today** — bills, sales and average bill per cashier
- **Reorder Needed** — items at or below reorder level, with a shortcut to Purchases
- **Expiry Watch** — expired and soon-to-expire items (7 / 30 days) that are still in stock

Use this page at opening and during the day to track sales pace and (as admin) stock and expiry risk.

---

## 4. Billing / POS

Cashier checkout. Open **Billing / POS** from the sidebar. The search box is focused automatically for barcode scanners.

### Add items to the cart

1. Scan a barcode, or type the barcode and press **Enter** / click **Add**.
2. The product is added at selling price and tax from the product record.
3. Scanning the same product again increases quantity by 1.
4. If stock is insufficient, you get **Insufficient stock** and the quantity is not increased.
5. **Weighing-scale labels** (barcodes starting with `21`) add the loose item with the weight printed on the label, priced at the POS rate. Scanning the same label twice in one bill asks for confirmation.

Unknown barcodes show **Product not found**.

### Change the cart

- **− / +** — decrease or increase quantity (cannot exceed stock)
- **Delete** — remove the line
- Empty cart message: *Scan or search products to add to cart*

The right panel shows **Subtotal**, **Tax**, and **Grand Total**.

### Complete a sale

1. Click **Checkout** (disabled if the cart is empty).
2. Choose **Payment Mode**: Cash or UPI (and Card when **Accept card payments** is on in Settings → Billing).
   - **UPI:** when the store UPI ID is set (Settings → Payments), a QR code for the exact UPI amount is shown. The customer scans it with any UPI app (Google Pay, PhonePe, Paytm, BHIM…) and the amount fills in by itself. The money goes straight to the store's UPI account; the system is not told about it, so **check that the payment has arrived on the store's UPI app** before completing the bill. Optionally type the UPI transaction ID. In a split bill the QR code is for the UPI part only.
3. Optionally enter **Customer Name** and **Customer Phone**.
4. Confirm the total, then click **Complete & Print**.
5. Success toast shows the sale / invoice number (for example `Sale completed! Invoice: …`).
6. The cart clears and focus returns to search for the next customer.

Stock is reduced when the sale is saved. Find the bill later under **Invoices**.

### Hold and recall a bill

Use this when a customer steps away (for example to fetch an item) and you need to serve the next customer.

1. With items in the cart, click **Hold Bill**. Optionally type a note to recognise the customer (e.g. `lady in blue saree`).
2. The cart clears. The **Held (n)** button shows how many bills are waiting.
3. To continue, click **Held (n)** and select the bill. Its items and customer details return to the cart and a **Recalled held bill** notice is shown. Clear or hold the current cart first if it has items.
4. Check out as usual. The held bill is removed once the sale is completed. Clicking **Hold Bill** again saves the changed cart back to the same held bill.
5. To drop a held bill without selling it, click its delete icon in the list and confirm. Discards are recorded in **Audit Logs**.

Notes:

- Holding a bill does not reduce stock. Prices and stock are checked again at checkout.
- Each user can hold up to 10 bills at a time.
- Cashiers see only their own held bills. Supervisors and admins see all held bills in the store.

### Cash drawer shifts

The store has one shared cash drawer. A shift runs from the opening float to the closing count, and every bill, return and void is recorded against the open shift. All cashiers on the counter work in the same shift.

1. **Open Shift** (top of the Billing screen): count the change money already in the drawer and enter it as the **Opening float**.
2. While the shift is open, the top bar shows **Shift SH…-1 · since …**. Click it for:
   - **Cash In** — money added to the drawer (for example change brought from the bank), with a reason.
   - **Cash Out** (supervisors and admins) — money taken out, for example a supplier paid in cash or cash moved to the safe at end of day. It cannot be more than the cash expected in the drawer.
   - **X Report** (supervisors and admins) — interim summary; the shift stays open.
   - **Close Shift** — count the cash note by note (₹500 down to ₹1; ₹10 and ₹20 include coins) and optionally add a note.
3. The count is blind: the expected amount is shown only after **Close Shift**. The **Z Report** then shows expected cash, counted cash and the difference (short or excess). Click **Print** for an 80 mm copy with signature lines.

Expected cash = opening float + cash received on bills − cash refunds on returns − cash of bills voided in this shift + cash in − cash out.

Notes:

- A difference above the limit in **Settings → Billing** (default ₹100) is marked **Needs approval**. A supervisor or admin approves it with a reason on the **Shifts** page.
- A closed shift cannot be changed. The next shift is opened with its own float.
- If **Require an open cash drawer shift** is on in Settings, billing, returns and voids are blocked until a shift is opened.
- A return or void of an older bill takes its cash out of the shift open at the time.

### Expenses

Record the running costs of the store (rent, electricity, salary, transport and so on) on the **Expenses** page.

1. Click **Add Expense**, enter the date, category, amount, how it was paid and an optional description, then **Save**.
2. An expense added by an admin is **Approved** at once. One added by a cashier or supervisor is **Pending** until an admin clicks **Approve**, or **Reject** with a reason.

- Only approved expenses are taken off profit, on the expense date. See **Reports → Profit**.
- Expenses cannot be edited: delete the wrong entry and add it again. Staff can delete their own pending expenses; admins can delete any.
- Record stock bought for sale in **Purchases**, not here; its cost is already in gross profit.
- An expense does not change the cash drawer. If it was paid from the drawer, also record a **Cash Out** in the shift.

---

## 5. Products (Admin)

Master catalog used by POS, purchases, inventory, and barcodes.

### Browse and search

- Table columns: Name, Barcode, Type, PLU, Category, MRP, Price, Stock, Expiry, Location, Status, Actions
- **Expiry** shows the date as DD/MM/YYYY: red when expired, orange within 7 days, outlined within 30 days; hover it to see the days left
- **Location** shows the primary display location (or the first assigned one); hover it to see all locations
- Search by name or related text; click refresh to reload
- **Location** filter: All locations, **No location assigned**, or one active location
- **Type** filter (dropdown): All types, **Manufacturer**, **Own packed**, **Loose**
- **Barcode** filter: All, or **Missing barcode** (e.g. manufacturer items imported without one)
- **Expiry** filter: All, **Expired**, **Within 7 days** or **Within 30 days** (earliest expiry first)
- Search box on the first row; the four filters sit in an even row below it
- **Export** button, after the filters — downloads the products matching the search and selected filters (all pages) to Excel (.xlsx). For loose items only, set **Type** to **Loose** first
- **Add Product** button (bottom right) — opens a menu with **Add product** and **Import products** (see below)
- Paginate with 10 / 25 / 50 rows per page
- Status chip: **active** (green) or inactive

### Product types and naming

| Type | Barcode | Brand | Name format | Example |
|---|---|---|---|---|
| **Manufacturer** | Maker's EAN printed on the pack (required; may be left empty on import) | Maker's brand | Item + Pack size + Brand | `Salt 1 kg Tata` |
| **Own packed** | In-store barcode, auto-generated if blank | Store's own brand (default `MF`, see **Settings → Products**) | Item + Pack size + own brand | `Toor Dal 1 kg MF` |
| **Loose** | Scale label: `21` + PLU (5) + weight in g/ml (5) + check digit | None | Item + `Loose`, no size | `Toor Dal Loose` |

Type only the **Item Name** (e.g. `Salt`, without size or brand). The **Display Name** used on bills, labels and reports is generated from the item name, pack size and brand, and is updated whenever one of them or the product type changes. A pack size of `1 pcs` (a single item) is left out of the name; other piece counts are shown, e.g. `Eggs 6 pcs MF`. For own-packed items the brand is one of the store's own brands: the default one (first in **Settings → Products**, `MF` unless changed) is filled in, and another own brand can be picked from the **Brand** list. For loose items, the PLU (scale item number) is assigned automatically from 1 upwards and the brand is cleared. Keep loose names short (24 characters or less) so they fit on the scale label.

The display name can be changed by hand if really needed; it then stops following the item name, pack size and brand until you click the reset button next to it. Products that existed before item names were introduced keep their old name as a hand-set name: check the item name and pack size, then click reset to switch to the generated name.

Create one product per pack size (e.g. `Chana Dal 250 g MF`, `Chana Dal 500 g MF`, `Chana Dal 1 kg MF`), each with its own barcode, price and stock. In the online shop, packed products with the same **Item Name** and **Brand** are shown as one item and the customer picks the size, so keep the item name spelt the same for every size.

Turn off **Sell online** in the product form to sell a product in store only; it disappears from the online shop (and from carts there) but billing at the counter is unchanged. For example, keep loose dal and rice in store for self-packing and sell their MF packs online, while loose fruit and vegetables stay online and are weighed by staff when the order is packed. New products are sold online by default.

### Add a product

1. Click **Add Product** and choose **Add product**.
2. Pick a **Product Type**: **Manufacturer**, **Own packed** or **Loose**. A short description of the type appears below the box, and the form opens with only the fields that apply to that type; **Save** stays disabled until a type is picked.
3. Enter at least **Item Name**, and **Pack Size** / **Pack Unit** for manufacturer and own-packed items. Check the generated **Display Name**. Enter **Barcode** for manufacturer items. For own-packed items the barcode is optional: leave it blank to generate a new one (print it from **Barcode** → **Own Packed Labels**), or scan an own-packed label you already printed to reuse its barcode. Change the **Brand** if the item is packed under another own brand.
4. Click **Save**.

| Field | Manufacturer | Own packed | Loose |
|---|---|---|---|
| Brand | Yes | Picked from the own brands (default first) | No |
| Barcode | Required | Optional | No (PLU assigned automatically) |
| Pack Size / Pack Unit | Required | Required | No |
| MRP | Yes | Yes | No |
| Expiry Date | Yes | Yes | Yes |

The form also holds category, MRP, selling price, tax %, reorder level, unit type, and status. The purchase price is not entered here; it is set from the unit cost when stock is received on the **Purchases** page. If those fields are not visible in the dialog, set prices and category after create by editing, or ensure the product dialog is fully filled before save.

### Import products (bulk)

1. Click **Add Product** (bottom right) and choose **Import products**.
2. Click **Download template** and fill the **Products** sheet, one product per row. Columns: **Item Name**, **Product Type** (Manufacturer, Own packed or Loose), Brand, Pack Size, Pack Unit, HSN Code, GST %, MRP, Selling Price and Expiry Date (all types). Only Item Name and Product Type are required. The **Instructions** sheet explains each column and has examples.
3. Drag the Excel (.xlsx) or CSV file onto the dashed box, or click the box to choose it. Click the × next to the file name to remove it. Old .xls files must be saved as .xlsx first.
4. Optionally click **Check file** to see the result without saving anything, then click **Import**.

- Other columns in the file (e.g. Barcode, Category) are ignored. Set barcode, category, GST item and locations later by editing each product; purchase price and stock come from **Purchases**.
- Manufacturer items are imported without a barcode; no in-store barcode is generated for them. Find them later with the **Missing barcode** filter and add the barcode by editing each product.
- Own-packed items get an in-store barcode; loose items are sold per kg and get the next PLU.
- Reorder level is set to 10 for every imported product.
- **Expiry Date:** best entered as an Excel date (the template column is already formatted DD/MM/YYYY). Text is also accepted as `30/03/2027`, `30-03-2027`, `30.03.2027` or `2027-03-30`, always read as day/month/year. An invalid date fails the row.
- **Skipped** rows: a product with the same display name and type already exists. A repeat of an earlier row in the same file is also skipped.
- **Failed** rows: something in the row is wrong; the reason lists every problem.
- After the import, the summary shows created / skipped / failed counts and a table of skipped and failed rows. **Download report** saves those rows as CSV with Row, Status and Reason columns; fix the failed rows and import them again.
- Up to 5000 rows and 5 MB per file.

### Assign store locations

A product can be placed at several locations. Each location's role comes from its rack type — **display** (D rack, customer shelf), **storage** (S rack, backroom / overstock) or **promo** (P rack, end-cap, seasonal display). Stock stays a single total per product; locations only tell staff where it belongs.

1. In the product form, under **Store Locations**, click **Add Location**.
2. Pick the **Location** (shown as code · role · floor); the role chip appears next to it. Click **Primary** to mark the main location for that role.
3. Remove a row with the trash icon. **Save**.

- One primary per role; if none is marked, the first location of each role becomes primary.
- The same location cannot be added twice to a product.
- Only active locations can be newly assigned; existing assignments to an inactive location are kept.
- Create locations on the **Locations** page first.

### View, edit or delete

- Eye — detail dialog: picture, product no, name, type, status, brand, barcode, category, HSN code, MRP (packed items), selling price, purchase price, GST %, stock, reorder level, unit, expiry date (with days left) and locations; click **Edit** to open the edit form
- Pencil — edit and **Save**
- Trash — confirm **Delete this product?**

### Product picture (Admin, Supervisor)

Pictures show in the product list and on the shop website. Open a product with the pencil, then use **Add picture** (or **Replace**) next to the product type and pick a JPG, PNG or WEBP file up to 5 MB. The picture is saved at once; **Remove** deletes it. For a new product, save it first and then edit it to add the picture. A square photo of the pack on a plain background looks best; phone photos are turned upright automatically.

**Tips**

- Assign a unique barcode so POS scan works.
- Set **selling price** and **tax percent** before selling.
- **Reorder level** drives Dashboard low-stock and Inventory status chips.
- Manufacturer products need the maker's barcode entered here; own-packed products without one get an in-store barcode when their label is first printed.

---

## 6. Categories (Admin)

Groups products (Groceries, Beverages, Dairy, and so on). Sample data is seeded for Warsi Family Mart.

1. Open **Categories**.
2. **Add Category** — name (required), description, status Active / Inactive.
3. Pencil to edit; trash to delete (confirm first).

Inactive categories stay in history but should not be used for new products. Assign a category on each product so **Reports → Category Sales** is meaningful.

---

## 7. Store Locations (Admin)

Places in the store where products belong, so staff can put goods away and find them without searching.

**Columns:** Code, Type, Floor, Rack, Shelf, Description, Status, Actions.

A location is a rack, or one shelf of a rack. The rack name starts with its type letter:

| Type | Rack | Shelf codes |
|---|---|---|
| D - Display | `D01`, `D02`, … | `D01-1`, `D01-2`, … |
| S - Storage | `S01`, `S02`, … | `S01-1`, `S01-2`, … |
| P - Promo | `P01`, `P02`, … | `P01-1`, `P01-2`, … |

### Add or edit

1. Click **Add Location**.
2. Choose **Type** first. The next free rack (last rack + 1, for example `D03`) and shelf `1` are filled in.
3. Choose **Floor**: Ground or 1st.
4. **Rack** — keep the suggestion, pick an existing rack, or type a new one. For an existing rack, its floor and the next free shelf (last shelf + 1) are filled in.
5. **Shelf** — keep the suggestion or change it; leave empty for the whole rack.
6. The **Location code** (rack-shelf, for example `D01-2`) is shown below. Optional description.
7. **Save**. When editing, you can also change **Status**.

- The rack must start with the letter of its type.
- All shelves of a rack share one floor; changing the floor of a rack moves all its shelves.

### Actions

- Box icon — **Products at** the location: product no, product, role (and primary), stock
- Pencil — edit
- Block icon — deactivate (confirm first). Products assigned there keep the assignment, but the location can no longer be newly assigned.

Search by code or description. Print each location code as a shelf label so staff can match products to shelves.

---

## 8. Suppliers (Admin)

Vendor master used when recording purchases.

**Columns:** Code, Name, Contact, Phone, Email, Status, Actions.

### Add or edit

1. **Add Supplier**.
2. Enter **Supplier Name** (required).
3. Optional: contact person, phone, email, address, status.
4. **Save**. A supplier code is assigned.

Search works like Products. Only **active** suppliers appear in the New Purchase supplier list.

---

## 9. Purchases (Admin)

Goods-in: receiving stock from a supplier increases inventory.

### Record a purchase

1. Click **New Purchase**.
2. Select **Supplier** and **Purchase Date**.
3. Check **Bill Type** (see below). It is set from the supplier: **GST bill** when the supplier has a GSTIN, else **No GST (receipt / bill of supply)**.
4. Optionally click **Attach Bill** to add the supplier's bill (JPG, PNG, WEBP or PDF, up to 10 MB).
5. For each line: product, quantity, rate as on the bill → **Add**. MRP, selling price and **Expiry** are pre-filled from the product; change the expiry if this delivery has a different date. Saving the purchase sets that date as the product's expiry (a line left without an expiry keeps the current one). On a GST bill also enter **HSN** (pre-filled from the product) and **GST %** as printed on the bill.
6. Remove a line with the trash icon. The table shows line amounts and the items total.
7. Enter **Bill Grand Total** as printed on the bill. A difference of up to ₹1 from the items total is saved as round-off; a larger difference must be fixed before saving.
8. **Save Purchase**.

You need a supplier and at least one item. Success: **Purchase recorded**. The grid lists Purchase No, Date, Supplier, Amount, and Status (`completed` vs other).

### GST on purchases

| Bill type | Use for | GST claimed | Cost saved to stock |
|---|---|---|---|
| **GST bill** | Bills with the supplier's GSTIN, HSN and GST % | Yes, on lines with GST % entered | Rate without GST |
| **No GST** | Handwritten receipts, bills of supply (composition suppliers) | No | Full rate |

- Rates are entered as printed, GST included. GST is worked out from the line amount: at 5%, ₹1,050 is ₹1,000 taxable value + ₹50 GST.
- Leave **GST %** blank when the bill does not show it. That line's GST is not claimed and its cost is the full rate. The helper text shows the product's GST % for reference only.
- A GST bill needs a supplier with a GSTIN (set it on **Suppliers**). GST is split into CGST + SGST when the supplier's state (first two digits of the GSTIN) matches the store's, else IGST.
- The purchase cost saved to stock (used for profit and stock value) excludes claimed GST.
- Eye shows bill type, supplier GSTIN, HSN, GST % and GST per line (**Not claimed** when blank), taxable value, CGST / SGST or IGST, round-off and total.
- Editing a purchase recalculates GST and costs; changing the supplier may change the bill type.

### Supplier bill

- Paperclip icon in the grid — opens the attached bill in a new tab (disabled when no bill is attached)
- Eye → **Supplier Bill** section — **Upload Bill**, or **Open**, **Replace** and **Delete** an existing one

Do this when stock arrives so POS quantity stays accurate.

### Put-away list

Eye → **Put-away List** — every product on the purchase with its received quantity, main location (display primary first) and other locations, sorted by location code so goods can be placed in one walk. Products with no location are marked **Unassigned** and listed last.

---

## 10. Inventory (Admin)

Live stock and movement history.

### Stock Overview

- Product No, name, barcode, category, stock, reorder level
- Stock figure turns emphasis when at or below reorder
- Status: **In Stock**, **Low Stock**, or **Out of Stock**
- Search and refresh as on Products

### Adjust stock

Use for damage, shrinkage, found stock, or opening balances (not a supplier receipt — use Purchases for that).

1. Click the pencil on a row.
2. See **Current Stock**.
3. **Add Stock** or **Remove Stock**, quantity, and reason.
4. **Adjust Stock**.

### Stock Movements

Second tab: date, product, type (`in` / `out`), quantity, reference number, notes. Use it to audit how stock changed (sales, purchases, adjustments).

---

## 11. Barcode (Admin)

Print labels in three tabs. Loose items are not listed in the two barcode tabs; their labels are printed by the weighing scale.

### Manufacturer Labels

Reprint the maker's barcode when a pack's label is damaged.

1. Select a **Manufacturer** product that has a barcode.
2. Set how many labels, then **Add to List**. Same product again adds to the label count.
3. **Print Labels (n)** opens the print window. Labels are 2×1 inch (50.8×25.4mm). The label shows product name, barcode and MRP.

Only manufacturer products with a barcode are listed. Enter the maker's barcode in **Products**.

### Own Packed Labels

Legal Metrology labels for items packed in the store.

1. Select an **Own packed** product. Only products with a pack size are listed.
2. Enter **Packed On** and, optionally, **Best Before**; set how many labels, then **Add to List**.
3. Click **Print Packed Labels (n)**. Labels are 2×1 inch (50.8×25.4mm).

The label shows product name, net quantity, MRP, packed / best before dates and barcode. Packer address, customer care and FSSAI licence go on the product's front label. Pack size, MRP and barcode come from the product; a product without a barcode gets its in-store barcode automatically on first print.

### Name Labels

Labels with only a name (e.g. `Toor Daal`, `Kali Mirch`) for jars, bins and shelves.

1. Type any name, or pick a product's item name from the list and edit it if needed. The item does not have to exist in **Products**.
2. Set how many labels, then **Add to List**. Same name again adds to the label count.
3. Click **Print Name Labels (n)**. Labels are 2×1 inch (50.8×25.4mm). The name prints as large as fits, on one or two lines.

These labels have no barcode, quantity, MRP or dates. Use **Own Packed Labels** for packs you sell.

Remove a line with trash before printing.

---

## 12. Online Orders

Home delivery orders placed on your store's shop website (e.g. `demo-shop.mfmart.co.in`, `warsi-shop.mfmart.co.in`), for stores with online ordering switched on.

### New order alerts

- The **Online Orders** menu item shows the number of new orders waiting to be confirmed.
- While the staff app is open (any page, any tab), a new order plays a chime and shows a message within a few seconds.
- Click **Turn on** on the Online Orders page to also get desktop notifications when the tab is in the background. Clicking the notification opens Online Orders.

### Handle an order

The tabs are **New**, **To pack**, **Packed**, **Out for delivery**, **Delivered**, **Cancelled** and **All**; open orders show their count. Search by order number or mobile. Click an order to open it.

1. **Confirm** — accept a new order. The customer sees **Confirmed**.
2. **Pack** — enter what goes in the bag for each item: the weighed quantity for loose items (up to 10% over the ordered weight), or a lower number / **0** when an item is short. The bill is worked out again at the order's prices. Use **Edit packing** to correct it before delivery.
3. **Packing slip** — prints the address, items and the amount to collect.
4. **Out for delivery** — the order has left the store.
5. **Delivered** — choose how the customer paid (**Cash** or **UPI**, with an optional UPI reference) and confirm. The order is billed as a normal sale: tax invoice, loyalty points, stock taken off, and the payment goes into the **open cash drawer shift** (open one first if the store requires shifts). The delivery charge is billed as a separate line (SAC 996813, GST 18%). The customer is never charged more than the price shown when they ordered.

Stock is held for open orders, so other online customers cannot order it, but counter billing is not blocked. Customers can cancel their order themselves until it is packed.

Customers who turned on order updates on the shop website get a notification on their phone or computer when you **Confirm**, send the order **Out for delivery** (with the amount to keep ready), mark it **Delivered**, or cancel it (with your reason). Packing is not announced. The order page on the shop website also updates by itself.

### Cancel an order (Supervisor, Admin)

Click **Cancel order**, type a reason (shown to the customer) and confirm. The held stock is released. Delivered orders cannot be cancelled; use a return on **Invoices** instead.

---

## 13. Invoices

Sales history for Admin and Cashier.

### Find an invoice

- Search by invoice number
- Filter **From** / **To** dates (defaults: start of month → today)
- Refresh to reload
- Columns: Invoice No, Date, Customer, Amount, Status, Actions
- Status: **Completed**, **Returned** (every item returned) or **Voided**

### View and print

- Eye — detail dialog: date, customer (or **Walk-in**), payment mode, lines, subtotal, tax, total, plus any returns (credit notes) and void details
- Printer icon (grid or dialog) — print-friendly invoice in a new window

Walk-in sales have no customer name. Use this for reprints and end-of-day checks.

### Return items (full or partial)

1. Click the return icon on the row (or **Return** in the detail dialog).
2. For each item, enter **Return now** (up to the quantity not yet returned). Loose items accept decimals.
3. Leave **Restock** ticked to put the item back in stock. Untick it for damaged or expired goods.
4. Pick a **Reason** (Damaged / defective item, Expired / near expiry, Wrong item given, Customer changed mind, or **Other** to type your own), choose the **Refund mode** (Cash / Card / UPI) and click **Save Return**.
5. A credit note number (`CN…`) and the refund amount are shown. Refund the customer that amount.

- A sale can have several partial returns. Once every item is returned, its status becomes **Returned**.
- Cashiers can return items up to **7 days** after the sale. Supervisors can return items up to **15 days** after the sale; after that, an admin must process the return. Returns past the 7-day window are marked **Override**.

### Void a sale

Use this for billing mistakes. Click the void icon (or **Void** in the detail dialog), pick a reason (Wrong items billed, Wrong quantity or price, Wrong payment mode, Customer cancelled purchase, or **Other** to type your own) and confirm.

- The whole sale is cancelled and all items go back into stock. The invoice stays on record as **Voided**.
- Cashiers can only void their own sales on the same day. Supervisors can void any sale up to 7 days old. Admins can void any sale.
- A sale that already has returns cannot be voided. Return the remaining items instead.

---

## 14. Reports (Admin)

Analytics for a date range (default: start of month → today). The summary cards and the open tab load for the chosen dates; other tabs load when you open them. GST returns have their own page (see **GST Returns** below).

**Summary cards**

- Net Sales (sales minus returns; voided sales excluded)
- Transactions
- Avg Transaction

**Tabs**

| Tab | Columns |
|-----|---------|
| Top Products | Product, qty sold, revenue |
| Category Sales | Category, items sold, total sales |
| Cashier Performance | Cashier name, transactions, total sales |
| Payment Modes | Mode, bills, collected, refunds, refunded, net; plus net by day |
| Profit | Revenue, cost, gross profit and margin %, by product, category or day; expenses and net profit for the period |

**Payment Modes** is for matching takings with the cash drawer and bank statements:

- Days follow India time (midnight to midnight IST).
- A split bill counts under each mode it was paid by, for the amount paid by that mode. Voided sales are left out.
- Refunds are counted on the return date, under the refund mode chosen at return. Points credited back count under **Points**.
- The **Total (Cash + Card + UPI)** row leaves out loyalty points, since they are not money received.

**Profit** shows gross profit (sales minus purchase cost) and net profit (gross profit minus approved expenses):

- Switch between **By Product**, **By Category** and **By Day**; click a column heading to sort (e.g. lowest margin first to find items sold at a loss).
- Revenue is after all discounts (offers, near-expiry, coupons) and without GST. Loyalty points are a payment, not a discount, so they do not lower revenue.
- Cost is the purchase price saved on each bill line when it was billed (the batch's cost, else the product's), so later price changes do not alter past profit. Returns take off both revenue and cost on the return date.
- Days follow India time. Bills made before cost tracking started, and items with no purchase price, appear under **Revenue without Cost** and are left out of profit and margin.

Use this for purchasing, staffing, and daily/monthly review.

---

## 15. GST Returns (Admin)

Helps prepare the GST returns. Open **GST Returns** under **Insights** in the sidebar.

1. Choose **Monthly** and pick the **Return Month** (default: last month), or **Quarterly** and pick the **Return Quarter** (financial-year quarters: Q1 Apr–Jun, Q2 Jul–Sep, Q3 Oct–Dec, Q4 Jan–Mar; default: last quarter). The dates covered are shown next to the picker.
2. Switch between **GSTR-1** and **GSTR-3B**. Only the selected return is loaded.

- **GSTR-1** lists B2B invoices (buyer with GSTIN, table 4A), B2C Large (inter-state bills above ₹1,00,000, table 5), B2C Small by place of supply and rate (table 7, after its returns), nil rated / exempt (0% items, table 8), credit notes to registered buyers (CDNR) and on B2C Large bills (CDNUR), the HSN summary split into B2B and B2C (table 12), and invoice / credit note number ranges (table 13).
- **GSTR-3B** shows outward taxable and nil / exempt supplies after returns (3.1), inter-state sales to unregistered buyers (3.2), input tax credit from purchases (4), exempt / nil / no-GST purchases (5), and an estimate of tax paid from credit and in cash (6.1), with credit left to carry forward.
- Bills count on their bill date, credit notes on their return date and purchases on their purchase date. Voided bills are left out of the tables and counted as cancelled in table 13.
- Input tax credit comes only from **GST bill** purchase lines with GST % entered (see Purchases). The tax payment table is an estimate; the GST portal does the final set-off.
- Warnings at the top flag a missing store GSTIN or bill lines without an HSN code. 0% items are shown together as nil rated / exempt; split them as your CA advises.
- Check the figures with your CA before filing.

---

## 16. Users (Admin)

Staff accounts. Roles: **admin**, **supervisor** or **cashier**.

### Add a user

1. **Add User**.
2. Username, email, full name, password, role, status.
3. **Save**. Username cannot be changed later.

### Maintain users

- Pencil — email, name, role, status
- Lock — **Reset Password** (new password → **Reset**)
- Trash — confirm delete
- Search as on other lists

Inactive users should not sign in. Give cashiers **cashier**, floor supervisors **supervisor**; keep **admin** for owners and managers.

---

## 17. Audit Logs (Admin)

Who did what, and when. Default range: last 7 days.

**Filters:** Action (All, Create, Update, Delete, Login), Entity Type (Product, Category, Sale, User), From / To.

**Columns:** Timestamp, Action (color chip), Entity Type, Entity ID, User ID, IP Address.

Use after unexpected stock, price, or user changes.

---

## 18. Settings (Admin)

### Store Settings

Store name, phone, email, GST number, address. **Save Settings**. These values appear on invoices and identify the tenant.

### Billing Settings

- **Enable Tax Calculation**
- **Default Tax %** (seed default 18)
- **Invoice Prefix** (for example `INV` or `INV-`)
- **Invoice Footer Text** (for example *Thank you for shopping with us!*)
- **Require an open cash drawer shift for billing, returns and voids** (off by default)
- **Shift difference needing approval (₹)** (default 100)
- **Accept card payments** (off by default): shows **Card** as a payment mode at billing and as a refund mode on returns. Turn it on when the store has a card machine. Returns of a sale paid by card can always be refunded to card.

Save after changes. Currency in the UI is **₹**.

### Online Ordering Settings

- **Show this store on the shop website and take online orders** — switches online ordering on or off for the store.
- **Delivery pincodes** — 6-digit pincodes separated by commas (for example `210431`). Customers can only place orders to these pincodes; other addresses are greyed out at checkout. At least one pincode is needed to switch online ordering on.
- **Delivery charge (₹)** and **Free delivery from (₹)** — orders with items worth less than the free delivery amount pay the delivery charge (default ₹30 below ₹300).

Changes show on the shop website within about a minute.

### Product Settings

- **Own brands** — brand names for products the store packs itself, separated by commas (for example `MF, Ghar Ka`). The first one is the default for new own-packed products; the others can be picked in the product form. Default: `MF`.
- The brand is added to the end of the product name (`Toor Dal 1 kg Ghar Ka`). Existing products keep their brand when brands are renamed or removed here; to move a product to another brand, edit it and pick the new brand.
- Own-packed rows in a product import may name one of these brands in the **Brand** column; empty or unknown brands get the default.

### Payment Settings

The store's payment accounts. Only this store's admins can see or change them; other stores, supervisors and cashiers cannot. Every change is recorded in **Audit Logs** (secrets only as "saved" or not).

- **Store UPI ID** (for example `mfmart@okicici`): billing shows a payment QR code for this ID; empty = no QR code. Cashiers see only the QR code and the payee name.
- **UPI payee name**: name shown in the customer's UPI app (empty = store name)
- **Razorpay key ID, key secret and webhook secret** (not in use yet; for online payments later): the secrets are stored encrypted and are never shown again, only **Saved**. Leave a secret box empty to keep the saved one, type a new one to replace it, or click **Remove saved secret**. Secrets can be saved only once the server's `PAYMENT_ENCRYPTION_KEY` is set.

---

## 19. Recommended workflows

### First-time setup (Admin)

1. Log in as `admin`.
2. **Settings** — store and billing details.
3. **Users** — create cashier accounts; share passwords securely.
4. **Categories** — confirm or add groups.
5. **Locations** — create display (D), storage (S) and promo (P) racks and their shelves on each floor.
6. **Suppliers** — add vendors.
7. **Products** — name, category, prices, tax, reorder level, barcode, display and storage locations.
8. **Barcode** — reprint manufacturer barcodes; print own-packed labels.
9. **Purchases** or **Inventory → Adjust** — opening stock.
10. **Billing / POS** — test a sale; reprint from **Invoices**.

### Daily store operation

| Who | Tasks |
|-----|--------|
| Cashier | First cashier of the day: **Open Shift** with the opening float. Login → Billing → scan → checkout (cash/card/UPI) → next customer. Reprint from Invoices. At closing: **Close Shift** with the note-by-note count and print the Z report. Logout at shift end. |
| Cashier / packer | Keep **Online Orders** open: confirm new orders, pack, print the packing slip, send out, and mark **Delivered** when the payment is collected. |
| Supervisor | Record cash taken out (**Cash Out**), check the **X Report** during the day, approve shift differences on **Shifts**, cancel online orders that cannot be fulfilled. |
| Admin | Dashboard for sales and stock alerts → receive goods on Purchases → put goods away using the Put-away List → adjust exceptions in Inventory → print labels → Reports and Audit as needed. |

---

## 20. Troubleshooting

| Problem | What to try |
|---------|-------------|
| Login failed | Check username/password. Seed admin is `admin` / `admin123`. User must be **active**. |
| Product not found at POS | Product needs a matching **barcode**. Enter it in Products, or type the exact code. |
| Insufficient stock | Receive a purchase or **Add Stock** on Inventory. |
| Checkout disabled | Cart is empty — add at least one item. |
| Cashier cannot open Products | Expected. Only Dashboard, Billing, Invoices. |
| Product missing in Manufacturer Labels | Only manufacturer products with a barcode are listed. Enter the maker's barcode in Products. |
| Product missing in Own Packed Labels | Only own-packed products with a pack size are listed. Set the pack size in Products. |
| Invoice print window blank | Allow pop-ups for the site and try Print again. |
| "Return window of 7 days has passed" | Ask a supervisor (up to 15 days) or an admin to process the return. |
| Cannot void a sale | Cashiers can only void their own same-day sales; supervisors, any sale up to 7 days old. Sales with returns cannot be voided. |
| "No shift is open" | Click **Open Shift** on the Billing screen and enter the opening float. |
| Session lost | Sign in again. Logout, or 30 minutes without activity, clears the stored token. |
| Location missing in product form | Only active locations are listed. Create or reactivate it on **Locations**. |
| Put-away List shows **Unassigned** | Assign a location to that product on **Products**. |
| No sound or notification for online orders | Keep the staff app open in a browser tab, click anywhere on the page once (browsers block sound until then), and click **Turn on** on Online Orders. If notifications were blocked, allow them in the browser's site settings. |
| "Packed more than ordered" | Packed quantity cannot exceed the order (loose items: up to 10% over). |

---

## 21. Quick menu map

| Menu | Path | Who |
|------|------|-----|
| Dashboard | `/dashboard` | All |
| Billing / POS | `/billing` | All |
| Products | `/products` | Admin, Supervisor |
| Categories | `/categories` | Admin |
| Locations | `/locations` | Admin, Supervisor |
| Suppliers | `/suppliers` | Admin |
| Purchases | `/purchases` | Admin |
| Inventory | `/inventory` | Admin |
| Barcode | `/barcode` | Admin, Supervisor |
| Online Orders | `/online-orders` | All (cancel: Admin, Supervisor) |
| Invoices | `/invoices` | All |
| Shifts | `/shifts` | Admin, Supervisor |
| Expenses | `/expenses` | All (approve: Admin) |
| Reports | `/reports` | Admin |
| GST Returns | `/gst-returns` | Admin |
| Users | `/users` | Admin |
| Audit Logs | `/audit` | Admin |
| Settings | `/settings` | Admin |

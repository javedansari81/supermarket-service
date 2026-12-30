/**
 * TypeScript type definitions
 */

// Auth types
export interface LoginRequest {
  username: string;
  password: string;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
  expires_in: number;
  user_id: number;
  username: string;
  role: string;
  tenant_id: number;
  tenant_name: string;
  // Admin, or a user the admin allowed to use the Special Sale screen
  can_special_sale?: boolean;
}

export interface Role {
  id: number;
  role_name: string;
}

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: Role | string;
  role_id?: number;
  tenant_id: number;
  tenant_name?: string;
  status: string;
  last_login?: string;
  can_special_sale?: boolean;
}

// Tenant types
export interface Tenant {
  id: number;
  tenant_code: string;
  tenant_name: string;
  status: string;
  created_at: string;
}

// Category types
export interface Category {
  id: number;
  category_name: string;
  description?: string;
  gst_item_ids?: number[];
  status: string;
  created_at: string;
}

// GST lookup item (shared by all stores) and the category it is listed under in this store
export interface GstItem {
  id: number;
  item_name: string;
  hsn_code: string;
  gst_percent_loose: number | string;  // sold loose / weighed in front of customer
  gst_percent_packed: number | string; // pre-packaged and labelled
  category_id?: number | null;
  category_name?: string | null;
}

// Store location types
export type LocationRole = 'display' | 'storage' | 'promo';
export type LocationType = LocationRole;

export interface StoreLocation {
  id: number;
  location_code: string;
  location_type: LocationType;
  floor: string;
  rack_no: string;
  shelf_no?: string;
  description?: string;
  status: string;
}

export interface LocationSuggestion {
  location_type: LocationType;
  rack_no: string;
  shelf_no: string;
  floor?: string;
  existing_racks: string[];
}

export interface ProductLocation {
  id: number;
  location_id: number;
  location_code?: string;
  floor?: string;
  role: LocationRole;
  is_primary: boolean;
}

export interface LocationProduct {
  product_id: number;
  product_no: string;
  product_name: string;
  role: LocationRole;
  is_primary: boolean;
  stock_quantity: number | string;
}

export interface PutawayItem {
  product_id: number;
  product_no: string;
  product_name: string;
  quantity: number | string;
  locations: ProductLocation[];
}

// Product types
export type NetUnit = 'g' | 'kg' | 'ml' | 'L' | 'pcs' | 'pages';
// manufacturer = maker's barcode, own_packed = our barcode, loose = weighed, scale label (21 + PLU + weight)
export type ProductType = 'manufacturer' | 'own_packed' | 'loose';

export interface Product {
  id: number;
  product_no: string;
  product_name: string;
  item_name?: string | null;
  name_is_custom?: boolean;
  barcode?: string;
  category_id?: number;
  category_name?: string;
  category?: Category;
  brand?: string;
  hsn_code?: string;
  gst_item_id?: number | null;
  gst_overridden?: boolean;
  is_loose?: boolean;
  product_type?: ProductType;
  plu_code?: number | null;
  net_quantity?: number | string | null;
  net_unit?: NetUnit | null;
  expiry_date?: string;
  mrp?: number;
  selling_price?: number;
  purchase_price?: number;
  tax_percent?: number;
  stock_quantity: number;
  reorder_level?: number;
  unit_type: string;
  status: string;
  // false = sold in store only, hidden from the online shop
  sell_online?: boolean;
  locations?: ProductLocation[];
  // 800 px and 320 px pictures: absolute, or a path under the API base address (see imageSrc)
  image_url?: string | null;
  thumb_url?: string | null;
}

// Stock batch of a packed product (one per MRP / price / expiry)
export interface ProductBatch {
  id: number;
  product_id: number;
  batch_no?: string;
  barcode?: string;
  mrp?: number | string;
  selling_price?: number | string;
  purchase_price?: number | string;
  expiry_date?: string;
  quantity_received: number | string;
  quantity_left: number | string;
  purchase_id?: number;
}

// Supplier types
export interface Supplier {
  id: number;
  supplier_code: string;
  supplier_name: string;
  contact_person?: string;
  contact_no?: string;
  email?: string;
  address?: string;
  gst_no?: string;
  status: string;
}

// Customer types
export interface Customer {
  id: number;
  mobile: string;
  customer_name?: string;
  customer_gstin?: string;
  status: string;
  visits: number;
  total_spent: number;
  first_visit?: string;
  last_visit?: string;
  points_balance: number;
  points_value: number;
  points_expires_at?: string;
  // Owed from Special Sale bills; most the customer may owe (null = no limit)
  credit_balance?: number;
  credit_limit?: number | null;
  created_at: string;
}

// Customer credit (dues from Special Sale bills)
export interface OpenBill {
  sale_id: number;
  sale_no: string;
  invoice_no?: string | null;
  sale_date: string;
  total_amount: number;
  credit_amount: number;
  amount_due: number;
}

export interface CreditLedgerEntry {
  id: number;
  entry_type: 'sale_credit' | 'payment' | 'return_credit' | 'void_reversal' | 'adjustment';
  amount: number;
  balance_after: number;
  sale_id?: number | null;
  sale_no?: string | null;
  payment_id?: number | null;
  receipt_no?: string | null;
  return_no?: string | null;
  remarks?: string | null;
  created_by_name?: string | null;
  created_at: string;
}

export interface CustomerCredit {
  customer_id: number;
  mobile: string;
  customer_name?: string | null;
  credit_balance: number;
  credit_limit?: number | null;
  open_bills: OpenBill[];
  ledger: CreditLedgerEntry[];
  total: number;
  page: number;
  page_size: number;
}

export interface CreditPaymentReceipt {
  id: number;
  receipt_no: string;
  customer_id: number;
  customer_name?: string | null;
  mobile: string;
  mode: string;
  amount: number;
  reference?: string | null;
  remarks?: string | null;
  balance_before: number;
  balance_after: number;
  allocations: { sale_id: number; sale_no: string; amount: number }[];
  created_by_name?: string | null;
  created_at: string;
}

export interface DuesRow {
  customer_id: number;
  mobile: string;
  customer_name?: string | null;
  credit_balance: number;
  credit_limit?: number | null;
  open_bills: number;
  oldest_due_date?: string | null;
  days_overdue?: number | null;
  last_payment_at?: string | null;
}

export interface SpecialRateRow {
  sale_id: number;
  sale_no: string;
  sale_date: string;
  customer_name?: string | null;
  customer_phone?: string | null;
  product_name: string;
  quantity: number;
  unit_type?: string | null;
  selling_price: number;
  rate_charged: number;
  discount_amount: number;
  line_total: number;
  status: string;
  created_by_name?: string | null;
}

// Loyalty points types
export interface LoyaltySettings {
  enabled: boolean;
  earn_points_per_100: number;
  point_value: number;
  min_redeem_points: number;
  max_redeem_percent: number;
  expiry_days: number;
}

export interface LoyaltyTransaction {
  id: number;
  txn_type: 'earn' | 'redeem' | 'reverse' | 'refund' | 'adjust' | 'expire' | string;
  points: number;
  balance_after: number;
  sale_id?: number;
  sale_no?: string;
  return_id?: number;
  return_no?: string;
  remarks?: string;
  created_by?: number;
  created_by_name?: string;
  created_at: string;
}

export interface LoyaltyHistory {
  points_balance: number;
  points_value: number;
  points_expires_at?: string;
  items: LoyaltyTransaction[];
  total: number;
  page: number;
  page_size: number;
}

export interface CustomerSale {
  sale_id: number;
  sale_no: string;
  sale_date: string;
  invoice_id?: number;
  invoice_no?: string;
  item_count: number;
  total_amount: number;
  payment_mode?: string;
  status: string;
}

// Sale types
export interface SaleItem {
  product_id: number;
  batch_id?: number;
  mrp?: number;
  product_name?: string;
  barcode?: string;
  quantity: number;
  unit_price: number;
  discount_percent?: number;
  tax_percent?: number;
  line_total?: number;
}

export interface SalePayment {
  mode: string;
  amount: number;
  reference?: string;
}

export interface Sale {
  id: number;
  sale_no: string;
  sale_date: string;
  subtotal: number;
  tax_amount: number;
  discount_amount: number;
  total_amount: number;
  // A single mode, or 'split' when paid by more than one mode (see payments)
  payment_mode: string;
  payments: SalePayment[];
  cash_tendered?: number;
  change_given?: number;
  customer_name?: string;
  customer_phone?: string;
  customer_gstin?: string;
  customer_id?: number;
  place_of_supply?: string;
  is_interstate?: boolean;
  cgst_amount?: number;
  sgst_amount?: number;
  igst_amount?: number;
  status: string;
  voided_at?: string;
  voided_by?: number;
  void_reason?: string;
  items: SaleItem[];
  points_earned?: number;
  points_redeemed?: number;
  points_balance?: number;
  invoice_id?: number;
  invoice_no?: string;
}

// Sale return (credit note) types
export interface SaleReturnItem {
  id: number;
  sale_item_id: number;
  product_id: number;
  product_name: string;
  unit_type?: string;
  quantity: number;
  unit_price: number;
  taxable_value: number;
  tax_percent: number;
  tax_amount: number;
  line_total: number;
  restock: boolean;
}

export interface SaleReturn {
  id: number;
  sale_id: number;
  return_no: string;
  return_date: string;
  subtotal: number;
  tax_amount: number;
  discount_amount: number;
  total_amount: number;
  refund_mode: string;
  points_refunded?: number;
  points_refund_amount?: number;
  points_reversed?: number;
  reason?: string;
  window_override: boolean;
  created_by_name?: string;
  sale_no?: string;
  invoice_no?: string;
  customer_name?: string;
  customer_phone?: string;
  items: SaleReturnItem[];
}

export interface ReturnableItem {
  sale_item_id: number;
  product_id: number;
  product_name: string;
  unit_type?: string;
  is_loose: boolean;
  unit_price: number;
  line_total: number;
  sold_quantity: number;
  returned_quantity: number;
  returnable_quantity: number;
}

export interface ReturnableSale {
  sale_id: number;
  sale_no: string;
  sale_date: string;
  invoice_no?: string;
  status: string;
  payment_mode?: string;
  total_amount: number;
  returned_amount: number;
  days_since_sale: number;
  return_window_days: number;
  within_window: boolean;
  can_return: boolean;
  return_block_reason?: string;
  can_void: boolean;
  void_block_reason?: string;
  void_reason?: string;
  voided_at?: string;
  items: ReturnableItem[];
  returns: SaleReturn[];
}

// Invoice types
export interface Invoice {
  id: number;
  invoice_no: string;
  invoice_date: string;
  sale_id: number;
  total_amount: number;
  customer_name?: string;
  customer_phone?: string;
  customer_gstin?: string;
  cgst_amount?: number;
  sgst_amount?: number;
  igst_amount?: number;
  sale_status?: string;
}

// Dashboard types
export interface DashboardAdminData {
  gross_margin: number;
  gross_margin_pct: number | null;
  stock_value: number;
  expired_count: number;
  expiring_7_count: number;
  expiring_30_count: number;
  expiring_items: {
    product_id: number;
    product_name: string;
    expiry_date: string;
    days_left: number;
    stock_quantity: number;
    unit_type?: string;
  }[];
  reorder_items: {
    product_id: number;
    product_name: string;
    stock_quantity: number;
    reorder_level: number;
    unit_type?: string;
  }[];
  cashiers: { user_id: number; full_name: string; transactions: number; sales: number }[];
}

export interface DashboardData {
  today_sales: number;
  today_transactions: number;
  mtd_sales: number;
  low_stock_count: number;
  out_of_stock_count: number;
  total_products: number;
  total_categories: number;
  scope: 'store' | 'self';
  as_of: string;
  today: {
    avg_bill: number;
    items_per_bill: number;
    discount: number;
    discount_pct: number;
    yesterday_sales: number;
    last_week_sales: number;
    vs_yesterday_pct: number | null;
    vs_last_week_pct: number | null;
  };
  mtd: { transactions: number; prev_sales: number; vs_prev_pct: number | null };
  cancelled_today: { count: number; amount: number };
  returns_today: { count: number; amount: number };
  payment_mix: { mode: string; transactions: number; amount: number }[];
  hourly_sales: { hour: number; transactions: number; sales: number }[];
  daily_trend: { date: string; transactions: number; sales: number }[];
  top_products: { product_id: number; product_name: string; quantity: number; revenue: number }[];
  customers_today: { identified_bills: number; unique: number; repeat: number };
  admin: DashboardAdminData | null;
}

// Pagination
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

// Store expense; amounts arrive as decimal strings
export interface Expense {
  id: number;
  expense_date: string;
  category: string;
  amount: string;
  description?: string | null;
  payment_mode: string;
  status: 'pending' | 'approved' | 'rejected';
  created_by?: number | null;
  created_by_name?: string | null;
  decided_by_name?: string | null;
  reject_reason?: string | null;
}

export interface ExpenseListResponse extends PaginatedResponse<Expense> {
  approved_amount: string;
  pending_amount: string;
}

// Cashier shift (cash drawer) types; amounts arrive as decimal strings
export interface CashierShift {
  id: number;
  shift_no: string;
  status: 'open' | 'closed';
  opening_float: number;
  opened_by_name?: string | null;
  opened_at: string;
  closed_by_name?: string | null;
  closed_at?: string | null;
  counted_cash?: number | null;
  expected_cash?: number | null;
  difference?: number | null;
  close_note?: string | null;
  approval_status?: 'pending' | 'approved' | null;
  approved_by_name?: string | null;
  approved_at?: string | null;
  approval_note?: string | null;
  bill_count: number;
}

export interface ShiftCashMovement {
  id: number;
  movement_type: 'in' | 'out';
  amount: number;
  reason: string;
  created_by_name?: string | null;
  created_at: string;
}

export interface ShiftReport extends CashierShift {
  report_type: 'X' | 'Z';
  cash: {
    opening_float: number; cash_sales: number; cash_refunds: number; cash_voids: number;
    cash_in: number; cash_out: number; dues_cash?: number; expected_cash: number;
  };
  denominations: { value: number; count: number; amount: number }[];
  modes: { mode: string; collected: number; refunded: number; voided: number; net: number }[];
  cashiers: { user_id?: number | null; name: string; bills: number; amount: number }[];
  movements: ShiftCashMovement[];
  void_count: number;
  return_count: number;
  variance_limit: number;
  // Customer dues collected during the shift, per mode
  dues_collected?: { mode: string; payments: number; amount: number }[];
}

// Online orders (from the customer shop)
export type OnlineOrderStatus = 'placed' | 'confirmed' | 'packed' | 'out_for_delivery' | 'delivered' | 'cancelled';

export interface OnlineOrderItem {
  id: number;
  product_id: number;
  product_name: string;
  is_loose: boolean;
  unit_type?: string | null;
  quantity: number;
  packed_quantity?: number | null;
  mrp?: number | null;
  unit_price: number;
  offer_price: number;
  discount_source?: string | null;
  offer_name?: string | null;
  line_total: number;
}

export interface OnlineOrderSummary {
  id: number;
  order_no: string;
  status: OnlineOrderStatus;
  payment_method: 'cod' | 'online';
  payment_status: string;
  customer_name?: string | null;
  customer_mobile: string;
  delivery_pincode: string;
  item_count: number;
  created_at: string;
  mrp_total: number;
  discount_amount: number;
  items_total: number;
  delivery_charge: number;
  total_amount: number;
}

export interface OnlineOrder extends OnlineOrderSummary {
  items: OnlineOrderItem[];
  delivery_name: string;
  delivery_mobile: string;
  delivery_address: string;
  notes?: string | null;
  cancel_reason?: string | null;
  cancelled_by?: 'customer' | 'store' | null;
  confirmed_at?: string | null;
  packed_at?: string | null;
  dispatched_at?: string | null;
  delivered_at?: string | null;
  cancelled_at?: string | null;
  sale_id?: number | null;
  sale_no?: string | null;
  invoice_no?: string | null;
}

export interface OnlineOrderListResponse extends PaginatedResponse<OnlineOrderSummary> {
  counts: Partial<Record<OnlineOrderStatus, number>>;
}




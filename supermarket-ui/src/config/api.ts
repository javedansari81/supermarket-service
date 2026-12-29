/**
 * API Configuration
 */

export const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000/api/v1';

/** Product picture address: absolute URLs as they are, API paths joined to the API base */
export const imageSrc = (url?: string | null) =>
  !url ? undefined : /^https?:\/\//.test(url) ? url : `${API_BASE_URL}${url}`;

export const API_ENDPOINTS = {
  // Auth
  LOGIN: '/auth/login',
  LOGOUT: '/auth/logout',
  REFRESH: '/auth/refresh',
  ME: '/auth/me',
  
  // Tenants
  TENANTS: '/tenants',
  TENANT_CURRENT: '/tenants/current',
  
  // Users
  USERS: '/users',
  ROLES: '/users/roles',
  
  // Categories
  CATEGORIES: '/categories',
  CATEGORIES_ACTIVE: '/categories/active',

  // GST lookup items
  GST_ITEMS: '/gst-items',

  // Products
  PRODUCTS: '/products',
  PRODUCT_SEARCH: '/products/search',
  PRODUCTS_IMPORT: '/products/import',
  PRODUCTS_IMPORT_TEMPLATE: '/products/import/template',
  PRODUCTS_EXPORT: '/products/export',

  // Store locations
  LOCATIONS: '/locations',
  LOCATIONS_ACTIVE: '/locations/active',
  LOCATIONS_SUGGEST: '/locations/suggest',

  // Suppliers
  SUPPLIERS: '/suppliers',
  SUPPLIERS_ACTIVE: '/suppliers/active',
  
  // Purchases
  PURCHASES: '/purchases',
  
  // Inventory
  INVENTORY_STOCK: '/inventory/stock',
  INVENTORY_MOVEMENTS: '/inventory/movements',
  INVENTORY_ADJUST: '/inventory/adjust',

  // Repacking loose stock into own-packed products
  REPACKS: '/repacks',
  REPACK_SOURCE: '/repacks/sources',
  
  // Barcode
  BARCODE_CONFIGS: '/barcode/configs',
  BARCODE_GENERATE: '/barcode/generate',
  BARCODE_GENERATE_CODE: '/barcode/generate-code',
  BARCODE_PRINT: '/barcode/print',
  BARCODE_PACKED_LABELS: '/barcode/packed-labels',
  BARCODE_SCALE_EXPORT: '/barcode/scale-export',
  
  // Sales
  SALES: '/sales',
  SALE_RETURNS: '/sale-returns',
  HELD_BILLS: '/held-bills',

  // Online orders from the customer shop
  ONLINE_ORDERS: '/online-orders',
  ONLINE_ORDERS_STREAM: '/online-orders/stream',

  // Cashier shifts (cash drawer)
  SHIFTS: '/shifts',
  SHIFT_CURRENT: '/shifts/current',
  SHIFT_OPEN: '/shifts/open',

  // Near-expiry (clearance) discounts
  CLEARANCE_RULES: '/clearance/rules',
  CLEARANCE_SETTINGS: '/clearance/settings',
  CLEARANCE_NEAR_EXPIRY: '/clearance/near-expiry',
  CLEARANCE_MARKDOWN: '/clearance/markdown',

  // Festival / promotional offers
  OFFERS: '/offers',

  // Coupon codes
  COUPONS: '/coupons',
  COUPON_CHECK: '/sales/coupon-check',

  // Special Sale (negotiated rates; balance left unpaid)
  SPECIAL_PRICE_CHECK: '/sales/special/price-check',
  SPECIAL_RATES: '/sales/special-rates',

  // Customer credit (dues)
  CREDIT_CUSTOMERS: '/credit/customers',
  CREDIT_PAYMENTS: '/credit/payments',
  CREDIT_DUES: '/credit/dues',

  // Customers
  CUSTOMERS: '/customers',
  CUSTOMER_LOOKUP: '/customers/lookup',

  // Invoices
  INVOICES: '/invoices',
  
  // Reports
  REPORTS_DASHBOARD: '/reports/dashboard',
  REPORTS_SALES_SUMMARY: '/reports/sales-summary',
  REPORTS_TOP_PRODUCTS: '/reports/top-products',
  REPORTS_CATEGORY_SALES: '/reports/category-sales',
  REPORTS_CASHIER_PERFORMANCE: '/reports/cashier-performance',
  REPORTS_PAYMENT_MODES: '/reports/payment-modes',
  REPORTS_PROFIT: '/reports/profit',
  REPORTS_STOCK: '/reports/stock-report',
  REPORTS_GSTR1: '/reports/gst/gstr1',
  REPORTS_GSTR3B: '/reports/gst/gstr3b',
  
  // Settings
  SETTINGS: '/settings',
  SETTINGS_STORE: '/settings/store',
  SETTINGS_BILLING: '/settings/billing',
  SETTINGS_LOYALTY: '/settings/loyalty',
  SETTINGS_ONLINE: '/settings/online',
  SETTINGS_PRODUCTS: '/settings/products',
  SETTINGS_PAYMENT: '/settings/payment',
  SETTINGS_UPI_QR: '/settings/upi-qr',
  
  // Audit
  AUDIT_LOGS: '/audit',
};


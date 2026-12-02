-- =====================================================
-- Supermarket Management System - Special Sale (negotiated rates) and customer credit
-- Schema: mart
-- =====================================================

SET search_path TO mart, public;

-- Users the admin allows to use the Special Sale screen (admins always can)
ALTER TABLE users ADD COLUMN IF NOT EXISTS can_special_sale BOOLEAN NOT NULL DEFAULT FALSE;

-- 'special' = billed on the Special Sale screen (rates may be changed, part may be left as balance)
ALTER TABLE sales ADD COLUMN IF NOT EXISTS sale_type VARCHAR(20) NOT NULL DEFAULT 'regular';
ALTER TABLE sales DROP CONSTRAINT IF EXISTS sales_sale_type_check;
ALTER TABLE sales ADD CONSTRAINT sales_sale_type_check CHECK (sale_type IN ('regular', 'special'));

-- Part of the bill put on the customer's balance at checkout, and how much of it is still owed
ALTER TABLE sales ADD COLUMN IF NOT EXISTS credit_amount NUMERIC(12, 2) NOT NULL DEFAULT 0;
ALTER TABLE sales ADD COLUMN IF NOT EXISTS amount_due NUMERIC(12, 2) NOT NULL DEFAULT 0;
ALTER TABLE sales DROP CONSTRAINT IF EXISTS sales_amount_due_check;
ALTER TABLE sales ADD CONSTRAINT sales_amount_due_check
    CHECK (amount_due >= 0 AND amount_due <= credit_amount);
CREATE INDEX IF NOT EXISTS idx_sales_customer_due ON sales(customer_id) WHERE amount_due > 0;

-- 'credit' = the unpaid part of a bill
ALTER TABLE sale_payments DROP CONSTRAINT IF EXISTS sale_payments_mode_check;
ALTER TABLE sale_payments ADD CONSTRAINT sale_payments_mode_check
    CHECK (mode IN ('cash', 'card', 'upi', 'points', 'credit'));

-- Part of a return taken off the bill's balance instead of refunded;
-- refund_mode 'credit' when all of it was
ALTER TABLE sale_returns ADD COLUMN IF NOT EXISTS credit_adjusted NUMERIC(12, 2) NOT NULL DEFAULT 0;
ALTER TABLE sale_returns DROP CONSTRAINT IF EXISTS sale_returns_refund_mode_check;
ALTER TABLE sale_returns ADD CONSTRAINT sale_returns_refund_mode_check
    CHECK (refund_mode IN ('cash', 'card', 'upi', 'points', 'credit'));

-- Customer's total due (sum of amount_due of their bills) and optional limit
ALTER TABLE customers ADD COLUMN IF NOT EXISTS credit_balance NUMERIC(12, 2) NOT NULL DEFAULT 0;
ALTER TABLE customers ADD COLUMN IF NOT EXISTS credit_limit NUMERIC(12, 2);
ALTER TABLE customers DROP CONSTRAINT IF EXISTS customers_credit_balance_check;
ALTER TABLE customers ADD CONSTRAINT customers_credit_balance_check CHECK (credit_balance >= 0);
ALTER TABLE customers DROP CONSTRAINT IF EXISTS customers_credit_limit_check;
ALTER TABLE customers ADD CONSTRAINT customers_credit_limit_check
    CHECK (credit_limit IS NULL OR credit_limit >= 0);

-- Dues collected from a customer after the bill
CREATE TABLE IF NOT EXISTS customer_payments (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    receipt_no VARCHAR(50) NOT NULL,
    mode VARCHAR(20) NOT NULL CHECK (mode IN ('cash', 'card', 'upi')),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    reference VARCHAR(50),
    remarks TEXT,
    shift_id INTEGER REFERENCES cashier_shifts(id),
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_customer_payments_tenant_receipt UNIQUE (tenant_id, receipt_no)
);

CREATE INDEX IF NOT EXISTS idx_customer_payments_customer ON customer_payments(customer_id);
CREATE INDEX IF NOT EXISTS idx_customer_payments_shift ON customer_payments(shift_id);

-- Which bills a payment (or write-off) cleared, oldest bill first
CREATE TABLE IF NOT EXISTS customer_payment_allocations (
    id SERIAL PRIMARY KEY,
    payment_id INTEGER NOT NULL REFERENCES customer_payments(id) ON DELETE CASCADE,
    sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0)
);

CREATE INDEX IF NOT EXISTS idx_customer_payment_allocations_payment ON customer_payment_allocations(payment_id);
CREATE INDEX IF NOT EXISTS idx_customer_payment_allocations_sale ON customer_payment_allocations(sale_id);

-- Every change to a customer's balance (+ owed more, - owed less) with the balance after it
CREATE TABLE IF NOT EXISTS customer_ledger (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    entry_type VARCHAR(20) NOT NULL CHECK (entry_type IN
        ('sale_credit', 'payment', 'return_credit', 'void_reversal', 'adjustment')),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount <> 0),
    balance_after NUMERIC(12, 2) NOT NULL CHECK (balance_after >= 0),
    sale_id INTEGER REFERENCES sales(id) ON DELETE SET NULL,
    payment_id INTEGER REFERENCES customer_payments(id) ON DELETE SET NULL,
    return_id INTEGER REFERENCES sale_returns(id) ON DELETE SET NULL,
    remarks TEXT,
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_customer_ledger_customer ON customer_ledger(customer_id, id);
CREATE INDEX IF NOT EXISTS idx_customer_ledger_tenant ON customer_ledger(tenant_id);

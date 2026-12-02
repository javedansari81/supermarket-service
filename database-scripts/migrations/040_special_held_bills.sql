-- =====================================================
-- Supermarket Management System - Held bills on the Special Sale screen
-- Schema: mart
-- =====================================================

SET search_path TO mart, public;

-- 'special' = held on the Special Sale screen; its lines keep the agreed rate (items[].rate),
-- checked again at checkout
ALTER TABLE held_bills ADD COLUMN IF NOT EXISTS sale_type VARCHAR(20) NOT NULL DEFAULT 'regular';
ALTER TABLE held_bills DROP CONSTRAINT IF EXISTS held_bills_sale_type_check;
ALTER TABLE held_bills ADD CONSTRAINT held_bills_sale_type_check CHECK (sale_type IN ('regular', 'special'));

CREATE INDEX IF NOT EXISTS idx_held_bills_tenant_type ON held_bills(tenant_id, sale_type);

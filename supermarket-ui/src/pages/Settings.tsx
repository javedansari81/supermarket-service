/**
 * Settings Page
 */
import React, { useState, useEffect } from 'react';
import {
  Box, Typography, Card, CardContent, TextField, Button,
  Tabs, Tab, Switch, FormControlLabel, Alert,
} from '@mui/material';
import Grid from '@mui/material/Grid';
import { Save } from '@mui/icons-material';
import api from '../services/api';
import PageHeader from '../components/layout/PageHeader';
import SearchableSelect from '../components/common/SearchableSelect';
import { API_ENDPOINTS } from '../config/api';
import { INDIAN_STATES, stateNameFromCode } from '../config/gst';
import { LoyaltySettings } from '../types';
import toast from 'react-hot-toast';

interface StoreSettings {
  store_name: string; store_address: string; store_phone: string; store_email: string;
  gstin: string; store_state: string; fssai_license: string;
}
interface BillingSettings {
  currency_symbol: string; tax_inclusive_pricing: boolean; default_tax_percent: number;
  invoice_prefix: string; invoice_footer: string;
  shift_required: boolean; shift_variance_limit: number;
  card_payments_enabled: boolean;
  // Most a Special Sale rate may be below the selling price (%); null = no limit
  special_sale_max_discount_percent: number | null;
}
// Store payment accounts (admins only); secrets are never sent back, only whether they are saved
interface PaymentSettings {
  upi_id: string; upi_payee_name: string; razorpay_key_id: string;
  razorpay_key_secret_set: boolean; razorpay_webhook_secret_set: boolean; encryption_configured: boolean;
}
interface OnlineSettings {
  enabled: boolean; delivery_charge: number; free_delivery_min: number; delivery_pincodes: string[];
}

// Own brands for own-packed products, typed comma-separated; the first is the default
const splitBrands = (text: string) => {
  const seen = new Set<string>();
  return text.split(',').map((b) => b.trim().replace(/\s+/g, ' ')).filter((b) => {
    const key = b.toLowerCase();
    if (!b || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
};
const MAX_BRAND_LENGTH = 30;

const PINCODE_REGEX = /^[1-9][0-9]{5}$/;
const splitPincodes = (text: string) => text.split(/[\s,]+/).map((p) => p.trim()).filter(Boolean);

const GSTIN_REGEX = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/;
const UPI_ID_REGEX = /^[a-zA-Z0-9._-]{2,256}@[a-zA-Z][a-zA-Z0-9]{1,63}$/;
const RAZORPAY_KEY_ID_REGEX = /^rzp_(test|live)_[A-Za-z0-9]{8,40}$/;
const EMPTY_PAYMENT: PaymentSettings = {
  upi_id: '', upi_payee_name: '', razorpay_key_id: '',
  razorpay_key_secret_set: false, razorpay_webhook_secret_set: false, encryption_configured: false,
};

const Settings: React.FC = () => {
  const [tab, setTab] = useState(0);
  const [loading, setLoading] = useState(false);
  const [storeSettings, setStoreSettings] = useState<StoreSettings>({
    store_name: '', store_address: '', store_phone: '', store_email: '',
    gstin: '', store_state: '', fssai_license: ''
  });
  const [billingSettings, setBillingSettings] = useState<BillingSettings>({
    currency_symbol: '₹', tax_inclusive_pricing: true, default_tax_percent: 0,
    invoice_prefix: 'INV', invoice_footer: 'Thank you for shopping!',
    shift_required: false, shift_variance_limit: 100, card_payments_enabled: false,
    special_sale_max_discount_percent: null,
  });
  const [paymentSettings, setPaymentSettings] = useState<PaymentSettings>(EMPTY_PAYMENT);
  // New secret typed by the admin ('' = keep the saved one), or marked for removal
  const [newSecrets, setNewSecrets] = useState({ key: '', webhook: '' });
  const [removeSecrets, setRemoveSecrets] = useState({ key: false, webhook: false });
  const [loyaltySettings, setLoyaltySettings] = useState<LoyaltySettings>({
    enabled: false, earn_points_per_100: 1, point_value: 1, min_redeem_points: 100,
    max_redeem_percent: 50, expiry_days: 365
  });
  const [onlineSettings, setOnlineSettings] = useState<OnlineSettings>({
    enabled: false, delivery_charge: 30, free_delivery_min: 300, delivery_pincodes: [],
  });
  const [pincodeText, setPincodeText] = useState('');
  const [ownBrandsText, setOwnBrandsText] = useState('MF');
  const ownBrands = splitBrands(ownBrandsText);
  const longBrand = ownBrands.find((b) => b.length > MAX_BRAND_LENGTH);
  const badPincodes = splitPincodes(pincodeText).filter((p) => !PINCODE_REGEX.test(p));
  const gstinError = !!storeSettings.gstin && !GSTIN_REGEX.test(storeSettings.gstin);
  const upiIdError = !!paymentSettings.upi_id.trim() && !UPI_ID_REGEX.test(paymentSettings.upi_id.trim());
  const keyIdError = !!paymentSettings.razorpay_key_id.trim()
    && !RAZORPAY_KEY_ID_REGEX.test(paymentSettings.razorpay_key_id.trim());
  const gstinStateMismatch = !gstinError && !!storeSettings.gstin && !!storeSettings.store_state
    && stateNameFromCode(storeSettings.gstin.slice(0, 2)) !== storeSettings.store_state;

  const handleGstinChange = (value: string) => {
    const gstin = value.toUpperCase().replace(/[^0-9A-Z]/g, '').slice(0, 15);
    const stateFromGstin = gstin.length >= 2 ? stateNameFromCode(gstin.slice(0, 2)) : '';
    setStoreSettings({ ...storeSettings, gstin, store_state: stateFromGstin || storeSettings.store_state });
  };

  useEffect(() => {
    const fetchSettings = async () => {
      try {
        const [store, billing, loyalty, online, payment, products] = await Promise.all([
          api.get(API_ENDPOINTS.SETTINGS_STORE),
          api.get(API_ENDPOINTS.SETTINGS_BILLING),
          api.get(API_ENDPOINTS.SETTINGS_LOYALTY),
          api.get<OnlineSettings>(API_ENDPOINTS.SETTINGS_ONLINE),
          api.get<PaymentSettings>(API_ENDPOINTS.SETTINGS_PAYMENT),
          api.get<{ own_brands: string[] }>(API_ENDPOINTS.SETTINGS_PRODUCTS),
        ]);
        if (products.data) setOwnBrandsText(products.data.own_brands.join(', '));
        if (payment.data) setPaymentSettings(payment.data);
        if (online.data) {
          setOnlineSettings({ ...online.data, delivery_charge: Number(online.data.delivery_charge),
            free_delivery_min: Number(online.data.free_delivery_min) });
          setPincodeText(online.data.delivery_pincodes.join(', '));
        }
        if (store.data) setStoreSettings((prev) => ({ ...prev, ...store.data }));
        if (billing.data) setBillingSettings((prev) => ({
          ...prev, ...billing.data, shift_variance_limit: Number(billing.data.shift_variance_limit ?? 100),
          special_sale_max_discount_percent: billing.data.special_sale_max_discount_percent != null
            ? Number(billing.data.special_sale_max_discount_percent) : null,
        }));
        if (loyalty.data) setLoyaltySettings({ ...loyalty.data, point_value: Number(loyalty.data.point_value) });
      } catch (error) { console.error('Failed to load settings'); }
    };
    fetchSettings();
  }, []);

  const applyOnline = (data: OnlineSettings) => {
    setOnlineSettings({ ...data, delivery_charge: Number(data.delivery_charge),
      free_delivery_min: Number(data.free_delivery_min) });
    setPincodeText(data.delivery_pincodes.join(', '));
  };

  const saveOnlineSettings = async () => {
    const delivery_pincodes = splitPincodes(pincodeText);
    if (badPincodes.length) { toast.error(`Invalid pincode: ${badPincodes[0]}`); return; }
    if (onlineSettings.enabled && !delivery_pincodes.length) {
      toast.error('Add at least one delivery pincode'); return;
    }
    setLoading(true);
    try {
      const response = await api.put<OnlineSettings>(API_ENDPOINTS.SETTINGS_ONLINE,
        { ...onlineSettings, delivery_pincodes });
      applyOnline(response.data);
      toast.success('Online ordering settings saved');
    } catch (error: any) {
      const detail = error.response?.data?.detail;
      toast.error(Array.isArray(detail) ? detail[0]?.msg : detail || 'Failed to save settings');
    }
    finally { setLoading(false); }
  };

  const saveStoreSettings = async () => {
    if (!storeSettings.store_name.trim()) { toast.error('Store name is required'); return; }
    if (gstinError) { toast.error('GSTIN is not valid'); return; }
    setLoading(true);
    try {
      const response = await api.put(API_ENDPOINTS.SETTINGS_STORE, storeSettings);
      setStoreSettings((prev) => ({ ...prev, ...response.data }));
      toast.success('Store settings saved');
    } catch (error: any) {
      const detail = error.response?.data?.detail;
      toast.error(Array.isArray(detail) ? detail[0]?.msg : detail || 'Failed to save settings');
    }
    finally { setLoading(false); }
  };

  const saveBillingSettings = async () => {
    setLoading(true);
    try {
      await api.put(API_ENDPOINTS.SETTINGS_BILLING, billingSettings);
      toast.success('Billing settings saved');
    } catch (error: any) {
      const detail = error.response?.data?.detail;
      toast.error(Array.isArray(detail) ? detail[0]?.msg : detail || 'Failed to save settings');
    }
    finally { setLoading(false); }
  };

  const secretValue = (typed: string, remove: boolean) => (typed.trim() ? typed.trim() : remove ? '' : null);

  const savePaymentSettings = async () => {
    if (upiIdError) { toast.error('UPI ID is not valid'); return; }
    if (keyIdError) { toast.error('Razorpay key ID is not valid'); return; }
    setLoading(true);
    try {
      const response = await api.put<PaymentSettings>(API_ENDPOINTS.SETTINGS_PAYMENT, {
        upi_id: paymentSettings.upi_id, upi_payee_name: paymentSettings.upi_payee_name,
        razorpay_key_id: paymentSettings.razorpay_key_id,
        razorpay_key_secret: secretValue(newSecrets.key, removeSecrets.key),
        razorpay_webhook_secret: secretValue(newSecrets.webhook, removeSecrets.webhook),
      });
      setPaymentSettings(response.data);
      setNewSecrets({ key: '', webhook: '' });
      setRemoveSecrets({ key: false, webhook: false });
      toast.success('Payment settings saved');
    } catch (error: any) {
      const detail = error.response?.data?.detail;
      toast.error(Array.isArray(detail) ? detail[0]?.msg : detail || 'Failed to save settings');
    }
    finally { setLoading(false); }
  };

  const saveProductSettings = async () => {
    if (!ownBrands.length) { toast.error('Add at least one own brand'); return; }
    if (longBrand) { toast.error(`Brand "${longBrand}" is longer than ${MAX_BRAND_LENGTH} characters`); return; }
    setLoading(true);
    try {
      const response = await api.put<{ own_brands: string[] }>(API_ENDPOINTS.SETTINGS_PRODUCTS,
        { own_brands: ownBrands });
      setOwnBrandsText(response.data.own_brands.join(', '));
      toast.success('Product settings saved');
    } catch (error: any) {
      const detail = error.response?.data?.detail;
      toast.error(Array.isArray(detail) ? detail[0]?.msg : detail || 'Failed to save settings');
    }
    finally { setLoading(false); }
  };

  const saveLoyaltySettings = async () => {
    setLoading(true);
    try {
      const response = await api.put(API_ENDPOINTS.SETTINGS_LOYALTY, loyaltySettings);
      setLoyaltySettings({ ...response.data, point_value: Number(response.data.point_value) });
      toast.success('Loyalty settings saved');
    } catch (error: any) {
      const detail = error.response?.data?.detail;
      toast.error(Array.isArray(detail) ? detail[0]?.msg : detail || 'Failed to save settings');
    }
    finally { setLoading(false); }
  };

  const setLoyaltyNumber = (key: keyof LoyaltySettings, value: string, decimal = false) =>
    setLoyaltySettings({ ...loyaltySettings, [key]: (decimal ? parseFloat(value) : parseInt(value, 10)) || 0 });

  return (
    <Box>
      <PageHeader title="Settings" />
      <Card>
        <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ px: 2, borderBottom: 1, borderColor: 'divider' }}>
          <Tab label="Store" />
          <Tab label="Billing" />
          <Tab label="Loyalty Points" />
          <Tab label="Online Ordering" />
          <Tab label="Payments" />
          <Tab label="Products" />
        </Tabs>
      {tab === 0 && (
          <CardContent sx={{ p: 3 }}>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
              Printed on invoices and packed-goods labels.
            </Typography>
            <Grid container spacing={3}>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Store Name" value={storeSettings.store_name}
                  onChange={(e) => setStoreSettings({ ...storeSettings, store_name: e.target.value })} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Phone" value={storeSettings.store_phone}
                  onChange={(e) => setStoreSettings({ ...storeSettings, store_phone: e.target.value })} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Email" value={storeSettings.store_email}
                  onChange={(e) => setStoreSettings({ ...storeSettings, store_email: e.target.value })} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="GSTIN" value={storeSettings.gstin} error={gstinError}
                  placeholder="e.g. 27ABCDE1234F1Z5"
                  helperText={gstinError ? '15 characters: state code, PAN, entity no., Z, check character'
                    : 'Printed on every tax invoice'}
                  onChange={(e) => handleGstinChange(e.target.value)} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <SearchableSelect label="State" value={storeSettings.store_state}
                  helperText="Place of supply for CGST/SGST"
                  onChange={(v) => setStoreSettings({ ...storeSettings, store_state: v })}
                  options={INDIAN_STATES.map((s) => ({ value: s.name, label: `${s.code} - ${s.name}` }))} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="FSSAI Licence No." value={storeSettings.fssai_license}
                  helperText="Optional, 14 digits"
                  onChange={(e) => setStoreSettings({ ...storeSettings, fssai_license: e.target.value.replace(/[^0-9]/g, '').slice(0, 14) })} />
              </Grid>
              {gstinStateMismatch && (
                <Grid size={12}>
                  <Alert severity="warning">The GSTIN state code does not match the selected state.</Alert>
                </Grid>
              )}
              <Grid size={12}>
                <TextField fullWidth label="Full Address" multiline rows={3} value={storeSettings.store_address}
                  helperText="Printed on invoices and packed-goods labels (include city and PIN code)"
                  onChange={(e) => setStoreSettings({ ...storeSettings, store_address: e.target.value })} />
              </Grid>
              <Grid size={12} sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                <Button variant="contained" startIcon={<Save />} onClick={saveStoreSettings} disabled={loading}>
                  Save Settings
                </Button>
              </Grid>
            </Grid>
          </CardContent>
      )}
      {tab === 1 && (
          <CardContent sx={{ p: 3 }}>
            <Grid container spacing={3}>
              <Grid size={12}>
                <FormControlLabel
                  control={<Switch checked={billingSettings.tax_inclusive_pricing}
                    onChange={(e) => setBillingSettings({ ...billingSettings, tax_inclusive_pricing: e.target.checked })} />}
                  label="Selling prices include GST" />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Invoice Prefix" value={billingSettings.invoice_prefix}
                  helperText="Max 16 characters in total invoice number (GST rule)"
                  onChange={(e) => setBillingSettings({ ...billingSettings, invoice_prefix: e.target.value.toUpperCase().replace(/[^A-Z0-9/-]/g, '') })} />
              </Grid>
              <Grid size={12}>
                <TextField fullWidth label="Invoice Footer Text" multiline rows={2} value={billingSettings.invoice_footer}
                  onChange={(e) => setBillingSettings({ ...billingSettings, invoice_footer: e.target.value })} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <FormControlLabel
                  control={<Switch checked={billingSettings.shift_required}
                    onChange={(e) => setBillingSettings({ ...billingSettings, shift_required: e.target.checked })} />}
                  label="Require an open cash drawer shift for billing, returns and voids" />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Shift difference needing approval (₹)" type="number"
                  value={billingSettings.shift_variance_limit}
                  helperText="A closing count short or over by more than this waits for supervisor approval"
                  inputProps={{ min: 0, step: '1' }}
                  onChange={(e) => setBillingSettings({ ...billingSettings, shift_variance_limit: Math.max(0, Number(e.target.value) || 0) })} />
              </Grid>
              <Grid size={12}>
                <FormControlLabel
                  control={<Switch checked={billingSettings.card_payments_enabled}
                    onChange={(e) => setBillingSettings({ ...billingSettings, card_payments_enabled: e.target.checked })} />}
                  label="Accept card payments (turn on when the store has a card machine)" />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Special Sale: most below selling price (%)" type="number"
                  value={billingSettings.special_sale_max_discount_percent ?? ''}
                  helperText="Empty = no limit. A rate can never go below purchase cost either way."
                  inputProps={{ min: 0, max: 99.99, step: '0.5' }}
                  onChange={(e) => setBillingSettings({
                    ...billingSettings,
                    special_sale_max_discount_percent: e.target.value === '' || Number(e.target.value) <= 0
                      ? null : Math.min(99.99, Number(e.target.value)),
                  })} />
              </Grid>
              <Grid size={12} sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                <Button variant="contained" startIcon={<Save />} onClick={saveBillingSettings} disabled={loading}>
                  Save Settings
                </Button>
              </Grid>
            </Grid>
          </CardContent>
      )}
      {tab === 2 && (
          <CardContent sx={{ p: 3 }}>
            <Grid container spacing={3}>
              <Grid size={12}>
                <FormControlLabel
                  control={<Switch checked={loyaltySettings.enabled}
                    onChange={(e) => setLoyaltySettings({ ...loyaltySettings, enabled: e.target.checked })} />}
                  label="Customers earn and redeem points (identified by mobile number)" />
              </Grid>
              <Grid size={{ xs: 12, md: 4 }}>
                <TextField fullWidth label="Points earned per ₹100" type="number"
                  value={loyaltySettings.earn_points_per_100} disabled={!loyaltySettings.enabled}
                  helperText="On the amount paid by cash, card or UPI"
                  onChange={(e) => setLoyaltyNumber('earn_points_per_100', e.target.value)} />
              </Grid>
              <Grid size={{ xs: 12, md: 4 }}>
                <TextField fullWidth label="Value of 1 point (₹)" type="number"
                  value={loyaltySettings.point_value} disabled={!loyaltySettings.enabled}
                  inputProps={{ step: 0.01, min: 0.01 }}
                  onChange={(e) => setLoyaltyNumber('point_value', e.target.value, true)} />
              </Grid>
              <Grid size={{ xs: 12, md: 4 }}>
                <TextField fullWidth label="Minimum points to redeem" type="number"
                  value={loyaltySettings.min_redeem_points} disabled={!loyaltySettings.enabled}
                  onChange={(e) => setLoyaltyNumber('min_redeem_points', e.target.value)} />
              </Grid>
              <Grid size={{ xs: 12, md: 4 }}>
                <TextField fullWidth label="Max % of bill payable by points" type="number"
                  value={loyaltySettings.max_redeem_percent} disabled={!loyaltySettings.enabled}
                  onChange={(e) => setLoyaltyNumber('max_redeem_percent', e.target.value)} />
              </Grid>
              <Grid size={{ xs: 12, md: 4 }}>
                <TextField fullWidth label="Expire after inactivity (days)" type="number"
                  value={loyaltySettings.expiry_days} disabled={!loyaltySettings.enabled}
                  helperText="0 = points never expire"
                  onChange={(e) => setLoyaltyNumber('expiry_days', e.target.value)} />
              </Grid>
              <Grid size={12} sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                <Button variant="contained" startIcon={<Save />} onClick={saveLoyaltySettings} disabled={loading}>
                  Save Settings
                </Button>
              </Grid>
            </Grid>
          </CardContent>
      )}
      {tab === 3 && (
          <CardContent sx={{ p: 3 }}>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
              Home delivery orders from the shop website. Customers can only order to the pincodes listed here.
            </Typography>
            <Grid container spacing={3}>
              <Grid size={12}>
                <FormControlLabel
                  control={<Switch checked={onlineSettings.enabled}
                    onChange={(e) => setOnlineSettings({ ...onlineSettings, enabled: e.target.checked })} />}
                  label="Show this store on the shop website and take online orders" />
              </Grid>
              <Grid size={12}>
                <TextField fullWidth label="Delivery pincodes" value={pincodeText} error={badPincodes.length > 0}
                  placeholder="e.g. 210431, 210432"
                  helperText={badPincodes.length ? `Not a valid pincode: ${badPincodes.join(', ')}`
                    : '6-digit pincodes separated by commas. Orders to other pincodes are refused.'}
                  onChange={(e) => setPincodeText(e.target.value.replace(/[^0-9,\s]/g, ''))} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Delivery charge (₹)" type="number" value={onlineSettings.delivery_charge}
                  inputProps={{ min: 0, step: '1' }}
                  onChange={(e) => setOnlineSettings({ ...onlineSettings, delivery_charge: Math.max(0, Number(e.target.value) || 0) })} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Free delivery from (₹)" type="number" value={onlineSettings.free_delivery_min}
                  helperText="Orders with items worth this much or more are delivered free"
                  inputProps={{ min: 0, step: '1' }}
                  onChange={(e) => setOnlineSettings({ ...onlineSettings, free_delivery_min: Math.max(0, Number(e.target.value) || 0) })} />
              </Grid>
              <Grid size={12} sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                <Button variant="contained" startIcon={<Save />} onClick={saveOnlineSettings} disabled={loading}>
                  Save Settings
                </Button>
              </Grid>
            </Grid>
          </CardContent>
      )}
      {tab === 4 && (
          <CardContent sx={{ p: 3 }}>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
              This store's payment accounts. Only this store's admins can see or change them.
            </Typography>
            <Grid container spacing={3}>
              <Grid size={12}><Typography fontWeight={600}>UPI QR code at billing</Typography></Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="Store UPI ID" value={paymentSettings.upi_id}
                  placeholder="e.g. mfmart@okicici" error={upiIdError}
                  helperText={upiIdError ? 'Enter a UPI ID like name@bank'
                    : 'Billing shows a QR code for UPI payments to this ID. Leave empty for no QR code.'}
                  inputProps={{ maxLength: 100 }}
                  onChange={(e) => setPaymentSettings({ ...paymentSettings, upi_id: e.target.value.replace(/\s/g, '') })} />
              </Grid>
              <Grid size={{ xs: 12, md: 6 }}>
                <TextField fullWidth label="UPI payee name" value={paymentSettings.upi_payee_name}
                  helperText="Shown in the customer's UPI app (empty = store name)"
                  inputProps={{ maxLength: 50 }}
                  onChange={(e) => setPaymentSettings({ ...paymentSettings, upi_payee_name: e.target.value })} />
              </Grid>
              <Grid size={12}>
                <Typography fontWeight={600}>Razorpay (online payments, not in use yet)</Typography>
                <Typography variant="body2" color="text.secondary">
                  Keys can be saved now for later. Secrets are stored encrypted and are never shown again.
                </Typography>
              </Grid>
              {!paymentSettings.encryption_configured && (
                <Grid size={12}>
                  <Alert severity="warning">
                    Razorpay secrets cannot be saved until the server's PAYMENT_ENCRYPTION_KEY is set.
                  </Alert>
                </Grid>
              )}
              <Grid size={12}>
                <TextField fullWidth label="Razorpay key ID" value={paymentSettings.razorpay_key_id}
                  placeholder="rzp_live_…" error={keyIdError}
                  helperText={keyIdError ? 'Starts with rzp_test_ or rzp_live_' : 'From Razorpay Dashboard → Account & Settings → API keys'}
                  inputProps={{ maxLength: 50 }}
                  onChange={(e) => setPaymentSettings({ ...paymentSettings, razorpay_key_id: e.target.value.trim() })} />
              </Grid>
              {([['key', 'Razorpay key secret', paymentSettings.razorpay_key_secret_set],
                ['webhook', 'Razorpay webhook secret', paymentSettings.razorpay_webhook_secret_set]] as const)
                .map(([field, label, saved]) => (
                  <Grid key={field} size={{ xs: 12, md: 6 }}>
                    <TextField fullWidth type="password" label={label} value={newSecrets[field]}
                      autoComplete="new-password" disabled={!paymentSettings.encryption_configured}
                      placeholder={saved && !removeSecrets[field] ? 'Saved (type to replace)' : 'Not saved'}
                      helperText={removeSecrets[field] ? 'Will be removed when you save' : saved ? 'Saved' : ' '}
                      inputProps={{ maxLength: 100 }}
                      onChange={(e) => setNewSecrets({ ...newSecrets, [field]: e.target.value })} />
                    {saved && (
                      <Button size="small" color="error" sx={{ mt: 0.5 }}
                        onClick={() => { setRemoveSecrets({ ...removeSecrets, [field]: !removeSecrets[field] });
                          setNewSecrets({ ...newSecrets, [field]: '' }); }}>
                        {removeSecrets[field] ? 'Keep saved secret' : 'Remove saved secret'}
                      </Button>
                    )}
                  </Grid>
                ))}
              <Grid size={12} sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                <Button variant="contained" startIcon={<Save />} onClick={savePaymentSettings} disabled={loading}>
                  Save Settings
                </Button>
              </Grid>
            </Grid>
          </CardContent>
      )}
      {tab === 5 && (
          <CardContent sx={{ p: 3 }}>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
              Brand names for products the store packs itself. The brand is added to the end of the
              product name, e.g. Toor Dal 1 kg {ownBrands[0] || 'MF'}.
            </Typography>
            <Grid container spacing={3}>
              <Grid size={12}>
                <TextField fullWidth label="Own brands" value={ownBrandsText}
                  placeholder="e.g. MF, Ghar Ka" error={!ownBrands.length || !!longBrand}
                  helperText={!ownBrands.length ? 'Add at least one brand'
                    : longBrand ? `"${longBrand}" is longer than ${MAX_BRAND_LENGTH} characters`
                    : 'Separate brands with commas. The first one is the default for new own-packed products; '
                      + 'others can be picked in the product form. Existing products keep their brand.'}
                  onChange={(e) => setOwnBrandsText(e.target.value)} />
              </Grid>
              {ownBrands.length > 0 && (
                <Grid size={12}>
                  <Typography variant="body2" color="text.secondary">
                    Default: <b>{ownBrands[0]}</b>
                    {ownBrands.length > 1 && <> · Also available: {ownBrands.slice(1).join(', ')}</>}
                  </Typography>
                </Grid>
              )}
              <Grid size={12} sx={{ display: 'flex', justifyContent: 'flex-end' }}>
                <Button variant="contained" startIcon={<Save />} onClick={saveProductSettings} disabled={loading}>
                  Save Settings
                </Button>
              </Grid>
            </Grid>
          </CardContent>
      )}
      </Card>
    </Box>
  );
};

export default Settings;


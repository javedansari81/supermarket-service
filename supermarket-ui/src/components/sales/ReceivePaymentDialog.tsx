/**
 * Receive Payment: collect a customer's dues (balance left on Special Sale bills).
 * The oldest bills are cleared first; cash goes into the open shift's drawer.
 */
import React, { useEffect, useState } from 'react';
import {
  Alert, Box, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle,
  InputAdornment, Table, TableBody, TableCell, TableHead, TableRow, TextField, ToggleButton,
  ToggleButtonGroup, Typography,
} from '@mui/material';
import toast from 'react-hot-toast';
import api from '../../services/api';
import { API_ENDPOINTS } from '../../config/api';
import { printPaymentReceipt } from '../../services/receipt';
import { Customer, CustomerCredit, CreditPaymentReceipt } from '../../types';

const MOBILE_REGEX = /^[6-9][0-9]{9}$/;
const money = (n: number | string | null | undefined) => Number(n || 0).toFixed(2);

interface Props {
  open: boolean;
  onClose: () => void;
  // Customer already chosen (Customers / Dues pages); otherwise looked up by mobile
  customerId?: number;
  onDone?: (receipt: CreditPaymentReceipt) => void;
}

const ReceivePaymentDialog: React.FC<Props> = ({ open, onClose, customerId, onDone }) => {
  const [mobile, setMobile] = useState('');
  const [lookupError, setLookupError] = useState('');
  const [credit, setCredit] = useState<CustomerCredit | null>(null);
  const [loadingCredit, setLoadingCredit] = useState(false);
  const [mode, setMode] = useState<'cash' | 'card' | 'upi'>('cash');
  const [amount, setAmount] = useState('');
  const [reference, setReference] = useState('');
  const [remarks, setRemarks] = useState('');
  const [saving, setSaving] = useState(false);

  const loadCredit = async (id: number) => {
    setLoadingCredit(true);
    try {
      const res = await api.get<CustomerCredit>(`${API_ENDPOINTS.CREDIT_CUSTOMERS}/${id}`);
      setCredit(res.data);
      setAmount(Number(res.data.credit_balance) > 0 ? money(res.data.credit_balance) : '');
    } catch (err: any) {
      setLookupError(err.response?.data?.detail || 'Could not load the customer');
    } finally {
      setLoadingCredit(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    setMobile('');
    setLookupError('');
    setCredit(null);
    setMode('cash');
    setAmount('');
    setReference('');
    setRemarks('');
    if (customerId) loadCredit(customerId);
  }, [open, customerId]);

  // Look the customer up as soon as a full mobile number is typed
  useEffect(() => {
    if (!open || customerId) return;
    setCredit(null);
    setLookupError('');
    if (!MOBILE_REGEX.test(mobile)) return;
    let cancelled = false;
    api.get<Customer>(API_ENDPOINTS.CUSTOMER_LOOKUP, { params: { mobile } })
      .then((res) => { if (!cancelled) loadCredit(res.data.id); })
      .catch(() => { if (!cancelled) setLookupError('No customer with this mobile number'); });
    return () => { cancelled = true; };
  }, [mobile, open, customerId]);

  const balance = Number(credit?.credit_balance || 0);
  const value = Math.round((Number(amount) || 0) * 100) / 100;
  const amountError = !credit ? '' : value <= 0 ? 'Enter the amount received'
    : value > balance ? `Customer owes only ₹${money(balance)}` : '';

  const submit = async () => {
    if (!credit || amountError) return;
    setSaving(true);
    try {
      const res = await api.post<CreditPaymentReceipt>(
        `${API_ENDPOINTS.CREDIT_CUSTOMERS}/${credit.customer_id}/payments`,
        { mode, amount: value, reference: reference.trim() || undefined, remarks: remarks.trim() || undefined },
      );
      toast.success(`Received ₹${money(res.data.amount)} (${res.data.receipt_no}). `
        + `Balance now ₹${money(res.data.balance_after)}`);
      printPaymentReceipt(res.data.id).catch(() => toast.error('Receipt printing failed'));
      onDone?.(res.data);
      onClose();
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : 'Could not record the payment');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Receive Payment (Dues)</DialogTitle>
      <DialogContent>
        <Box sx={{ pt: 1 }}>
          {!customerId && (
            <TextField
              fullWidth autoFocus label="Customer Mobile" value={mobile}
              onChange={(e) => setMobile(e.target.value.replace(/\D/g, '').slice(-10))}
              error={!!lookupError} helperText={lookupError}
              inputProps={{ inputMode: 'numeric' }}
              InputProps={{ startAdornment: <InputAdornment position="start">+91</InputAdornment> }}
              sx={{ mb: 2 }}
            />
          )}
          {loadingCredit && <Box sx={{ textAlign: 'center', py: 2 }}><CircularProgress size={28} /></Box>}
          {customerId && lookupError && <Alert severity="error">{lookupError}</Alert>}
          {credit && (
            <>
              <Alert severity={balance > 0 ? 'warning' : 'success'} sx={{ mb: 2 }}>
                {credit.customer_name || 'Customer'} ({credit.mobile})
                {balance > 0 ? ` owes ₹${money(balance)}` : ' has no balance to pay'}
                {credit.credit_limit != null && ` · limit ₹${money(credit.credit_limit)}`}
              </Alert>
              {credit.open_bills.length > 0 && (
                <Table size="small" sx={{ mb: 2 }}>
                  <TableHead>
                    <TableRow>
                      <TableCell>Bill</TableCell>
                      <TableCell>Date</TableCell>
                      <TableCell align="right">Bill total</TableCell>
                      <TableCell align="right">Still owed</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {credit.open_bills.map((b) => (
                      <TableRow key={b.sale_id}>
                        <TableCell>{b.invoice_no || b.sale_no}</TableCell>
                        <TableCell>{new Date(b.sale_date + 'Z').toLocaleDateString('en-IN')}</TableCell>
                        <TableCell align="right">₹{money(b.total_amount)}</TableCell>
                        <TableCell align="right">₹{money(b.amount_due)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
              {balance > 0 && (
                <>
                  <ToggleButtonGroup exclusive fullWidth color="primary" value={mode} sx={{ mb: 2 }}
                    onChange={(_, v) => { if (v) setMode(v); }}>
                    <ToggleButton value="cash">Cash</ToggleButton>
                    <ToggleButton value="upi">UPI</ToggleButton>
                    <ToggleButton value="card">Card</ToggleButton>
                  </ToggleButtonGroup>
                  <TextField
                    fullWidth type="number" label="Amount received" value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    error={!!amountError}
                    helperText={amountError || 'Oldest bills are cleared first'}
                    inputProps={{ min: 0, step: '0.01' }}
                    InputProps={{ startAdornment: <InputAdornment position="start">₹</InputAdornment> }}
                    sx={{ mb: 2 }}
                  />
                  {mode !== 'cash' && (
                    <TextField fullWidth label={mode === 'upi' ? 'UPI transaction ID (optional)' : 'Card last 4 digits (optional)'}
                      value={reference} onChange={(e) => setReference(e.target.value)}
                      inputProps={{ maxLength: 50 }} sx={{ mb: 2 }} />
                  )}
                  <TextField fullWidth label="Note (optional)" value={remarks}
                    onChange={(e) => setRemarks(e.target.value)} inputProps={{ maxLength: 500 }} />
                  {value > 0 && !amountError && (
                    <Typography sx={{ mt: 2 }} fontWeight={600}>
                      Balance after this payment: ₹{money(balance - value)}
                    </Typography>
                  )}
                </>
              )}
            </>
          )}
        </Box>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" onClick={submit}
          disabled={saving || !credit || balance <= 0 || !!amountError}>
          {saving ? 'Saving...' : 'Receive & Print'}
        </Button>
      </DialogActions>
    </Dialog>
  );
};

export default ReceivePaymentDialog;

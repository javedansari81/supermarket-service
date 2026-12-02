/**
 * A customer's dues: balance, bills still owed and the statement (every change to the balance).
 * Anyone can receive a payment; admins set the credit limit and write off dues.
 */
import React, { useEffect, useState } from 'react';
import {
  Alert, Box, Button, Chip, Dialog, DialogActions, DialogContent, DialogTitle, InputAdornment,
  Table, TableBody, TableCell, TableHead, TablePagination, TableRow, TextField, Typography,
} from '@mui/material';
import toast from 'react-hot-toast';
import api from '../../services/api';
import { API_ENDPOINTS } from '../../config/api';
import { useAuth } from '../../context/AuthContext';
import { CustomerCredit, CreditLedgerEntry } from '../../types';
import { printPaymentReceipt } from '../../services/receipt';
import ReceivePaymentDialog from './ReceivePaymentDialog';

const money = (n: number | string | null | undefined) => `₹${Number(n || 0).toFixed(2)}`;
const fmtDateTime = (v: string) => new Date(v.endsWith('Z') ? v : `${v}Z`).toLocaleString('en-IN', {
  day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
});

const ENTRY_LABELS: Record<CreditLedgerEntry['entry_type'], string> = {
  sale_credit: 'Bill balance',
  payment: 'Payment received',
  return_credit: 'Return',
  void_reversal: 'Bill voided',
  adjustment: 'Written off',
};

interface Props {
  customerId: number | null;
  onClose: () => void;
  onChange?: () => void;
}

const CustomerCreditDialog: React.FC<Props> = ({ customerId, onClose, onChange }) => {
  const { isAdmin } = useAuth();
  const [credit, setCredit] = useState<CustomerCredit | null>(null);
  const [page, setPage] = useState(0);
  const [receiveOpen, setReceiveOpen] = useState(false);
  const [limitInput, setLimitInput] = useState('');
  const [writeOffAmount, setWriteOffAmount] = useState('');
  const [writeOffReason, setWriteOffReason] = useState('');
  const [saving, setSaving] = useState(false);

  const load = (p = page) => {
    if (customerId == null) return;
    api.get<CustomerCredit>(`${API_ENDPOINTS.CREDIT_CUSTOMERS}/${customerId}`, { params: { page: p + 1, page_size: 10 } })
      .then((res) => {
        setCredit(res.data);
        setLimitInput(res.data.credit_limit != null ? Number(res.data.credit_limit).toString() : '');
      })
      .catch(() => toast.error('Failed to load dues'));
  };

  useEffect(() => {
    setCredit(null);
    setPage(0);
    setWriteOffAmount('');
    setWriteOffReason('');
    if (customerId != null) load(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [customerId]);

  const changed = () => { load(); onChange?.(); };

  const saveLimit = async () => {
    if (customerId == null) return;
    setSaving(true);
    try {
      await api.put(`${API_ENDPOINTS.CREDIT_CUSTOMERS}/${customerId}/limit`,
        { credit_limit: limitInput.trim() === '' ? null : Number(limitInput) });
      toast.success(limitInput.trim() === '' ? 'Credit limit removed' : 'Credit limit saved');
      changed();
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : 'Could not save the limit');
    } finally { setSaving(false); }
  };

  const writeOff = async () => {
    if (customerId == null) return;
    setSaving(true);
    try {
      await api.post(`${API_ENDPOINTS.CREDIT_CUSTOMERS}/${customerId}/write-off`,
        { amount: Number(writeOffAmount), remarks: writeOffReason.trim() });
      toast.success(`₹${Number(writeOffAmount).toFixed(2)} written off`);
      setWriteOffAmount('');
      setWriteOffReason('');
      changed();
    } catch (err: any) {
      const detail = err.response?.data?.detail;
      toast.error(typeof detail === 'string' ? detail : 'Could not write off');
    } finally { setSaving(false); }
  };

  const balance = Number(credit?.credit_balance || 0);

  return (
    <Dialog open={customerId != null} onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>
        Dues · {credit?.customer_name || 'Customer'} {credit && <Typography component="span" color="text.secondary">({credit.mobile})</Typography>}
      </DialogTitle>
      <DialogContent>
        {credit && (
          <>
            <Box sx={{ display: 'flex', gap: 2, alignItems: 'center', flexWrap: 'wrap', mb: 2 }}>
              <Alert severity={balance > 0 ? 'warning' : 'success'} sx={{ flex: 1 }}>
                {balance > 0 ? `Owes ${money(balance)}` : 'Nothing owed'}
                {credit.credit_limit != null ? ` · limit ${money(credit.credit_limit)}` : ' · no credit limit'}
              </Alert>
              <Button variant="contained" disabled={balance <= 0} onClick={() => setReceiveOpen(true)}>
                Receive Payment
              </Button>
            </Box>

            {credit.open_bills.length > 0 && (
              <>
                <Typography variant="subtitle2" sx={{ mb: 1 }}>Bills still owed (cleared oldest first)</Typography>
                <Table size="small" sx={{ mb: 2 }}>
                  <TableHead>
                    <TableRow>
                      <TableCell>Bill</TableCell><TableCell>Date</TableCell>
                      <TableCell align="right">Bill total</TableCell><TableCell align="right">Left as balance</TableCell>
                      <TableCell align="right">Still owed</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {credit.open_bills.map((b) => (
                      <TableRow key={b.sale_id}>
                        <TableCell>{b.invoice_no || b.sale_no}</TableCell>
                        <TableCell>{fmtDateTime(b.sale_date)}</TableCell>
                        <TableCell align="right">{money(b.total_amount)}</TableCell>
                        <TableCell align="right">{money(b.credit_amount)}</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 600 }}>{money(b.amount_due)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </>
            )}

            <Typography variant="subtitle2" sx={{ mb: 1 }}>Statement</Typography>
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Date</TableCell><TableCell>Entry</TableCell><TableCell>Reference</TableCell>
                  <TableCell align="right">Amount</TableCell><TableCell align="right">Balance</TableCell>
                  <TableCell>By</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {credit.ledger.map((e) => (
                  <TableRow key={e.id}>
                    <TableCell>{fmtDateTime(e.created_at)}</TableCell>
                    <TableCell>
                      <Chip size="small" label={ENTRY_LABELS[e.entry_type] || e.entry_type}
                        color={Number(e.amount) > 0 ? 'warning' : 'success'} variant="outlined" />
                      {e.remarks && e.entry_type === 'adjustment' && (
                        <Typography variant="caption" display="block" color="text.secondary">{e.remarks}</Typography>
                      )}
                    </TableCell>
                    <TableCell>
                      {e.receipt_no ? (
                        <Button size="small" onClick={() => e.payment_id && printPaymentReceipt(e.payment_id)
                          .catch(() => toast.error('Receipt printing failed'))}>
                          {e.receipt_no}
                        </Button>
                      ) : (e.return_no || e.sale_no || '')}
                    </TableCell>
                    <TableCell align="right" sx={{ color: Number(e.amount) > 0 ? 'warning.main' : 'success.main' }}>
                      {Number(e.amount) > 0 ? '+' : '−'}{money(Math.abs(Number(e.amount)))}
                    </TableCell>
                    <TableCell align="right">{money(e.balance_after)}</TableCell>
                    <TableCell>{e.created_by_name}</TableCell>
                  </TableRow>
                ))}
                {credit.ledger.length === 0 && (
                  <TableRow><TableCell colSpan={6} align="center">No dues history</TableCell></TableRow>
                )}
              </TableBody>
            </Table>
            <TablePagination component="div" count={credit.total} page={page} rowsPerPage={10}
              rowsPerPageOptions={[10]} onPageChange={(_, p) => { setPage(p); load(p); }} />

            {isAdmin && (
              <Box sx={{ display: 'flex', gap: 3, flexWrap: 'wrap', mt: 2 }}>
                <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
                  <TextField size="small" type="number" label="Credit limit" value={limitInput}
                    onChange={(e) => setLimitInput(e.target.value)} helperText="Empty = no limit"
                    inputProps={{ min: 0, step: '1' }}
                    InputProps={{ startAdornment: <InputAdornment position="start">₹</InputAdornment> }} sx={{ width: 170 }} />
                  <Button variant="outlined" onClick={saveLimit} disabled={saving} sx={{ height: 40 }}>Save</Button>
                </Box>
                {balance > 0 && (
                  <Box sx={{ display: 'flex', gap: 1, alignItems: 'flex-start' }}>
                    <TextField size="small" type="number" label="Write off" value={writeOffAmount}
                      onChange={(e) => setWriteOffAmount(e.target.value)} inputProps={{ min: 0, step: '0.01' }}
                      InputProps={{ startAdornment: <InputAdornment position="start">₹</InputAdornment> }} sx={{ width: 140 }} />
                    <TextField size="small" label="Reason" value={writeOffReason}
                      onChange={(e) => setWriteOffReason(e.target.value)} inputProps={{ maxLength: 500 }} />
                    <Button color="error" variant="outlined" sx={{ height: 40 }}
                      disabled={saving || !(Number(writeOffAmount) > 0) || Number(writeOffAmount) > balance || !writeOffReason.trim()}
                      onClick={writeOff}>
                      Write off
                    </Button>
                  </Box>
                )}
              </Box>
            )}
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
      <ReceivePaymentDialog open={receiveOpen} customerId={customerId ?? undefined}
        onClose={() => setReceiveOpen(false)} onDone={changed} />
    </Dialog>
  );
};

export default CustomerCreditDialog;

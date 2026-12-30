/**
 * Expenses: running costs of the store. Entries by cashiers and supervisors wait for an admin;
 * approved ones are taken off profit in Reports.
 */
import React, { useCallback, useEffect, useState } from 'react';
import {
  Box, Button, Card, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem,
  Table, TableBody, TableCell, TableContainer, TableHead, TablePagination, TableRow, TextField, Typography,
} from '@mui/material';
import { Check, Close, Delete } from '@mui/icons-material';
import dayjs from 'dayjs';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/layout/PageHeader';
import PageFab from '../components/layout/PageFab';
import { ListToolbar, RowAction, StatusChip } from '../components/common/ListParts';
import { useConfirm } from '../components/common/ConfirmDialog';
import { money } from '../components/sales/ShiftReportDialog';
import { useAuth } from '../context/AuthContext';
import { API_ENDPOINTS } from '../config/api';
import { Expense, ExpenseListResponse } from '../types';

const CATEGORIES = ['Rent', 'Electricity', 'Salary', 'Transport', 'Tea & Snacks', 'Repairs', 'Packing',
  'Phone & Internet', 'Other'];
const PAYMENT_MODES: Record<string, string> = { cash: 'Cash', upi: 'UPI', card: 'Card', bank: 'Bank transfer' };
const STATUS_COLORS = { pending: 'warning', approved: 'success', rejected: 'error' } as const;

const today = () => dayjs().format('YYYY-MM-DD');
const emptyForm = () => ({ expense_date: today(), category: '', amount: '', description: '', payment_mode: 'cash' });

const showError = (err: any, fallback: string) => {
  const detail = err.response?.data?.detail;
  toast.error(typeof detail === 'string' ? detail : fallback);
};

const Expenses: React.FC = () => {
  const { user, isAdmin } = useAuth();
  const confirm = useConfirm();
  const [data, setData] = useState<ExpenseListResponse | null>(null);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(20);
  const [fromDate, setFromDate] = useState(dayjs().startOf('month').format('YYYY-MM-DD'));
  const [toDate, setToDate] = useState(today());
  const [category, setCategory] = useState('');
  const [status, setStatus] = useState('');
  const [form, setForm] = useState<ReturnType<typeof emptyForm> | null>(null);
  const [rejecting, setRejecting] = useState<Expense | null>(null);
  const [reason, setReason] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await api.get<ExpenseListResponse>(API_ENDPOINTS.EXPENSES, {
        params: {
          page: page + 1, page_size: pageSize, from_date: fromDate || undefined, to_date: toDate || undefined,
          category: category || undefined, status: status || undefined,
        },
      });
      // The last row of the last page was deleted or decided
      if (!res.data.items.length && page > 0) setPage(page - 1);
      else setData(res.data);
    } catch (err) { showError(err, 'Failed to load expenses'); }
  }, [page, pageSize, fromDate, toDate, category, status]);

  useEffect(() => { load(); }, [load]);

  const run = async (action: () => Promise<unknown>, success: string, fallback: string) => {
    setSaving(true);
    try {
      await action();
      toast.success(success);
      setForm(null);
      setRejecting(null);
    } catch (err) { showError(err, fallback); }
    finally { setSaving(false); }
    load();
  };

  const save = () => form && run(
    () => api.post(API_ENDPOINTS.EXPENSES, form),
    isAdmin ? 'Expense added' : 'Expense sent for approval', 'Failed to add the expense');

  const approve = (e: Expense) => run(
    () => api.post(`${API_ENDPOINTS.EXPENSES}/${e.id}/approve`), 'Expense approved', 'Failed to approve');

  const reject = () => rejecting && run(
    () => api.post(`${API_ENDPOINTS.EXPENSES}/${rejecting.id}/reject`, { reason }), 'Expense rejected', 'Failed to reject');

  const remove = async (e: Expense) => {
    if (!(await confirm({
      title: 'Delete expense?', message: `${e.category} · ${money(e.amount)}`, confirmLabel: 'Delete', destructive: true,
    }))) return;
    run(() => api.delete(`${API_ENDPOINTS.EXPENSES}/${e.id}`), 'Expense deleted', 'Failed to delete');
  };

  const filter = (set: (v: string) => void) => (e: React.ChangeEvent<HTMLInputElement>) => {
    set(e.target.value);
    setPage(0);
  };
  const field = (name: keyof ReturnType<typeof emptyForm>) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((f) => f && { ...f, [name]: e.target.value });

  const rows = data?.items ?? [];

  return (
    <Box>
      <PageHeader title="Expenses" subtitle="Approved expenses are taken off profit" />
      <Card>
        <ListToolbar>
          <TextField size="small" type="date" label="From" value={fromDate} onChange={filter(setFromDate)}
            slotProps={{ inputLabel: { shrink: true } }} />
          <TextField size="small" type="date" label="To" value={toDate} onChange={filter(setToDate)}
            slotProps={{ inputLabel: { shrink: true } }} />
          <TextField select size="small" label="Category" value={category} onChange={filter(setCategory)} sx={{ minWidth: 160 }}>
            <MenuItem value="">All</MenuItem>
            {CATEGORIES.map((c) => <MenuItem key={c} value={c}>{c}</MenuItem>)}
          </TextField>
          <TextField select size="small" label="Status" value={status} onChange={filter(setStatus)} sx={{ minWidth: 130 }}>
            <MenuItem value="">All</MenuItem>
            <MenuItem value="pending">Pending</MenuItem>
            <MenuItem value="approved">Approved</MenuItem>
            <MenuItem value="rejected">Rejected</MenuItem>
          </TextField>
          {data && (
            <Typography variant="body2" sx={{ ml: 'auto' }}>
              Approved <b>{money(data.approved_amount)}</b> · Pending <b>{money(data.pending_amount)}</b>
            </Typography>
          )}
        </ListToolbar>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Date</TableCell><TableCell>Category</TableCell><TableCell>Description</TableCell>
                <TableCell>Paid by</TableCell><TableCell align="right">Amount</TableCell>
                <TableCell>Added by</TableCell><TableCell>Status</TableCell><TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map((e) => (
                <TableRow key={e.id} hover>
                  <TableCell>{dayjs(e.expense_date).format('DD/MM/YYYY')}</TableCell>
                  <TableCell>{e.category}</TableCell>
                  <TableCell>{e.description}</TableCell>
                  <TableCell>{PAYMENT_MODES[e.payment_mode] ?? e.payment_mode}</TableCell>
                  <TableCell align="right">{money(e.amount)}</TableCell>
                  <TableCell>{e.created_by_name}</TableCell>
                  <TableCell>
                    <StatusChip status={e.status} color={STATUS_COLORS[e.status]} />
                    {e.reject_reason && <Typography variant="caption" component="div">{e.reject_reason}</Typography>}
                  </TableCell>
                  <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                    {isAdmin && e.status === 'pending' && (
                      <>
                        <RowAction title="Approve" icon={<Check fontSize="small" />} color="primary" disabled={saving}
                          onClick={() => approve(e)} />
                        <RowAction title="Reject" icon={<Close fontSize="small" />} disabled={saving}
                          onClick={() => { setReason(''); setRejecting(e); }} />
                      </>
                    )}
                    {(isAdmin || (e.status === 'pending' && e.created_by === user?.id)) && (
                      <RowAction title="Delete" icon={<Delete fontSize="small" />} color="error" disabled={saving}
                        onClick={() => remove(e)} />
                    )}
                  </TableCell>
                </TableRow>
              ))}
              {data && rows.length === 0 && (
                <TableRow><TableCell colSpan={8} align="center">No expenses found</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </TableContainer>
        <TablePagination component="div" count={data?.total ?? 0} page={page} rowsPerPage={pageSize}
          rowsPerPageOptions={[20, 50, 100]} onPageChange={(_, p) => setPage(p)}
          onRowsPerPageChange={(e) => { setPageSize(parseInt(e.target.value, 10)); setPage(0); }} />
      </Card>
      <PageFab label="Add Expense" onClick={() => setForm(emptyForm())} />

      <Dialog open={!!form} onClose={() => setForm(null)} maxWidth="xs" fullWidth>
        <DialogTitle>Add Expense</DialogTitle>
        {form && (
          <DialogContent>
            <Box sx={{ display: 'grid', gap: 2, pt: 1 }}>
              <TextField type="date" label="Date" value={form.expense_date} onChange={field('expense_date')}
                slotProps={{ inputLabel: { shrink: true }, htmlInput: { max: today() } }} />
              <TextField select required label="Category" value={form.category} onChange={field('category')}>
                {CATEGORIES.map((c) => <MenuItem key={c} value={c}>{c}</MenuItem>)}
              </TextField>
              <TextField required type="number" label="Amount (₹)" value={form.amount} onChange={field('amount')}
                slotProps={{ htmlInput: { min: 0.01, step: 0.01 } }} />
              <TextField select label="Paid by" value={form.payment_mode} onChange={field('payment_mode')}>
                {Object.entries(PAYMENT_MODES).map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
              </TextField>
              <TextField label="Description" multiline rows={2} value={form.description} onChange={field('description')}
                slotProps={{ htmlInput: { maxLength: 300 } }} />
              <Typography variant="caption" color="text.secondary">
                {!isAdmin && 'An admin will approve or reject this expense. '}
                Record stock bought for sale in Purchases, not here.
              </Typography>
            </Box>
          </DialogContent>
        )}
        <DialogActions>
          <Button onClick={() => setForm(null)}>Cancel</Button>
          <Button variant="contained" onClick={save}
            disabled={saving || !form?.category || !form.expense_date || !(Number(form.amount) > 0)}>Save</Button>
        </DialogActions>
      </Dialog>

      <Dialog open={!!rejecting} onClose={() => setRejecting(null)} maxWidth="xs" fullWidth>
        <DialogTitle>Reject expense</DialogTitle>
        <DialogContent>
          <Typography variant="body2" sx={{ mb: 2 }}>
            {rejecting?.category} · {money(rejecting?.amount)} · {rejecting?.created_by_name}
          </Typography>
          <TextField autoFocus fullWidth multiline rows={2} label="Reason" value={reason}
            onChange={(e) => setReason(e.target.value)} slotProps={{ htmlInput: { maxLength: 300 } }} />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setRejecting(null)}>Cancel</Button>
          <Button variant="contained" color="error" onClick={reject} disabled={saving || !reason.trim()}>Reject</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
};

export default Expenses;

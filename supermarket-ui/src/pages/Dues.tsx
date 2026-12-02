/**
 * Customer dues (balance left on Special Sale bills) and lines sold at a special rate
 * (supervisors and admins)
 */
import React, { useEffect, useState } from 'react';
import {
  Box, Button, Card, Chip, Tab, Table, TableBody, TableCell, TableContainer, TableHead, TablePagination,
  TableRow, Tabs, TextField, Typography,
} from '@mui/material';
import toast from 'react-hot-toast';
import api from '../services/api';
import PageHeader from '../components/layout/PageHeader';
import { API_ENDPOINTS } from '../config/api';
import { DuesRow, SpecialRateRow } from '../types';
import ReceivePaymentDialog from '../components/sales/ReceivePaymentDialog';
import CustomerCreditDialog from '../components/sales/CustomerCreditDialog';

const money = (n: number | string | null | undefined) => `₹${Number(n || 0).toFixed(2)}`;
const fmtDate = (v?: string | null) => (v ? new Date(v.endsWith('Z') ? v : `${v}Z`).toLocaleDateString('en-IN') : '');

const DuesTab: React.FC = () => {
  const [rows, setRows] = useState<DuesRow[]>([]);
  const [total, setTotal] = useState(0);
  const [totalDue, setTotalDue] = useState(0);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState('');
  const [receiveFor, setReceiveFor] = useState<number | null>(null);
  const [statementFor, setStatementFor] = useState<number | null>(null);

  const load = () => {
    api.get(API_ENDPOINTS.CREDIT_DUES, {
      params: { page: page + 1, page_size: pageSize, search: search.trim() || undefined },
    })
      .then((res) => { setRows(res.data.items); setTotal(res.data.total); setTotalDue(Number(res.data.total_due)); })
      .catch(() => toast.error('Failed to load dues'));
  };

  useEffect(() => {
    const timer = setTimeout(load, 250);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, search]);

  return (
    <>
      <Card sx={{ p: 2, mb: 2, display: 'flex', gap: 3, flexWrap: 'wrap', alignItems: 'center' }}>
        <TextField size="small" label="Search name or mobile" value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(0); }} />
        <Box>
          <Typography variant="caption" color="text.secondary">Total due</Typography>
          <Typography variant="h6" fontWeight={700} color="warning.main">{money(totalDue)}</Typography>
        </Box>
        <Box>
          <Typography variant="caption" color="text.secondary">Customers owing</Typography>
          <Typography variant="h6" fontWeight={700}>{total}</Typography>
        </Box>
      </Card>
      <Card>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Customer</TableCell>
                <TableCell align="right">Owes</TableCell>
                <TableCell align="right">Limit</TableCell>
                <TableCell align="right">Open bills</TableCell>
                <TableCell>Oldest unpaid</TableCell>
                <TableCell>Last payment</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map((r) => (
                <TableRow key={r.customer_id} hover>
                  <TableCell>
                    <Typography variant="body2" fontWeight={600}>{r.customer_name || '-'}</Typography>
                    <Typography variant="caption" color="text.secondary">{r.mobile}</Typography>
                  </TableCell>
                  <TableCell align="right" sx={{ fontWeight: 700 }}>{money(r.credit_balance)}</TableCell>
                  <TableCell align="right">{r.credit_limit != null ? money(r.credit_limit) : '-'}</TableCell>
                  <TableCell align="right">{r.open_bills}</TableCell>
                  <TableCell>
                    {fmtDate(r.oldest_due_date)}{' '}
                    {r.days_overdue != null && (
                      <Chip size="small" label={`${r.days_overdue} days`}
                        color={r.days_overdue > 60 ? 'error' : r.days_overdue > 30 ? 'warning' : 'default'} />
                    )}
                  </TableCell>
                  <TableCell>{fmtDate(r.last_payment_at) || '-'}</TableCell>
                  <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                    <Button size="small" onClick={() => setStatementFor(r.customer_id)}>Statement</Button>
                    <Button size="small" variant="contained" onClick={() => setReceiveFor(r.customer_id)}>Receive</Button>
                  </TableCell>
                </TableRow>
              ))}
              {rows.length === 0 && (
                <TableRow><TableCell colSpan={7} align="center">No customer owes money</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </TableContainer>
        <TablePagination component="div" count={total} page={page} rowsPerPage={pageSize}
          rowsPerPageOptions={[20, 50, 100]} onPageChange={(_, p) => setPage(p)}
          onRowsPerPageChange={(e) => { setPageSize(parseInt(e.target.value, 10)); setPage(0); }} />
      </Card>
      <ReceivePaymentDialog open={receiveFor != null} customerId={receiveFor ?? undefined}
        onClose={() => setReceiveFor(null)} onDone={load} />
      <CustomerCreditDialog customerId={statementFor} onClose={() => setStatementFor(null)} onChange={load} />
    </>
  );
};

const SpecialRatesTab: React.FC = () => {
  const [rows, setRows] = useState<SpecialRateRow[]>([]);
  const [total, setTotal] = useState(0);
  const [totalDiscount, setTotalDiscount] = useState(0);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(20);
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');

  useEffect(() => {
    api.get(API_ENDPOINTS.SPECIAL_RATES, {
      params: { page: page + 1, page_size: pageSize, from_date: fromDate || undefined, to_date: toDate || undefined },
    })
      .then((res) => {
        setRows(res.data.items);
        setTotal(res.data.total);
        setTotalDiscount(Number(res.data.total_discount));
      })
      .catch(() => toast.error('Failed to load special rates'));
  }, [page, pageSize, fromDate, toDate]);

  return (
    <>
      <Card sx={{ p: 2, mb: 2, display: 'flex', gap: 3, flexWrap: 'wrap', alignItems: 'center' }}>
        <TextField size="small" type="date" label="From" value={fromDate} InputLabelProps={{ shrink: true }}
          onChange={(e) => { setFromDate(e.target.value); setPage(0); }} />
        <TextField size="small" type="date" label="To" value={toDate} InputLabelProps={{ shrink: true }}
          onChange={(e) => { setToDate(e.target.value); setPage(0); }} />
        <Box>
          <Typography variant="caption" color="text.secondary">Given below selling price</Typography>
          <Typography variant="h6" fontWeight={700}>{money(totalDiscount)}</Typography>
        </Box>
      </Card>
      <Card>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Date</TableCell>
                <TableCell>Bill</TableCell>
                <TableCell>Customer</TableCell>
                <TableCell>Product</TableCell>
                <TableCell align="right">Qty</TableCell>
                <TableCell align="right">Selling price</TableCell>
                <TableCell align="right">Rate charged</TableCell>
                <TableCell align="right">Less</TableCell>
                <TableCell>By</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map((r, i) => (
                <TableRow key={`${r.sale_id}-${i}`} hover>
                  <TableCell>{fmtDate(r.sale_date)}</TableCell>
                  <TableCell>
                    {r.sale_no}{' '}
                    {r.status === 'cancelled' && <Chip size="small" label="Voided" />}
                  </TableCell>
                  <TableCell>{r.customer_name || r.customer_phone || '-'}</TableCell>
                  <TableCell>{r.product_name}</TableCell>
                  <TableCell align="right">{Number(r.quantity)}{r.unit_type && r.unit_type !== 'pcs' ? ` ${r.unit_type}` : ''}</TableCell>
                  <TableCell align="right">{money(r.selling_price)}</TableCell>
                  <TableCell align="right" sx={{ fontWeight: 600 }}>{money(r.rate_charged)}</TableCell>
                  <TableCell align="right">{money(r.discount_amount)}</TableCell>
                  <TableCell>{r.created_by_name}</TableCell>
                </TableRow>
              ))}
              {rows.length === 0 && (
                <TableRow><TableCell colSpan={9} align="center">No special rates in this period</TableCell></TableRow>
              )}
            </TableBody>
          </Table>
        </TableContainer>
        <TablePagination component="div" count={total} page={page} rowsPerPage={pageSize}
          rowsPerPageOptions={[20, 50, 100]} onPageChange={(_, p) => setPage(p)}
          onRowsPerPageChange={(e) => { setPageSize(parseInt(e.target.value, 10)); setPage(0); }} />
      </Card>
    </>
  );
};

const Dues: React.FC = () => {
  const [tab, setTab] = useState(0);
  return (
    <Box>
      <PageHeader title="Dues & Special Rates" subtitle="Money owed by customers, and lines sold below the selling price" />
      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 2 }}>
        <Tab label="Dues" />
        <Tab label="Special rates" />
      </Tabs>
      {tab === 0 ? <DuesTab /> : <SpecialRatesTab />}
    </Box>
  );
};

export default Dues;

/**
 * Main Application Component
 */
import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider, CssBaseline } from '@mui/material';
import { Toaster } from 'react-hot-toast';
import { LocalizationProvider } from '@mui/x-date-pickers';
import { AdapterDayjs } from '@mui/x-date-pickers/AdapterDayjs';

import theme from './theme/theme';
import { AuthProvider } from './context/AuthContext';
import ProtectedRoute from './components/auth/ProtectedRoute';
import { ConfirmProvider } from './components/common/ConfirmDialog';
import MainLayout from './components/layout/MainLayout';

// Pages
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Billing from './pages/Billing';
import Products from './pages/Products';
import Categories from './pages/Categories';
import Locations from './pages/Locations';
import Suppliers from './pages/Suppliers';
import Purchases from './pages/Purchases';
import Inventory from './pages/Inventory';
import Barcode from './pages/Barcode';
import Invoices from './pages/Invoices';
import Customers from './pages/Customers';
import Reports from './pages/Reports';
import GstReturns from './pages/GstReturns';
import Users from './pages/Users';
import AuditLogs from './pages/AuditLogs';
import Settings from './pages/Settings';
import NearExpiry from './pages/NearExpiry';
import Offers from './pages/Offers';
import Coupons from './pages/Coupons';
import Shifts from './pages/Shifts';
import Expenses from './pages/Expenses';
import OnlineOrders from './pages/OnlineOrders';
import Dues from './pages/Dues';

function App() {
  return (
    <ThemeProvider theme={theme} defaultMode="light" noSsr>
      <CssBaseline enableColorScheme />
      <LocalizationProvider dateAdapter={AdapterDayjs}>
        <Toaster
          position="top-right"
          toastOptions={{
            style: {
              background: 'var(--mui-palette-background-paper)',
              color: 'var(--mui-palette-text-primary)',
              border: '1px solid var(--mui-palette-divider)',
              borderRadius: 10,
              boxShadow: '0 8px 24px rgba(16,24,40,0.12)',
              fontSize: '0.875rem',
              maxWidth: 420,
            },
          }}
        />
        <BrowserRouter>
          <AuthProvider>
          <ConfirmProvider>
            <Routes>
              <Route path="/login" element={<Login />} />

              <Route path="/" element={
                <ProtectedRoute>
                  <MainLayout />
                </ProtectedRoute>
              }>
                <Route index element={<Navigate to="/dashboard" replace />} />
                <Route path="dashboard" element={<Dashboard />} />
                <Route path="billing" element={<Billing key="billing" />} />
                <Route path="special-sale" element={<ProtectedRoute requireSpecialSale><Billing key="special" special /></ProtectedRoute>} />
                <Route path="dues" element={<ProtectedRoute requireSupervisor><Dues /></ProtectedRoute>} />
                <Route path="products" element={<ProtectedRoute requireSupervisor><Products /></ProtectedRoute>} />
                <Route path="categories" element={<ProtectedRoute requireAdmin><Categories /></ProtectedRoute>} />
                <Route path="locations" element={<ProtectedRoute requireSupervisor><Locations /></ProtectedRoute>} />
                <Route path="suppliers" element={<ProtectedRoute requireAdmin><Suppliers /></ProtectedRoute>} />
                <Route path="purchases" element={<ProtectedRoute requireAdmin><Purchases /></ProtectedRoute>} />
                <Route path="inventory" element={<ProtectedRoute requireAdmin><Inventory /></ProtectedRoute>} />
                <Route path="near-expiry" element={<ProtectedRoute requireAdmin><NearExpiry /></ProtectedRoute>} />
                <Route path="offers" element={<ProtectedRoute requireAdmin><Offers /></ProtectedRoute>} />
                <Route path="coupons" element={<ProtectedRoute requireAdmin><Coupons /></ProtectedRoute>} />
                <Route path="barcode" element={<ProtectedRoute requireSupervisor><Barcode /></ProtectedRoute>} />
                <Route path="online-orders" element={<OnlineOrders />} />
                <Route path="invoices" element={<Invoices />} />
                <Route path="shifts" element={<ProtectedRoute requireSupervisor><Shifts /></ProtectedRoute>} />
                <Route path="expenses" element={<Expenses />} />
                <Route path="customers" element={<Customers />} />
                <Route path="reports" element={<ProtectedRoute requireAdmin><Reports /></ProtectedRoute>} />
                <Route path="gst-returns" element={<ProtectedRoute requireAdmin><GstReturns /></ProtectedRoute>} />
                <Route path="users" element={<ProtectedRoute requireAdmin><Users /></ProtectedRoute>} />
                <Route path="audit" element={<ProtectedRoute requireAdmin><AuditLogs /></ProtectedRoute>} />
                <Route path="settings" element={<ProtectedRoute requireAdmin><Settings /></ProtectedRoute>} />
              </Route>

              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </ConfirmProvider>
          </AuthProvider>
        </BrowserRouter>
      </LocalizationProvider>
    </ThemeProvider>
  );
}

export default App;

/** Cobros del tenant base a sus clientes (tenants hijos, ADR-046). */

import api from './api';
import type {
  BillingPayment,
  BillingPaymentInput,
  BillingPayments,
  BillingSettings,
  BillingSettingsUpdate,
  BillingSummary,
} from '../types/billing.types';

const billingService = {
  async getSummary(month?: string): Promise<BillingSummary> {
    const query = month ? `?month=${encodeURIComponent(month)}` : '';
    const response = await api.get<{ success: boolean } & BillingSummary>(`/partner/billing/summary${query}`);
    return response.data;
  },

  async getPayments(month?: string): Promise<BillingPayments> {
    const query = month ? `?month=${encodeURIComponent(month)}` : '';
    const response = await api.get<{ success: boolean } & BillingPayments>(`/partner/billing/payments${query}`);
    return response.data;
  },

  async createPayment(data: BillingPaymentInput): Promise<BillingPayment> {
    const response = await api.post<{ success: boolean; payment: BillingPayment }>(
      '/partner/billing/payments',
      data,
    );
    return response.data.payment;
  },

  async getSettings(): Promise<BillingSettings> {
    const response = await api.get<{ success: boolean; settings: BillingSettings }>(
      '/partner/billing/settings',
    );
    return response.data.settings;
  },

  async updateSettings(data: BillingSettingsUpdate): Promise<BillingSettings> {
    const response = await api.put<{ success: boolean; settings: BillingSettings }>(
      '/partner/billing/settings',
      data,
    );
    return response.data.settings;
  },
};

export default billingService;

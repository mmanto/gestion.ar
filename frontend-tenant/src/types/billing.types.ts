/** Cobros del tenant base a sus tenants derivados (`/api/partner/billing/*`). */

export interface BillingSettings {
  grace_days: number;
  soon_days: number;
  auto_suspend: boolean;
  holder: string | null;
  cuit: string | null;
  alias: string | null;
}

export interface BillingDue {
  payer_tenant_id: string;
  name: string;
  slug: string | null;
  domain: string | null;
  phone: string | null;
  status: 'suspendido' | 'atrasado' | 'pronto' | 'prueba' | 'activo';
  plan_id: string;
  plan_name: string;
  plan_amount: number;
  due_date: string;
  left_days: number;
  months_due: number;
  amount_due: number;
}

export interface BillingSummary {
  month: string;
  settings: BillingSettings;
  overdue_amount: number;
  overdue_count: number;
  pending_proofs: number;
  collected_month: number;
  collected_count: number;
  mrr: number;
  active_count: number;
  due: BillingDue[];
}

export interface BillingPayment {
  payment_id: string;
  payer_tenant_id: string;
  payer_name: string;
  payer_slug: string | null;
  amount: number;
  months: number;
  paid_at: string;
  period_from: string;
  period_to: string;
  method: string;
  note: string | null;
  receipt_number: number;
  created_by: string | null;
  created_at: string;
}

export interface BillingPayments {
  month: string;
  payments: BillingPayment[];
  total: number;
  count: number;
}

export interface BillingPaymentInput {
  payer_tenant_id: string;
  amount: number;
  months: number;
  paid_at: string;
  method: string;
  note?: string;
  period_from?: string;
}

export interface BillingSettingsUpdate {
  grace_days?: number;
  soon_days?: number;
  auto_suspend?: boolean;
  holder?: string | null;
  cuit?: string | null;
  alias?: string | null;
}

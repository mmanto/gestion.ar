import { useCallback, useEffect, useState } from 'react';
import { useTenant } from '../../../hooks/useTenant';
import billingService from '../../../services/billing.service';
import type {
  BillingDue, BillingPayment, BillingPayments, BillingSummary,
} from '../../../types/billing.types';
import { MES, money, waLink } from '../demo/format';
import { useToast } from '../ui/Toast';
import { UvIcon } from '../ui/UvIcon';
import { DuesTab } from './DuesTab';
import { PaymentsTab } from './PaymentsTab';
import { PayModal } from './PayModal';
import { BatchRemindModal } from './BatchRemindModal';
import { reminderText } from './reminder';
import { openBillingReceipt } from './receipt';

type Tab = 'cobrar' | 'comprobantes' | 'pagos';

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

/** Cobros y abonos del backoffice UrbanVoice (datos reales de `/api/partner/billing`). */
export function CobrosPage() {
  const { tenant } = useTenant();
  const { showToast } = useToast();
  const [tab, setTab] = useState<Tab>('cobrar');
  const [summary, setSummary] = useState<BillingSummary | null>(null);
  const [payments, setPayments] = useState<BillingPayments | null>(null);
  const [paymentsMonth, setPaymentsMonth] = useState(currentMonth());
  const [loading, setLoading] = useState(true);
  const [paymentsLoading, setPaymentsLoading] = useState(false);
  const [error, setError] = useState('');
  const [payTarget, setPayTarget] = useState<BillingDue | null>(null);
  const [batchOpen, setBatchOpen] = useState(false);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setSummary(await billingService.getSummary());
    } catch {
      setError('No se pudieron cargar los cobros. Probá de nuevo.');
    } finally {
      setLoading(false);
    }
  }, []);

  const loadPayments = useCallback(async (month: string) => {
    setPaymentsLoading(true);
    try {
      setPayments(await billingService.getPayments(month));
    } catch {
      setPayments(null);
      showToast('No se pudieron cargar los pagos');
    } finally {
      setPaymentsLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    if (tab === 'pagos') loadPayments(paymentsMonth);
  }, [tab, paymentsMonth, loadPayments]);

  const due = summary?.due || [];
  const settings = summary?.settings;
  const now = new Date();

  const remind = (payer: BillingDue) => {
    if (!payer.phone || !settings) {
      showToast('El cliente no tiene WhatsApp configurado');
      return;
    }
    window.open(waLink(payer.phone, reminderText(payer, settings)), '_blank', 'noopener');
    showToast(<>Recordatorio enviado a <b>{payer.name}</b></>);
  };

  const onPaid = async () => {
    await loadSummary();
    window.dispatchEvent(new Event('billing-changed'));
    setTab('pagos');
  };

  const receipt = (payment: BillingPayment) => {
    if (!settings) return;
    openBillingReceipt(payment, settings, tenant?.name || 'UrbanVoice');
  };

  return (
    <>
      <div className="vh">
        <div>
          <h1>Cobros y abonos</h1>
          <p className="sub">Lo que te pagan los clientes por usar UrbanVoice.</p>
        </div>
        {tab === 'cobrar' && due.length ? (
          <div className="vh-a">
            <button type="button" className="btn" onClick={() => setBatchOpen(true)}>
              <UvIcon name="wa" />Recordar a todos ({due.length})
            </button>
          </div>
        ) : null}
      </div>

      {error ? (
        <div className="alert bad">
          <UvIcon name="alert" />
          <span>{error}</span>
          <button type="button" className="btn sm" onClick={loadSummary}>Reintentar</button>
        </div>
      ) : null}

      {loading && !summary ? (
        <div className="card"><div className="empty sm"><b>Cargando cobros…</b></div></div>
      ) : summary ? (
        <>
          <div className="kpis">
            <div className="kpi bad">
              <b>{money(summary.overdue_amount)}</b>
              <span>Deuda vencida</span>
              <small>{summary.overdue_count} {summary.overdue_count === 1 ? 'cliente sin pagar' : 'clientes sin pagar'}</small>
            </div>
            <div className="kpi warn">
              <b>{summary.pending_proofs}</b>
              <span>Comprobantes para revisar</span>
              <small>enviados por los clientes</small>
            </div>
            <div className="kpi ok">
              <b>{money(summary.collected_month)}</b>
              <span>Cobrado en {MES[now.getMonth()]}</span>
              <small>{summary.collected_count} {summary.collected_count === 1 ? 'pago' : 'pagos'}</small>
            </div>
            <div className="kpi">
              <b>{money(summary.mrr)}</b>
              <span>Abono mensual</span>
              <small>{summary.active_count} {summary.active_count === 1 ? 'cliente' : 'clientes'}</small>
            </div>
          </div>

          <div className="tabs">
            <button type="button" className={tab === 'cobrar' ? 'on' : ''} onClick={() => setTab('cobrar')}>
              A cobrar <em>{due.length}</em>
            </button>
            <button type="button" className={tab === 'comprobantes' ? 'on' : ''} onClick={() => setTab('comprobantes')}>
              Comprobantes
            </button>
            <button type="button" className={tab === 'pagos' ? 'on' : ''} onClick={() => setTab('pagos')}>
              Pagos recibidos
            </button>
          </div>

          {tab === 'cobrar' ? (
            <DuesTab
              due={due}
              settings={summary.settings}
              onRemind={remind}
              onPay={setPayTarget}
            />
          ) : tab === 'comprobantes' ? (
            <div className="card">
              <div className="empty">
                <UvIcon name="inbox" />
                <b>Comprobantes: segunda etapa</b>
                <span>La subida y aprobación de comprobantes se conecta con el backend de archivos en la próxima etapa.</span>
              </div>
            </div>
          ) : (
            <PaymentsTab
              data={payments}
              loading={paymentsLoading}
              onMonthChange={setPaymentsMonth}
              onReceipt={receipt}
            />
          )}
        </>
      ) : null}

      <PayModal payer={payTarget} onClose={() => setPayTarget(null)} onPaid={onPaid} />
      {summary ? (
        <BatchRemindModal
          open={batchOpen}
          due={due}
          settings={summary.settings}
          onClose={() => setBatchOpen(false)}
        />
      ) : null}
    </>
  );
}

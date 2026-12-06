import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import billingService from '../../../services/billing.service';
import type { BillingDue, BillingPayment } from '../../../types/billing.types';
import { fD, money } from '../demo/format';
import { Modal } from '../ui/Modal';
import { useToast } from '../ui/Toast';

const METHODS = ['Transferencia', 'Efectivo', 'Mercado Pago', 'Tarjeta', 'Cheque', 'Otro'];
const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

interface PayModalProps {
  payer: BillingDue | null;
  onClose: () => void;
  onPaid: (payment: BillingPayment) => void;
}

/** Registro manual de un pago de un cliente (tenant hijo). */
export function PayModal({ payer, onClose, onPaid }: PayModalProps) {
  const { showToast } = useToast();
  const [months, setMonths] = useState(1);
  const [amount, setAmount] = useState(0);
  const [date, setDate] = useState(today());
  const [method, setMethod] = useState('Transferencia');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!payer) return;
    const m = Math.max(1, payer.months_due || 1);
    setMonths(m);
    setAmount(payer.plan_amount * m || payer.amount_due);
    setDate(today());
    setMethod('Transferencia');
    setNote('');
    setBusy(false);
  }, [payer]);

  if (!payer) return null;

  const changeMonths = (value: number) => {
    const m = Math.max(1, Math.min(24, value || 1));
    setMonths(m);
    setAmount(payer.plan_amount * m);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const value = Math.round(Number(amount) || 0);
    if (value <= 0) {
      showToast('Ingresá el monto del pago');
      return;
    }
    setBusy(true);
    try {
      const payment = await billingService.createPayment({
        payer_tenant_id: payer.payer_tenant_id,
        amount: value,
        months,
        paid_at: date,
        method,
        note: note.trim() || undefined,
      });
      showToast(<>Pago registrado · <b>{money(payment.amount)}</b></>);
      onPaid(payment);
      onClose();
    } catch {
      showToast('No se pudo registrar el pago');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open title="Registrar pago" onClose={onClose}>
      <p className="muted">
        <b>{payer.name}</b> · plan {payer.plan_name} · abono de {money(payer.plan_amount)}
        {payer.phone ? <> · {payer.phone}</> : null}
        {payer.due_date ? <> · vencía el {fD(payer.due_date)}</> : null}
      </p>
      <form onSubmit={submit}>
        <div className="fg3">
          <div>
            <label>Meses</label>
            <input
              type="number"
              min={1}
              max={24}
              step={1}
              value={months}
              onChange={(e) => changeMonths(+e.target.value)}
              required
            />
          </div>
          <div>
            <label>Monto</label>
            <input type="number" min={1} step={1} value={amount} onChange={(e) => setAmount(+e.target.value)} required />
          </div>
          <div>
            <label>Fecha</label>
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
          </div>
        </div>

        <div className="fg3">
          <div>
            <label>Medio</label>
            <select value={method} onChange={(e) => setMethod(e.target.value)}>
              {METHODS.map((m) => <option key={m}>{m}</option>)}
            </select>
          </div>
          <div style={{ gridColumn: 'span 2' }}>
            <label>Nota</label>
            <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="opcional" />
          </div>
        </div>

        <p className="muted sm">
          {months > 1
            ? `Abono de ${months} meses: ${money(payer.plan_amount * months)}.`
            : `Abono de ${money(payer.plan_amount)} por un mes.`}
        </p>

        <div className="m-a">
          <button type="submit" className="btn pri" disabled={busy}>{busy ? 'Registrando…' : 'Registrar pago'}</button>
          <button type="button" className="btn" onClick={onClose} disabled={busy}>Cancelar</button>
        </div>
      </form>
    </Modal>
  );
}

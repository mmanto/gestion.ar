import type { BillingPayment, BillingPayments } from '../../../types/billing.types';
import { MES, fD, fDs, money } from '../demo/format';
import { UvIcon } from '../ui/UvIcon';

function downloadCsv(data: BillingPayments): void {
  const rows: Array<Array<string | number>> = [
    ['Recibo', 'Fecha', 'Cliente', 'Desde', 'Hasta', 'Meses', 'Medio', 'Monto', 'Nota'],
    ...data.payments.map((p) => [
      p.receipt_number, fD(p.paid_at), p.payer_name, fD(p.period_from), fD(p.period_to), p.months, p.method, p.amount, p.note ?? '',
    ]),
  ];
  const csv = `\uFEFF${rows.map((r) => r.map((v) => `"${String(v ?? '').replace(/"/g, '""')}"`).join(';')).join('\n')}`;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
  a.download = `pagos-${data.month}.csv`;
  a.click();
}

interface PaymentsTabProps {
  data: BillingPayments | null;
  loading: boolean;
  onMonthChange: (month: string) => void;
  onReceipt: (payment: BillingPayment) => void;
}

/** «Pagos recibidos»: pagos reales por mes, con CSV. */
export function PaymentsTab({ data, loading, onMonthChange, onReceipt }: PaymentsTabProps) {
  const now = new Date();
  const currentMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
  const month = data?.month || currentMonth;
  const [y, m] = month.split('-').map(Number);

  const move = (n: number) => {
    const d = new Date(y, m - 1 + n, 1);
    onMonthChange(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`);
  };

  return (
    <div className="card">
      <div className="ch">
        <div className="mnav">
          <button type="button" className="ico sm" aria-label="Mes anterior" onClick={() => move(-1)}><UvIcon name="left" /></button>
          <b>{MES[m - 1][0].toUpperCase() + MES[m - 1].slice(1)} {y}</b>
          <button type="button" className="ico sm" aria-label="Mes siguiente" disabled={month >= currentMonth} onClick={() => move(1)}><UvIcon name="right" /></button>
        </div>
        <div className="ch-r">
          <span className="muted"><b>{money(data?.total || 0)}</b> en {data?.count || 0} pagos</span>
          <button type="button" className="btn sm ghost" disabled={!data?.payments.length} onClick={() => data && downloadCsv(data)}>
            <UvIcon name="down" />Descargar
          </button>
        </div>
      </div>

      {loading ? (
        <div className="empty sm"><b>Cargando pagos…</b></div>
      ) : data?.payments.length ? (
        <div className="tbl-w">
          <table className="tbl pays">
            <thead>
              <tr>
                <th>Recibo</th>
                <th>Fecha</th>
                <th>Cliente</th>
                <th>Período</th>
                <th>Medio</th>
                <th className="r">Monto</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data.payments.map((p) => (
                <tr key={p.payment_id}>
                  <td data-l="Recibo">{String(p.receipt_number).padStart(6, '0')}</td>
                  <td data-l="Fecha">{fD(p.paid_at)}</td>
                  <td data-l="Cliente"><b>{p.payer_name}</b></td>
                  <td data-l="Período">
                    {fDs(p.period_from)} al {fDs(p.period_to)}
                    {p.months > 1 ? <> <em className="tag">{p.months} meses</em></> : null}
                  </td>
                  <td data-l="Medio">{p.method}</td>
                  <td className="r" data-l="Monto"><b>{money(p.amount)}</b></td>
                  <td className="ra">
                    <button
                      type="button"
                      className="ico sm tint"
                      title="Ver recibo"
                      aria-label={`Ver recibo ${p.receipt_number}`}
                      onClick={() => onReceipt(p)}
                    >
                      <UvIcon name="down" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="empty sm"><b>No hay pagos en este mes</b></div>
      )}
    </div>
  );
}

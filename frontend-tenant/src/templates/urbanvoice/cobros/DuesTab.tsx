import type { BillingDue, BillingSettings } from '../../../types/billing.types';
import { fD, money, rel } from '../demo/format';
import { UvIcon } from '../ui/UvIcon';
import { ClubLogo } from './ClubLogo';

const STATUS: Record<string, [string, string]> = {
  activo: ['Al día', 'ok'],
  pronto: ['Vence pronto', 'warn'],
  prueba: ['En prueba', 'info'],
  atrasado: ['Pago atrasado', 'bad'],
  suspendido: ['Suspendido', 'sus'],
};

interface DuesTabProps {
  due: BillingDue[];
  settings: BillingSettings;
  onRemind: (payer: BillingDue) => void;
  onPay: (payer: BillingDue) => void;
}

/** «A cobrar»: vencimientos y acciones de cobro (datos reales). */
export function DuesTab({ due, settings, onRemind, onPay }: DuesTabProps) {
  return (
    <>
      <div className="card tbl-w">
        {due.length ? (
          <table className="tbl dues">
            <thead>
              <tr>
                <th>Cliente</th>
                <th>Estado</th>
                <th>Vencimiento</th>
                <th className="r">Monto</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {due.map((payer) => {
                const [label, tone] = STATUS[payer.status] || ['—', 'off'];
                return (
                  <tr key={payer.payer_tenant_id}>
                    <td data-l="Cliente">
                      <div className="cn">
                        <ClubLogo payer={payer} />
                        <div>
                          <b>{payer.name}</b>
                          <small>{payer.phone || payer.domain || payer.slug || 'sin acceso'}</small>
                        </div>
                      </div>
                    </td>
                    <td data-l="Estado"><span className={`bdg ${tone}`}>{label}</span></td>
                    <td data-l="Vencimiento">
                      {fD(payer.due_date)}
                      <small>{rel(payer.due_date)}</small>
                    </td>
                    <td className="r" data-l="Monto">
                      <b>{money(payer.amount_due)}</b>
                      <small>{payer.months_due > 1 ? `${payer.months_due} meses · ` : ''}plan {payer.plan_name}</small>
                    </td>
                    <td className="ra acts">
                      <button
                        type="button"
                        className="btn sm"
                        title={payer.phone ? 'Mandar recordatorio por WhatsApp' : 'El cliente no tiene WhatsApp configurado'}
                        aria-label="Recordar"
                        onClick={() => onRemind(payer)}
                        disabled={!payer.phone}
                      >
                        <UvIcon name="wa" /><span>Recordar</span>
                      </button>
                      <button type="button" className="btn sm pri" onClick={() => onPay(payer)}>Registrar pago</button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        ) : (
          <div className="empty">
            <UvIcon name="check" />
            <b>No hay nada para cobrar</b>
            <span>Todos los clientes están al día.</span>
          </div>
        )}
      </div>

      <div className="card how">
        <h3>Cómo funcionan los vencimientos</h3>
        <ol>
          <li><b>Vence el abono.</b> El cliente tiene {settings.grace_days} días de gracia desde el vencimiento.</li>
          <li>
            <b>{settings.auto_suspend ? `Pasados los ${settings.grace_days} días figura como suspendido en Cobros.` : 'La suspensión automática está apagada.'}</b>{' '}
            {settings.auto_suspend
              ? 'El estado de cobro se calcula con el último pago registrado.'
              : 'Podés suspenderlo manualmente desde Clientes.'}
          </li>
          <li><b>Cuando paga</b>, registrás el pago y el período se extiende desde el último pago.</li>
          <li><b>Si no paga</b>, lo das de baja desde Clientes. Los datos se guardan por si vuelve.</li>
        </ol>
      </div>
    </>
  );
}

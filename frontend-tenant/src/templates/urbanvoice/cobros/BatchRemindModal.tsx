import { useState } from 'react';
import type { BillingDue, BillingSettings } from '../../../types/billing.types';
import { fD, money, waLink } from '../demo/format';
import { reminderText } from './reminder';
import { Modal } from '../ui/Modal';
import { UvIcon } from '../ui/UvIcon';
import { ClubLogo } from './ClubLogo';

interface BatchRemindModalProps {
  open: boolean;
  due: BillingDue[];
  settings: BillingSettings;
  onClose: () => void;
}

/** Recordatorios en lote: WhatsApp no permite varios mensajes juntos. */
export function BatchRemindModal({ open, due, settings, onClose }: BatchRemindModalProps) {
  const [sent, setSent] = useState<Set<string>>(new Set());

  const close = () => {
    setSent(new Set());
    onClose();
  };

  const send = (payer: BillingDue) => {
    if (!payer.phone) return;
    window.open(waLink(payer.phone, reminderText(payer, settings)), '_blank', 'noopener');
    setSent((prev) => new Set(prev).add(payer.payer_tenant_id));
  };

  return (
    <Modal open={open} title="Recordar a todos" onClose={close} wide>
      <p className="muted">
        WhatsApp no deja mandar varios mensajes juntos: tocá <b>Enviar</b> en cada uno y se abre el chat con el mensaje listo.
      </p>
      <div className="br">
        {due.map((payer) => (
          <div className={`br-r${sent.has(payer.payer_tenant_id) ? ' done' : ''}`} key={payer.payer_tenant_id}>
            <ClubLogo payer={payer} size={34} />
            <div>
              <b>{payer.name}</b>
              <small>
                {payer.phone
                  ? `${payer.left_days >= 0 ? 'vence' : 'venció'} el ${fD(payer.due_date)} · ${money(payer.amount_due)}`
                  : 'sin WhatsApp configurado'}
              </small>
            </div>
            {sent.has(payer.payer_tenant_id) ? (
              <span className="br-ok"><UvIcon name="check" />Enviado</span>
            ) : (
              <button type="button" className="btn sm pri" disabled={!payer.phone} onClick={() => send(payer)}>
                <UvIcon name="wa" />Enviar
              </button>
            )}
          </div>
        ))}
      </div>
      <div className="m-a" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
        <span className="muted">{sent.size} de {due.length} enviados</span>
        <button type="button" className="btn" onClick={close}>Listo</button>
      </div>
    </Modal>
  );
}

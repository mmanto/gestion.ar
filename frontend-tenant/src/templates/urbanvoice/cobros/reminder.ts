import type { BillingDue, BillingSettings } from '../../../types/billing.types';
import { fD, money } from '../demo/format';

/** Texto de WhatsApp para recordar un vencimiento real. */
export function reminderText(payer: BillingDue, settings: BillingSettings): string {
  const payTo = settings.alias ? `alias ${settings.alias}` : settings.holder || 'los datos de pago habituales';
  return `Hola! Te recordamos el abono de UrbanVoice de ${payer.name}: ${money(payer.amount_due)}, con vencimiento ${fD(payer.due_date)}. Podés transferir a ${payTo}. ¡Gracias!`;
}

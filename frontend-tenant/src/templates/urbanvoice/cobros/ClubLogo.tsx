import type { BillingDue } from '../../../types/billing.types';

const COLORS = ['#F9A30A', '#2563EB', '#0E9F6E', '#DC2626', '#7C3AED', '#0891B2', '#DB2777', '#65A30D'];

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] || '') + (parts[1]?.[0] || '')).toUpperCase() || '?';
}

/** Iniciales estables por cliente (el tenant real no guarda logo de facturación). */
export function ClubLogo({ payer, size = 36 }: { payer: BillingDue; size?: number }) {
  const color = COLORS[[...payer.payer_tenant_id].reduce((a, ch) => a + ch.charCodeAt(0), 0) % COLORS.length];
  return (
    <span className="clogo" style={{ width: size, height: size, background: color, fontSize: Math.round(size * 0.38) }}>
      {initials(payer.name)}
    </span>
  );
}

/** Recibo de un pago real (`tenant_payments`). */

import type { BillingPayment, BillingSettings } from '../../../types/billing.types';
import { fD, money } from '../demo/format';

const esc = (s: unknown): string =>
  String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] as string));

export function billingReceiptNumber(payment: BillingPayment): string {
  return `0001-${String(payment.receipt_number || 0).padStart(8, '0')}`;
}

export function openBillingReceipt(payment: BillingPayment, settings: BillingSettings, issuerName: string): void {
  const nro = billingReceiptNumber(payment);
  const w = window.open('', '_blank');
  if (!w) return;
  const logo = new URL('/uv/logo-icono.png', window.location.href).href;
  w.document.write(`<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><title>Recibo ${nro} · ${esc(payment.payer_name)}</title><meta name="viewport" content="width=device-width,initial-scale=1">
  <style>*{box-sizing:border-box;margin:0;padding:0}body{font-family:Inter,system-ui,sans-serif;color:#071C70;background:#F4F5F8;padding:30px 16px}.r{max-width:720px;margin:0 auto;background:#fff;border-radius:16px;padding:40px;box-shadow:0 10px 40px rgba(14,26,58,.08)}
  .h{display:flex;justify-content:space-between;gap:20px;align-items:flex-start;border-bottom:2px solid #087CF5;padding-bottom:22px;flex-wrap:wrap}.b{display:flex;gap:10px;align-items:center;font-size:24px;font-weight:900;letter-spacing:-.03em;color:#15237A}.b img{height:30px;width:auto}.b b{color:#087CF5}
  .h small,.f{color:#6B7591;font-size:12.5px;line-height:1.6}.n{text-align:right}.n h1{font-size:22px;letter-spacing:.04em}.n p{font-size:14px;color:#4B5675}
  .g{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:26px 0}.g div{background:#F7F8FA;border-radius:12px;padding:14px 16px}.g small{display:block;color:#8A93A8;font-size:12px;margin-bottom:4px}.g b{font-size:15px}
  table{width:100%;border-collapse:collapse;margin:8px 0 20px}th{text-align:left;font-size:12px;color:#8A93A8;text-transform:uppercase;letter-spacing:.04em;padding:10px 0;border-bottom:1px solid #ECEEF4}td{padding:14px 0;border-bottom:1px solid #ECEEF4;font-size:14px}.t{text-align:right}
  .tot{display:flex;justify-content:flex-end;gap:30px;align-items:baseline;font-size:15px}.tot b{font-size:26px}.a{display:flex;gap:10px;justify-content:center;margin-top:20px}.a button{font:inherit;font-weight:700;border:0;border-radius:10px;padding:12px 22px;cursor:pointer;background:#087CF5;color:#fff}.a button+button{background:#fff;color:#071C70;border:1px solid #ECEEF4}
  @media print{body{background:#fff;padding:0}.r{box-shadow:none;padding:10px}.a{display:none}}@media (max-width:560px){.r{padding:24px}.g{grid-template-columns:1fr}.n{text-align:left}}</style></head><body>
  <div class="r"><div class="h"><div><div class="b"><img src="${logo}" alt=""><span>Urban<b>Voice</b></span></div><small>${esc(issuerName)}${settings.holder ? ` · ${esc(settings.holder)}` : ''}${settings.cuit ? `<br>CUIT ${esc(settings.cuit)}` : ''}${settings.alias ? `<br>Alias ${esc(settings.alias)}` : ''}</small></div><div class="n"><h1>RECIBO</h1><p>N° ${nro}</p><p>${fD(payment.paid_at)}</p></div></div>
  <div class="g"><div><small>Recibimos de</small><b>${esc(payment.payer_name)}</b>${payment.payer_slug ? `<br><span style="font-size:13px;color:#4B5675">${esc(payment.payer_slug)}</span>` : ''}</div><div><small>Medio de pago</small><b>${esc(payment.method)}</b>${payment.note ? `<br><span style="font-size:13px;color:#4B5675">${esc(payment.note)}</span>` : ''}</div></div>
  <table><thead><tr><th>Concepto</th><th>Período</th><th class="t">Importe</th></tr></thead><tbody><tr><td>Abono UrbanVoice${payment.months > 1 ? ` · ${payment.months} meses` : ''}</td><td>${fD(payment.period_from)} al ${fD(payment.period_to)}</td><td class="t">${money(payment.amount)}</td></tr></tbody></table>
  <div class="tot"><span>Total recibido</span><b>${money(payment.amount)}</b></div>
  <p class="f" style="margin-top:30px">Documento no válido como factura. Gracias por usar UrbanVoice.</p>
  <div class="a"><button onclick="print()">Descargar PDF / Imprimir</button><button onclick="close()">Cerrar</button></div></div></body></html>`);
  w.document.close();
}

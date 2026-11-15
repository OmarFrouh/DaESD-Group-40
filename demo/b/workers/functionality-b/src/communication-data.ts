import { createHash } from 'node:crypto';
import { canonicalJson, type Handover } from './case-data.js';

export function reference(prefix: string, identity: unknown): string {
  return `${prefix}-${createHash('sha256').update(canonicalJson(identity)).digest('hex')}`;
}

export function orderLinks(links: Handover['orderLinks']): Handover['orderLinks'] {
  const unique = new Map<string, string | null>();
  for (const link of links) {
    if (unique.has(link.orderId) && unique.get(link.orderId) !== link.fulfilmentStatus) throw new Error('Conflicting duplicate order links.');
    unique.set(link.orderId, link.fulfilmentStatus);
  }
  return [...unique].sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)
    .map(([orderId, fulfilmentStatus]) => ({ orderId, fulfilmentStatus }));
}

// Identifies the investigation content requiring a prepared message. It is not
// approval, a sent message, a revision counter or proof of customer contact.
export function concernKey(h: Handover): string {
  return reference('CONCERN', { productId: h.productId, riskFinding: h.riskFinding, findings: h.findings,
    evidenceReferences: [...new Set(h.evidenceReferences)].sort(), uncertainties: [...new Set(h.uncertainties)].sort() });
}

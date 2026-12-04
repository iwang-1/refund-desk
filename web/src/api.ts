export type Refund = { id: string; status: string; order_id: string; amount_cents: number; reason: string }
const BASE = import.meta.env.VITE_API ?? 'http://localhost:5001'

export async function listRefunds(): Promise<Refund[]> {
  const r = await fetch(`${BASE}/refunds`)
  if (!r.ok) throw new Error(`list failed: ${r.status}`)
  return r.json()
}

/** Idempotency-Key is generated once per submission attempt, so a retry after a network error can't double-refund. */
export async function createRefund(order_id: string, amount_cents: number, key: string): Promise<Refund> {
  const r = await fetch(`${BASE}/refunds`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify({ order_id, amount_cents }) })
  if (!r.ok) throw new Error((await r.json()).error ?? `create failed: ${r.status}`)
  return r.json()
}

export const parseDollars = (s: string): number | null => (/^\d+(\.\d{1,2})?$/.test(s.trim()) && Number(s) > 0 ? Math.round(Number(s) * 100) : null)

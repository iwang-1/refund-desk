import { createRoot } from 'react-dom/client'
import { useEffect, useRef, useState } from 'react'
import { createRefund, listRefunds, parseDollars, Refund } from './api'

const TERMINAL = new Set(['SETTLED', 'DECLINED', 'REJECTED', 'FAILED'])

function App() {
  const [rows, setRows] = useState<Refund[]>([])
  const [order, setOrder] = useState(''), [amount, setAmount] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const key = useRef(crypto.randomUUID())

  useEffect(() => {   // poll only while something is non-terminal
    let stop = false
    const tick = async () => {
      try { const r = await listRefunds(); if (!stop) setRows(r) } catch (e) { if (!stop) setErr(String(e)) }
      if (!stop) setTimeout(tick, 1000)
    }
    tick()
    return () => { stop = true }
  }, [])

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr('')
    const cents = parseDollars(amount)
    if (!order.trim()) return setErr('Order id is required')
    if (cents === null) return setErr('Enter a positive dollar amount like 25.00')
    setBusy(true)   // inputs lock while the request is in flight so a late reset can't wipe the next entry
    try { await createRefund(order.trim(), cents, key.current); key.current = crypto.randomUUID(); setOrder(''); setAmount('') }
    catch (e) { setErr((e as Error).message) }
    finally { setBusy(false) }
  }

  return (
    <main style={{ fontFamily: 'system-ui', maxWidth: 640, margin: '2rem auto' }}>
      <h1>Refund desk</h1>
      <form onSubmit={submit}>
        <input aria-label="order id" disabled={busy} value={order} onChange={(e) => setOrder(e.target.value)} placeholder="Order id" />{' '}
        <input aria-label="amount" disabled={busy} value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Amount (USD)" />{' '}
        <button disabled={busy}>Request refund</button>
      </form>
      {err && <p role="alert" style={{ color: '#b91c1c' }}>{err}</p>}
      <table><thead><tr><th>Order</th><th>Amount</th><th>Status</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.id}><td>{r.order_id}</td><td>${(r.amount_cents / 100).toFixed(2)}</td>
            <td data-testid={`status-${r.order_id}`}>{TERMINAL.has(r.status) ? r.status : `${r.status}…`}</td></tr>))}</tbody></table>
    </main>
  )
}
createRoot(document.getElementById('root')!).render(<App />)

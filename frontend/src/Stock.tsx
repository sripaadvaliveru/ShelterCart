import { useState } from 'react'
import {
  Art,
  Cards,
  Categories,
  dateTime,
  emergencies,
  Icon,
  money,
  shortId,
  Slip,
  useLoad,
} from './shared'
import type { Item, Receipt } from './shared'

function EmergencyFilter({ value, change }: { value: string; change: (v: string) => void }) {
  return (
    <select aria-label="Emergency type" value={value} onChange={(e) => change(e.target.value)}>
      <option value="">All emergencies</option>
      {emergencies.map((e) => (
        <option key={e}>{e}</option>
      ))}
    </select>
  )
}
export function Inventory() {
  const { data = [], notice } = useLoad<Item[]>('inventory')
  const [grid, setGrid] = useState(false)
  const [query, search] = useState('')
  const [emergency, choose] = useState('')
  const [filters, filter] = useState<string[]>([])
  const items = data.filter(
    (i) =>
      (!emergency || i.emergencies.includes(emergency)) &&
      (!filters.length || filters.includes(i.category)) &&
      (i.name + ' ' + i.category + ' ' + i.id).toLowerCase().includes(query.trim().toLowerCase()),
  )
  return (
    <div className="stack roomy">
      <div className="toolbar row">
        <input
          type="search"
          aria-label="Search supplies"
          placeholder="Search supplies…"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <EmergencyFilter value={emergency} change={choose} />
        <Categories items={data} values={filters} onChange={filter} />
        <button aria-pressed={!grid} onClick={() => setGrid(false)}>
          Table view
        </button>
        <button aria-pressed={grid} onClick={() => setGrid(true)}>
          Grid view
        </button>
      </div>
      {notice ||
        (!items.length ? (
          <p>No supplies match your filters.</p>
        ) : grid ? (
          <Cards items={items} />
        ) : (
          <div className="panel scroll" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  {['Product', 'ID', 'Category', 'Unit price', 'In stock', 'Status'].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {items.map((i) => (
                  <tr key={i.id}>
                    <td>
                      <div className="row">
                        <Art item={i} />
                        <b>{i.name}</b>
                      </div>
                    </td>
                    <td>{i.id}</td>
                    <td>{i.category}</td>
                    <td>
                      <b>{money(i.price)}</b>
                    </td>
                    <td>{i.quantity}</td>
                    <td>
                      <span
                        className={
                          'status ' + (!i.quantity ? 'error' : i.quantity <= 5 ? 'warning' : '')
                        }
                      >
                        {!i.quantity ? 'Out of stock' : i.quantity <= 5 ? '! Low stock' : '✓ Available'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      {!notice && (
        <strong className="success" role="status">
          {items.length} products, {items.reduce((n, i) => n + i.quantity, 0)} units
        </strong>
      )}
    </div>
  )
}
function ReceiptRow({ r }: { r: Receipt }) {
  return (
    <div className="receiptRow">
      <div className="row">
        {r.updatedStock.map((item) => (
          <Art key={item.id} item={item} />
        ))}
      </div>
      <div>
        <b>{shortId(r.matchId)}</b>
        <p>{r.updatedStock.map((i) => i.name).join(' + ')}</p>
        <small>
          {r.emergency} · {dateTime(r.redeemedAt)}
        </small>
      </div>
      <b>{money(r.total)}</b>
    </div>
  )
}
export function Redemptions() {
  const { data = [], notice } = useLoad<Receipt[]>('redemptions')
  const [id, select] = useState(location.hash.split('/')[1] || '')
  const [query, search] = useState('')
  const [emergency, choose] = useState('')
  const [date, setDate] = useState('')
  const receipts = data.filter(
    (r) =>
      (!emergency || r.emergency === emergency) &&
      (!date || new Date(r.redeemedAt).toLocaleDateString('sv-SE') === date) &&
      (shortId(r.matchId) + ' ' + r.matchId).toLowerCase().includes(query.trim().toLowerCase()),
  )
  const active = receipts.find((r) => r.matchId === id) ?? receipts[0]
  return (
    <div className="stack roomy">
      <div className="toolbar row">
        <input
          type="search"
          aria-label="Receipt ID"
          placeholder="Search by receipt ID"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <EmergencyFilter value={emergency} change={choose} />
        <input
          type="date"
          aria-label="Receipt date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
        />
      </div>
      {notice ||
        (!active ? (
          <p>{data.length ? 'No receipts match these filters.' : 'No confirmed redemptions yet.'}</p>
        ) : (
          <div className="split">
            <div className="panel stack">
              <h2>Recent receipts</h2>
              {receipts.map((r) => (
                <button
                  key={r.matchId}
                  aria-pressed={active === r}
                  className="receiptButton"
                  onClick={() => select(r.matchId)}
                >
                  <ReceiptRow r={r} />
                </button>
              ))}
            </div>
            <div className="panel ticket">
              <Slip receipt={active} />
            </div>
          </div>
        ))}
    </div>
  )
}
export function Overview() {
  const inventory = useLoad<Item[]>('inventory')
  const history = useLoad<Receipt[]>('redemptions')
  const items = inventory.data ?? [],
    receipts = history.data ?? []
  const total = items.reduce((n, i) => n + i.quantity, 0)
  const max = items.reduce((n, i) => Math.max(n, i.quantity), 1)
  return (
    <div className="stack roomy">
      <div className="camp">
        <h2>Shelter desk</h2>
        <a className="btn primary" href="#voucher">
          <Icon name="Search" />
          Match a voucher
        </a>
      </div>
      {inventory.notice || history.notice || (
        <>
          <div className="stats">
            {[total, items.length, receipts.length].map((n, i) => (
              <div key={i} className="panel row">
                <Icon name={['Inventory', 'Overview', 'Redemptions'][i]} />
                <div>
                  <strong>{n}</strong>
                  {['Units in stock', 'Supply types', 'Redemptions'][i]}
                </div>
              </div>
            ))}
          </div>
          <div className="columns">
            <section className="panel stack">
              <h2>Recent redemptions</h2>
              {!receipts.length && <p className="subtle">Confirmed vouchers will appear here.</p>}
              {receipts.slice(0, 3).map((r) => (
                <a key={r.matchId} href={'#redemptions/' + r.matchId}>
                  <ReceiptRow r={r} />
                </a>
              ))}
            </section>
            <section className="panel stack">
              <h2>Stock levels</h2>
              {items.map((i) => (
                <div className="stock" key={i.id}>
                  <Art item={i} />
                  <span>
                    {i.name}
                    {i.quantity <= 5 && <small>{i.quantity ? 'Low stock' : 'Out of stock'}</small>}
                  </span>
                  <progress aria-label={i.name} value={i.quantity} max={max} />
                  <strong>{i.quantity}</strong>
                </div>
              ))}
            </section>
          </div>
        </>
      )}
    </div>
  )
}

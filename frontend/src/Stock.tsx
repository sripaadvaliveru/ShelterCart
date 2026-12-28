import { useRef, useState } from 'react'
import {
  Art,
  Cards,
  Categories,
  dateTime,
  emergencies,
  Icon,
  Kit,
  money,
  shortId,
  Slip,
  useLoad,
  useNarrow,
  usePages,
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
  const compact = useNarrow('(max-width: 1150px)')
  const narrow = useNarrow()
  const [choice, setGrid] = useState<boolean>()
  const grid = choice ?? compact
  const [expanded, expand] = useState(false)
  const [query, search] = useState('')
  const [emergency, choose] = useState('')
  const [filters, filter] = useState<string[]>([])
  const [kitsOnly, setKits] = useState(false)
  const [availability, setAvailability] = useState('All stock')
  const [range, setRange] = useState('0-')
  const [min, max] = range.split('-').map(Number)
  const [sort, setSort] = useState('Price ↑')
  const filterCount = [
    emergency,
    filters.length,
    kitsOnly,
    range !== '0-',
    availability !== 'All stock',
    sort !== 'Price ↑',
  ].filter(Boolean).length
  const items = data.filter(
    (i) =>
      (!kitsOnly || i.contents.length > 0) &&
      (!emergency || i.emergencies.includes(emergency)) &&
      (!filters.length || filters.includes(i.category)) &&
      i.price >= min &&
      (!max || i.price <= max) &&
      (availability === 'All stock' ||
        (availability === 'Low stock'
          ? i.quantity > 0 && i.quantity <= 5
          : availability === 'In stock'
            ? i.quantity > 0
            : i.quantity === 0)) &&
      [i.name, i.category, i.id, ...i.contents]
        .join(' ')
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  )
  if (sort === 'Price ↓') items.reverse()
  if (sort === 'Name') items.sort((a, b) => a.name.localeCompare(b.name))
  if (sort === 'Lowest stock') items.sort((a, b) => a.quantity - b.quantity)
  const { visible, pager } = usePages(
    items,
    JSON.stringify([query, emergency, filters, availability, sort, range, kitsOnly]),
  )
  return (
    <div className="stack roomy">
      <div className="toolbar row inventoryTools">
        <input
          type="search"
          aria-label="Search supplies"
          placeholder="Search supplies or kit contents…"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        {narrow && (
          <button
            className="filterToggle"
            aria-expanded={expanded}
            aria-controls="stockFilters"
            onClick={() => expand(!expanded)}
          >
            <Icon name="Filter" /> {expanded ? 'Hide filters' : 'Filters & sort'}
            {filterCount ? ' (' + filterCount + ')' : ''}
          </button>
        )}
        <div id="stockFilters" hidden={narrow && !expanded}>
          <EmergencyFilter value={emergency} change={choose} />
          <Categories items={data} values={filters} onChange={filter} />
          <button aria-pressed={kitsOnly} onClick={() => setKits(!kitsOnly)}>
            Kits only
          </button>
          <select aria-label="Price range" value={range} onChange={(e) => setRange(e.target.value)}>
            <option value="0-">All prices</option>
            <option value="0-100">Up to ₹100</option>
            <option value="101-500">₹101 – ₹500</option>
            <option value="501-1000">₹501 – ₹1,000</option>
            <option value="1001-">Over ₹1,000</option>
          </select>
          <select
            aria-label="Stock availability"
            value={availability}
            onChange={(e) => setAvailability(e.target.value)}
          >
            {['All stock', 'In stock', 'Low stock', 'Out of stock'].map((o) => (
              <option key={o}>{o}</option>
            ))}
          </select>
          <select aria-label="Sort supplies" value={sort} onChange={(e) => setSort(e.target.value)}>
            {['Price ↑', 'Price ↓', 'Name', 'Lowest stock'].map((o) => (
              <option key={o}>{o}</option>
            ))}
          </select>
        </div>
        <button aria-pressed={!grid} onClick={() => setGrid(false)}>
          Table view
        </button>
        <button aria-pressed={grid} onClick={() => setGrid(true)}>
          Grid view
        </button>
      </div>
      {pager}
      {notice ||
        (!items.length ? (
          <p>No supplies match your filters.</p>
        ) : grid ? (
          <Cards items={visible} inventory />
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
                {visible.map((i) => (
                  <tr key={i.id}>
                    <td>
                      <div className="row">
                        <Art item={i} />
                        <div>
                          <b>{i.name}</b>
                          <Kit item={i} />
                        </div>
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
          {items.length} {items.length === 1 ? 'product' : 'products'},{' '}
          {items.reduce((n, i) => n + i.quantity, 0)} units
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
  const narrow = useNarrow()
  const detail = useRef<HTMLDivElement>(null)
  const list = useRef<HTMLHeadingElement>(null)
  const { visible, pager } = usePages(receipts, JSON.stringify([query, emergency, date]), 5)
  const active = visible.find((r) => r.matchId === id) ?? visible[0]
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
              <h2 tabIndex={-1} ref={list}>
                Recent receipts
              </h2>
              {pager}
              {visible.map((r) => (
                <button
                  key={r.matchId}
                  aria-pressed={active === r}
                  className="receiptButton"
                  onClick={() => {
                    select(r.matchId)
                    if (narrow)
                      requestAnimationFrame(() => {
                        detail.current?.focus({ preventScroll: true })
                        detail.current?.scrollIntoView({ block: 'start' })
                      })
                  }}
                >
                  <ReceiptRow r={r} />
                </button>
              ))}
            </div>
            <div
              className="panel ticket"
              tabIndex={-1}
              ref={detail}
              role="region"
              aria-label={'Receipt ' + shortId(active.matchId)}
            >
              <Slip receipt={active} />
              {narrow && (
                <button
                  className="quiet"
                  onClick={() => {
                    list.current?.focus({ preventScroll: true })
                    list.current?.scrollIntoView({ block: 'start' })
                  }}
                >
                  ↑ Back to receipts
                </button>
              )}
            </div>
          </div>
        ))}
    </div>
  )
}
export function Overview({ allowed }: { allowed: boolean }) {
  const inventory = useLoad<Item[]>('inventory')
  const history = useLoad<Receipt[]>(allowed ? 'redemptions' : '')
  const items = inventory.data ?? [],
    receipts = history.data ?? []
  const total = items.reduce((n, i) => n + i.quantity, 0)
  const lowest = [...items].sort((a, b) => a.quantity - b.quantity).slice(0, 6)
  const max = lowest.reduce((n, i) => Math.max(n, i.quantity), 1)
  return (
    <div className="stack roomy overview">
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
            {[total, items.length, allowed ? receipts.length : "Locked"].map((n, i) => (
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
              {!allowed ? <p className="subtle">Volunteer access required.</p> : !receipts.length && <p className="subtle">Confirmed vouchers will appear here.</p>}
              {receipts.slice(0, 3).map((r) => (
                <a key={r.matchId} href={'#redemptions/' + r.matchId}>
                  <ReceiptRow r={r} />
                </a>
              ))}
            </section>
            <section className="panel stack">
              <div className="between">
                <h2>Lowest stock</h2>
                <a href="#inventory">View all</a>
              </div>
              {lowest.map((i) => (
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

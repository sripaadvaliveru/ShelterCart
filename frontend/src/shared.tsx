import { useEffect, useRef, useState } from 'react'

export function useNarrow(query = '(max-width: 760px)') {
  const [matches, set] = useState(() => matchMedia(query).matches)
  useEffect(() => {
    const media = matchMedia(query)
    const update = () => set(media.matches)
    update()
    media.addEventListener('change', update)
    return () => media.removeEventListener('change', update)
  }, [query])
  return matches
}

export const emergencies = ['Flood', 'Cyclone', 'Earthquake', 'Heatwave', 'Cold wave']
export type Product = {
  id: string
  name: string
  category: string
  price: number
  quantity: number
  contents: string[]
}
export type Item = Product & { emergencies: string[] }
export type Query = {
  emergency: string
  categories: string[]
  targetAmount: number
  example?: boolean
  kitsOnly?: boolean
}
export type Receipt = Query & {
  matchId: string
  redeemedAt: string
  updatedStock: Product[]
  total: number
  remaining: number
}
export type Match = {
  matchId: string | null
  found: boolean
  products: Product[] | null
  comparisons: number
  total: number | null
  remaining: number | null
}
export const money = (n: number) => '₹' + n.toLocaleString('en-IN')
export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
export const noPair = 'No exact pair available. Please ask a shelter volunteer for assistance.'
export const shortId = (id: string) => 'SC-' + id.slice(0, 8).toUpperCase()

export class Failure extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
  }
}
export const accessKey = 'sheltercart.volunteer'
export async function api<T>(route: string, body?: unknown, signal?: AbortSignal,
  key = sessionStorage.getItem(accessKey)): Promise<T> {
  const response = await fetch('/api/' + route, {
    signal,
    cache: 'no-store',
    headers: {
      ...(key ? { 'X-Volunteer-Key': key } : {}),
      ...(body ? { 'Content-Type': 'application/json' } : {}),
    },
    ...(body
      ? { method: 'POST', body: JSON.stringify(body) }
      : {}),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Failure(
      typeof error?.detail === 'string'
        ? error.detail
        : 'Unable to load data. Check the connection and retry.',
      response.status,
    )
  }
  return response.json()
}

export function useLoad<T>(route: string, revision = 0, body?: Query) {
  const [attempt, retry] = useState(0)
  const [state, set] = useState<{ key: string; data?: T; error?: string }>({ key: '' })
  const key = JSON.stringify([route, revision, attempt, body])
  useEffect(() => {
    if (!route) return
    const controller = new AbortController()
    api<T>(route, body, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) set({ key, data })
      })
      .catch((e) => {
        if (!controller.signal.aborted)
          set({ key, error: e instanceof Failure ? e.message : 'Connection failed. Please retry.' })
      })
    return () => controller.abort()
  }, [route, body, key])
  const current = state.key === key ? state : undefined
  return {
    data: current?.data,
    notice: !route ? null : current?.error ? (
      <div className="panel row" role="alert">
        {current.error}
        <button onClick={() => retry((n) => n + 1)}>Retry</button>
      </div>
    ) : !current?.data ? (
      <p role="status">Loading…</p>
    ) : null,
  }
}

const paths: Record<string, string> = {
  Overview: 'M3 10 12 3l9 7v11h-6v-7H9v7H3z',
  'Voucher Matching': 'M2 5h20v5a2 2 0 0 0 0 4v5H2v-5a2 2 0 0 0 0-4z M15 5v3m0 3v2m0 3v3',
  Inventory: 'M12 2 2 7v10l10 5 10-5V7z M2 7l10 5 10-5M12 12v10M7 4.5l10 5',
  Redemptions: 'M3 8h18l-4-4M21 16H3l4 4',
  Visualiser: 'M3 20h18M5 16V9h4v7M11 16V4h4v12M17 16v-5h4v5',
  Benchmarks: 'M2 19l6-8 5 4 8-11M16 4h5v5',
  Flood: 'M2 7q2-3 5 0t5 0 5 0 5 0M2 12q2-3 5 0t5 0 5 0 5 0M2 17q2-3 5 0t5 0 5 0 5 0',
  Cyclone: 'M3 12C6 2 19 3 19 11s-12 8-12 1 14-7 14 0q0 7-10 10M5 8l6-6',
  Earthquake: 'M1 13h5l3-9 4 16 3-12 2 5h5',
  Heatwave:
    'M7 12a5 5 0 1 0 10 0 5 5 0 1 0-10 0 M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
  'Cold wave':
    'M12 1v22M3 7l18 10M3 17 21 7M9 3l3 3 3-3M9 21l3-3 3 3M3 10l4-1-1-4M18 19l-1-4 4-1M3 14l4 1-1 4M18 5l-1 4 4 1',
  Search: 'M3 10a7 7 0 1 0 14 0 7 7 0 1 0-14 0M15 15l6 6',
  Filter: 'M2 6h6m4 0h10M2 17h12m4 0h4M8 4h4v4H8zM14 15h4v4h-4z',
  Menu: 'M3 6h18M3 12h18M3 18h18',
  Help: 'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0M9 9a3 3 0 1 1 4 3q-1 0-1 2m0 3h.01',
}
export function Icon({ name }: { name: string }) {
  return (
    <svg
      aria-hidden="true"
      width="22"
      height="22"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  )
}
const sheets = import.meta.glob('../../design-system/assets/supplies-*.png', {
  eager: true,
  import: 'default',
}) as Record<string, string>
// White gutters on the hand-painted sheets vary slightly between rows.
const bounds = [
  [
    [0, 282, 564, 830, 1100, 1402],
    [0, 283, 561, 840, 1122],
  ],
  [
    [0, 285, 570, 828, 1110, 1402],
    [0, 290, 565, 836, 1122],
  ],
  [
    [0, 295, 557, 838, 1110, 1402],
    [0, 312, 602, 856, 1122],
  ],
  [
    [0, 303, 575, 835, 1098, 1402],
    [0, 306, 579, 852, 1122],
  ],
  [
    [0, 295, 565, 840, 1102, 1402],
    [0, 295, 575, 838, 1122],
  ],
  [
    [0, 301, 572, 834, 1108, 1402],
    [0, 300, 560, 842, 1122],
  ],
]
const rowCuts: Record<number, number[]> = {
  2: [0, 282, 564, 830, 1111, 1402],
  6: [0, 285, 522, 831, 1110, 1402],
  11: [0, 281, 558, 855, 1110, 1402],
  15: [0, 250, 552, 839, 1098, 1402],
  21: [0, 301, 568, 846, 1108, 1402],
  22: [0, 296, 570, 812, 1108, 1402],
}
export function Art({ item }: { item: Product }) {
  if (/^P10[1-6]$/.test(item.id)) return <span className="art" data-id={item.id} aria-hidden="true" />
  const slot = Number(item.id.slice(1)) - 201
  if (!/^P\d{3}$/.test(item.id) || slot < 0 || slot >= 120) return <Icon name="Inventory" />
  const sheet = Math.floor(slot / 20),
    row = Math.floor((slot % 20) / 5),
    col = slot % 5
  const [xs, ys] = bounds[sheet]
  const x = rowCuts[sheet * 4 + row] ?? xs
  const width = x[col + 1] - x[col],
    height = ys[row + 1] - ys[row]
  return (
    <span className="art painted" data-id={item.id} aria-hidden="true">
      <span
        style={{
          clipPath:
            item.id === 'P256'
              ? 'polygon(0 0,100% 0,100% 43%,92% 63%,100% 79%,100% 100%,0 100%)'
              : item.id === 'P312'
                ? 'inset(0 0 0 3%)'
                : undefined,
          backgroundImage:
            'url(' + sheets['../../design-system/assets/supplies-' + sheet + '.png'] + ')',
          backgroundSize: 140200 / width + '% ' + 112200 / height + '%',
          backgroundPosition:
            (100 * x[col]) / (1402 - width) + '% ' + (100 * ys[row]) / (1122 - height) + '%',
          aspectRatio: width + '/' + height,
          width: Math.min(100, (width / height) * 100) + '%',
        }}
      />
    </span>
  )
}

export function usePages<T>(items: T[], key: string, size = 12) {
  const [selection, select] = useState({ key, page: 0 })
  const pages = Math.ceil(items.length / size)
  const page = selection.key === key ? Math.max(0, Math.min(pages - 1, selection.page)) : 0
  const start = page * size
  return {
    visible: items.slice(start, start + size),
    pager: pages > 1 && (
      <div className="pager between">
        <button disabled={!page} onClick={() => select({ key, page: page - 1 })}>
          ‹ Previous
        </button>
        <span role="status">
          {start + 1}–{Math.min(items.length, start + size)} of {items.length}
        </span>
        <button disabled={page === pages - 1} onClick={() => select({ key, page: page + 1 })}>
          Next ›
        </button>
      </div>
    ),
  }
}
export function Kit({ item }: { item: Product }) {
  if (!item.contents?.length) return null
  return (
    <details className="kit">
      <summary>Kit contents</summary>
      <p>{item.contents.join(' · ')}</p>
    </details>
  )
}
export function Cards({
  items,
  selected = [],
  inventory = false,
}: {
  items: Product[]
  selected?: Product[]
  inventory?: boolean
}) {
  const Heading = inventory ? 'h2' : 'h3'
  return (
    <div className="catalogue">
      {items.map((item) => {
        const active = selected.some((p) => p.id === item.id)
        return (
          <article className={'supply' + (active ? ' matched' : '')} key={item.id}>
            <code>{item.id}</code>
            {active && <span className="sr-only">Matched</span>}
            <Art item={item} />
            <Heading>{item.name}</Heading>
            <small>
              {item.category} · {item.quantity} in stock
            </small>
            <strong>{money(item.price)}</strong>
            {inventory && (
              <span
                className={'status ' + (!item.quantity ? 'error' : item.quantity <= 5 ? 'warning' : '')}
              >
                {!item.quantity ? 'Out of stock' : item.quantity <= 5 ? 'Low stock' : 'Available'}
              </span>
            )}
            <Kit item={item} />
          </article>
        )
      })}
    </div>
  )
}
export function Categories({
  items,
  values,
  onChange,
  disabled = false,
}: {
  items: Product[]
  values: string[]
  onChange: (v: string[]) => void
  disabled?: boolean
}) {
  const root = useRef<HTMLDetailsElement>(null)
  useEffect(() => {
    function outside(e: PointerEvent) {
      if (root.current && !root.current.contains(e.target as Node)) root.current.open = false
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [])
  return (
    <details
      className="categories"
      ref={root}
      onKeyDown={(e) => {
        if (e.key === 'Escape' && root.current) {
          root.current.open = false
          root.current.querySelector('summary')?.focus()
        }
      }}
    >
      <summary>
        <Icon name="Filter" />
        {values.length ? values.length + ' selected' : 'All categories'} <span>⌄</span>
      </summary>
      <div className="panel">
        {Array.from(new Set([...items.map((i) => i.category), ...values]))
          .sort()
          .map((c) => (
            <label key={c}>
              <input
                type="checkbox"
                disabled={disabled}
                checked={values.includes(c)}
                onChange={() =>
                  onChange(values.includes(c) ? values.filter((x) => x !== c) : [...values, c])
                }
              />
              {c}
            </label>
          ))}
        <button disabled={disabled} onClick={() => onChange([])}>
          Clear filters
        </button>
      </div>
    </details>
  )
}
export function Lines({ items, illustrated = false }: { items: Product[]; illustrated?: boolean }) {
  return (
    <>
      {items.map((item) => (
        <div key={item.id} className="line">
          {illustrated && <Art item={item} />}
          <div>
            1 × {item.name}
            <small>{item.id}</small>
            {illustrated ? (
              item.contents?.length > 0 && <small>{item.contents.join(' · ')}</small>
            ) : (
              <Kit item={item} />
            )}
          </div>
          <strong>{money(item.price)}</strong>
        </div>
      ))}
    </>
  )
}
export function Slip({ receipt }: { receipt: Receipt }) {
  return (
    <div className="slip stack">
      <h3>✓ Confirmed</h3>
      <strong>Sponsored two-item bundle</strong>
      <small>Simulated receipt · {shortId(receipt.matchId)}</small>
      <div className="between">
        Voucher value <b>{money(receipt.targetAmount)}</b>
      </div>
      <div>
        {receipt.emergency} · {dateTime(receipt.redeemedAt)}
      </div>
      <div className="receipt">
        <Lines items={receipt.updatedStock} illustrated />
      </div>
      <strong className="between">
        Total <span>{money(receipt.total)}</span>
      </strong>
      <div className="between">
        Remaining <span>{money(receipt.remaining)}</span>
      </div>
      <button onClick={() => window.print()}>Print receipt</button>
    </div>
  )
}

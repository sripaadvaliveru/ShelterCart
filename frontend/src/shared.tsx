import { useEffect, useRef, useState } from 'react'

export const emergencies = ['Flood', 'Cyclone', 'Earthquake', 'Heatwave', 'Cold wave']
export type Product = { id: string; name: string; category: string; price: number; quantity: number }
export type Item = Product & { emergencies: string[] }
export type Query = { emergency: string; categories: string[]; targetAmount: number }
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
export async function api<T>(route: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch('/api/' + route, {
    signal,
    cache: 'no-store',
    ...(body
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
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
    notice: current?.error ? (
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
export function Art({ item }: { item: Product }) {
  return /^P10[1-6]$/.test(item.id) ? (
    <span className="art" data-id={item.id} aria-hidden="true" />
  ) : (
    <Icon name="Inventory" />
  )
}
export function Cards({ items, selected = [] }: { items: Product[]; selected?: Product[] }) {
  return (
    <div className="catalogue">
      {items.map((item) => {
        const active = selected.some((p) => p.id === item.id)
        return (
          <article className={'supply' + (active ? ' matched' : '')} key={item.id}>
            <code>{item.id}</code>
            {active && <span className="sr-only">Matched</span>}
            <Art item={item} />
            <h3>{item.name}</h3>
            <small>
              {item.category} · {item.quantity} in stock
            </small>
            <strong>{money(item.price)}</strong>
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
            {item.name}
            <small>{item.id}</small>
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
      <small>Simulated receipt · {shortId(receipt.matchId)}</small>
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

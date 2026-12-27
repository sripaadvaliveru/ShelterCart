import { useEffect, useRef, useState } from 'react'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
  ResponsiveContainer,
} from 'recharts'
import { Art, money, noPair, useLoad, useNarrow } from './shared'
import type { Product, Query } from './shared'

type Step = {
  left: number
  right: number
  total: number
  action: 'advance_left' | 'retreat_right' | 'return'
}
type Trace = { products: Product[]; steps: Step[]; found: boolean }
const actions = { advance_left: 'Advance left', retreat_right: 'Retreat right', return: 'Exact match' }
export function Visualiser({ query }: { query: Query }) {
  const { data, notice } = useLoad<Trace>('trace', 0, query)
  const [index, go] = useState(0)
  const [playing, play] = useState(false)
  const [speed, setSpeed] = useState(1)
  const rail = useRef<HTMLDivElement>(null)
  const steps = data?.steps ?? [],
    items = data?.products ?? []
  const step = steps[index],
    end = index === steps.length - 1
  useEffect(() => {
    if (!playing) return
    if (end) {
      play(false)
      return
    }
    const timer = setTimeout(() => go(index + 1), 1400 / speed)
    return () => clearTimeout(timer)
  }, [playing, index, end, speed])
  useEffect(() => {
    if (!step || !rail.current) return
    const prev = steps[index - 1]
    const pos = prev?.right !== step.right && prev ? step.right : step.left
    const el = rail.current.children[pos] as HTMLElement
    if (el) rail.current.scrollLeft = el.offsetLeft - (rail.current.clientWidth - el.offsetWidth) / 2
  }, [index, step, steps])
  function jump(n: number) {
    play(false)
    go(n)
  }
  return (
    <div className="stack roomy">
      <div className="panel between">
        <h2>Target {money(query.targetAmount)}</h2>
        <span>
          {query.emergency} · {query.example ? 'Six-item example · ' : ''}
          {query.kitsOnly ? 'Kits only · ' : ''}
          {query.categories.join(', ') || 'All categories'}
        </span>
        {!!step && (
          <div className="stepMeter">
            <strong>
              Step {index + 1} of {steps.length}
            </strong>
            {steps.length <= 8 ? (
              <div className="stepDots" aria-hidden="true">
                {steps.map((_, i) => (
                  <span key={i} className={i === index ? 'current' : i < index ? 'complete' : ''}>
                    {i < index ? '✓' : i + 1}
                  </span>
                ))}
              </div>
            ) : (
              <progress value={index + 1} max={steps.length} aria-label="Search progress" />
            )}
          </div>
        )}
        <a href="#voucher">Edit voucher</a>
      </div>
      {notice ||
        (!step ? (
          <p className="status warning">{noPair} 0 comparisons.</p>
        ) : (
          <>
            <section className="panel stack roomy">
              <div className="rail" ref={rail} tabIndex={0} aria-label="Products sorted by price">
                {items.map((p, i) => {
                  const side = i === step.left ? 'Left' : i === step.right ? 'Right' : ''
                  const gone = i < step.left || i > step.right
                  return (
                    <div className="tile" key={p.id}>
                      <div className={'indicator ' + side}>{side && <span>{side} ↓</span>}</div>
                      <div className={'supply ' + (gone ? 'gone' : '') + (side ? ' active' + side : '')}>
                        <code>{p.id}</code>
                        <Art item={p} />
                        <strong>{money(p.price)}</strong>
                        <small>{gone ? 'Discarded' : p.name}</small>
                      </div>
                    </div>
                  )
                })}
              </div>
              <div className="equation" aria-live="polite">
                <div className="indices">
                  <span>
                    Left · {items[step.left].id} <b>{money(items[step.left].price)}</b>
                  </span>
                  <span>
                    Right · {items[step.right].id} <b>{money(items[step.right].price)}</b>
                  </span>
                </div>
                <h2>
                  {money(items[step.left].price)} + {money(items[step.right].price)} ={' '}
                  {money(step.total)}
                </h2>
                {step.action === 'return'
                  ? 'Exact match found'
                  : step.action === 'advance_left'
                    ? 'Below target by ' +
                      money(query.targetAmount - step.total) +
                      '. Move the left pointer right.'
                    : 'Above target by ' +
                      money(step.total - query.targetAmount) +
                      '. Move the right pointer left.'}
                {end && !data?.found && <p>{noPair}</p>}
              </div>
              <div className="between controls">
                <button onClick={() => jump(0)}>↻ Reset</button>
                <button disabled={!index} onClick={() => jump(index - 1)}>
                  ‹ Previous
                </button>
                <button
                  className="primary"
                  onClick={() => {
                    if (end) go(0)
                    play(!playing)
                  }}
                >
                  {playing ? 'Ⅱ Pause' : end ? '▶ Replay' : '▶ Play'}
                </button>
                <button disabled={end} onClick={() => jump(index + 1)}>
                  Next ›
                </button>
                <select
                  aria-label="Playback speed"
                  value={speed}
                  onChange={(e) => setSpeed(Number(e.target.value))}
                >
                  {[0.5, 1, 1.5, 2].map((n) => (
                    <option key={n} value={n}>
                      {n}×
                    </option>
                  ))}
                </select>
              </div>
            </section>
            <section className="panel stack">
              <div className="between">
                <h2>Comparison history</h2>
                <b>
                  {index + 1} comparison{index ? 's' : ''}
                </b>
              </div>
              <div className="scroll traceHistory" tabIndex={0}>
                <table>
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Pair (left + right)</th>
                      <th>Total</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {steps.slice(0, index + 1).map((s, i) => (
                      <tr key={i}>
                        <td>{i + 1}</td>
                        <td>
                          {items[s.left].id} + {items[s.right].id}
                        </td>
                        <td>{money(s.total)}</td>
                        <td>{actions[s.action]}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        ))}
    </div>
  )
}

type Run = {
  size: number
  scenario: string
  method: string
  environment: string
  meanTimeMs: number
  meanComparisons: number
  meanPeakMb: number | null
  meanPythonPeakMb: number | null
  runs: number
  agreements: number
}
const sizes = [1000, 10000, 50000, 100000, 500000]
const methods = ['pointer', 'naive'] as const
const names = { pointer: 'Two-Pointer', naive: 'Brute Force' }
const metrics = [
  'Comparisons',
  'Time (ms)',
  'Python peak (MB)',
  'Native peak (MB)',
  'Reduction',
  'Agreement',
]
const fmt = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 6 })
function save(text: string, name: string, type: string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([text], { type }))
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
export function Benchmarks() {
  const compact = useNarrow('(max-width: 1250px)')
  const { data = [], notice } = useLoad<Run[]>('benchmarks')
  const [scenario, select] = useState('miss')
  const [size, change] = useState(500000)
  const charts = useRef<HTMLDivElement>(null)
  const batch = data
    .map((d) => d.environment)
    .sort()
    .at(-1)
  const rows = data.filter((r) => r.environment === batch)
  const get = (n: number, m: string, s = scenario) =>
    rows.find((r) => r.size === n && r.scenario === s && r.method === m)
  function reduction(n: number, s = scenario) {
    const base = get(n, 'naive', s),
      fast = get(n, 'pointer', s)
    return base && fast && base.meanTimeMs > 0 ? 100 * (1 - fast.meanTimeMs / base.meanTimeMs) : null
  }
  const summaries = methods.map((method) => {
    const r = get(size, method),
      pct = reduction(size)
    const values = [
      r ? fmt(r.meanComparisons) : 'Pending',
      r ? fmt(r.meanTimeMs) : 'Pending',
      r?.meanPythonPeakMb != null ? r.meanPythonPeakMb.toFixed(7) : 'Pending',
      r?.meanPeakMb != null ? r.meanPeakMb.toFixed(6) : 'Pending',
      method === 'naive' ? '—' : pct == null ? 'Pending' : pct.toFixed(5) + '%',
      r ? r.agreements + '/' + r.runs : 'Pending',
    ]
    return { method, label: (method === 'pointer' ? '● ' : '◆ ') + names[method], values }
  })
  function csv() {
    const header =
      'Products,Scenario,Method,Mean comparisons,Mean ms,Mean native auxiliary peak MB,Mean Python peak MB,Reduction %,Agreements,Runs'
    save(
      [
        header,
        ...rows.map((r) =>
          [
            r.size,
            r.scenario,
            r.method,
            r.meanComparisons,
            r.meanTimeMs,
            r.meanPeakMb ?? 'NA',
            r.meanPythonPeakMb ?? 'NA',
            r.method === 'pointer' ? (reduction(r.size, r.scenario) ?? 'NA') : '',
            r.agreements,
            r.runs,
          ].join(','),
        ),
      ].join('\n'),
      'sheltercart-means.csv',
      'text/csv',
    )
  }
  function exportGraphs() {
    const svg = Array.from(charts.current!.querySelectorAll('svg.recharts-surface')).filter(
      (el) => el.closest('.recharts-wrapper') && !el.closest('.recharts-legend-wrapper'),
    )
    const body = svg
      .map((el, i) => {
        const copy = el.cloneNode(true) as SVGSVGElement
        copy.setAttribute('x', '20')
        copy.setAttribute('y', String(i * 400 + 82))
        copy.setAttribute('width', '760')
        copy.setAttribute('height', '300')
        copy.removeAttribute('style')
        return (
          '<text x="20" y="' +
          (i * 400 + 35) +
          '">' +
          (i ? 'Mean execution time (ms)' : 'Mean comparisons') +
          ' · ' +
          (scenario === 'miss' ? 'No pair' : 'Valid pair') +
          '</text>' +
          copy.outerHTML
        )
      })
      .join('')
    save(
      '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="800" font-family="sans-serif"><rect width="100%" height="100%" fill="white"/><text x="20" y="65" fill="#174d3e">Two-Pointer</text><text x="160" y="65" fill="#a53d28">Brute Force</text>' +
        body +
        '</svg>',
      'sheltercart-' + scenario + '.svg',
      'image/svg+xml',
    )
  }
  if (notice) return notice
  return (
    <div className="stack roomy">
      <div className="between">
        <div className="row">
          <b>Scenario</b>
          {['match', 'miss'].map((s) => (
            <button key={s} aria-pressed={s === scenario} onClick={() => select(s)}>
              {s === 'match' ? 'Valid pair' : 'No pair'}
            </button>
          ))}
        </div>
        <div className="row">
          <button onClick={csv} disabled={!rows.length}>
            Export CSV
          </button>
          <button onClick={exportGraphs} disabled={!rows.length}>
            Export graphs
          </button>
        </div>
      </div>
      <div className="columns" ref={charts}>
        {(['meanComparisons', 'meanTimeMs'] as const).map((metric) => {
          const points = sizes.map((n) => ({
            size: n,
            pointer: get(n, 'pointer')?.[metric],
            naive: get(n, 'naive')?.[metric],
          }))
          return (
            <section className="panel chart" key={metric}>
              <h2 className="sectionTitle">
                {metric === 'meanComparisons' ? 'Mean comparisons' : 'Mean execution time (ms)'}
              </h2>
              {!points.some((p) => p.naive || p.pointer) ? (
                <p>Pending</p>
              ) : (
                <ResponsiveContainer width="100%" height={290}>
                  <LineChart data={points} margin={{ top: 20, right: 20, bottom: 12, left: 4 }}>
                    <CartesianGrid vertical={false} stroke="#d5d9d2" />
                    <XAxis dataKey="size" tickFormatter={(n) => n / 1000 + 'k'} fontSize={12} />
                    <YAxis
                      scale="log"
                      domain={['auto', 'auto']}
                      allowDecimals
                      tickFormatter={(n) =>
                        Intl.NumberFormat('en', {
                          notation: 'compact',
                          maximumSignificantDigits: 3,
                        }).format(n)
                      }
                      width={63}
                      fontSize={12}
                    />
                    <Tooltip
                      formatter={(v) => fmt(Number(v))}
                      labelFormatter={(v) => fmt(Number(v)) + ' products'}
                    />
                    <Legend verticalAlign="top" />
                    {methods.map((m) => (
                      <Line
                        key={m}
                        type="linear"
                        dataKey={m}
                        name={names[m]}
                        stroke={m === 'pointer' ? '#174d3e' : '#a53d28'}
                        strokeWidth={3}
                        dot={{ r: 4 }}
                        isAnimationActive={false}
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              )}
              <small>Products · logarithmic vertical scale</small>
            </section>
          )
        })}
      </div>
      <section className="panel stack">
        <div className="between">
          <h2>{scenario === 'miss' ? 'No pair' : 'Valid pair'}</h2>
          <select aria-label="Dataset size" value={size} onChange={(e) => change(+e.target.value)}>
            {sizes.map((n) => (
              <option key={n} value={n}>
                {fmt(n)} products
              </option>
            ))}
          </select>
        </div>
        {compact ? (
          <div className="methodCards">
            {summaries.map(({ method, label, values }) => (
              <section key={method} className="panel">
                <h3 className={method}>{label}</h3>
                <dl>
                  {metrics.map((metric, i) => (
                    <div key={metric}>
                      <dt>{metric}</dt>
                      <dd>{values[i]}</dd>
                    </div>
                  ))}
                </dl>
              </section>
            ))}
          </div>
        ) : (
          <div className="scroll" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  {['Method', ...metrics].map((label) => (
                    <th key={label}>{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {summaries.map(({ method, label, values }) => (
                  <tr key={method}>
                    <th scope="row" className={method}>
                      {label}
                    </th>
                    {values.map((value, i) => (
                      <td key={metrics[i]}>{value}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <small>
          {batch
            ? 'Recorded ' +
              new Date(batch).toLocaleDateString('en-IN') +
              ' · Native peak covers the search stack and extra heap, excluding inputs. Python peak includes call overhead in a separate run. Do not add the two. Negative reduction means brute force was faster.'
            : 'Measurements pending. Import the recorded results to populate this view.'}
        </small>
      </section>
    </div>
  )
}

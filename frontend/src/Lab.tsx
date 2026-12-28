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
  action: 'advance_left' | 'retreat_right' | 'return' | 'next_pair' | 'next_row'
}
const methods = ['pointer', 'naive', 'frequency'] as const
type Method = (typeof methods)[number]
const names = { pointer: 'Two-Pointer', naive: 'Brute Force', frequency: 'Frequency + Two Pointers' }
const colors = { pointer: '#174d3e', naive: '#a53d28', frequency: '#5044ae' }
const marks = { pointer: '●', naive: '◆', frequency: '▲' }
const demo: Query = { emergency: 'Flood', categories: [], targetAmount: 1000 }
type Trace = { products: Product[]; steps: Step[]; found: boolean; counts: Record<Method, number> }
const actions = {
  advance_left: 'Advance left',
  retreat_right: 'Retreat right',
  return: 'Exact match',
  next_pair: 'Next partner',
  next_row: 'Next left ID',
}
export function Visualiser({ query }: { query: Query }) {
  const [method, choose] = useState<Method>('pointer')
  const [duplicates, example] = useState(false)
  return (
    <div className="stack roomy">
      <div className="between">
        <div className="row labTabs" role="group" aria-label="Search method">
          {methods.map((m) => (
            <button key={m} aria-pressed={method === m} onClick={() => choose(m)}>
              {names[m]}
            </button>
          ))}
        </div>
        <label className="example">
          <input type="checkbox" checked={duplicates} onChange={(e) => example(e.target.checked)} />
          Duplicate-price example
        </label>
      </div>
      <Playback
        key={method + duplicates}
        method={method}
        duplicates={duplicates}
        query={duplicates ? demo : query}
      />
    </div>
  )
}

function Playback({ query, method, duplicates }: { query: Query; method: Method; duplicates: boolean }) {
  const { data, notice } = useLoad<Trace>(
    'lab/trace?method=' + method + '&duplicates=' + duplicates,
    0,
    query,
  )
  const [index, go] = useState(0)
  const [playing, play] = useState(false)
  const [speed, setSpeed] = useState(1)
  const rail = useRef<HTMLDivElement>(null)
  const steps = data?.steps ?? [],
    items = data?.products ?? []
  const step = steps[index],
    end = index === steps.length - 1
  const grouped = method === 'frequency'
  const groups: { start: number; last: number; item: Product }[] = []
  items.forEach((item, i) => {
    const prev = groups.at(-1)
    if (grouped && prev?.item.price === item.price) prev.last = i
    else groups.push({ start: i, last: i, item })
  })
  const groupAt = (i: number) => groups.findIndex((g) => g.start <= i && g.last >= i)
  const left = step ? groupAt(step.left) : -1,
    right = step ? groupAt(step.right) : -1
  const historyStart = Math.max(0, index - 49)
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
    const pos = prev?.right !== step.right && prev ? right : left
    const el = rail.current.children[pos] as HTMLElement
    if (el) rail.current.scrollLeft = el.offsetLeft - (rail.current.clientWidth - el.offsetWidth) / 2
  }, [index, step, steps, left, right])
  function jump(n: number) {
    play(false)
    go(n)
  }
  return (
    <div className="stack roomy">
      <div className="panel between">
        <h2>Target {money(query.targetAmount)}</h2>
        <span>
          {duplicates
            ? 'Six sample IDs · No stock changes'
            : [
                query.emergency,
                query.example && 'Six-item example',
                query.kitsOnly && 'Kits only',
                query.categories.join(', ') || 'All categories',
              ]
                .filter(Boolean)
                .join(' · ')}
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
      {data && (
        <div className="labStrip stack">
          <div className="between">
            <strong>
              {grouped
                ? items.length + ' products → ' + groups.length + ' price buckets'
                : 'Full search comparisons'}
            </strong>
            <div className="row">
              {methods.map((m) => (
                <span key={m} className={m === method ? 'selectedCount' : ''}>
                  {m === 'frequency' ? 'Indexed' : names[m]} · {data.counts[m]}
                </span>
              ))}
            </div>
          </div>
          {grouped && (
            <small>
              Each bucket counts distinct IDs. Use the first ID on the left and the last on the right. A
              single bucket needs two IDs to form a pair.
            </small>
          )}
        </div>
      )}
      {notice ||
        (!step ? (
          <p className="status warning">{noPair} 0 comparisons.</p>
        ) : (
          <>
            <section className="panel stack roomy">
              <div
                className="rail"
                ref={rail}
                tabIndex={0}
                aria-label={grouped ? 'Occupied prices and ID counts' : 'Products sorted by price'}
              >
                {groups.map(({ item: p, start, last }, i) => {
                  const side =
                    i === left && i === right ? 'Both' : i === left ? 'Left' : i === right ? 'Right' : ''
                  const gone = i < left || (method !== 'naive' && i > right)
                  return (
                    <div className="tile" key={p.id}>
                      <div className={'indicator ' + side}>
                        {side && <span>{side === 'Both' ? 'L + R' : side} ↓</span>}
                      </div>
                      <div className={'supply ' + (gone ? 'gone' : '') + (side ? ' active' + side : '')}>
                        {grouped ? (
                          <div className="bucket">
                            <strong>{money(p.price)}</strong>
                            <small>
                              {last - start + 1} {last === start ? 'ID' : 'IDs'}
                            </small>
                            <div>
                              {items.slice(start, last + 1).map((item) => (
                                <code
                                  key={item.id}
                                  className={
                                    item.id === items[step.left].id
                                      ? 'pickLeft'
                                      : item.id === items[step.right].id
                                        ? 'pickRight'
                                        : ''
                                  }
                                >
                                  {item.id}
                                </code>
                              ))}
                            </div>
                            {gone && <small>Discarded</small>}
                          </div>
                        ) : (
                          <>
                            <code>{p.id}</code>
                            <Art item={p} />
                            <strong>{money(p.price)}</strong>
                            <small>{gone ? 'Discarded' : p.name}</small>
                          </>
                        )}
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
                  ? left === right
                    ? 'Exact match found · Two distinct IDs at the same price'
                    : 'Exact match found'
                  : method === 'naive'
                    ? end
                      ? 'Every pair has been checked.'
                      : step.action === 'next_row'
                        ? 'Advance the left ID and restart from the right end.'
                        : 'Keep the left ID and check the next partner.'
                    : grouped
                      ? step.action === 'advance_left'
                        ? 'Below target. Discard every ID at the left price.'
                        : 'Above target. Discard every ID at the right price.'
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
                {steps.length > 8 && (
                  <input
                    type="range"
                    min={1}
                    max={steps.length}
                    value={index + 1}
                    aria-label="Jump to comparison"
                    onChange={(e) => jump(+e.target.value - 1)}
                  />
                )}
              </div>
            </section>
            <section className="panel stack">
              <div className="between">
                <h2>Comparison history</h2>
                <b>
                  {index + 1} comparison{index ? 's' : ''}
                </b>
              </div>
              {historyStart > 0 && (
                <small>Showing the last 50 comparisons. Use the slider to review earlier steps.</small>
              )}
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
                    {steps.slice(historyStart, index + 1).map((s, i) => (
                      <tr key={historyStart + i}>
                        <td>{historyStart + i + 1}</td>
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
  method: Method
  environment: string
  meanTimeMs: number
  meanComparisons: number
  meanPeakMb: number | null
  meanPythonPeakMb?: number | null
  distinct?: number
  buildMs?: number
  firstMs?: number
  indexBytes?: number
  minMs?: number
  maxMs?: number
  pointerBatch?: number
  indexedBatch?: number
  withBuild?: number
  runs: number
  agreements: number
}
const sizes = [1000, 10000, 50000, 100000, 500000]
const originalMetrics = [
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
  const [experiment, study] = useState(true)
  const compact = useNarrow(experiment ? '(max-width: 1420px)' : '(max-width: 1250px)')
  const { data = [], notice } = useLoad<Run[]>(experiment ? 'lab/benchmarks' : 'benchmarks')
  const shown = methods.filter((m) => experiment || m !== 'frequency')
  const metrics = experiment
    ? ['Comparisons', 'Search (ms)', 'First query (ms)', 'Native peak (B)', 'Reduction', 'Agreement']
    : originalMetrics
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
  function reduction(n: number, s = scenario, method: Method = 'pointer') {
    const base = get(n, 'naive', s),
      fast = get(n, method, s)
    return base && fast && base.meanTimeMs > 0 ? 100 * (1 - fast.meanTimeMs / base.meanTimeMs) : null
  }
  const indexed = get(size, 'frequency')
  const standard = get(size, 'pointer')
  const summaries = shown.map((method) => {
    const r = get(size, method),
      pct = reduction(size, scenario, method)
    const values = [
      r ? fmt(r.meanComparisons) : 'Pending',
      r ? fmt(r.meanTimeMs) : 'Pending',
      experiment
        ? r?.firstMs != null
          ? fmt(r.firstMs)
          : 'Pending'
        : r?.meanPythonPeakMb != null
          ? r.meanPythonPeakMb.toFixed(7)
          : 'Pending',
      r?.meanPeakMb != null
        ? experiment
          ? fmt(r.meanPeakMb * 1e6)
          : r.meanPeakMb.toFixed(6)
        : 'Pending',
      method === 'naive' ? '—' : pct == null ? 'Pending' : pct.toFixed(5) + '%',
      r ? r.agreements + '/' + r.runs : 'Pending',
    ]
    return {
      method,
      label: marks[method] + ' ' + (method === 'frequency' ? 'Indexed' : names[method]),
      values,
    }
  })
  function csv() {
    const header =
      'Products,Scenario,Method,Mean comparisons,Mean ms,Mean native auxiliary peak MB,Mean Python peak MB,Reduction %,Agreements,Runs' +
      (experiment
        ? ',Distinct prices,Build ms,First query ms,Index bytes,Min ms,Max ms,100 pointer queries ms,100 indexed queries ms,100 indexed queries incl build estimate ms'
        : '')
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
            r.method !== 'naive' ? (reduction(r.size, r.scenario, r.method) ?? 'NA') : '',
            r.agreements,
            r.runs,
            ...(experiment
              ? [
                  r.distinct,
                  r.buildMs,
                  r.firstMs,
                  r.indexBytes,
                  r.minMs,
                  r.maxMs,
                  r.pointerBatch,
                  r.indexedBatch,
                  r.withBuild,
                ]
              : []),
          ].join(','),
        ),
      ].join('\n'),
      experiment ? 'sheltercart-three-way.csv' : 'sheltercart-means.csv',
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
        copy.setAttribute('viewBox', '0 0 ' + el.getAttribute('width') + ' ' + el.getAttribute('height'))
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
        (experiment
          ? '<text x="310" y="65" fill="#5044ae">Frequency + Two Pointers (prebuilt)</text>'
          : '') +
        body +
        '</svg>',
      'sheltercart-' + (experiment ? 'three-way-' : '') + scenario + '.svg',
      'image/svg+xml',
    )
  }
  return (
    <div className="stack roomy">
      <div className="between">
        <div className="row labTabs" role="group" aria-label="Benchmark study">
          <button aria-pressed={experiment} onClick={() => study(true)}>
            Three-way study
          </button>
          <button aria-pressed={!experiment} onClick={() => study(false)}>
            Original study
          </button>
        </div>
        {rows.length > 0 && (
          <small>{rows.reduce((n, r) => n + r.runs, 0)} timed searches · Five runs per case</small>
        )}
      </div>
      {notice || (
        <>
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
                frequency: get(n, 'frequency')?.[metric],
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
                        {shown.map((m) => (
                          <Line
                            key={m}
                            type="linear"
                            dataKey={m}
                            name={names[m]}
                            stroke={colors[m]}
                            strokeDasharray={m === 'frequency' ? '6 3' : undefined}
                            strokeWidth={3}
                            dot={{ r: 4 }}
                            isAnimationActive={false}
                          />
                        ))}
                      </LineChart>
                    </ResponsiveContainer>
                  )}
                  <small>
                    Products · logarithmic vertical scale{experiment ? ' · Prebuilt index' : ''}
                  </small>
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
            {experiment && indexed && standard && (
              <div className="labStrip stack">
                <h3>Frequency + Two Pointers</h3>
                <div className="indexFacts">
                  <span>
                    Occupied prices<strong>{fmt(indexed.distinct!)}</strong>
                  </span>
                  <span>
                    Fewer comparisons vs two pointers
                    <strong>
                      {(100 * (1 - indexed.meanComparisons / standard.meanComparisons)).toFixed(2)}%
                    </strong>
                  </span>
                  <span>
                    Mean index build<strong>{fmt(indexed.buildMs!)} ms</strong>
                  </span>
                  <span>
                    Retained index<strong>{fmt(indexed.indexBytes!)} B</strong>
                  </span>
                </div>
                <small>
                  Indexed search range {fmt(indexed.minMs!)}–{fmt(indexed.maxMs!)} ms. First query
                  includes building the index. Native peak excludes retained index storage.
                </small>
                <details>
                  <summary>100 queries on unchanged stock</summary>
                  <p>
                    50 hits and 50 misses averaged over five batches. Two pointers took{' '}
                    {fmt(indexed.pointerBatch!)} ms. Indexed searches took {fmt(indexed.indexedBatch!)}{' '}
                    ms, or an estimated {fmt(indexed.withBuild!)} ms with one build.
                  </p>
                </details>
              </div>
            )}
            <small>
              {batch
                ? 'Recorded ' +
                  new Date(batch).toLocaleDateString('en-IN') +
                  (experiment
                    ? ' · Reductions compare search time with brute force. Negative values mean brute force was faster. All methods start from sorted stock.'
                    : ' · Native peak covers the search stack and extra heap, excluding inputs. Python peak includes call overhead in a separate run. Do not add the two. Negative reduction means brute force was faster.')
                : 'Measurements pending. Import the recorded results to populate this view.'}
            </small>
          </section>
        </>
      )}
    </div>
  )
}

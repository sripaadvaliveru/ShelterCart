import { lazy, StrictMode, Suspense, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import mark from '../../design-system/assets/mark.svg'
import { Icon } from './shared'
import type { Query } from './shared'
import { Voucher } from './Voucher'
import { Inventory, Overview, Redemptions } from './Stock'
import './app.css'

const Visualiser = lazy(() => import('./Lab').then((m) => ({ default: m.Visualiser })))
const Benchmarks = lazy(() => import('./Lab').then((m) => ({ default: m.Benchmarks })))
const pages = {
  overview: ['Overview', 'Sponsored relief programme · Two different items per voucher.'],
  voucher: [
    'Voucher Matching',
    'Each sponsored voucher covers exactly two different items. Their prices must add up to the voucher amount.',
  ],
  inventory: ['Inventory', 'Each prepacked kit counts as one of the two items on a voucher.'],
  redemptions: ['Redemptions', 'Review confirmed two-item bundles and print simulated receipts.'],
  visualiser: [
    'Visualiser',
    'See how two pointers find the first pair of distinct items that totals the voucher amount.',
  ],
  benchmarks: [
    'Benchmarks',
    'Compare two methods for finding an exact two-item bundle across five catalogue sizes.',
  ],
}
type Page = keyof typeof pages
function current(): Page {
  const key = location.hash.slice(1).split('/')[0]
  return Object.hasOwn(pages, key) ? (key as Page) : 'voucher'
}
function App() {
  const [page, setPage] = useState(current)
  const [open, toggle] = useState(false)
  const [revision, refresh] = useState(0)
  const [query, setQuery] = useState<Query>({
    emergency: 'Flood',
    categories: [],
    targetAmount: 1500,
    example: true,
  })
  const help = useRef<HTMLDialogElement>(null)
  const menu = useRef<HTMLButtonElement>(null)
  const guide = useRef<HTMLButtonElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const [name, subtitle] = pages[page]
  useEffect(() => {
    const route = () => {
      setPage(current())
      toggle(false)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', route)
    return () => window.removeEventListener('hashchange', route)
  }, [])
  useEffect(() => {
    document.title = name + ' · ShelterCart'
    heading.current?.focus({ preventScroll: true })
  }, [name])
  function links(keys: Page[]) {
    return keys.map((key) => (
      <a
        key={key}
        href={'#' + key}
        aria-current={page === key ? 'page' : undefined}
        onClick={() => toggle(false)}
      >
        <Icon name={pages[key][0]} />
        {pages[key][0]}
      </a>
    ))
  }
  return (
    <>
      <aside
        aria-label="Workspace navigation"
        className="sidebar"
        onKeyDown={(e) => {
          if (open && e.key === 'Escape') {
            toggle(false)
            menu.current?.focus()
          }
        }}
      >
        <div className="brand">
          <img src={mark} width="58" alt="" />
          ShelterCart
        </div>
        <button
          ref={menu}
          aria-expanded={open}
          aria-controls="menu"
          className="menu"
          onClick={() => toggle(!open)}
        >
          <Icon name="Menu" />
          Menu
        </button>
        <nav id="menu" className={open ? 'open' : ''}>
          <small>Workspace</small>
          {links(['overview', 'voucher', 'inventory', 'redemptions'])}
          <small>Algorithm Lab</small>
          {links(['visualiser', 'benchmarks'])}
          <div className="scenery" />
          <button
            ref={guide}
            onClick={() => {
              toggle(false)
              help.current?.showModal()
            }}
          >
            <Icon name="Help" />
            Help &amp; guide
          </button>
        </nav>
      </aside>
      <main>
        <header>
          <h1 ref={heading} tabIndex={-1}>
            {page === 'visualiser' ? 'Algorithm Visualiser' : name}
          </h1>
          <span className="demo">Demo mode</span>
          {subtitle && <p>{subtitle}</p>}
        </header>
        <div hidden={page !== 'voucher'}>
          <Voucher revision={revision} refresh={() => refresh((v) => v + 1)} remember={setQuery} />
        </div>
        <Suspense fallback={<p role="status">Loading…</p>}>
          {page === 'overview' && <Overview />}
          {page === 'inventory' && <Inventory />}
          {page === 'redemptions' && <Redemptions />}
          {page === 'visualiser' && <Visualiser query={query} />}
          {page === 'benchmarks' && <Benchmarks />}
        </Suspense>
      </main>
      <dialog
        ref={help}
        aria-label="Help and guide"
        onClose={() => {
          const trigger = menu.current?.offsetWidth ? menu.current : guide.current
          trigger?.focus()
        }}
      >
        <div className="stack">
          <h2>Help &amp; guide</h2>
          <p>
            <strong>One voucher, two different items.</strong> This simulated sponsorship covers one unit
            of each of two different catalogue products. A sealed kit counts as one item, regardless of
            its contents. Two units of the same product cannot form a pair.
          </p>
          <p>
            Select an emergency and any relevant categories. Leave all categories unchecked to search the
            full available catalogue.
          </p>
          <p>
            Enter whole rupees and choose Find a match. Try Flood with ₹1,500 for a match or ₹1,501 for a
            miss. Switch on Six-item example to replay the original five comparisons.
          </p>
          <p>
            Check that both items suit the household before confirming. The search returns the first
            exact pair by price, without assessing need. Confirmation deducts one unit of each. Cancel
            leaves stock unchanged.
          </p>
          <p>
            Choose View comparisons to replay the search. If the pair is unsuitable, no match exists or
            more supplies are needed, ask a volunteer for separate assistance. A voucher result never
            determines access to aid.
          </p>
          <button className="primary" onClick={() => help.current?.close()}>
            Close guide
          </button>
        </div>
      </dialog>
    </>
  )
}
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

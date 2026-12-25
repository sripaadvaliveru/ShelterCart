import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import mark from '../../design-system/assets/mark.svg'
import './app.css'

type Supply = {
  id: string
  name: string
  category: string
  quantity: number
  price: number
}

function Inventory() {
  const [items, setItems] = useState<Supply[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'failed'>('loading')
  const [attempt, retry] = useState(0)
  const [filters, setFilters] = useState<string[]>([])

  useEffect(() => {
    const controller = new AbortController()
    setStatus('loading')
    fetch('/api/supplies?emergency=Flood', { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw Error('Catalogue unavailable')
        return response.json()
      })
      .then(data => {
        if (controller.signal.aborted) return
        setItems(data)
        setStatus('ready')
      })
      .catch(() => { if (!controller.signal.aborted) setStatus('failed') })
    return () => controller.abort()
  }, [attempt])

  const visible = items.filter(item => !filters.length || filters.includes(item.category))
  const categories = [...new Set(items.map(item => item.category))]
  return <main className="mx-auto max-w-6xl px-5 py-6 grid gap-6">
    <header className="between">
      <div className="brand row text-3xl"><img width="44" src={mark} alt="" />ShelterCart</div>
      <span className="status">Demo mode</span>
    </header>
    <div className="camp"><h1>Inventory</h1></div>
    {status === 'loading' && <p role="status">Loading supplies…</p>}
    {status === 'failed' && <div role="alert" className="row">
      Could not load supplies. Check the API and try again.
      <button onClick={() => retry(attempt + 1)}>Retry</button>
    </div>}
    {status === 'ready' && <>
      <div className="between"><h2>Flood supplies</h2>
        <span role="status">{visible.length} products · {visible.reduce((n,p) => n+p.quantity,0)} units</span>
      </div>
      <div className="row" role="group" aria-label="Categories">
        <button aria-pressed={!filters.length} onClick={() => setFilters([])}>All categories</button>
        {categories.map(c => <button key={c} aria-pressed={filters.includes(c)}
          onClick={() => setFilters(prev => prev.includes(c) ? prev.filter(x => x !== c) : [...prev,c])}>{c}</button>)}
      </div>
      {!visible.length && <p>No supplies available.</p>}
      <div className="catalogue">
        {visible.map(item => <article className="supply" key={item.id}>
          <div className="between"><code>{item.id}</code><small>{item.category}</small></div>
          <span className="art" data-id={item.id} aria-hidden="true" />
          <h3>{item.name}</h3>
          <div className="between"><strong>₹{item.price.toLocaleString('en-IN')}</strong>
            <small>{item.quantity} in stock</small></div>
        </article>)}
      </div>
    </>}
  </main>
}

createRoot(document.getElementById('root')!).render(<StrictMode><Inventory /></StrictMode>)

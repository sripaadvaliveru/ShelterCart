import { useState } from 'react'
import {
  api,
  Cards,
  Categories,
  emergencies,
  Failure,
  Icon,
  Lines,
  money,
  noPair,
  Slip,
  useLoad,
} from './shared'
import type { Match, Product, Query, Receipt } from './shared'

export function Voucher({
  revision,
  refresh,
  remember,
}: {
  revision: number
  refresh: () => void
  remember: (q: Query) => void
}) {
  const [emergency, choose] = useState('Flood')
  const [categories, filter] = useState<string[]>([])
  const [amount, edit] = useState('1500')
  const [match, show] = useState<Match>()
  const [receipt, confirm] = useState<Receipt>()
  const [error, message] = useState('')
  const [invalid, flag] = useState(false)
  const [busy, setBusy] = useState(false)
  const [uncertain, setUncertain] = useState(false)
  const { data = [], notice } = useLoad<Product[]>(
    'supplies?emergency=' + encodeURIComponent(emergency),
    revision,
  )
  const eligible = data.filter((p) => !categories.length || categories.includes(p.category))
  const request = { emergency, categories, targetAmount: Number(amount) }
  const locked = busy || uncertain
  function clear() {
    show(undefined)
    confirm(undefined)
    message('')
    flag(false)
    setUncertain(false)
  }
  async function find() {
    if (locked) return
    clear()
    if (!/^\d+$/.test(amount) || !Number.isSafeInteger(Number(amount)) || Number(amount) <= 0) {
      flag(true)
      message('Enter a positive whole-rupee amount, such as 1500.')
      return
    }
    setBusy(true)
    try {
      show(await api<Match>('match', request))
      remember(request)
    } catch {
      message('Search failed. Check your connection and try Find a match again.')
    } finally {
      setBusy(false)
    }
  }
  async function redeem() {
    if (!match?.matchId || busy) return
    setBusy(true)
    message('')
    try {
      const saved = await api<Receipt>('redeem', { matchId: match.matchId })
      clear()
      confirm(saved)
      refresh()
    } catch (e) {
      if (e instanceof Failure && [409, 404].includes(e.status)) {
        clear()
        refresh()
        message(e.message)
      } else {
        setUncertain(true)
        message(
          'Confirmation could not be verified. Retry this confirmation to retrieve the same receipt.',
        )
      }
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="split workspace">
      <section className="stack catalogueArea">
        <h3>Emergency type</h3>
        <div className="emergencies">
          {emergencies.map((e) => (
            <button
              key={e}
              disabled={locked}
              aria-pressed={emergency === e}
              onClick={() => {
                clear()
                choose(e)
                filter([])
              }}
            >
              <Icon name={e} />
              {e}
            </button>
          ))}
        </div>
        <div className="between sectionHead">
          <h2>Available supplies</h2>
          <Categories
            items={data}
            values={categories}
            disabled={locked}
            onChange={(v) => {
              clear()
              filter(v)
            }}
          />
        </div>
        <div className="products">
          {notice ||
            (!eligible.length ? (
              <p className="status warning">{noPair}</p>
            ) : (
              <Cards items={eligible} selected={match?.products ?? []} />
            ))}
        </div>
      </section>
      <aside className="panel stack ticket">
        {receipt ? (
          <>
            <Slip receipt={receipt} />
            <button
              className="primary"
              onClick={() => {
                clear()
                edit('')
              }}
            >
              New voucher
            </button>
          </>
        ) : (
          <>
            <h2 className="row">
              <Icon name="Voucher Matching" />
              Voucher details
            </h2>
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault()
                void find()
              }}
            >
              <label htmlFor="amount">Voucher amount</label>
              <div className="currency">
                <span>₹</span>
                <input
                  id="amount"
                  inputMode="numeric"
                  value={amount}
                  disabled={locked}
                  aria-invalid={invalid}
                  aria-describedby="feedback"
                  onChange={(e) => {
                    clear()
                    edit(e.target.value)
                  }}
                />
              </div>
              <button className={match?.found ? '' : 'primary'} disabled={locked || !!notice}>
                <Icon name="Search" />
                Find a match
              </button>
            </form>
            <div id="feedback" role="status">
              {busy ? 'Please wait…' : error && <span className="status error">{error}</span>}
            </div>
            <div className="receipt stack" aria-live="polite">
              {!match ? (
                <p className="subtle">
                  Find two supplies that use the full voucher amount. Stock changes only after
                  confirmation.
                </p>
              ) : (
                <>
                  {match.products ? (
                    <>
                      <h3 className="success">✓ Exact match found</h3>
                      <Lines items={match.products} />
                      <strong className="between">
                        Total <span>{money(match.total!)}</span>
                      </strong>
                      <div className="between">
                        Remaining <span>{money(match.remaining!)}</span>
                      </div>
                    </>
                  ) : (
                    <div className="status warning">{noPair}</div>
                  )}
                  <button
                    className="quiet"
                    disabled={locked}
                    onClick={() => {
                      location.hash = 'visualiser'
                    }}
                  >
                    View {match.comparisons} comparison{match.comparisons === 1 ? '' : 's'} →
                  </button>
                </>
              )}
            </div>
            <button className="primary" disabled={!match?.found || busy} onClick={redeem}>
              {uncertain ? 'Retry confirmation' : 'Confirm redemption'}
            </button>
            <button
              className="quiet"
              disabled={locked}
              onClick={() => {
                clear()
                edit('')
              }}
            >
              Cancel
            </button>
          </>
        )}
      </aside>
    </div>
  )
}

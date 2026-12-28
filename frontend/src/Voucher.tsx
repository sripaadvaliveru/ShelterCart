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
  useNarrow,
  usePages,
} from './shared'
import type { Match, Product, Query, Receipt } from './shared'

export function Voucher({
  allowed,
  protectedMode,
  revision,
  refresh,
  remember,
}: {
  allowed: boolean
  protectedMode: boolean
  revision: number
  refresh: () => void
  remember: (q: Query) => void
}) {
  const [emergency, choose] = useState('Flood')
  const [example, setExample] = useState(false)
  const [kitsOnly, setKits] = useState(false)
  const [categories, filter] = useState<string[]>([])
  const [amount, edit] = useState('1500')
  const [match, show] = useState<Match>()
  const [receipt, confirm] = useState<Receipt>()
  const [error, message] = useState('')
  const [invalid, flag] = useState(false)
  const [busy, setBusy] = useState(false)
  const [uncertain, setUncertain] = useState(false)
  const { data = [], notice } = useLoad<Product[]>(
    'supplies?emergency=' +
      encodeURIComponent(emergency) +
      '&example=' +
      example +
      '&kitsOnly=' +
      kitsOnly,
    revision,
  )
  const eligible = data.filter((p) => !categories.length || categories.includes(p.category))
  const request = { emergency, categories, targetAmount: Number(amount), example, kitsOnly }
  const matched = new Set(match?.products?.map((p) => p.id))
  const ordered = match?.products
    ? [...match.products, ...eligible.filter((p) => !matched.has(p.id))]
    : eligible
  const { visible, pager } = usePages(
    ordered,
    JSON.stringify([emergency, example, kitsOnly, categories, match?.matchId]),
    6,
  )
  const locked = busy || uncertain
  const narrow = useNarrow()
  function clear() {
    show(undefined)
    confirm(undefined)
    message('')
    flag(false)
    setUncertain(false)
  }
  function setAmount(value: string) {
    clear()
    edit(value)
  }
  function broaden() {
    clear()
    filter([])
    setKits(false)
    setExample(false)
  }
  const assistance = (
    <div className="assistance stack">
      <strong>{noPair}</strong>
      <p>Stock is unchanged. Check the voucher value and offer separate support for unmet needs.</p>
      {(categories.length > 0 || kitsOnly || example) && (
        <button disabled={locked} onClick={broaden}>
          Show all eligible supplies
        </button>
      )}
    </div>
  )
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
    if (!allowed || !match?.matchId || busy) return
    setBusy(true)
    message('')
    try {
      const saved = await api<Receipt>('redeem', { matchId: match.matchId })
      clear()
      confirm(saved)
      refresh()
    } catch (e) {
      if (e instanceof Failure && e.status === 403) {
        message("Volunteer key expired. Lock the demo and unlock with a valid key.")
      } else if (e instanceof Failure && [409, 404].includes(e.status)) {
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
  const products = (
    <div className="products stack">
      {pager}
      {notice ||
        (!eligible.length ? (
          <p className="subtle">No supplies in this selection.</p>
        ) : (
          <Cards items={visible} selected={match?.products ?? []} />
        ))}
    </div>
  )
  return (
    <div className="split workspace">
      <section className="stack catalogueArea">
        <div className="between">
          <h2 className="sectionTitle">Emergency type</h2>
          <label className="example">
            <input
              type="checkbox"
              checked={example}
              disabled={locked}
              onChange={(e) => {
                clear()
                setKits(false)
                filter([])
                choose('Flood')
                setExample(e.target.checked)
              }}
            />
            Six-item example
          </label>
        </div>
        <div className="emergencies">
          {emergencies.map((e) => (
            <button
              key={e}
              disabled={locked}
              aria-pressed={emergency === e}
              onClick={() => {
                clear()
                setExample(false)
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
          <div className="row">
            <button
              aria-pressed={kitsOnly}
              disabled={locked}
              onClick={() => {
                clear()
                filter([])
                setKits(!kitsOnly)
              }}
            >
              Kits only
            </button>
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
        </div>
        {!narrow && products}
      </section>
      <aside className="panel stack ticket" aria-label="Voucher details">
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
                  onChange={(e) => setAmount(e.target.value)}
                />
              </div>
              <div className="presets" role="group" aria-label="Suggested sponsored amounts">
                {[800, 1000, 1500].map((n) => (
                  <button
                    key={n}
                    type="button"
                    disabled={locked}
                    aria-pressed={Number(amount) === n}
                    onClick={() => setAmount(String(n))}
                  >
                    {money(n)}
                  </button>
                ))}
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
              {!match && !notice && eligible.length < 2 ? (
                assistance
              ) : !match ? (
                <p className="subtle">
                  A kit counts as one item. Choose a suggested amount or enter the value on the voucher.
                  Stock changes only after confirmation.
                </p>
              ) : (
                <>
                  {match.products ? (
                    <>
                      <h3 className="success">✓ Exact match found</h3>
                      <small>
                        Check that both items suit the household. Confirming deducts one unit of each.
                        Each kit counts as one item.
                      </small>
                      <Lines items={match.products} />
                      <strong className="between">
                        Total <span>{money(match.total!)}</span>
                      </strong>
                      <div className="between">
                        Remaining <span>{money(match.remaining!)}</span>
                      </div>
                    </>
                  ) : (
                    assistance
                  )}
                  {eligible.length > 100 ? (
                    <p>
                      {match.comparisons} comparisons. Narrow the categories to 100 or fewer products to
                      view the steps.
                    </p>
                  ) : (
                    <button
                      className="quiet"
                      disabled={locked}
                      onClick={() => {
                        location.hash = 'visualiser'
                      }}
                    >
                      View {match.comparisons} comparison{match.comparisons === 1 ? '' : 's'} →
                    </button>
                  )}
                </>
              )}
            </div>
            {protectedMode && !allowed && <p className="subtle">Public demo. Volunteer access is required to confirm.</p>}
            <button className="primary" disabled={!allowed || !match?.found || busy} onClick={redeem}>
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
      {narrow && products}
    </div>
  )
}

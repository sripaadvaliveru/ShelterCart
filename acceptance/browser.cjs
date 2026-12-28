const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { DatabaseSync } = require('node:sqlite')
const { chromium } = require('playwright-core')
const [, , url, path] = process.argv

async function workflows(p, db) {
  const live = path === 'live'
  p.setDefaultTimeout(live ? 90000 : 10000)
  const client = live ? await require('playwright-core').request.newContext({
    extraHTTPHeaders: { 'X-Demo-Workspace': process.env.DEMO_TEST_KEY },
    timeout: 90000,
  }) : p.request
  function install(spec) {
    require('node:child_process').execFileSync(process.env.PYTHON, [
      '-m', 'acceptance.live', JSON.stringify(spec)
    ])
  }
  if (live) {
    const access = await (await client.get(url + '/api/access')).json()
    assert.equal(access.isolated, true)
    assert.equal(access.canRedeem, true)
    await p.goto(url)
    await p.getByRole('button', { name: 'Find a match' }).click()
    await p.locator('.ticket .success').waitFor()
    assert.equal(await p.getByRole('button', { name: 'Confirm redemption' }).isDisabled(), access.protected)
    assert.equal(await p.getByRole('button', { name: 'Volunteer access' }).count(), Number(access.protected))
    assert.deepEqual(await (await client.get(url + '/api/redemptions')).json(), [])
    await p.route(url + '/api/**', route => route.continue({
      headers: { ...route.request().headers(), 'X-Demo-Workspace': process.env.DEMO_TEST_KEY }
    }))
    await p.reload()
    console.log('Fresh visitor and workspace checks PASS')
  }
  const errors = []
  let searches = 0
  p.on('pageerror', (e) => errors.push(e.message))
  p.on('request', (req) => {
    if (req.url().endsWith('/api/match')) searches++
  })
  const button = (name) => p.getByRole('button', { name, exact: true })
  const click = (name) => button(name).click()
  const amount = p.locator('#amount')
  const confirm = button('Confirm redemption')
  const get = async (route) => (await client.get(url + '/api/' + route)).json()
  const response = (route) => p.waitForResponse((r) => r.url().endsWith('/api/' + route))
  const search = async (value) => {
    await amount.fill(String(value))
    const result = response('match')
    await amount.press('Enter')
    const r = await result
    assert.equal(r.status(), 200)
    const m = await r.json()
    if (live) {
      const replay = await client.post(url + '/api/lab/trace?method=naive', {
        data: r.request().postDataJSON()
      })
      assert.equal(replay.status(), 200)
      const baseline = await replay.json()
      assert.deepEqual(baseline.pairIds, m.pairIds)
      assert.equal(baseline.counts.pointer, m.comparisons)
      if (value === 600) assert.equal(baseline.comparisons, 3)
    }
    await p.locator(m.found ? '.ticket .success' : '.ticket .assistance').waitFor()
    assert.equal(await confirm.isEnabled(), m.found)
    if (m.found)
      assert.deepEqual(
        await p.locator('.ticket .line div > small:first-of-type').allTextContents(),
        m.pairIds,
      )
    else {
      assert.equal(m.matchId, null)
      assert.equal(
        await p.locator('.assistance strong').innerText(),
        'No exact pair available. Please ask a shelter volunteer for assistance.',
      )
    }
    return m
  }
  const open = async () => {
    await p.goto(url + '/#voucher')
    await p.locator('.supply').first().waitFor()
    await p.getByLabel('Six-item example').check()
    await p.getByText('P104', { exact: true }).first().waitFor()
  }
  await p.setViewportSize({ width: 390, height: 844 })
  await p.goto(url + '/#voucher')
  await p.locator('.pager').waitFor()
  await click('Menu')
  await p.keyboard.press('Tab')
  await p.keyboard.press('Escape')
  await p.locator('.menu:focus').waitFor()
  await click('Menu')
  await click('Help & guide')
  await p.keyboard.press('Escape')
  await p.locator('.menu:focus').waitFor()
  await p.locator('.categories summary').press('Tab')
  await p.locator('#amount:focus').waitFor()
  await p.keyboard.press('Shift+Tab')
  await p.locator('.categories summary:focus').waitFor()
  await click('Menu')
  await clickLink('inventory')
  await p.locator('.catalogue .status').first().waitFor()
  await click('Filters & sort')
  await p.getByLabel('Stock availability').selectOption('Low stock')
  await p.locator('.catalogue .warning').first().waitFor()
  await click('Table view')
  await p.locator('tbody').waitFor()
  await click('Menu')
  await clickLink('benchmarks')
  await p.locator('.methodCards').waitFor()
  assert.equal(await p.locator('.methodCards dd').count(), 18)
  assert.match(await p.locator('.methodCards').innerText(), /4,996/)
  await click('Original study')
  await p.locator('.methodCards').waitFor()
  assert.equal(await p.locator('.methodCards dd').count(), 12)
  assert.match(await p.locator('.methodCards').innerText(), /124,999,750,000/)
  console.log('Mobile navigation, inventory and benchmark summaries PASS')
  await p.setViewportSize({ width: 1440, height: 980 })
  async function clickLink(key) {
    await p.locator('nav a[href="#' + key + '"]').click()
  }
  await open()
  const first = await search(1500)
  assert.deepEqual(
    [first.pairIds, first.total, first.remaining, first.comparisons],
    [['P104', 'P105'], 1500, 0, 5],
  )
  console.log('T01 PASS')
  await click('View 5 comparisons →')
  const equation = p.locator('.equation')
  for (const [i, [l, r, sum, reason]] of [
    [1, 6, '1,000', 'Below'],
    [2, 6, '1,200', 'Below'],
    [3, 6, '1,400', 'Below'],
    [4, 6, '1,600', 'Above'],
    [4, 5, '1,500', 'Exact'],
  ].entries()) {
    await p.getByText('Step ' + (i + 1) + ' of 5').waitFor()
    assert.equal(await p.locator('.stepDots .current').innerText(), String(i + 1))
    const text = await equation.innerText()
    for (const part of ['P10' + l, 'P10' + r, '= ₹' + sum, reason]) assert.ok(text.includes(part), text)
    assert.equal(await p.locator('.gone').count(), i)
    if (i < 4) await click('Next ›')
  }
  await click('‹ Previous')
  await p.getByText('Step 4 of 5').waitFor()
  await click('↻ Reset')
  await p.getByText('Step 1 of 5').waitFor()
  await click('▶ Play')
  await p.getByText('Step 2 of 5').waitFor()
  await click('Ⅱ Pause')
  await click('Brute Force')
  await p.getByText('Step 1 of 14').waitFor()
  await click('Frequency + Two Pointers')
  await p.getByText('Step 1 of 5').waitFor()
  await p.getByLabel('Duplicate-price example').check()
  await p.getByText('Step 1 of 3').waitFor()
  assert.equal(await p.locator('.bucket').count(), 3)
  await click('Next ›')
  await click('Next ›')
  await p.locator('.indicator.Both').waitFor()
  assert.equal(await p.locator('.pickLeft').innerText(), 'D')
  assert.equal(await p.locator('.pickRight').innerText(), 'F')
  await p.getByLabel('Duplicate-price example').uncheck()
  await p.getByText('Step 1 of 5').waitFor()
  await p.locator('nav a[href="#benchmarks"]').click()
  await reconcile(p, await get('lab/benchmarks'), click, true)
  for (const label of ['Export CSV', 'Export graphs']) {
    const pending = p.waitForEvent('download')
    await click(label)
    const file = readFileSync(await (await pending).path(), 'utf8')
    if (label === 'Export CSV') {
      assert.equal(file.trim().split(/\r?\n/).length, 31)
      assert.match(file, /,frequency,/)
    } else {
      assert.match(file, /Frequency \+ Two Pointers/)
      assert.equal((file.match(/recharts-line-curve/g) || []).length, 6)
    }
  }
  await click('Original study')
  await reconcile(p, await get('benchmarks'), click)
  console.log('T10 PASS')

  await open()
  const original = await get('inventory')
  await search(1500)
  await click('Cancel')
  assert.deepEqual(await get('inventory'), original)
  assert.deepEqual(await get('redemptions'), [])
  const m = await search(1500)
  const saved = response('redeem')
  await confirm.click()
  const receipt = await (await saved).json()
  await p.locator('.slip:visible').first().waitFor()
  const replay = await client.post(url + '/api/redeem', { data: { matchId: m.matchId } })
  assert.deepEqual(await replay.json(), receipt)
  assert.deepEqual(await get('redemptions'), [receipt])
  for (const item of original) if (m.pairIds.includes(item.id)) item.quantity--
  assert.deepEqual(await get('inventory'), original)
  console.log('T08 PASS')
  await click('New voucher')
  await search(1500)
  if (live) install("sold")
  else db.exec("UPDATE products SET quantity=0 WHERE id='P105'")
  const sold = await get('inventory')
  const conflict = response('redeem')
  await confirm.click()
  assert.equal((await conflict).status(), 409)
  await p.getByText(/Supplies changed/).waitFor()
  assert.ok(await confirm.isDisabled())
  assert.deepEqual(await get('inventory'), sold)
  assert.deepEqual(await get('redemptions'), [receipt])
  console.log('T09 PASS')

  // Add five receipts in this disposable database to exercise the second page.
  for (let i = 0; i < 5; i++) {
    const match = await client.post(url + '/api/match', {
      data: { example: true, emergency: 'Flood', targetAmount: 600 },
    })
    const saved = await client.post(url + '/api/redeem', {
      data: { matchId: (await match.json()).matchId },
    })
    assert.equal(saved.status(), 200)
  }
  await clickLink('redemptions')
  await p.setViewportSize({ width: 390, height: 844 })
  await click('Next ›')
  await p.locator('.receiptButton').click()
  await p.locator('.ticket:focus').waitFor()
  assert.ok(
    (await p.locator('.slip:visible').innerText()).includes(receipt.matchId.slice(0, 8).toUpperCase()),
  )
  await click('↑ Back to receipts')
  await p.locator('h2:focus').waitFor()
  await p.setViewportSize({ width: 1440, height: 980 })
  await clickLink('voucher')
  console.log('Receipt paging and mobile detail focus PASS')

  // Disposable catalogue for the SRS letter-ID fixtures.
  const fixture = async (prices, qty = [], excluded = []) => {
    if (live) {
      install([prices, qty, excluded])
      await p.reload({ waitUntil: "networkidle" })
      await p.locator(".supply, .ticket .assistance").first().waitFor()
      return
    }
    db.exec("DELETE FROM eligibility WHERE emergency='Flood'")
    prices.forEach((price, i) => {
      const id = String.fromCharCode(65 + i)
      db.prepare("INSERT OR REPLACE INTO products VALUES (?,?,'Food',?,?)").run(
        id,
        'Fixture ' + id,
        price,
        qty[i] ?? 2,
      )
      if (!excluded.includes(id)) db.prepare("INSERT INTO eligibility VALUES ('Flood',?)").run(id)
    })
    await p.reload({ waitUntil: 'networkidle' })
  }
  await fixture([400, 200, 300, 100])
  assert.deepEqual((await search(500)).pairIds, ['D', 'A'])
  console.log('T02 PASS')
  await fixture([500, 500, 500])
  assert.deepEqual((await search(1000)).pairIds, ['A', 'C'])
  console.log('T03 PASS')
  for (const prices of [[], [500]]) {
    await fixture(prices)
    await p.locator('.ticket .assistance').waitFor()
    assert.ok(await confirm.isDisabled())
    assert.equal((await search(1000)).comparisons, 0)
  }
  console.log('T04 PASS')
  await fixture([500, 500, 500], [2, 0, 2], ['C'])
  assert.deepEqual(
    (await get('supplies?emergency=Flood')).map((x) => x.id),
    ['A'],
  )
  assert.equal((await search(1000)).comparisons, 0)
  console.log('T05 PASS')
  await fixture([100, 200, 300])
  const before = searches
  for (const value of ['', '-1', '0', '2.5', 'text']) {
    await amount.fill(value)
    await amount.press('Enter')
    await p.locator('#amount[aria-invalid=true]').waitFor()
    assert.match(await p.locator('#feedback').innerText(), /positive whole-rupee/)
    assert.ok(await confirm.isDisabled())
  }
  assert.equal(searches, before)
  console.log('T06 PASS')
  assert.equal((await search(600)).comparisons, 2)
  console.log('T07 PASS')
  const menu = p.locator('.categories summary')
  await menu.press('Enter')
  await p.keyboard.press('Tab')
  await p.keyboard.press('Space')
  assert.ok(await p.getByLabel('Food', { exact: true }).isChecked())
  await p.keyboard.press('Escape')
  assert.ok(await menu.evaluate((el) => el === document.activeElement && !el.parentElement.open))
  await amount.fill('400')
  await p.route('**/api/match', (route) => route.abort(), { times: 1 })
  await amount.press('Enter')
  await p.getByText(/Search failed/).waitFor()
  assert.equal(await amount.inputValue(), '400')
  assert.ok(await confirm.isDisabled())
  const retry = response('match')
  await amount.press('Enter')
  const result = await retry
  assert.deepEqual(result.request().postDataJSON(), {
    targetAmount: 400,
    emergency: 'Flood',
    categories: ['Food'],
    example: false,
    kitsOnly: false,
  })
  assert.deepEqual((await result.json()).pairIds, ['A', 'C'])
  await p.locator('.ticket .success').waitFor()
  assert.deepEqual(errors, [])
  console.log('T11 browser PASS')
}

async function reconcile(p, groups, click, experiment = false) {
  const labels = [
    ['pointer', 'Two-Pointer'],
    ['naive', 'Brute Force'],
  ]
  if (experiment) labels.push(['frequency', 'Frequency + Two Pointers'])
  const raw = readFileSync(
    experiment ? 'benchmarks/three_way_results/timings.csv' : 'benchmarks/results/timings.csv',
    'utf8',
  )
    .trim()
    .split(/\r?\n/)
    .slice(1)
    .map((line) => line.split(','))
  assert.equal(raw.length, labels.length * 50)
  assert.equal(groups.length, labels.length * 10)
  for (const scenario of ['miss', 'match']) {
    await click(scenario === 'miss' ? 'No pair' : 'Valid pair')
    await p
      .locator('.recharts-line-dot')
      .nth(labels.length * 10 - 1)
      .waitFor()
    for (const [i, size] of [1000, 10000, 50000, 100000, 500000].entries()) {
      await p.getByLabel('Dataset size').selectOption(String(size))
      for (const [chartIndex, key] of ['meanComparisons', 'meanTimeMs'].entries()) {
        const chart = p.locator('.chart').nth(chartIndex)
        await chart.locator('.recharts-line-dot').nth(i).hover({ force: true })
        const tip = chart.locator('.recharts-default-tooltip')
        await tip.getByText(size.toLocaleString('en-US') + ' products', { exact: true }).waitFor()
        for (const [method, label] of labels) {
          const point = groups.find(
            (g) => g.scenario === scenario && g.size === size && g.method === method,
          )
          const value = await tip
            .locator('li')
            .filter({ hasText: label })
            .locator('.recharts-tooltip-item-value')
            .innerText()
          assert.ok(Math.abs(Number(value.replaceAll(',', '')) - point[key]) < 1e-6)
        }
      }
      for (const [method] of labels) {
        const rows = raw.filter((r) => +r[0] === size && r[2] === scenario && r[6] === method)
        assert.equal(rows.length, 5)
        const group = groups.find(
          (g) => g.scenario === scenario && g.size === size && g.method === method,
        )
        const cells = await p.locator('tr:has(th.' + method + ') td').allTextContents()
        for (const [index, key, column] of [
          [7, 'meanTimeMs', 1],
          [8, 'meanComparisons', 0],
        ]) {
          const mean = rows.reduce((s, r) => s + Number(r[index]), 0) / 5
          assert.ok(Math.abs(mean - group[key]) < 1e-6)
          assert.ok(Math.abs(mean - Number(cells[column].replaceAll(',', ''))) < 1e-6)
        }
        assert.equal(cells.at(-1), '5/5')
      }
    }
  }
}

async function main() {
  if (path === 'live') assert.equal(url, 'https://sheltercart.onrender.com')
  else assert.equal(require('node:path').basename(path), 'acceptance.sqlite3')
  const db = path === 'live' ? null : new DatabaseSync(path)
  const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge' })
  try {
    await workflows(await browser.newPage({ viewport: { width: 1440, height: 980 } }), db)
  } finally {
    db?.close()
    await browser.close()
  }
}
main().catch((e) => {
  console.error(e)
  process.exitCode = 1
})

# ShelterCart pre-deployment UI/UX audit

## Follow-up verification

All three priority issues were resolved in the local build. At 390 px, closing
Menu or Help returns focus to Menu. Tab moves from categories to amount,
and Shift+Tab reverses the path. Selecting only Hygiene in the six-item
example shows assistance immediately and keeps confirmation disabled.

| Screen | Verified change |
|---|---|
| Overview | Shorter hero and more compact panels. The 1366×768 sample dropped from 973 to 769 px in document height. |
| Voucher Matching | Logical focus order, immediate assistance, distinct landmarks and corrected heading levels. |
| Inventory | Small screens default to cards with quantity and availability. Filters collapse on phones and users can still choose a table. |
| Redemptions | Five receipts per page. A six-receipt test verified second-page selection and mobile focus in both directions. |
| Visualiser | Short traces show step markers and long ones use a progress bar. Both pointer IDs and prices remain together below the scrolling rail. History wraps on phones. |
| Benchmarks | Compact method cards display all six metrics per method without horizontal scrolling. Desktop retains the table. |

The repeated 36-layout check found no page-level horizontal overflow.
Default Inventory and Benchmarks layouts no longer require sideways scrolling.
All six pages recovered after a simulated failed data request. The 12 axe-core
scans at 390 and 1536 px reported no violations under the selected rules.
These browser checks do not cover physical devices or screen-reader usage.
See the [acceptance report](../acceptance/README.md) for regression coverage.

## Original observations before refinements

The six screens retain the approved forest green palette,
serif titles, illustrated stock and distinct volunteer and algorithm navigation.
The recorded benchmark values and expanded catalogue improve the usefulness
of the original mockups.

### Priority fixes

| Source | Reproduction and impact | Acceptance check |
|---|---|---|
| `frontend/src/main.tsx:75–99` | At 390 px, open Menu, Tab to a link and press Escape. Repeat with Help & guide and dismiss the dialog. Both paths leave focus on BODY. | Restore focus to the visible Menu button when closing either surface on mobile. On desktop return to the Help trigger. Keep heading focus after an actual route change. |
| `frontend/src/app.css:629–645`, `frontend/src/Voucher.tsx:193–203` | At 390 px, Tab from All categories on the full Flood catalogue. Focus jumps down to Next at document y≈1057, then back to the amount at y≈631. CSS reorders the form visually while keyboard order follows the DOM. | Put the form between filters and products in logical order on narrow screens. Tab and Shift+Tab should follow the visible order without positive tabindex. Recheck desktop layout. |
| `frontend/src/Voucher.tsx:265` | Enable Six-item example, choose only Hygiene. With one ID left, confirmation stays disabled but the generic amount hint remains until a search. FR-05 assistance appears after submission. | Once inventory finishes loading, show the existing assistance immediately for fewer than two IDs. Keep the broader-search action and allow recovery when filters change. Do not show a miss while loading. |

## Screen-by-screen comparison

| Screen | Match with approved design | Recommended polish |
|---|---|---|
| Overview | Hero illustration, matching shortcut, three totals, recent receipts and stock panel retained. Six lowest-stock products replace the original six-item summary. | Keep the more useful ranking. At 1366×768 the page is 973 px tall. Reduce hero and panel spacing for short displays so more stock rows fit. `Stock.tsx:247` |
| Voucher Matching | Selected cards move to the front. The ticket adds presets, kit contents and review guidance. On phones the form appears above the cards. | Apply the filter and tab fixes above. Change Emergency type from h3 to h2 and distinguish the two aside landmarks with accessible names. `Voucher.tsx:133,203`, `main.tsx:75` |
| Inventory | Artwork, table/grid toggle and availability labels retained. Extra filters and 12-row pages add height. | At 390 px, 356 px of an 804 px table are visible. Default to the existing grid on small screens while preserving user choice. Keep stock quantity and status visible together. `Stock.tsx:114` |
| Redemptions | Confirmed detail, prices, date, balance and print action retained. Mobile stacks list and receipt. | With one receipt the detail is easy to reach. For a long list, test a jump-to-receipt action or pagination so the selected detail is discoverable. This is a follow-up risk, not a reproduced failure. `Stock.tsx:221–235` |
| Visualiser | Target, text step count, marked pointers, equation, playback and history retained. The mockup's dot tracker is omitted. | At 390 px the rail shows 324 of 750 px. The right card starts offscreen, though both IDs are shown below. Keep both pointer IDs and prices visible together or add an explicit scroll cue. `Lab.tsx:75,148` |
| Benchmarks | Two charts and scenario controls retained. Recorded values replace mockup placeholders. | At 390 px the results table shows 324 of 956 px. Use stacked method summaries or freeze the method column and indicate scrolling. Change chart headings from h3 to h2. `Lab.tsx:306,363` |

## Verification scope

- Local production build, isolated SQLite and FastAPI, headless desktop Edge with resized viewports. Compared each screen to its 1536×1024 reference. Sampled 1536×1024, 1366×768, 1024×768, 768×1024, 390×844 and 320×640. No page-level horizontal overflow in 36 layouts. Internal tables and the product rail can scroll.
- Forced a delayed failure on a data request for each screen. All six showed loading, offered Retry and cleared the error on retry. Checked empty redemption history and a populated receipt. No changes to live stock.
- Automated axe-core scans at 1536 and 390 px found heading-order issues on Voucher Matching and Benchmarks and duplicate landmark names on Voucher Matching. These are best-practice findings. The scans do not establish accessibility compliance.
- SRS FR-01–08 and NFR-03 informed the review. The [T01–T11 report](../acceptance/README.md) covers the functional workflow. The additional one-item issue concerns feedback before submitting. Retest the priority fixes with keyboard and touch, including an actual phone and screen reader before final sign-off.
- References include the six local high-fidelity mockups, SRS v1.0 pages 2, 4 and 6, and [Web Interface Guidelines](https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/command.md).

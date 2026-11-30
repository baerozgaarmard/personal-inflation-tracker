import { useCallback, useEffect, useState } from "react"
import { motion } from "motion/react"
import SplitText from "./components/SplitText"
import { ChartTooltip } from "./components/charts/tooltip/chart-tooltip"
import { Grid } from "./components/charts/grid"
import { Line, LineChart } from "./components/charts/line-chart"
import { XAxis } from "./components/charts/x-axis"

const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000"

type ReceiptItem = {
  name: string
  normalized_name?: string
  qty: number
  unit_price: number
  total_price: number
  confidence: string
}

type Receipt = {
  id: number
  store: string
  receipt_date: string
  source: string
  total: number
  item_count: number
  items?: ReceiptItem[]
}

type ComparePoint = { month: string; index: number | null; coverage: number; rate_pct: number | null }
type CompareData = {
  personal: ComparePoint[]
  cpi: { month: string; index: number }[]
  cpi_source: string | null
  cpi_fetched_at: string | null
  base_month: string | null
  note: string
}

type ParsedItem = { name: string; qty: number; unit_price: number; total_price: number }

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, init)
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(typeof body.detail === "string" ? body.detail : `request failed: ${res.status}`)
  }
  return res.json() as Promise<T>
}

function input(cls = "") {
  return `rounded-md border border-input bg-background px-3 py-2 text-sm ${cls}`
}

export default function App() {
  const [health, setHealth] = useState<{ ocr_available: boolean } | null>(null)
  const [receipts, setReceipts] = useState<Receipt[]>([])
  const [compare, setCompare] = useState<CompareData | null>(null)
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  // upload + correct flow
  const [file, setFile] = useState<File | null>(null)
  const [upDate, setUpDate] = useState(new Date().toISOString().slice(0, 10))
  const [upStore, setUpStore] = useState("")
  const [parsed, setParsed] = useState<{ items: ParsedItem[]; unparsed: string[]; skipped: number } | null>(null)

  // manual entry
  const [manual, setManual] = useState<ParsedItem[]>([{ name: "", qty: 1, unit_price: 0, total_price: 0 }])
  const [manDate, setManDate] = useState(new Date().toISOString().slice(0, 10))
  const [manStore, setManStore] = useState("")

  // period comparison
  const [baseMonth, setBaseMonth] = useState("")
  const [cmpMonth, setCmpMonth] = useState("")
  const [period, setPeriod] = useState<{
    base: string; compare: string; index: number | null; rate_pct: number | null
    basket_size: number; matched: number; coverage: number
    items: { name: string; base_price: number; compare_price: number; change_pct: number }[]
  } | null>(null)

  const refresh = useCallback(async () => {
    const [r, c] = await Promise.all([
      api<Receipt[]>("/api/receipts"),
      api<CompareData>("/api/inflation/compare"),
    ])
    setReceipts(r)
    setCompare(c)
    const months = [...new Set(r.map((x) => x.receipt_date.slice(0, 7)))].sort()
    if (months.length >= 2) {
      setBaseMonth((b) => b || months[0])
      setCmpMonth((c2) => c2 || months[months.length - 1])
    }
  }, [])

  useEffect(() => {
    api<{ ocr_available: boolean }>("/api/health").then(setHealth).catch(() => setHealth({ ocr_available: false }))
    refresh().catch((e: Error) => setError(e.message))
  }, [refresh])

  async function runParse() {
    if (!file) return
    setBusy(true); setError("")
    try {
      const fd = new FormData()
      fd.append("file", file)
      const out = await api<{ items: ParsedItem[]; unparsed: string[]; skipped: number }>("/api/receipts/parse", { method: "POST", body: fd })
      setParsed(out)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally { setBusy(false) }
  }

  async function saveParsed() {
    if (!parsed) return
    setBusy(true); setError("")
    try {
      await api("/api/receipts/manual", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          store: upStore, receipt_date: upDate,
          items: parsed.items.map((i) => ({ name: i.name, qty: i.qty, unit_price: i.unit_price })),
        }),
      })
      setParsed(null); setFile(null)
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally { setBusy(false) }
  }

  async function saveManual() {
    const items = manual.filter((i) => i.name.trim() && i.unit_price > 0)
    if (!items.length) { setError("add at least one item with a price"); return }
    setBusy(true); setError("")
    try {
      await api("/api/receipts/manual", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ store: manStore, receipt_date: manDate, items }),
      })
      setManual([{ name: "", qty: 1, unit_price: 0, total_price: 0 }])
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally { setBusy(false) }
  }

  async function loadSamples() {
    setBusy(true); setError("")
    try {
      for (const f of ["sample-receipt-2026-01.expected.json", "sample-receipt-2026-10.expected.json"]) {
        const s = await fetch(`/samples/${f}`).then((r) => r.json())
        await api("/api/receipts/manual", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ store: s.store, receipt_date: s.receipt_date, items: s.items }),
        })
      }
      await refresh()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally { setBusy(false) }
  }

  async function runPeriodCompare() {
    if (!baseMonth || !cmpMonth) return
    setError("")
    try {
      const out = await api<typeof period>("/api/inflation/personal?base=" + baseMonth + "&compare=" + cmpMonth)
      setPeriod(out)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  async function removeReceipt(id: number) {
    await api(`/api/receipts/${id}`, { method: "DELETE" })
    await refresh()
  }

  const months = [...new Set(receipts.map((r) => r.receipt_date.slice(0, 7)))].sort()
  const chartRows = (compare?.personal ?? [])
    .filter((p) => p.index !== null)
    .map((p) => {
      const c = compare?.cpi.find((x) => x.month === p.month)
      return { month: p.month, personal: p.index, cpi: c?.index ?? null }
    })
  const latest = [...(compare?.personal ?? [])].reverse().find((p) => p.index !== null)
  const latestCpi = [...(compare?.cpi ?? [])].reverse()[0]

  return (
    <div className="mx-auto max-w-5xl px-4 py-10">
      <SplitText
        text="Your real inflation rate."
        tag="h1"
        className="text-4xl font-bold tracking-tight sm:text-5xl"
        delay={60}
        duration={0.6}
      />
      <p className="mt-3 text-muted-foreground">
        Upload grocery receipts. We OCR the items, rebuild your own basket, and compare
        your personal inflation against the official US CPI (BLS, series CUUR0000SA0).
        No prices are invented — every number comes from a receipt you uploaded or a live BLS fetch.
      </p>

      {error && <div className="mt-4 rounded-md border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>}

      <div className="mt-8 grid gap-4 sm:grid-cols-3">
        {[
          { label: "Your basket vs base month", value: latest ? `${latest.rate_pct?.toFixed(2)}%` : "—", sub: latest ? `index ${latest.index} · ${latest.month}` : "upload receipts to start" },
          { label: "Official CPI vs base month", value: latestCpi && compare?.base_month ? `${(latestCpi.index - 100).toFixed(2)}%` : "—", sub: latestCpi ? `index ${latestCpi.index} · ${latestCpi.month}` : "—" },
          { label: "CPI data source", value: compare?.cpi_source === "live" ? "BLS live" : compare?.cpi_source === "cache" ? "BLS cached" : "—", sub: compare?.cpi_fetched_at ? `fetched ${compare.cpi_fetched_at}` : "no CPI yet" },
        ].map((s, i) => (
          <motion.div key={s.label} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.08 }}
            className="rounded-xl border bg-card p-5">
            <div className="text-sm text-muted-foreground">{s.label}</div>
            <div className="mt-1 text-3xl font-bold">{s.value}</div>
            <div className="mt-1 text-xs text-muted-foreground">{s.sub}</div>
          </motion.div>
        ))}
      </div>

      <section className="mt-8 rounded-xl border bg-card p-5">
        <h2 className="text-lg font-semibold">Personal index vs CPI (base month = 100)</h2>
        {chartRows.length >= 2 ? (
          <LineChart data={chartRows} xDataKey="month" className="mt-4 h-72">
            <Grid />
            <XAxis />
            <ChartTooltip />
            <Line dataKey="personal" stroke="#2563eb" strokeWidth={2} />
            <Line dataKey="cpi" stroke="#dc2626" strokeWidth={2} />
          </LineChart>
        ) : (
          <p className="mt-3 text-sm text-muted-foreground">
            Need receipts in at least two different months to draw the comparison. Try the sample receipts below.
          </p>
        )}
        <p className="mt-2 text-xs text-muted-foreground">Blue = your basket · Red = official CPI · {compare?.note}</p>
      </section>

      <section className="mt-8 rounded-xl border bg-card p-5">
        <h2 className="text-lg font-semibold">Upload a receipt</h2>
        {!health?.ocr_available && (
          <p className="mt-2 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">
            OCR (Tesseract) is not installed on this server, so image upload is unavailable — use manual entry below.
          </p>
        )}
        <div className="mt-3 flex flex-wrap gap-3">
          <input type="file" accept="image/*" disabled={!health?.ocr_available}
            onChange={(e) => setFile(e.target.files?.[0] ?? null)} className={input()} />
          <input type="date" value={upDate} onChange={(e) => setUpDate(e.target.value)} className={input()} />
          <input placeholder="Store (optional)" value={upStore} onChange={(e) => setUpStore(e.target.value)} className={input()} />
          <button onClick={runParse} disabled={!file || busy || !health?.ocr_available}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50">
            {busy ? "Reading…" : "Read receipt"}
          </button>
          <button onClick={loadSamples} disabled={busy}
            className="rounded-md border px-4 py-2 text-sm font-medium disabled:opacity-50">
            Load 2 SAMPLE receipts
          </button>
        </div>
        {parsed && (
          <div className="mt-4">
            <p className="text-sm text-muted-foreground">
              Parsed {parsed.items.length} items · {parsed.unparsed.length} unparsed lines · {parsed.skipped} skipped.
              Correct anything wrong, then save.
            </p>
            <table className="mt-3 w-full text-sm">
              <thead><tr className="text-left text-muted-foreground">
                <th className="py-1">Item</th><th>Qty</th><th>Unit price</th><th>Total</th><th></th>
              </tr></thead>
              <tbody>
                {parsed.items.map((it, i) => (
                  <tr key={i} className="border-t">
                    <td className="py-1 pr-2"><input value={it.name} className={input("w-full")}
                      onChange={(e) => setParsed({ ...parsed, items: parsed.items.map((x, j) => j === i ? { ...x, name: e.target.value } : x) })} /></td>
                    <td><input type="number" min={0.01} step={0.01} value={it.qty} className={input("w-20")}
                      onChange={(e) => setParsed({ ...parsed, items: parsed.items.map((x, j) => j === i ? { ...x, qty: Number(e.target.value) || 0, total_price: Number(e.target.value) * x.unit_price } : x) })} /></td>
                    <td><input type="number" min={0.01} step={0.01} value={it.unit_price} className={input("w-24")}
                      onChange={(e) => setParsed({ ...parsed, items: parsed.items.map((x, j) => j === i ? { ...x, unit_price: Number(e.target.value) || 0, total_price: x.qty * Number(e.target.value) } : x) })} /></td>
                    <td className="px-2">{it.total_price.toFixed(2)}</td>
                    <td><button className="text-red-600" onClick={() => setParsed({ ...parsed, items: parsed.items.filter((_, j) => j !== i) })}>✕</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {parsed.unparsed.length > 0 && (
              <p className="mt-2 text-xs text-amber-700">Unparsed lines (not added): {parsed.unparsed.join(" · ")}</p>
            )}
            <button onClick={saveParsed} disabled={busy}
              className="mt-3 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50">
              Save corrected receipt
            </button>
          </div>
        )}
      </section>

      <section className="mt-8 rounded-xl border bg-card p-5">
        <h2 className="text-lg font-semibold">Manual entry</h2>
        <div className="mt-3 flex flex-wrap gap-3">
          <input type="date" value={manDate} onChange={(e) => setManDate(e.target.value)} className={input()} />
          <input placeholder="Store (optional)" value={manStore} onChange={(e) => setManStore(e.target.value)} className={input()} />
        </div>
        <table className="mt-3 w-full text-sm">
          <thead><tr className="text-left text-muted-foreground"><th className="py-1">Item</th><th>Qty</th><th>Unit price</th><th></th></tr></thead>
          <tbody>
            {manual.map((it, i) => (
              <tr key={i} className="border-t">
                <td className="py-1 pr-2"><input placeholder="e.g. MILK 1L" value={it.name} className={input("w-full")}
                  onChange={(e) => setManual(manual.map((x, j) => j === i ? { ...x, name: e.target.value } : x))} /></td>
                <td><input type="number" min={0.01} step={0.01} value={it.qty} className={input("w-20")}
                  onChange={(e) => setManual(manual.map((x, j) => j === i ? { ...x, qty: Number(e.target.value) || 0 } : x))} /></td>
                <td><input type="number" min={0.01} step={0.01} value={it.unit_price || ""} className={input("w-24")}
                  onChange={(e) => setManual(manual.map((x, j) => j === i ? { ...x, unit_price: Number(e.target.value) || 0 } : x))} /></td>
                <td><button className="text-red-600" onClick={() => setManual(manual.filter((_, j) => j !== i))}>✕</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="mt-3 flex gap-3">
          <button onClick={() => setManual([...manual, { name: "", qty: 1, unit_price: 0, total_price: 0 }])}
            className="rounded-md border px-3 py-2 text-sm">+ Add item</button>
          <button onClick={saveManual} disabled={busy}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50">Save receipt</button>
        </div>
      </section>

      <section className="mt-8 rounded-xl border bg-card p-5">
        <h2 className="text-lg font-semibold">Same-basket comparison</h2>
        <div className="mt-3 flex flex-wrap items-end gap-3">
          <label className="text-sm">Base month
            <select value={baseMonth} onChange={(e) => setBaseMonth(e.target.value)} className={`${input()} ml-2`}>
              {months.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </label>
          <label className="text-sm">Compare month
            <select value={cmpMonth} onChange={(e) => setCmpMonth(e.target.value)} className={`${input()} ml-2`}>
              {months.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </label>
          <button onClick={runPeriodCompare} disabled={!baseMonth || !cmpMonth}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50">Compare</button>
        </div>
        {period && (
          <div className="mt-4 text-sm">
            {period.index === null ? (
              <p>No overlapping items between {period.base} and {period.compare} — nothing to compare.</p>
            ) : (
              <>
                <p>Your basket: <b>{period.rate_pct?.toFixed(2)}%</b> from {period.base} to {period.compare}
                  (index {period.index}, {period.matched}/{period.basket_size} items matched, coverage {(period.coverage * 100).toFixed(0)}%).</p>
                <table className="mt-3 w-full">
                  <thead><tr className="text-left text-muted-foreground"><th>Item</th><th>Base</th><th>Now</th><th>Change</th></tr></thead>
                  <tbody>
                    {period.items.map((it) => (
                      <tr key={it.name} className="border-t">
                        <td className="py-1">{it.name}</td><td>{it.base_price.toFixed(2)}</td>
                        <td>{it.compare_price.toFixed(2)}</td>
                        <td className={it.change_pct >= 0 ? "text-red-600" : "text-green-600"}>{it.change_pct >= 0 ? "+" : ""}{it.change_pct.toFixed(2)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
          </div>
        )}
      </section>

      <section className="mt-8 rounded-xl border bg-card p-5">
        <h2 className="text-lg font-semibold">Receipts ({receipts.length})</h2>
        {receipts.length === 0 ? (
          <p className="mt-2 text-sm text-muted-foreground">No receipts yet. Upload one, enter items manually, or load the samples.</p>
        ) : (
          <table className="mt-3 w-full text-sm">
            <thead><tr className="text-left text-muted-foreground"><th>Date</th><th>Store</th><th>Items</th><th>Total</th><th>Source</th><th></th></tr></thead>
            <tbody>
              {receipts.map((r) => (
                <tr key={r.id} className="border-t">
                  <td className="py-2">{r.receipt_date}</td>
                  <td>{r.store || "—"}{r.store.includes("SAMPLE") ? " (sample)" : ""}</td>
                  <td>{r.item_count}</td><td>{r.total.toFixed(2)}</td><td>{r.source}</td>
                  <td><button className="text-red-600" onClick={() => removeReceipt(r.id)}>Delete</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <p className="mt-8 text-center text-xs text-muted-foreground">
        Personal index is a Laspeyres same-basket index from your own receipts. CPI is US CPI-U (BLS series CUUR0000SA0),
        fetched live from api.bls.gov with no key; if the fetch fails, the last cached series is shown and labelled cached.
      </p>
    </div>
  )
}

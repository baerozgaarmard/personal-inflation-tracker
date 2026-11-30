<div align="center">

<!-- Header -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:3d0000,100:e5383b&height=210&section=header&text=Personal%20Inflation%20Tracker&fontColor=ffffff&fontSize=38&fontAlignY=35&desc=Your%20Basket%20vs%20Official%20CPI&descAlignY=57&animation=fadeIn" width="100%" alt="Personal Inflation Tracker" />

<a href="https://git.io/typing-svg">
  <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=600&size=20&pause=1000&color=E5383B&center=true&vCenter=true&width=680&lines=Scan+your+grocery+receipts;Rebuild+your+own+basket;Your+inflation+vs+official+US+CPI;Laspeyres+index+%E2%80%94+nothing+imputed%2C+ever" alt="Typing SVG" />
</a>

<br />

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React" />
  <img src="https://img.shields.io/badge/Tests-13%2F13_passing-22c55e?style=for-the-badge" alt="Tests 13/13 passing" />
  <img src="https://img.shields.io/badge/BLS_CPI-Live%2C_no_key-e5383b?style=for-the-badge" alt="BLS CPI live, no key" />
  <img src="https://img.shields.io/badge/License-MIT-1f2937?style=for-the-badge" alt="License MIT" />
</p>

<h5><i>⚡️ Fast prototypes, production-grade craft, zero boilerplate. The best code is the code that ships. ⚡️</i></h5>

</div>

### 🚀 Live demo

**[personal-inflation-tracker-frontend.vercel.app](https://personal-inflation-tracker-frontend.vercel.app)** — the UI, hosted on Vercel. Receipt OCR and the CPI comparison run in the FastAPI backend, so the hosted UI loads but needs the backend running locally — clone the repo and follow **Run it** below. Want the whole app live, not just the UI? The backend is a plain FastAPI app — deploy it as a web service on Railway or Render with the same commands in **Run it** (Vercel's serverless functions can't run it).

### 📸 Screenshots

![Home — your real inflation rate](docs/screenshots/home.png)

![Personal index vs CPI, Jan→Oct 2026 — your basket +9.28% vs official CPI +3.77%](docs/screenshots/compare.png)

---

### 👋 About

```console
$ whoami
personal inflation tracker · fastapi + react · dehradun, in

$ focus --current
receipt ocr · same-basket index · live bls cpi

$ cat /etc/motd
your basket, your prices — the official number is just a comparison.
```

Scan grocery receipts, rebuild your own basket, and compare **your** inflation
rate against the official US CPI. No prices are invented: every number comes
from a receipt you upload (OCR or manual entry) or a live BLS fetch.
Anything demo is labelled **SAMPLE**.

---

### ⚡ What is real

- **Receipt OCR** — Tesseract if installed, otherwise RapidOCR (ONNX,
  pip-installed). The parser reports a per-line result: parsed items with a
  confidence flag, unparsed lines, skipped lines. It never invents an item.
- **Personal inflation** — Laspeyres same-basket index: your base month's
  basket repriced at the comparison month's prices. Items missing in either
  month are excluded and the coverage is shown, never imputed.
- **Official CPI** — BLS public API v1, series `CUUR0000SA0` (CPI-U, all
  items, not seasonally adjusted). Works **without a key** (verified live
  2026-11-30: Oct 2026 = 337.511). Optional `BLS_API_KEY` env raises the
  query limits. If the live fetch fails, the last cached series is used and
  labelled `cache` with its fetch date; if there is no cache, the endpoint
  returns 503 and says so.
- **Frontend** — React + Vite + Tailwind. Charts are real **Bklit UI**
  `LineChart` components (installed from the bklit.com shadcn registry);
  the headline uses real **React Bits** `SplitText` (reactbits.dev registry);
  card entrances use **Motion** (`motion` package). No Streamlit, no
  AI-generated substitute components.

---

### 📊 Verified end-to-end (2026-11-30)

The two bundled SAMPLE receipts share one 6-item basket (Jan 2026 vs Oct 2026)
and give a hand-checkable answer:

- Jan basket cost 20.68, Oct basket cost 22.60
- Personal index **109.28**, personal rate **+9.28%**
- Official CPI over the same months: index **103.77**, rate **+3.77%**

---

### 🛠 Tech Stack

<div align="center">
  <img src="https://skillicons.dev/icons?i=python,fastapi,react,ts,vite,tailwind,sqlite&perline=9" alt="Tech Stack" />
</div>

---

### ▶ Run

Backend (port 8000 by default):

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

The frontend talks to `VITE_API_URL` (default `http://localhost:8000`).
To point it at a backend on another port: `VITE_API_URL=http://127.0.0.1:8010 npm run dev`.

---

### 🧪 Try it without a real receipt

Click **Load 2 SAMPLE receipts** in the UI, or POST the JSON files in
`samples/` to `/api/receipts/manual`. `samples/make_samples.py` regenerates
the sample receipt PNGs (rendered at 2x so OCR reads them cleanly).

---

### 🔌 API

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/health` | status + OCR engine (`tesseract` / `rapidocr` / none) |
| POST | `/api/receipts/parse` | OCR + parse an image, no storing (correct first) |
| POST | `/api/receipts/upload` | OCR + parse + store a receipt |
| POST | `/api/receipts/manual` | store a receipt from an item list |
| GET | `/api/receipts` | list receipts with totals |
| GET | `/api/receipts/{id}` | one receipt + items |
| DELETE | `/api/receipts/{id}` | delete a receipt |
| GET | `/api/inflation/personal?base=YYYY-MM&compare=YYYY-MM` | same-basket index + per-item changes |
| GET | `/api/inflation/cpi?start=YYYY&end=YYYY` | raw BLS monthly CPI values + source |
| GET | `/api/inflation/compare` | personal vs CPI series, both rebased to 100 |

---

### 🧪 Tests

```bash
cd backend && .venv/bin/python -m pytest tests/ -q   # 13 passed (2026-11-30)
cd frontend && npm run build                            # tsc + vite, passes
```

---

### ⚠ Known limits (honest)

- **OCR engine:** the backend prefers Tesseract when installed, and falls
  back to **RapidOCR** otherwise (verified: reads the 2x sample receipts
  with all 6 items correct in both months).
- **RapidOCR misreads at 1x image scale** (merged words, `TOTAL` read as
  `T0TAL`). The parser now skips OCR-misread total lines, and the
  parse-then-correct flow exists precisely so noisy OCR never silently
  becomes data. Sample receipts are rendered at 2x for this reason.
- **Item matching is by normalized name.** The same product in a different
  pack size (e.g. `MILK 1L` vs `MILK 2L`) counts as a different item.
- **CPI is US-only.** BLS has no India CPI series; the comparison is
  your-basket vs US CPI-U. A different official series can be swapped by
  changing `SERIES_ID` in `backend/bls.py`.
- **BLS without a key** is limited (10 years of data, 25 queries/day per
  BLS docs). Set `BLS_API_KEY` for more.
- The frontend was verified by build + API end-to-end; no real-browser
  click-through was done in this VM.

---

<div align="center">
  <i>Built by <a href="https://github.com/baerozgaarmard">Ayush Bhatt</a> · Creative Engineer — Dehradun, IN</i>
</div>

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:3d0000,100:e5383b&height=120&section=footer" width="100%" />

# DataMind AI – Intelligent Data Analytics, Visualization & Decision Support Platform

DataMind AI is a full-stack analytical SaaS platform built with **FastAPI, Pandas, Polars, SciPy, Scikit-learn, Statsmodels, Plotly, ReportLab, PostgreSQL/SQLAlchemy**, and a **React + TypeScript + Tailwind CSS** frontend.

---

## Key Capabilities

1. **Multi-Format Data Ingestion**: Drag-and-drop upload for CSV, TSV, TXT, Excel (`.xlsx`/`.xls` with multi-sheet selection), JSON, JSONL, Parquet, SQLite databases, and read-only SQL database imports. Automatic encoding, delimiter, and header-row detection.
2. **Automatic Data Understanding & Explorer**: Semantic type inference (`numeric`, `categorical`, `datetime`, `boolean`, `text`, `identifier`, `empty`), candidate target/ID detection, searchable/sortable paginated preview, and global AND/OR filter bar.
3. **12-Point Data Quality & Non-Destructive Cleaning**: Transparent weighted Data Quality Score (`0.40*Completeness + 0.25*Uniqueness + 0.20*Validity + 0.15*Consistency`), immutable raw file preservation, separate cleaned Parquet storage, preview-before-apply, and step-by-step undo/redo.
4. **Automated EDA Engine**: Descriptive statistics (mean, median, mode, quartiles, IQR, skewness, kurtosis, percentiles), categorical distributions, temporal aggregations, one-way ANOVA group relationships, and chi-square cross-tabulations.
5. **Advanced Analytics Workspace**:
   - **Correlations**: Pearson, Spearman, and Kendall matrices with explicit non-causation caveats.
   - **Anomaly Detection**: IQR, Z-score, Isolation Forest, and Local Outlier Factor (LOF).
   - **Time-Series & Forecasting**: Rolling averages, seasonal decomposition, and Statsmodels Holt/Holt-Winters forecasting with 95% prediction intervals.
   - **Predictive ML & Clustering**: Linear/Logistic Regression, Decision Trees, Random Forests, Gradient Boosting, and K-Means clustering with leakage prevention and held-out evaluation.
   - **Multi-Dataset Join Studio**: Schema matching, incompatible type & many-to-many warnings, and inner/left/right/outer/concat preview and execution.
6. **Interactive Visualizations**: Automatic Plotly chart recommendation + custom studio supporting 17 chart types, dashboard pinning, and PNG export.
7. **AI Insights & Conversational Analyst**: Controlled analytical operation registry (zero arbitrary code execution) with optional Gemini API narrative enrichment (`GEMINI_API_KEY`) and full deterministic fallback when offline.
8. **Report Center**: Export publication-ready **PDF** (with cover page, tables, embedded charts, and page numbers), **Excel** (multi-sheet workbook), **HTML**, and **CSV** reports.

---

## Local Development Setup (VS Code)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the project root (or `backend/.env`):

```bash
cp .env.example .env
```

Optional: add your `GEMINI_API_KEY` in `.env` to enable Gemini-powered executive narratives. All statistical computations, charts, insights, and natural-language queries remain fully functional even without an API key via the deterministic analytics engine.

### 2. Start Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

- Interactive Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`

### 3. Start Frontend (React + Vite)

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Docker & PostgreSQL Production Deployment

To run the complete stack with **PostgreSQL 16**, **FastAPI**, and **Nginx**:

```bash
docker compose up --build -d
```

- Application UI: `http://localhost:3000`
- Backend API & Docs: `http://localhost:8000/docs`
- PostgreSQL tables are initialized automatically on FastAPI startup via SQLAlchemy (`app.database.session.init_db`).

---

## Running Automated Tests

### Backend Tests (Pytest)

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend Tests & TypeScript Build (Vitest + Vite)

```powershell
cd frontend
npm run test
npm run build
```

---

## API Endpoints Summary (`/api/v1`)

| Domain | Endpoints |
|---|---|
| **Auth** | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `PATCH /auth/preferences` |
| **Dashboard & History** | `GET /dashboard/overview`, `GET /history/sessions`, `DELETE /history/sessions/{id}` |
| **Datasets** | `GET /datasets`, `POST /datasets/upload`, `POST /datasets/import-sql`, `GET /datasets/samples/catalog`, `POST /datasets/samples/{key}`, `GET /datasets/{id}/profile`, `POST /datasets/{id}/preview`, `PUT /datasets/{id}/filters`, `DELETE /datasets/{id}` |
| **Quality & Cleaning** | `GET /datasets/{id}/quality`, `POST /datasets/{id}/quality/clean`, `POST /datasets/{id}/quality/undo/{op_id}`, `GET /datasets/{id}/quality/compare-raw-cleaned` |
| **Analytics & ML** | `GET /datasets/{id}/eda`, `GET /datasets/{id}/correlations`, `POST /datasets/{id}/anomalies`, `POST /datasets/{id}/forecast`, `POST /datasets/{id}/predictive`, `POST /datasets/{id}/compare`, `POST /datasets/multi/merge` |
| **Visualizations** | `GET /datasets/{id}/charts/recommended`, `POST /datasets/{id}/charts/build` |
| **AI & Chat** | `GET /ai/status`, `POST /datasets/{id}/insights/generate`, `GET /datasets/{id}/insights`, `POST /datasets/{id}/chat`, `GET /datasets/{id}/chat/history` |
| **Reports** | `POST /datasets/{id}/reports/generate`, `GET /reports`, `GET /reports/{id}/download`, `DELETE /reports/{id}` |

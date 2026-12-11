import type { Dataset, FilterGroup, TokenOut, User } from '@/types'

const API_BASE = '/api/v1'
const TOKEN_KEY = 'datamind_token'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  }
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const err = await res.json()
      if (err?.detail) {
        msg = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail)
      }
    } catch {
      // ignore JSON parse failure
    }
    throw new Error(msg)
  }
  return res.json()
}

export const api = {
  // Auth
  register: (payload: { email: string; password: string; full_name: string }) =>
    request<TokenOut>('/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload: { email: string; password: string }) =>
    request<TokenOut>('/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request<User>('/auth/me'),
  updatePreferences: (payload: Partial<User['preferences']>) =>
    request<User>('/auth/preferences', { method: 'PATCH', body: JSON.stringify(payload) }),

  // Dashboard & History
  dashboardOverview: () => request<any>('/dashboard/overview'),
  listSessions: () => request<{ sessions: any[] }>('/history/sessions'),
  deleteSession: (id: string) => request<any>(`/history/sessions/${id}`, { method: 'DELETE' }),

  // Datasets
  listDatasets: () => request<Dataset[]>('/datasets'),
  getDataset: (id: string) => request<Dataset>(`/datasets/${id}`),
  updateDataset: (id: string, payload: any) =>
    request<Dataset>(`/datasets/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteDataset: (id: string) => request<any>(`/datasets/${id}`, { method: 'DELETE' }),
  importSql: (payload: { connection_url: string; query_or_table: string; name: string; description?: string }) =>
    request<Dataset>('/datasets/import-sql', { method: 'POST', body: JSON.stringify(payload) }),
  getSampleCatalog: () => request<{ samples: any[] }>('/datasets/samples/catalog'),
  loadSample: (key: string) => request<Dataset>(`/datasets/samples/${key}`, { method: 'POST' }),

  uploadDatasetsWithProgress: (
    files: File[],
    meta: { name?: string; description?: string; delimiter?: string; header_row?: number },
    onProgress: (pct: number) => void,
  ): { promise: Promise<Dataset[]>; abort: () => void } => {
    const xhr = new XMLHttpRequest()
    const promise = new Promise<Dataset[]>((resolve, reject) => {
      const form = new FormData()
      files.forEach((f) => form.append('files', f))
      if (meta.name) form.append('name', meta.name)
      if (meta.description) form.append('description', meta.description)
      if (meta.delimiter) form.append('delimiter', meta.delimiter)
      if (meta.header_row !== undefined) form.append('header_row', String(meta.header_row))

      xhr.open('POST', `${API_BASE}/datasets/upload`)
      const token = getStoredToken()
      if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)

      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable) {
          onProgress(Math.round((ev.loaded / ev.total) * 100))
        }
      }
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText))
          } catch {
            reject(new Error('Invalid server response'))
          }
        } else {
          try {
            const err = JSON.parse(xhr.responseText)
            reject(new Error(err.detail || `Upload failed (${xhr.status})`))
          } catch {
            reject(new Error(`Upload failed (${xhr.status})`))
          }
        }
      }
      xhr.onerror = () => reject(new Error('Network error during upload'))
      xhr.onabort = () => reject(new Error('Upload cancelled by user'))
      xhr.send(form)
    })
    return { promise, abort: () => xhr.abort() }
  },

  // Profiling, Preview & Filters
  getProfile: (id: string, refresh = false) =>
    request<any>(`/datasets/${id}/profile?refresh=${refresh}`),
  previewRows: (
    id: string,
    params: { page?: number; page_size?: number; search?: string; sort_by?: string; sort_dir?: string; filters?: FilterGroup | null },
  ) => {
    const qs = new URLSearchParams()
    if (params.page) qs.set('page', String(params.page))
    if (params.page_size) qs.set('page_size', String(params.page_size))
    if (params.search) qs.set('search', params.search)
    if (params.sort_by) qs.set('sort_by', params.sort_by)
    if (params.sort_dir) qs.set('sort_dir', params.sort_dir)
    return request<any>(`/datasets/${id}/preview?${qs.toString()}`, {
      method: 'POST',
      body: JSON.stringify(params.filters || null),
    })
  },
  setFilters: (id: string, filters: FilterGroup | null) =>
    request<any>(`/datasets/${id}/filters`, { method: 'PUT', body: JSON.stringify(filters) }),

  // Data Quality & Cleaning
  getQuality: (id: string, refresh = false) =>
    request<any>(`/datasets/${id}/quality?refresh=${refresh}`),
  cleanDataset: (id: string, payload: { operation_type: string; parameters: Record<string, any>; preview_only: boolean }) =>
    request<any>(`/datasets/${id}/quality/clean`, { method: 'POST', body: JSON.stringify(payload) }),
  undoCleaning: (id: string, opId: string) =>
    request<any>(`/datasets/${id}/quality/undo/${opId}`, { method: 'POST' }),
  compareRawCleaned: (id: string) =>
    request<any>(`/datasets/${id}/quality/compare-raw-cleaned`),

  // EDA & Advanced Analytics
  getEda: (id: string, refresh = false) => request<any>(`/datasets/${id}/eda?refresh=${refresh}`),
  getCorrelations: (id: string) => request<any>(`/datasets/${id}/correlations`),
  runAnomalies: (id: string, payload: any) =>
    request<any>(`/datasets/${id}/anomalies`, { method: 'POST', body: JSON.stringify(payload) }),
  runForecast: (id: string, payload: any) =>
    request<any>(`/datasets/${id}/forecast`, { method: 'POST', body: JSON.stringify(payload) }),
  runPredictive: (id: string, payload: any) =>
    request<any>(`/datasets/${id}/predictive`, { method: 'POST', body: JSON.stringify(payload) }),
  runComparison: (id: string, payload: any) =>
    request<any>(`/datasets/${id}/compare`, { method: 'POST', body: JSON.stringify(payload) }),
  mergeDatasets: (payload: any) =>
    request<any>('/datasets/multi/merge', { method: 'POST', body: JSON.stringify(payload) }),

  // Visualizations
  getRecommendedCharts: (id: string, maxCharts = 6) =>
    request<any>(`/datasets/${id}/charts/recommended?max_charts=${maxCharts}`),
  buildChart: (id: string, payload: any) =>
    request<any>(`/datasets/${id}/charts/build`, { method: 'POST', body: JSON.stringify(payload) }),

  // AI Insights & Conversational Analyst
  getAiStatus: () => request<any>('/ai/status'),
  generateInsights: (id: string) => request<any>(`/datasets/${id}/insights/generate`, { method: 'POST' }),
  listInsights: (id: string) => request<any>(`/datasets/${id}/insights`),
  chatQuery: (id: string, payload: { question: string; conversation_id?: string | null; filters?: FilterGroup | null }) =>
    request<any>(`/datasets/${id}/chat`, { method: 'POST', body: JSON.stringify(payload) }),
  getChatHistory: (id: string, conversationId?: string) =>
    request<any>(`/datasets/${id}/chat/history${conversationId ? `?conversation_id=${conversationId}` : ''}`),

  // Reports
  generateReport: (id: string, payload: { title?: string; report_format: string; sections: string[]; filters?: FilterGroup | null }) =>
    request<any>(`/datasets/${id}/reports/generate`, { method: 'POST', body: JSON.stringify(payload) }),
  listReports: () => request<{ reports: any[] }>('/reports'),
  deleteReport: (reportId: string) => request<any>(`/reports/${reportId}`, { method: 'DELETE' }),
  downloadReportBlob: async (reportId: string, fallbackName: string) => {
    const token = getStoredToken()
    const res = await fetch(`${API_BASE}/reports/${reportId}/download`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!res.ok) throw new Error('Failed to download report')
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = fallbackName
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  },
}

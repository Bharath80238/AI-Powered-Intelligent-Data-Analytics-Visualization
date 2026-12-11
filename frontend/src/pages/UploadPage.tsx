import React, { useEffect, useRef, useState } from 'react'
import { AlertCircle, CheckCircle2, Database, FileUp, Sparkles, UploadCloud, X } from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input } from '@/components/ui/primitives'
import { api } from '@/services/api'
import { formatBytes } from '@/lib/utils'
import type { Dataset, NavSection } from '@/types'

const ACCEPTED_EXT = ['.csv', '.tsv', '.txt', '.xlsx', '.xls', '.json', '.jsonl', '.parquet', '.sqlite', '.db', '.sqlite3']

interface UploadPageProps {
  onDatasetUploaded: (ds: Dataset) => void
  onNavigate: (tab: NavSection) => void
}

export const UploadPage: React.FC<UploadPageProps> = ({ onDatasetUploaded, onNavigate }) => {
  const [files, setFiles] = useState<File[]>([])
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [delimiter, setDelimiter] = useState('')
  const [dragActive, setDragActive] = useState(false)
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)
  const abortRef = useRef<(() => void) | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [samples, setSamples] = useState<any[]>([])
  const [loadingSample, setLoadingSample] = useState<string | null>(null)

  const [sqlUrl, setSqlUrl] = useState('')
  const [sqlQuery, setSqlQuery] = useState('')
  const [sqlName, setSqlName] = useState('')
  const [sqlLoading, setSqlLoading] = useState(false)

  useEffect(() => {
    api.getSampleCatalog().then((r) => setSamples(r.samples || [])).catch(() => {})
  }, [])

  const validateAndAddFiles = (incoming: FileList | null) => {
    if (!incoming) return
    setError(null)
    const valid: File[] = []
    for (const f of Array.from(incoming)) {
      const ext = '.' + (f.name.split('.').pop() || '').toLowerCase()
      if (!ACCEPTED_EXT.includes(ext)) {
        setError(`Unsupported file '${f.name}'. Supported: ${ACCEPTED_EXT.join(', ')}`)
        continue
      }
      if (f.size === 0) {
        setError(`File '${f.name}' is empty (0 bytes).`)
        continue
      }
      if (f.size > 200 * 1024 * 1024) {
        setError(`File '${f.name}' exceeds the 200 MB upload limit.`)
        continue
      }
      valid.push(f)
    }
    if (valid.length > 0) {
      setFiles((prev) => [...prev, ...valid])
      if (!name && valid.length === 1) {
        setName(valid[0].name.replace(/\.[^.]+$/, ''))
      }
    }
  }

  const handleUpload = async () => {
    if (files.length === 0) return
    setError(null)
    setSuccessMsg(null)
    setProgress(0)
    const { promise, abort } = api.uploadDatasetsWithProgress(
      files,
      {
        name: files.length === 1 ? name : undefined,
        description: description || undefined,
        delimiter: delimiter || undefined,
      },
      setProgress,
    )
    abortRef.current = abort
    try {
      const created = await promise
      setSuccessMsg(`Successfully uploaded and profiled ${created.length} dataset(s).`)
      setFiles([])
      setName('')
      setDescription('')
      if (created[0]) {
        onDatasetUploaded(created[0])
      }
    } catch (err: any) {
      setError(err?.message || 'Upload failed')
    } finally {
      setProgress(null)
      abortRef.current = null
    }
  }

  const handleCancelUpload = () => {
    abortRef.current?.()
    setProgress(null)
  }

  const handleLoadSample = async (key: string) => {
    setError(null)
    setLoadingSample(key)
    try {
      const ds = await api.loadSample(key)
      onDatasetUploaded(ds)
      setSuccessMsg(`Loaded demonstration dataset: ${ds.name}`)
      onNavigate('explorer')
    } catch (err: any) {
      setError(err?.message || 'Failed to load sample dataset')
    } finally {
      setLoadingSample(null)
    }
  }

  const handleSqlImport = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSqlLoading(true)
    try {
      const ds = await api.importSql({
        connection_url: sqlUrl,
        query_or_table: sqlQuery,
        name: sqlName,
      })
      onDatasetUploaded(ds)
      setSuccessMsg(`Imported SQL table/query as '${ds.name}'.`)
      setSqlUrl('')
      setSqlQuery('')
      setSqlName('')
    } catch (err: any) {
      setError(err?.message || 'SQL import failed')
    } finally {
      setSqlLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold">Upload Dataset</h2>
        <p className="text-sm text-muted-foreground">
          Supports CSV, TSV, TXT, Excel (.xlsx/.xls), JSON, JSONL, Parquet, SQLite databases, and SQL queries.
        </p>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {successMsg && (
        <div className="flex items-center justify-between gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-300">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{successMsg}</span>
          </div>
          <Button size="sm" variant="secondary" onClick={() => onNavigate('explorer')}>
            Explore Dataset
          </Button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>File Upload &amp; Auto-Detection</CardTitle>
            <CardDescription>
              Automatic encoding, delimiter, header-row, and Excel sheet detection. Multi-file upload supported.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div
              onDragOver={(e) => {
                e.preventDefault()
                setDragActive(true)
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault()
                setDragActive(false)
                validateAndAddFiles(e.dataTransfer.files)
              }}
              onClick={() => fileInputRef.current?.click()}
              className={`cursor-pointer rounded-xl border-2 border-dashed p-8 text-center transition ${
                dragActive ? 'border-primary bg-primary/10' : 'border-border hover:border-primary/50 hover:bg-secondary/30'
              }`}
            >
              <UploadCloud className="mx-auto h-10 w-10 text-primary" />
              <p className="mt-3 text-sm font-medium">Drag &amp; drop files here, or click to browse</p>
              <p className="mt-1 text-xs text-muted-foreground">
                CSV, XLSX, XLS, JSON, JSONL, Parquet, TSV, TXT, SQLite (up to 200 MB per file)
              </p>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept={ACCEPTED_EXT.join(',')}
                className="hidden"
                onChange={(e) => validateAndAddFiles(e.target.files)}
              />
            </div>

            {files.length > 0 && (
              <div className="space-y-2">
                {files.map((f, idx) => (
                  <div key={idx} className="flex items-center justify-between rounded-lg border border-border bg-secondary/40 px-3 py-2 text-sm">
                    <div className="flex items-center gap-2 truncate">
                      <FileUp className="h-4 w-4 text-primary" />
                      <span className="truncate font-medium">{f.name}</span>
                      <Badge variant="outline">{formatBytes(f.size)}</Badge>
                    </div>
                    <button
                      onClick={() => setFiles(files.filter((_, i) => i !== idx))}
                      className="text-muted-foreground hover:text-destructive"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Dataset Name (optional)</label>
                <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Q4 Retail Sales" />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">CSV Delimiter Override (optional)</label>
                <Input value={delimiter} onChange={(e) => setDelimiter(e.target.value)} placeholder="Auto-detect (, ; \t |)" />
              </div>
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted-foreground">Description (optional)</label>
              <Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Context about this dataset..." />
            </div>

            {progress !== null && (
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Uploading &amp; profiling...</span>
                  <span>{progress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-secondary">
                  <div className="h-full bg-primary transition-all" style={{ width: `${progress}%` }} />
                </div>
              </div>
            )}

            <div className="flex gap-2">
              <Button onClick={handleUpload} disabled={files.length === 0 || progress !== null}>
                Upload &amp; Analyze
              </Button>
              {progress !== null && (
                <Button variant="destructive" onClick={handleCancelUpload}>
                  Cancel Upload
                </Button>
              )}
            </div>
          </CardContent>
        </Card>

        {/* SQL Connection Import */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="h-4 w-4 text-cyan-400" />
              SQL Database Import
            </CardTitle>
            <CardDescription>Connect to PostgreSQL, MySQL, or SQLite via SQLAlchemy URL (read-only SELECT).</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSqlImport} className="space-y-3">
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Dataset Name</label>
                <Input required value={sqlName} onChange={(e) => setSqlName(e.target.value)} placeholder="Production Orders" />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Connection URL</label>
                <Input
                  required
                  value={sqlUrl}
                  onChange={(e) => setSqlUrl(e.target.value)}
                  placeholder="postgresql://user:pass@host:5432/db"
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Table Name or SELECT Query</label>
                <Input
                  required
                  value={sqlQuery}
                  onChange={(e) => setSqlQuery(e.target.value)}
                  placeholder="SELECT * FROM orders LIMIT 5000"
                />
              </div>
              <Button type="submit" variant="secondary" className="w-full" disabled={sqlLoading}>
                {sqlLoading ? 'Importing...' : 'Import from SQL'}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Demonstration Sample Datasets */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-amber-400" />
            Optional Demonstration Datasets
          </CardTitle>
          <CardDescription>
            Clearly labeled sample datasets for testing platform capabilities. The platform never depends on sample data.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {samples.map((s) => (
              <div key={s.key} className="flex flex-col justify-between rounded-xl border border-border bg-secondary/25 p-4">
                <div>
                  <Badge variant="warning" className="mb-2">Demonstration Data</Badge>
                  <h4 className="text-sm font-semibold">{s.name.replace('Sample: ', '')}</h4>
                  <p className="mt-1 text-xs text-muted-foreground">{s.description}</p>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  className="mt-4 w-full"
                  disabled={loadingSample === s.key}
                  onClick={() => handleLoadSample(s.key)}
                >
                  {loadingSample === s.key ? 'Loading...' : 'Load Sample'}
                </Button>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

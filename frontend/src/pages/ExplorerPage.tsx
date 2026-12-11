import React, { useEffect, useState } from 'react'
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search, Table as TableIcon } from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Input, Skeleton } from '@/components/ui/primitives'
import { api } from '@/services/api'
import type { Dataset, DatasetProfile, NavSection } from '@/types'

interface ExplorerPageProps {
  dataset: Dataset | null
  onNavigate: (tab: NavSection) => void
}

export const ExplorerPage: React.FC<ExplorerPageProps> = ({ dataset, onNavigate }) => {
  const [profile, setProfile] = useState<DatasetProfile | null>(null)
  const [preview, setPreview] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [sortBy, setSortBy] = useState<string>('')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')

  useEffect(() => {
    if (!dataset) return
    setLoading(true)
    Promise.all([
      api.getProfile(dataset.id),
      api.previewRows(dataset.id, { page, page_size: 25, search, sort_by: sortBy || undefined, sort_dir: sortDir }),
    ])
      .then(([prof, prev]) => {
        setProfile(prof)
        setPreview(prev)
      })
      .finally(() => setLoading(false))
  }, [dataset?.id, dataset?.is_cleaned_active, dataset?.active_filters, page, sortBy, sortDir])

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (!dataset) return
    setPage(1)
    api
      .previewRows(dataset.id, { page: 1, page_size: 25, search, sort_by: sortBy || undefined, sort_dir: sortDir })
      .then(setPreview)
  }

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortBy(col)
      setSortDir('asc')
    }
  }

  if (!dataset) {
    return (
      <EmptyState
        icon={<TableIcon className="h-6 w-6" />}
        title="No active dataset selected"
        description="Select or upload a dataset to inspect its automatically profiled schema and preview rows."
        action={<Button onClick={() => onNavigate('upload')}>Upload Dataset</Button>}
      />
    )
  }

  if (loading && !profile) {
    return <Skeleton className="h-96 w-full" />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold">Data Explorer &amp; Schema Intelligence</h2>
          <p className="text-sm text-muted-foreground">
            Automatic semantic column inference, structural overview, and searchable data grid for <strong>{dataset.name}</strong>.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => onNavigate('quality')}>
            Inspect Data Quality
          </Button>
          <Button size="sm" onClick={() => onNavigate('analysis')}>
            Run AI Analysis
          </Button>
        </div>
      </div>

      {/* Overview KPIs */}
      {profile && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Rows</p><p className="text-xl font-bold">{profile.row_count.toLocaleString()}</p></CardContent></Card>
          <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Columns</p><p className="text-xl font-bold">{profile.column_count}</p></CardContent></Card>
          <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Missing %</p><p className="text-xl font-bold">{profile.missing_pct}%</p></CardContent></Card>
          <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Duplicates</p><p className="text-xl font-bold">{profile.duplicate_rows.toLocaleString()}</p></CardContent></Card>
          <Card><CardContent className="p-4"><p className="text-xs text-muted-foreground">Memory</p><p className="text-xl font-bold">{profile.memory_usage_mb} MB</p></CardContent></Card>
        </div>
      )}

      {/* Semantic Profile Table */}
      {profile && (
        <Card>
          <CardHeader>
            <CardTitle>Automatic Column Understanding</CardTitle>
            <CardDescription>
              {profile.potential_targets.length > 0 && (
                <span>
                  Candidate target variables: {profile.potential_targets.map((t) => `${t.column} (${t.task})`).join(', ')}.{' '}
                </span>
              )}
              {profile.identifier_columns.length > 0 && (
                <span>Detected IDs: {profile.identifier_columns.join(', ')}.</span>
              )}
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border text-muted-foreground">
                  <th className="py-2 pr-3">Column</th>
                  <th className="py-2 pr-3">Semantic Type</th>
                  <th className="py-2 pr-3">Missing</th>
                  <th className="py-2 pr-3">Unique</th>
                  <th className="py-2 pr-3">Summary</th>
                  <th className="py-2">Sample Values</th>
                </tr>
              </thead>
              <tbody>
                {profile.columns.map((c) => (
                  <tr key={c.name} className="border-b border-border/50">
                    <td className="py-2 pr-3 font-medium">
                      {c.name}{' '}
                      {c.is_identifier && <Badge variant="outline">ID</Badge>}
                      {c.is_constant && <Badge variant="warning">Constant</Badge>}
                    </td>
                    <td className="py-2 pr-3">
                      <Badge variant={c.semantic_type === 'numeric' ? 'default' : c.semantic_type === 'datetime' ? 'success' : 'secondary'}>
                        {c.semantic_type}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3">{c.missing_count} ({c.missing_pct}%)</td>
                    <td className="py-2 pr-3">{c.unique_count} ({c.unique_pct}%)</td>
                    <td className="py-2 pr-3 text-muted-foreground">
                      {c.numeric_summary
                        ? `mean ${c.numeric_summary.mean} • [${c.numeric_summary.min} .. ${c.numeric_summary.max}]`
                        : c.date_range
                        ? `${c.date_range.min.slice(0, 10)} → ${c.date_range.max.slice(0, 10)}`
                        : c.top_categories?.[0]
                        ? `Top: ${c.top_categories[0].value} (${c.top_categories[0].pct}%)`
                        : '—'}
                    </td>
                    <td className="py-2 font-mono text-[11px] text-muted-foreground">
                      {c.sample_values.slice(0, 3).join(', ')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* Searchable, Sortable Data Preview */}
      {preview && (
        <Card>
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <CardTitle>Interactive Data Preview</CardTitle>
              <CardDescription>
                Showing {preview.rows.length} of {preview.total_rows.toLocaleString()} matching rows
              </CardDescription>
            </div>
            <form onSubmit={handleSearch} className="flex gap-2">
              <div className="relative">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Search records..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="pl-8 w-56"
                />
              </div>
              <Button type="submit" size="sm" variant="secondary">Search</Button>
            </form>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full text-left text-xs">
                <thead className="bg-secondary/50">
                  <tr>
                    {preview.columns.map((col: string) => (
                      <th
                        key={col}
                        onClick={() => toggleSort(col)}
                        className="cursor-pointer whitespace-nowrap px-3 py-2.5 font-semibold hover:bg-secondary"
                      >
                        <div className="flex items-center gap-1">
                          <span>{col}</span>
                          {sortBy === col && (sortDir === 'asc' ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}
                        </div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.map((row: any, idx: number) => (
                    <tr key={idx} className="border-t border-border/50 hover:bg-secondary/25">
                      {preview.columns.map((col: string) => (
                        <td key={col} className="max-w-[240px] truncate whitespace-nowrap px-3 py-2">
                          {row[col] === null || row[col] === undefined ? (
                            <span className="italic text-muted-foreground">null</span>
                          ) : (
                            String(row[col])
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between text-xs text-muted-foreground">
              <span>
                Page {preview.page} of {preview.total_pages}
              </span>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                  <ChevronLeft className="h-4 w-4" /> Prev
                </Button>
                <Button size="sm" variant="outline" disabled={page >= preview.total_pages} onClick={() => setPage((p) => p + 1)}>
                  Next <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

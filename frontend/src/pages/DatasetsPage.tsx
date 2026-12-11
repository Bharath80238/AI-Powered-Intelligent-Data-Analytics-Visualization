import React, { useState } from 'react'
import { Check, Database, GitMerge, Trash2 } from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Input, Select } from '@/components/ui/primitives'
import { api } from '@/services/api'
import { formatBytes } from '@/lib/utils'
import type { Dataset, NavSection } from '@/types'

interface DatasetsPageProps {
  datasets: Dataset[]
  activeDatasetId: string | null
  onSelectDataset: (id: string) => void
  onRefreshDatasets: () => Promise<void>
  onNavigate: (tab: NavSection) => void
}

export const DatasetsPage: React.FC<DatasetsPageProps> = ({
  datasets,
  activeDatasetId,
  onSelectDataset,
  onRefreshDatasets,
  onNavigate,
}) => {
  const [leftId, setLeftId] = useState(datasets[0]?.id || '')
  const [rightId, setRightId] = useState(datasets[1]?.id || '')
  const [mergeOp, setMergeOp] = useState<'inner' | 'left' | 'right' | 'outer' | 'concat'>('inner')
  const [leftOn, setLeftOn] = useState('')
  const [rightOn, setRightOn] = useState('')
  const [mergeName, setMergeName] = useState('')
  const [mergePreview, setMergePreview] = useState<any>(null)
  const [mergeError, setMergeError] = useState<string | null>(null)
  const [merging, setMerging] = useState(false)

  const handleDelete = async (id: string) => {
    await api.deleteDataset(id)
    await onRefreshDatasets()
  }

  const handleSheetChange = async (dsId: string, sheet: string) => {
    await api.updateDataset(dsId, { selected_sheet: sheet })
    await onRefreshDatasets()
  }

  const runMerge = async (execute: boolean) => {
    setMergeError(null)
    setMerging(true)
    try {
      const res = await api.mergeDatasets({
        left_dataset_id: leftId || datasets[0]?.id,
        right_dataset_id: rightId || datasets[1]?.id,
        operation: mergeOp,
        left_on: leftOn || undefined,
        right_on: rightOn || undefined,
        execute,
        new_dataset_name: mergeName || undefined,
      })
      setMergePreview(res)
      if (!res.valid) setMergeError(res.error || 'Merge invalid')
      if (res.executed && res.new_dataset_id) {
        await onRefreshDatasets()
        onSelectDataset(res.new_dataset_id)
        onNavigate('explorer')
      }
    } catch (err: any) {
      setMergeError(err?.message || 'Merge failed')
    } finally {
      setMerging(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">My Datasets</h2>
          <p className="text-sm text-muted-foreground">Manage uploaded files, switch Excel sheets/SQLite tables, or merge related datasets.</p>
        </div>
        <Button onClick={() => onNavigate('upload')}>Upload Dataset</Button>
      </div>

      {datasets.length === 0 ? (
        <EmptyState
          icon={<Database className="h-6 w-6" />}
          title="No datasets uploaded"
          description="Upload your first CSV, Excel, JSON, Parquet, or SQLite dataset to start analyzing."
          action={<Button onClick={() => onNavigate('upload')}>Go to Upload</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {datasets.map((ds) => {
            const isActive = ds.id === activeDatasetId
            return (
              <Card key={ds.id} className={isActive ? 'border-primary ring-1 ring-primary/40' : ''}>
                <CardHeader className="pb-2">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <CardTitle className="truncate">{ds.name}</CardTitle>
                      <CardDescription className="truncate">{ds.original_filename}</CardDescription>
                    </div>
                    <Button variant="ghost" size="sm" onClick={() => handleDelete(ds.id)} title="Delete dataset">
                      <Trash2 className="h-4 w-4 text-rose-400" />
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex flex-wrap gap-1.5">
                    <Badge variant="outline">{ds.file_format.toUpperCase()}</Badge>
                    <Badge variant="secondary">{ds.row_count.toLocaleString()} rows</Badge>
                    <Badge variant="secondary">{ds.column_count} cols</Badge>
                    <Badge variant="outline">{formatBytes(ds.file_size_bytes)}</Badge>
                    {ds.is_cleaned_active && <Badge variant="success">Cleaned</Badge>}
                    {ds.is_sample && <Badge variant="warning">Sample</Badge>}
                  </div>

                  {ds.available_sheets && ds.available_sheets.length > 1 && (
                    <div className="space-y-1">
                      <label className="text-[11px] font-medium text-muted-foreground">Active Sheet / Table</label>
                      <Select
                        value={ds.selected_sheet || ds.available_sheets[0]}
                        onChange={(e) => handleSheetChange(ds.id, e.target.value)}
                        className="h-8 text-xs"
                      >
                        {ds.available_sheets.map((sh) => (
                          <option key={sh} value={sh}>
                            {sh}
                          </option>
                        ))}
                      </Select>
                    </div>
                  )}

                  <div className="flex gap-2 pt-1">
                    <Button
                      size="sm"
                      variant={isActive ? 'default' : 'secondary'}
                      className="flex-1"
                      onClick={() => {
                        onSelectDataset(ds.id)
                        onNavigate('explorer')
                      }}
                    >
                      {isActive ? (
                        <>
                          <Check className="h-3.5 w-3.5" /> Active
                        </>
                      ) : (
                        'Analyze'
                      )}
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        onSelectDataset(ds.id)
                        onNavigate('quality')
                      }}
                    >
                      Quality
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}

      {/* Multi-Dataset Merge & Schema Comparison */}
      {datasets.length >= 2 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GitMerge className="h-4 w-4 text-primary" />
              Multi-Dataset Comparison &amp; Join Studio
            </CardTitle>
            <CardDescription>
              Preview joins or concatenations, detect incompatible key types or many-to-many explosions, and save as a new dataset.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <Select value={leftId || datasets[0].id} onChange={(e) => setLeftId(e.target.value)}>
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>Left: {d.name}</option>
                ))}
              </Select>
              <Select value={rightId || datasets[1].id} onChange={(e) => setRightId(e.target.value)}>
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>Right: {d.name}</option>
                ))}
              </Select>
              <Select value={mergeOp} onChange={(e) => setMergeOp(e.target.value as any)}>
                <option value="inner">Inner Join</option>
                <option value="left">Left Join</option>
                <option value="right">Right Join</option>
                <option value="outer">Full Outer Join</option>
                <option value="concat">Concatenate (Stack)</option>
              </Select>
              <Input placeholder="Left join key (auto)" value={leftOn} onChange={(e) => setLeftOn(e.target.value)} />
              <Input placeholder="Right join key (auto)" value={rightOn} onChange={(e) => setRightOn(e.target.value)} />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Input
                className="max-w-xs"
                placeholder="Merged dataset name (optional)"
                value={mergeName}
                onChange={(e) => setMergeName(e.target.value)}
              />
              <Button variant="outline" onClick={() => runMerge(false)} disabled={merging}>
                Preview Join &amp; Schema Match
              </Button>
              <Button onClick={() => runMerge(true)} disabled={merging || !mergePreview?.valid}>
                Execute &amp; Save Merged Dataset
              </Button>
            </div>

            {mergeError && (
              <p className="text-xs text-rose-400">{mergeError}</p>
            )}

            {mergePreview && mergePreview.valid && (
              <div className="space-y-3 rounded-lg border border-border bg-secondary/20 p-4">
                <div className="flex flex-wrap gap-2 text-xs">
                  <Badge variant="secondary">Result Shape: {mergePreview.result_shape[0]} × {mergePreview.result_shape[1]}</Badge>
                  <Badge variant="outline">Shared Columns: {mergePreview.shared_columns.join(', ') || 'None'}</Badge>
                  {mergePreview.duplicate_rows_after_merge > 0 && (
                    <Badge variant="warning">Duplicates after merge: {mergePreview.duplicate_rows_after_merge}</Badge>
                  )}
                </div>
                {mergePreview.warnings?.map((w: string, idx: number) => (
                  <p key={idx} className="text-xs text-amber-400">⚠ {w}</p>
                ))}
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-border text-muted-foreground">
                        {mergePreview.preview_columns.slice(0, 8).map((c: string) => (
                          <th key={c} className="px-2 py-1.5">{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {mergePreview.preview_rows.slice(0, 5).map((r: any, idx: number) => (
                        <tr key={idx} className="border-b border-border/50">
                          {mergePreview.preview_columns.slice(0, 8).map((c: string) => (
                            <td key={c} className="px-2 py-1.5">{String(r[c] ?? '—')}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  )
}

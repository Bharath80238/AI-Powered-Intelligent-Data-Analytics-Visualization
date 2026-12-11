import React, { useEffect, useState } from 'react'
import { CheckCircle2, RotateCcw, ShieldCheck, Sparkles, Wand2 } from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Input, Select, Skeleton } from '@/components/ui/primitives'
import { api } from '@/services/api'
import type { CleaningOpRecord, Dataset, NavSection, QualityAssessment } from '@/types'

interface QualityPageProps {
  dataset: Dataset | null
  columns: string[]
  onDatasetMutated: () => Promise<void>
  onNavigate: (tab: NavSection) => void
}

export const QualityPage: React.FC<QualityPageProps> = ({ dataset, columns, onDatasetMutated, onNavigate }) => {
  const [quality, setQuality] = useState<QualityAssessment | null>(null)
  const [history, setHistory] = useState<CleaningOpRecord[]>([])
  const [comparison, setComparison] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  // Cleaning form state
  const [opType, setOpType] = useState('remove_duplicates')
  const [targetCol, setTargetCol] = useState(columns[0] || '')
  const [strategy, setStrategy] = useState('median')
  const [customVal, setCustomVal] = useState('')
  const [textCase, setTextCase] = useState('strip')
  const [targetDtype, setTargetDtype] = useState('numeric')
  const [outlierAction, setOutlierAction] = useState('clip')
  const [newColName, setNewColName] = useState('')

  const [previewResult, setPreviewResult] = useState<any>(null)
  const [cleaningMsg, setCleaningMsg] = useState<string | null>(null)
  const [cleaningErr, setCleaningErr] = useState<string | null>(null)

  const loadQuality = async (refresh = false) => {
    if (!dataset) return
    setLoading(true)
    try {
      const [qRes, compRes] = await Promise.all([
        api.getQuality(dataset.id, refresh),
        api.compareRawCleaned(dataset.id),
      ])
      setQuality(qRes.quality)
      setHistory(qRes.cleaning_history || [])
      setComparison(compRes)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadQuality()
  }, [dataset?.id, dataset?.is_cleaned_active])

  const buildParams = () => {
    const col = targetCol || columns[0]
    switch (opType) {
      case 'remove_duplicates':
        return { keep: 'first' }
      case 'fill_missing':
        return { column: col, strategy, value: customVal || undefined }
      case 'remove_missing_rows':
        return { columns: col ? [col] : undefined, how: 'any' }
      case 'standardize_text':
        return { column: col, case: textCase, convert_null_tokens: true }
      case 'convert_dtype':
        return { column: col, target_type: targetDtype }
      case 'normalize_numeric':
        return { column: col, method: 'minmax' }
      case 'handle_outliers':
        return { column: col, action: outlierAction, iqr_factor: 1.5 }
      case 'rename_column':
        return { old_name: col, new_name: newColName }
      case 'drop_columns':
        return { columns: [col] }
      default:
        return {}
    }
  }

  const runClean = async (previewOnly: boolean) => {
    if (!dataset) return
    setCleaningErr(null)
    setCleaningMsg(null)
    try {
      const res = await api.cleanDataset(dataset.id, {
        operation_type: opType,
        parameters: buildParams(),
        preview_only: previewOnly,
      })
      if (previewOnly) {
        setPreviewResult(res)
      } else {
        setPreviewResult(null)
        setCleaningMsg(res.summary)
        await onDatasetMutated()
        await loadQuality(true)
      }
    } catch (err: any) {
      setCleaningErr(err?.message || 'Cleaning operation failed')
    }
  }

  const handleUndo = async (opId: string) => {
    if (!dataset) return
    await api.undoCleaning(dataset.id, opId)
    await onDatasetMutated()
    await loadQuality(true)
  }

  if (!dataset) {
    return (
      <EmptyState
        icon={<ShieldCheck className="h-6 w-6" />}
        title="No active dataset selected"
        description="Select a dataset to assess its quality score and clean data without altering the immutable raw file."
        action={<Button onClick={() => onNavigate('upload')}>Upload Dataset</Button>}
      />
    )
  }

  if (loading && !quality) return <Skeleton className="h-96 w-full" />

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold">Data Quality &amp; Cleaning Engine</h2>
          <p className="text-sm text-muted-foreground">
            Raw data remains immutable. All cleaning creates a separate versioned dataset with full undo support.
          </p>
        </div>
        <Badge variant={dataset.is_cleaned_active ? 'success' : 'outline'}>
          {dataset.is_cleaned_active ? 'Viewing Cleaned Dataset' : 'Viewing Immutable Raw Dataset'}
        </Badge>
      </div>

      {/* Quality Score & Breakdown */}
      {quality && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
          <Card className="border-primary/30">
            <CardContent className="flex flex-col items-center justify-center p-6 text-center">
              <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">Data Quality Score</p>
              <p className="mt-2 text-5xl font-bold text-primary">{quality.quality_score}</p>
              <Badge
                variant={quality.quality_score >= 90 ? 'success' : quality.quality_score >= 70 ? 'warning' : 'danger'}
                className="mt-2"
              >
                {quality.grade}
              </Badge>
              <p className="mt-3 text-[11px] text-muted-foreground">{quality.formula_documentation}</p>
            </CardContent>
          </Card>

          <Card className="lg:col-span-3">
            <CardHeader>
              <CardTitle>Transparent Score Breakdown</CardTitle>
              <CardDescription>
                {quality.total_issues} issue(s) found — High: {quality.severity_counts.high}, Medium: {quality.severity_counts.medium}, Low: {quality.severity_counts.low}
              </CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {Object.entries(quality.score_breakdown).map(([k, info]) => (
                <div key={k} className="rounded-lg border border-border bg-secondary/25 p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold capitalize">{k} ({info.weight})</span>
                    <span className="text-sm font-bold">{info.score}%</span>
                  </div>
                  <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-secondary">
                    <div className="h-full bg-primary" style={{ width: `${info.score}%` }} />
                  </div>
                  <p className="mt-1.5 text-[11px] text-muted-foreground">{info.detail}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {/* Cleaning Workbench */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Wand2 className="h-4 w-4 text-primary" />
            Non-Destructive Cleaning Workbench
          </CardTitle>
          <CardDescription>Preview the projected impact before applying any transformation.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <Select value={opType} onChange={(e) => { setOpType(e.target.value); setPreviewResult(null) }}>
              <option value="remove_duplicates">Remove Duplicates</option>
              <option value="fill_missing">Fill Missing Values</option>
              <option value="remove_missing_rows">Remove Missing Rows</option>
              <option value="standardize_text">Standardize Text &amp; Null Tokens</option>
              <option value="convert_dtype">Convert Data Type</option>
              <option value="handle_outliers">Handle Outliers (IQR)</option>
              <option value="normalize_numeric">Normalize Numeric (Min-Max)</option>
              <option value="rename_column">Rename Column</option>
              <option value="drop_columns">Drop Column</option>
            </Select>

            {opType !== 'remove_duplicates' && (
              <Select value={targetCol || columns[0] || ''} onChange={(e) => setTargetCol(e.target.value)}>
                {columns.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </Select>
            )}

            {opType === 'fill_missing' && (
              <>
                <Select value={strategy} onChange={(e) => setStrategy(e.target.value)}>
                  <option value="median">Median (numeric)</option>
                  <option value="mean">Mean (numeric)</option>
                  <option value="mode">Mode (most frequent)</option>
                  <option value="zero">Zero (0)</option>
                  <option value="unknown">"Unknown"</option>
                  <option value="ffill">Forward Fill</option>
                  <option value="value">Custom Value</option>
                </Select>
                {strategy === 'value' && (
                  <Input placeholder="Custom value" value={customVal} onChange={(e) => setCustomVal(e.target.value)} />
                )}
              </>
            )}

            {opType === 'standardize_text' && (
              <Select value={textCase} onChange={(e) => setTextCase(e.target.value)}>
                <option value="strip">Trim &amp; Collapse Spaces</option>
                <option value="title">Title Case</option>
                <option value="lower">lowercase</option>
                <option value="upper">UPPERCASE</option>
              </Select>
            )}

            {opType === 'convert_dtype' && (
              <Select value={targetDtype} onChange={(e) => setTargetDtype(e.target.value)}>
                <option value="numeric">Numeric (float)</option>
                <option value="integer">Integer</option>
                <option value="datetime">Datetime</option>
                <option value="boolean">Boolean</option>
                <option value="string">String</option>
              </Select>
            )}

            {opType === 'handle_outliers' && (
              <Select value={outlierAction} onChange={(e) => setOutlierAction(e.target.value)}>
                <option value="clip">Winsorize / Clip to IQR bounds</option>
                <option value="remove">Remove Outlier Rows</option>
              </Select>
            )}

            {opType === 'rename_column' && (
              <Input placeholder="New column name" value={newColName} onChange={(e) => setNewColName(e.target.value)} />
            )}
          </div>

          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => runClean(true)}>Preview Operation</Button>
            <Button onClick={() => runClean(false)}>
              <Sparkles className="h-4 w-4" />
              Apply to Cleaned Dataset
            </Button>
          </div>

          {cleaningErr && <p className="text-xs text-rose-400">{cleaningErr}</p>}
          {cleaningMsg && (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-2.5 text-xs text-emerald-300">
              <CheckCircle2 className="h-4 w-4" />
              <span>{cleaningMsg}</span>
            </div>
          )}

          {previewResult && (
            <div className="rounded-lg border border-primary/40 bg-primary/5 p-3 text-xs space-y-2">
              <p className="font-semibold">Preview: {previewResult.summary}</p>
              <p className="text-muted-foreground">
                Rows: {previewResult.rows_before} → {previewResult.rows_after} | Columns: {previewResult.cols_before} → {previewResult.cols_after} | Projected Quality Score: <strong>{previewResult.projected_quality_score}/100</strong>
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Issues List */}
      {quality && (
        <Card>
          <CardHeader>
            <CardTitle>Detected Quality Issues</CardTitle>
            <CardDescription>12-point automated audit across completeness, types, outliers, whitespace, and consistency</CardDescription>
          </CardHeader>
          <CardContent>
            {quality.issues.length === 0 ? (
              <p className="py-6 text-center text-sm text-emerald-400">No data quality issues detected in this dataset.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-border text-muted-foreground">
                      <th className="py-2 pr-3">Severity</th>
                      <th className="py-2 pr-3">Issue</th>
                      <th className="py-2 pr-3">Column</th>
                      <th className="py-2 pr-3">Affected</th>
                      <th className="py-2 pr-3">Explanation</th>
                      <th className="py-2">Recommended Correction</th>
                    </tr>
                  </thead>
                  <tbody>
                    {quality.issues.map((iss, idx) => (
                      <tr key={idx} className="border-b border-border/50">
                        <td className="py-2 pr-3">
                          <Badge variant={iss.severity === 'high' ? 'danger' : iss.severity === 'medium' ? 'warning' : 'default'}>
                            {iss.severity.toUpperCase()}
                          </Badge>
                        </td>
                        <td className="py-2 pr-3 font-medium">{iss.issue_name}</td>
                        <td className="py-2 pr-3 font-mono">{iss.affected_column}</td>
                        <td className="py-2 pr-3">{iss.affected_records.toLocaleString()} ({iss.affected_pct}%)</td>
                        <td className="py-2 pr-3 text-muted-foreground">{iss.explanation}</td>
                        <td className="py-2">{iss.recommended_correction}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Cleaning History & Raw vs Cleaned Comparison */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Cleaning History &amp; Undo</CardTitle>
            <CardDescription>Revert or re-enable any step without losing the original raw data</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {history.length === 0 ? (
              <p className="py-4 text-xs text-muted-foreground">No cleaning operations applied yet.</p>
            ) : (
              history.map((op) => (
                <div key={op.id} className={`flex items-center justify-between rounded-lg border border-border p-3 text-xs ${op.is_reverted ? 'opacity-50' : ''}`}>
                  <div>
                    <p className="font-semibold">Step {op.step_order}: {op.summary}</p>
                    <p className="text-muted-foreground">Rows: {op.rows_before} → {op.rows_after} | Cols: {op.cols_before} → {op.cols_after}</p>
                  </div>
                  <Button size="sm" variant="outline" onClick={() => handleUndo(op.id)}>
                    <RotateCcw className="h-3.5 w-3.5" />
                    {op.is_reverted ? 'Re-apply' : 'Undo'}
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {comparison && (
          <Card>
            <CardHeader>
              <CardTitle>Raw vs. Cleaned Comparison</CardTitle>
              <CardDescription>Side-by-side verification of original immutable data vs active version</CardDescription>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-border bg-secondary/20 p-3 space-y-1">
                <p className="font-semibold text-muted-foreground">Immutable Raw</p>
                <p>Rows: <strong>{comparison.raw.rows.toLocaleString()}</strong></p>
                <p>Columns: <strong>{comparison.raw.columns}</strong></p>
                <p>Quality Score: <strong>{comparison.raw.quality_score}/100</strong></p>
                <p>Missing Cells: <strong>{comparison.raw.missing_cells}</strong></p>
                <p>Duplicates: <strong>{comparison.raw.duplicates}</strong></p>
              </div>
              <div className="rounded-lg border border-primary/30 bg-primary/5 p-3 space-y-1">
                <p className="font-semibold text-primary">Active ({comparison.is_cleaned_active ? 'Cleaned' : 'Raw'})</p>
                <p>Rows: <strong>{comparison.cleaned.rows.toLocaleString()}</strong></p>
                <p>Columns: <strong>{comparison.cleaned.columns}</strong></p>
                <p>Quality Score: <strong>{comparison.cleaned.quality_score}/100</strong></p>
                <p>Missing Cells: <strong>{comparison.cleaned.missing_cells}</strong></p>
                <p>Duplicates: <strong>{comparison.cleaned.duplicates}</strong></p>
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  )
}

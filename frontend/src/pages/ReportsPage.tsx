import React, { useEffect, useState } from 'react'
import { Download, FileBarChart, FileSpreadsheet, FileText, Trash2 } from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Input, Select } from '@/components/ui/primitives'
import { api } from '@/services/api'
import { formatBytes } from '@/lib/utils'
import type { Dataset, NavSection, ReportItem } from '@/types'

interface ReportsPageProps {
  dataset: Dataset | null
  onNavigate: (tab: NavSection) => void
}

const ALL_SECTIONS = [
  { id: 'overview', label: 'Dataset Overview & Schema' },
  { id: 'quality', label: 'Data Quality Assessment' },
  { id: 'cleaning', label: 'Data Cleaning History' },
  { id: 'descriptive_stats', label: 'Descriptive Statistics' },
  { id: 'charts', label: 'Embedded Analytical Charts' },
  { id: 'correlations', label: 'Correlation & Relationships' },
  { id: 'trends', label: 'Temporal Trend Analysis' },
  { id: 'anomalies', label: 'Anomaly & Outlier Detection' },
  { id: 'insights', label: 'Key Findings & Business Insights' },
  { id: 'recommendations', label: 'Actionable Recommendations' },
  { id: 'limitations', label: 'Analytical Limitations & Conclusion' },
]

export const ReportsPage: React.FC<ReportsPageProps> = ({ dataset, onNavigate }) => {
  const [reports, setReports] = useState<ReportItem[]>([])
  const [title, setTitle] = useState('')
  const [format, setFormat] = useState<'pdf' | 'xlsx' | 'html' | 'csv'>('pdf')
  const [sections, setSections] = useState<string[]>(ALL_SECTIONS.map((s) => s.id))
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadReports = () => {
    api.listReports().then((r) => setReports(r.reports || [])).catch(() => {})
  }

  useEffect(() => {
    loadReports()
  }, [])

  const toggleSection = (id: string) => {
    setSections((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  const handleGenerate = async () => {
    if (!dataset) return
    setError(null)
    setGenerating(true)
    try {
      await api.generateReport(dataset.id, {
        title: title.trim() || `Executive Analytics Report — ${dataset.name}`,
        report_format: format,
        sections,
      })
      setTitle('')
      loadReports()
    } catch (err: any) {
      setError(err?.message || 'Report generation failed')
    } finally {
      setGenerating(false)
    }
  }

  const handleDelete = async (id: string) => {
    await api.deleteReport(id)
    loadReports()
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold">Report Center</h2>
        <p className="text-sm text-muted-foreground">
          Generate publication-grade PDF, multi-sheet Excel, standalone HTML, or CSV reports from real analysis results.
        </p>
      </div>

      {!dataset ? (
        <EmptyState
          icon={<FileBarChart className="h-6 w-6" />}
          title="Select a dataset to generate a new report"
          description="You can still download previously generated reports below, or select a dataset first."
          action={<Button onClick={() => onNavigate('datasets')}>Choose Dataset</Button>}
        />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Generate New Analytical Report ({dataset.name})</CardTitle>
            <CardDescription>Customize report title, export format, and included analytical sections.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <Input
                placeholder={`Executive Analytics Report — ${dataset.name}`}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="sm:col-span-2"
              />
              <Select value={format} onChange={(e) => setFormat(e.target.value as any)}>
                <option value="pdf">PDF Document (Executive + Charts)</option>
                <option value="xlsx">Excel Workbook (.xlsx Multi-Sheet)</option>
                <option value="html">HTML Standalone Report</option>
                <option value="csv">CSV Processed Data Export</option>
              </Select>
            </div>

            {format !== 'csv' && (
              <div className="space-y-2">
                <p className="text-xs font-medium text-muted-foreground">Select Sections to Include:</p>
                <div className="flex flex-wrap gap-2">
                  {ALL_SECTIONS.map((sec) => {
                    const active = sections.includes(sec.id)
                    return (
                      <button
                        key={sec.id}
                        type="button"
                        onClick={() => toggleSection(sec.id)}
                        className={`rounded-lg border px-2.5 py-1 text-xs transition ${
                          active ? 'border-primary bg-primary/15 text-primary' : 'border-border text-muted-foreground'
                        }`}
                      >
                        {sec.label}
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            {error && <p className="text-xs text-rose-400">{error}</p>}

            <Button onClick={handleGenerate} disabled={generating}>
              <FileText className="h-4 w-4" />
              {generating ? 'Compiling Report...' : `Generate ${format.toUpperCase()} Report`}
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Report History */}
      <Card>
        <CardHeader>
          <CardTitle>Generated Reports History</CardTitle>
          <CardDescription>Download or remove previously exported analytical reports</CardDescription>
        </CardHeader>
        <CardContent>
          {reports.length === 0 ? (
            <p className="py-6 text-center text-xs text-muted-foreground">No reports generated yet.</p>
          ) : (
            <div className="space-y-2.5">
              {reports.map((r) => (
                <div key={r.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-secondary/25 p-3">
                  <div className="flex items-center gap-3">
                    {r.report_format === 'xlsx' ? (
                      <FileSpreadsheet className="h-5 w-5 text-emerald-400" />
                    ) : (
                      <FileBarChart className="h-5 w-5 text-primary" />
                    )}
                    <div>
                      <p className="text-sm font-semibold">{r.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {r.report_format.toUpperCase()} • {formatBytes(r.file_size_bytes)} • {new Date(r.created_at).toLocaleString()}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">{r.report_format.toUpperCase()}</Badge>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => api.downloadReportBlob(r.id, `${r.title}.${r.report_format}`)}
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => handleDelete(r.id)}>
                      <Trash2 className="h-4 w-4 text-rose-400" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

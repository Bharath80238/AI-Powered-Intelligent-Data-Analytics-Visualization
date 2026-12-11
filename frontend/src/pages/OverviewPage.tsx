import React, { useEffect, useState } from 'react'
import {
  Activity,
  Bot,
  Database,
  FileBarChart,
  FileSpreadsheet,
  Lightbulb,
  Sparkles,
  Upload,
} from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Skeleton } from '@/components/ui/primitives'
import { api } from '@/services/api'
import type { NavSection } from '@/types'

interface OverviewPageProps {
  onNavigate: (tab: NavSection) => void
  onSelectDataset: (id: string) => void
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ onNavigate, onSelectDataset }) => {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api
      .dashboardOverview()
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-32 w-full" />
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <Card className="border-primary/25 bg-gradient-to-r from-indigo-950/60 via-card to-cyan-950/30">
        <CardContent className="flex flex-col justify-between gap-4 p-6 md:flex-row md:items-center">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-primary/15 px-3 py-1 text-xs font-medium text-primary">
              <Sparkles className="h-3.5 w-3.5" />
              Autonomous Analytics Workspace
            </div>
            <h2 className="text-2xl font-bold tracking-tight">Welcome to DataMind AI</h2>
            <p className="max-w-2xl text-sm text-muted-foreground">
              Upload any tabular dataset to automatically profile schemas, audit data quality, run statistical EDA,
              build ML models, converse with an evidence-backed AI analyst, and export executive PDF reports.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Button size="lg" onClick={() => onNavigate('upload')}>
              <Upload className="h-4 w-4" />
              Upload New Dataset
            </Button>
            <Button variant="outline" size="lg" onClick={() => onNavigate('chat')}>
              <Bot className="h-4 w-4" />
              AI Data Analyst
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Card>
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">Datasets Analyzed</p>
              <p className="mt-1 text-3xl font-bold">{data?.total_datasets ?? 0}</p>
            </div>
            <div className="rounded-xl bg-indigo-500/15 p-3 text-indigo-400">
              <Database className="h-6 w-6" />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">Reports Generated</p>
              <p className="mt-1 text-3xl font-bold">{data?.total_reports ?? 0}</p>
            </div>
            <div className="rounded-xl bg-cyan-500/15 p-3 text-cyan-400">
              <FileBarChart className="h-6 w-6" />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between p-5">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">Analytical Sessions</p>
              <p className="mt-1 text-3xl font-bold">{data?.total_sessions ?? 0}</p>
            </div>
            <div className="rounded-xl bg-emerald-500/15 p-3 text-emerald-400">
              <Activity className="h-6 w-6" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Recent Datasets & Sessions */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recently Uploaded Datasets</CardTitle>
              <CardDescription>Click a dataset to inspect and analyze</CardDescription>
            </div>
            <Button variant="ghost" size="sm" onClick={() => onNavigate('datasets')}>
              View All
            </Button>
          </CardHeader>
          <CardContent>
            {data?.recent_datasets?.length ? (
              <div className="space-y-2.5">
                {data.recent_datasets.map((d: any) => (
                  <button
                    key={d.id}
                    onClick={() => {
                      onSelectDataset(d.id)
                      onNavigate('explorer')
                    }}
                    className="flex w-full items-center justify-between rounded-lg border border-border bg-secondary/30 px-3.5 py-2.5 text-left transition hover:border-primary/40 hover:bg-secondary/60"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <FileSpreadsheet className="h-4 w-4 shrink-0 text-primary" />
                      <div className="truncate">
                        <p className="truncate text-sm font-medium">{d.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {d.row_count.toLocaleString()} rows × {d.column_count} cols • {d.file_format.toUpperCase()}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      {d.is_sample && <Badge variant="warning">Sample</Badge>}
                      {d.is_cleaned_active && <Badge variant="success">Cleaned</Badge>}
                    </div>
                  </button>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={<Database className="h-6 w-6" />}
                title="No datasets yet"
                description="Upload a CSV, Excel, JSON, Parquet, or SQLite file—or load a sample dataset to explore."
                action={
                  <Button size="sm" onClick={() => onNavigate('upload')}>
                    Upload Dataset
                  </Button>
                }
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recent Insights &amp; Sessions</CardTitle>
              <CardDescription>Latest computed findings and saved analytical runs</CardDescription>
            </div>
            <Button variant="ghost" size="sm" onClick={() => onNavigate('history')}>
              History
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
            {data?.recent_insights?.length ? (
              data.recent_insights.slice(0, 4).map((ins: any) => (
                <div key={ins.id} className="rounded-lg border border-border bg-secondary/25 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-xs font-semibold text-primary">
                      <Lightbulb className="h-3.5 w-3.5" />
                      {ins.title}
                    </span>
                    <Badge variant="outline">{ins.category}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">{ins.finding}</p>
                </div>
              ))
            ) : data?.recent_sessions?.length ? (
              data.recent_sessions.slice(0, 5).map((s: any) => (
                <div key={s.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-xs">
                  <span className="font-medium">{s.title}</span>
                  <Badge variant="success">{s.status}</Badge>
                </div>
              ))
            ) : (
              <p className="py-8 text-center text-xs text-muted-foreground">
                Run AI Analysis on any uploaded dataset to populate evidence-backed insights here.
              </p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

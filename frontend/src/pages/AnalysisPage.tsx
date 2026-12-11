import React, { useEffect, useState } from 'react'
import { Brain, Lightbulb, RefreshCw, Sparkles, TrendingUp } from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Skeleton } from '@/components/ui/primitives'
import { api } from '@/services/api'
import { formatNumber } from '@/lib/utils'
import type { Dataset, DatasetInsight, NavSection } from '@/types'

interface AnalysisPageProps {
  dataset: Dataset | null
  onNavigate: (tab: NavSection) => void
}

export const AnalysisPage: React.FC<AnalysisPageProps> = ({ dataset, onNavigate }) => {
  const [eda, setEda] = useState<any>(null)
  const [insights, setInsights] = useState<DatasetInsight[]>([])
  const [execSummary, setExecSummary] = useState<string>('')
  const [aiSource, setAiSource] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [genLoading, setGenLoading] = useState(false)

  useEffect(() => {
    if (!dataset) return
    setLoading(true)
    Promise.all([api.getEda(dataset.id), api.listInsights(dataset.id)])
      .then(([edaRes, insRes]) => {
        setEda(edaRes)
        setInsights(insRes.insights || [])
      })
      .finally(() => setLoading(false))
  }, [dataset?.id, dataset?.is_cleaned_active, dataset?.active_filters])

  const handleGenerateInsights = async () => {
    if (!dataset) return
    setGenLoading(true)
    try {
      const res = await api.generateInsights(dataset.id)
      setInsights(res.insights || [])
      setExecSummary(res.executive_summary || '')
      setAiSource(res.ai_provider_used || '')
    } finally {
      setGenLoading(false)
    }
  }

  if (!dataset) {
    return (
      <EmptyState
        icon={<Brain className="h-6 w-6" />}
        title="No active dataset selected"
        description="Select or upload a dataset to run automated exploratory data analysis and AI insight generation."
        action={<Button onClick={() => onNavigate('upload')}>Upload Dataset</Button>}
      />
    )
  }

  if (loading && !eda) return <Skeleton className="h-96 w-full" />

  const badgeVariantForCategory = (cat: string) => {
    if (cat === 'positive') return 'success'
    if (cat === 'negative' || cat === 'anomaly') return 'danger'
    if (cat === 'recommendation') return 'default'
    if (cat === 'hidden_pattern') return 'warning'
    return 'secondary'
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">AI Analysis &amp; Automated EDA</h2>
          <p className="text-sm text-muted-foreground">
            Statistical summaries, group relationships, and evidence-backed AI insights computed from <strong>{dataset.name}</strong>.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => api.getEda(dataset.id, true).then(setEda)}>
            <RefreshCw className="h-3.5 w-3.5" /> Recompute EDA
          </Button>
          <Button size="sm" onClick={handleGenerateInsights} disabled={genLoading}>
            <Sparkles className="h-4 w-4" />
            {genLoading ? 'Analyzing...' : 'Generate AI Insights'}
          </Button>
        </div>
      </div>

      {/* Executive Summary & Insights */}
      <Card className="border-primary/30">
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Lightbulb className="h-4 w-4 text-amber-400" />
              Evidence-Backed Insights &amp; Recommendations
            </CardTitle>
            <CardDescription>
              Every finding cites actual computed metrics and distinguishes observed facts from interpretations.
            </CardDescription>
          </div>
          {aiSource && <Badge variant="outline">Engine: {aiSource}</Badge>}
        </CardHeader>
        <CardContent className="space-y-4">
          {execSummary && (
            <div className="rounded-lg border border-primary/25 bg-primary/5 p-4 text-sm leading-relaxed">
              <strong className="block mb-1 text-primary">Executive Summary</strong>
              {execSummary}
            </div>
          )}

          {insights.length === 0 ? (
            <div className="py-6 text-center text-sm text-muted-foreground">
              Click <strong>Generate AI Insights</strong> to synthesize findings, positive/negative drivers, hidden patterns, anomalies, and recommendations.
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {insights.map((ins, idx) => (
                <div key={idx} className="rounded-xl border border-border bg-secondary/25 p-4 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant={badgeVariantForCategory(ins.category) as any}>
                      {ins.category.replace('_', ' ').toUpperCase()}
                    </Badge>
                    <span className="text-[11px] text-muted-foreground">{ins.confidence.replace('_', ' ')}</span>
                  </div>
                  <h4 className="text-sm font-semibold">{ins.title}</h4>
                  <p className="text-xs leading-relaxed">{ins.finding}</p>
                  {ins.supporting_metric && (
                    <p className="rounded bg-background/60 px-2 py-1 font-mono text-[11px] text-cyan-400">
                      {ins.supporting_metric}
                    </p>
                  )}
                  <p className="text-xs text-muted-foreground">{ins.explanation}</p>
                  {ins.limitation && (
                    <p className="text-[11px] italic text-muted-foreground">Limitation: {ins.limitation}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Numerical EDA */}
      {eda?.numerical_analysis?.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Numerical Statistical Summary</CardTitle>
            <CardDescription>Count, central tendency, dispersion, quartiles, skewness, and kurtosis</CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border text-muted-foreground">
                  <th className="py-2 pr-3">Column</th>
                  <th className="py-2 pr-3">Count</th>
                  <th className="py-2 pr-3">Mean</th>
                  <th className="py-2 pr-3">Median</th>
                  <th className="py-2 pr-3">Std Dev</th>
                  <th className="py-2 pr-3">Min</th>
                  <th className="py-2 pr-3">Q1 / Q3</th>
                  <th className="py-2 pr-3">Max</th>
                  <th className="py-2 pr-3">Skew</th>
                  <th className="py-2">Distribution</th>
                </tr>
              </thead>
              <tbody>
                {eda.numerical_analysis.map((n: any) => (
                  <tr key={n.column} className="border-b border-border/50">
                    <td className="py-2 pr-3 font-medium">{n.column}</td>
                    <td className="py-2 pr-3">{n.count.toLocaleString()}</td>
                    <td className="py-2 pr-3">{formatNumber(n.mean)}</td>
                    <td className="py-2 pr-3">{formatNumber(n.median)}</td>
                    <td className="py-2 pr-3">{formatNumber(n.std)}</td>
                    <td className="py-2 pr-3">{formatNumber(n.min)}</td>
                    <td className="py-2 pr-3">{formatNumber(n.q1)} / {formatNumber(n.q3)}</td>
                    <td className="py-2 pr-3">{formatNumber(n.max)}</td>
                    <td className="py-2 pr-3">{formatNumber(n.skewness)}</td>
                    <td className="py-2 text-muted-foreground">{n.distribution_summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* Categorical & Group Relationships */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {eda?.categorical_analysis?.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>Categorical Distributions</CardTitle>
              <CardDescription>Frequencies, shares, and high-cardinality checks</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {eda.categorical_analysis.slice(0, 6).map((c: any) => (
                <div key={c.column} className="space-y-1.5 border-b border-border/50 pb-3 last:border-none">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold">{c.column} ({c.unique_categories} unique)</span>
                    {c.high_cardinality_warning && <Badge variant="warning">High Cardinality</Badge>}
                  </div>
                  <div className="space-y-1">
                    {c.top_distribution.slice(0, 4).map((t: any) => (
                      <div key={t.category} className="flex items-center justify-between text-xs">
                        <span className="truncate max-w-[60%]">{t.category}</span>
                        <span className="font-mono text-muted-foreground">{t.count.toLocaleString()} ({t.percentage}%)</span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        )}

        {eda?.group_relationships?.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-cyan-400" />
                Group-By &amp; ANOVA Relationships
              </CardTitle>
              <CardDescription>Statistically tested comparisons across categorical segments</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {eda.group_relationships.slice(0, 4).map((rel: any, idx: number) => (
                <div key={idx} className="space-y-1.5 border-b border-border/50 pb-3 last:border-none">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold">{rel.numeric_column} by {rel.categorical_column}</span>
                    {rel.anova_p_value !== null && (
                      <Badge variant={rel.statistically_significant ? 'success' : 'outline'}>
                        ANOVA p={rel.anova_p_value}
                      </Badge>
                    )}
                  </div>
                  <div className="space-y-1">
                    {rel.group_summary.slice(0, 4).map((g: any) => (
                      <div key={g.group} className="flex items-center justify-between text-xs">
                        <span>{g.group} (n={g.count})</span>
                        <span className="font-mono text-muted-foreground">mean {formatNumber(g.mean)} • sum {formatNumber(g.sum)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        )}
      </div>

      {eda?.skipped_metrics?.length > 0 && (
        <Card>
          <CardHeader><CardTitle>Metrics Skipped &amp; Explanations</CardTitle></CardHeader>
          <CardContent className="space-y-1 text-xs text-muted-foreground">
            {eda.skipped_metrics.map((sk: any, idx: number) => (
              <p key={idx}>• <strong>{sk.column}</strong>: {sk.reason}</p>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  )
}

import React, { useEffect, useState } from 'react'
import { Activity, AlertTriangle, BrainCircuit, GitCompare, LineChart, TrendingUp } from 'lucide-react'
import { PlotlyChart } from '@/components/PlotlyChart'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Input, Select } from '@/components/ui/primitives'
import { api } from '@/services/api'
import { formatNumber } from '@/lib/utils'
import type { Dataset, DatasetProfile, NavSection } from '@/types'

interface AdvancedAnalyticsPageProps {
  dataset: Dataset | null
  theme: 'dark' | 'light'
  onNavigate: (tab: NavSection) => void
}

export const AdvancedAnalyticsPage: React.FC<AdvancedAnalyticsPageProps> = ({ dataset, theme, onNavigate }) => {
  const [activeTab, setActiveTab] = useState<'corr' | 'anomaly' | 'forecast' | 'ml' | 'compare'>('corr')
  const [profile, setProfile] = useState<DatasetProfile | null>(null)

  // Correlation
  const [corrData, setCorrData] = useState<any>(null)
  const [corrChart, setCorrChart] = useState<any>(null)

  // Anomaly
  const [anomMethod, setAnomMethod] = useState('iqr')
  const [anomRes, setAnomRes] = useState<any>(null)

  // Forecast
  const [dateCol, setDateCol] = useState('')
  const [fcTarget, setFcTarget] = useState('')
  const [fcPeriods, setFcPeriods] = useState(6)
  const [fcRes, setFcRes] = useState<any>(null)

  // Predictive ML
  const [mlTask, setMlTask] = useState<'regression' | 'classification' | 'clustering'>('regression')
  const [mlAlgo, setMlAlgo] = useState('random_forest')
  const [mlTarget, setMlTarget] = useState('')
  const [mlFeatures, setMlFeatures] = useState<string[]>([])
  const [nClusters, setNClusters] = useState(3)
  const [mlRes, setMlRes] = useState<any>(null)

  // Compare
  const [cmpGroup, setCmpGroup] = useState('')
  const [cmpMetric, setCmpMetric] = useState('')
  const [cmpAgg, setCmpAgg] = useState('mean')
  const [cmpRes, setCmpRes] = useState<any>(null)

  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!dataset) return
    api.getProfile(dataset.id).then((p: DatasetProfile) => {
      setProfile(p)
      const numCols = p.columns.filter((c) => c.semantic_type === 'numeric').map((c) => c.name)
      const dtCols = p.columns.filter((c) => c.semantic_type === 'datetime').map((c) => c.name)
      const catCols = p.columns.filter((c) => c.semantic_type === 'categorical').map((c) => c.name)
      if (dtCols[0]) setDateCol(dtCols[0])
      if (numCols[0]) {
        setFcTarget(numCols[0])
        setMlTarget(numCols[0])
        setCmpMetric(numCols[0])
      }
      if (catCols[0]) setCmpGroup(catCols[0])
      setMlFeatures(numCols.slice(1, 5).concat(catCols.slice(0, 2)))
    })
    api.getCorrelations(dataset.id).then(setCorrData)
    api.buildChart(dataset.id, { chart_type: 'correlation_matrix' }).then(setCorrChart).catch(() => setCorrChart(null))
  }, [dataset?.id, dataset?.is_cleaned_active, dataset?.active_filters])

  if (!dataset) {
    return (
      <EmptyState
        icon={<BrainCircuit className="h-6 w-6" />}
        title="No active dataset selected"
        description="Select a dataset to run correlations, anomaly detection, time-series forecasting, ML models, and group comparisons."
        action={<Button onClick={() => onNavigate('upload')}>Upload Dataset</Button>}
      />
    )
  }

  const allCols = profile?.columns.map((c) => c.name) || []
  const numCols = profile?.columns.filter((c) => c.semantic_type === 'numeric').map((c) => c.name) || []
  const dtCols = profile?.columns.filter((c) => c.semantic_type === 'datetime').map((c) => c.name) || []
  const catCols = profile?.columns.filter((c) => c.semantic_type === 'categorical' || c.semantic_type === 'boolean').map((c) => c.name) || []

  const runAnomalies = async () => {
    setBusy(true)
    try {
      setAnomRes(await api.runAnomalies(dataset.id, { method: anomMethod }))
    } finally {
      setBusy(false)
    }
  }

  const runForecast = async () => {
    if (!dateCol || !fcTarget) return
    setBusy(true)
    try {
      setFcRes(await api.runForecast(dataset.id, { date_column: dateCol, target_column: fcTarget, periods: fcPeriods }))
    } finally {
      setBusy(false)
    }
  }

  const runPredictive = async () => {
    setBusy(true)
    try {
      setMlRes(
        await api.runPredictive(dataset.id, {
          task_type: mlTask,
          algorithm: mlTask === 'clustering' ? 'kmeans' : mlAlgo,
          target_column: mlTask === 'clustering' ? undefined : mlTarget,
          feature_columns: mlFeatures.filter((f) => f !== mlTarget),
          n_clusters: nClusters,
        }),
      )
    } finally {
      setBusy(false)
    }
  }

  const runCompare = async () => {
    if (!cmpGroup || !cmpMetric) return
    setBusy(true)
    try {
      setCmpRes(
        await api.runComparison(dataset.id, {
          group_column: cmpGroup,
          metric_columns: [cmpMetric],
          agg_func: cmpAgg,
        }),
      )
    } finally {
      setBusy(false)
    }
  }

  const tabs = [
    { id: 'corr', label: 'Correlations', icon: <Activity className="h-4 w-4" /> },
    { id: 'anomaly', label: 'Anomaly Detection', icon: <AlertTriangle className="h-4 w-4" /> },
    { id: 'forecast', label: 'Time-Series & Forecast', icon: <LineChart className="h-4 w-4" /> },
    { id: 'ml', label: 'Predictive ML & Clustering', icon: <BrainCircuit className="h-4 w-4" /> },
    { id: 'compare', label: 'Comparative Analysis', icon: <GitCompare className="h-4 w-4" /> },
  ] as const

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold">Advanced Analytics Workspace</h2>
        <p className="text-sm text-muted-foreground">
          Statistical correlation, multivariate outlier detection, Statsmodels forecasting, Scikit-learn modeling, and segment comparison.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-border pb-3">
        {tabs.map((t) => (
          <Button
            key={t.id}
            size="sm"
            variant={activeTab === t.id ? 'default' : 'outline'}
            onClick={() => setActiveTab(t.id)}
          >
            {t.icon}
            {t.label}
          </Button>
        ))}
      </div>

      {/* A. Correlations */}
      {activeTab === 'corr' && (
        <div className="space-y-4">
          {corrData?.available === false ? (
            <Card><CardContent className="p-6 text-sm text-muted-foreground">{corrData.reason}</CardContent></Card>
          ) : (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              {corrChart && (
                <Card>
                  <CardContent className="p-4">
                    <PlotlyChart figure={corrChart.plotly_figure} title={corrChart.title} explanation={corrChart.explanation} theme={theme} />
                  </CardContent>
                </Card>
              )}
              <Card>
                <CardHeader>
                  <CardTitle>Strongest Relationships</CardTitle>
                  <CardDescription>{corrData?.causation_note}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-2.5 text-xs">
                  {(corrData?.strong_positive || []).concat(corrData?.strong_negative || []).slice(0, 8).map((p: any, idx: number) => (
                    <div key={idx} className="rounded-lg border border-border bg-secondary/25 p-3">
                      <div className="flex justify-between font-semibold">
                        <span>{p.column_a} ↔ {p.column_b}</span>
                        <Badge variant={p.pearson_r > 0 ? 'success' : 'danger'}>r = {p.pearson_r}</Badge>
                      </div>
                      <p className="mt-1 text-muted-foreground">{p.interpretation}</p>
                    </div>
                  ))}
                  {corrData?.strong_positive?.length === 0 && corrData?.strong_negative?.length === 0 && (
                    <p className="text-muted-foreground">No strong correlations (|r| ≥ 0.5) found among numeric columns.</p>
                  )}
                </CardContent>
              </Card>
            </div>
          )}
        </div>
      )}

      {/* B. Anomaly Detection */}
      {activeTab === 'anomaly' && (
        <Card>
          <CardHeader>
            <CardTitle>Outlier &amp; Anomaly Detection</CardTitle>
            <CardDescription>Detect univariate and multivariate anomalies using IQR, Z-score, Isolation Forest, or Local Outlier Factor.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-3">
              <Select value={anomMethod} onChange={(e) => setAnomMethod(e.target.value)} className="w-56">
                <option value="iqr">IQR Method (1.5 × IQR)</option>
                <option value="zscore">Z-Score Method (|z| &gt; 3)</option>
                <option value="isolation_forest">Isolation Forest (Multivariate)</option>
                <option value="lof">Local Outlier Factor (LOF)</option>
              </Select>
              <Button onClick={runAnomalies} disabled={busy}>{busy ? 'Scanning...' : 'Run Anomaly Scan'}</Button>
            </div>

            {anomRes && !anomRes.available && <p className="text-sm text-amber-400">{anomRes.reason}</p>}
            {anomRes?.available && (
              <div className="space-y-3">
                <div className="flex flex-wrap gap-2 text-xs">
                  <Badge variant="danger">Detected: {anomRes.total_anomalies_detected}</Badge>
                  <Badge variant="outline">Rate: {anomRes.anomaly_rate_pct}%</Badge>
                  <Badge variant="secondary">Evaluated: {anomRes.rows_evaluated} rows</Badge>
                </div>
                <p className="text-xs italic text-muted-foreground">{anomRes.disclaimer}</p>
                <div className="space-y-2 max-h-96 overflow-y-auto">
                  {anomRes.anomalies.slice(0, 15).map((a: any, idx: number) => (
                    <div key={idx} className="rounded-lg border border-border bg-secondary/25 p-3 text-xs">
                      <div className="flex justify-between font-semibold">
                        <span>Row #{a.row_index}</span>
                        <Badge variant="warning">Score: {a.anomaly_score}</Badge>
                      </div>
                      <p className="mt-1 text-muted-foreground">{a.explanation}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* C. Time-Series Forecasting */}
      {activeTab === 'forecast' && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><TrendingUp className="h-4 w-4 text-cyan-400" /> Time-Series &amp; Forecasting</CardTitle>
            <CardDescription>Trend extraction, growth rates, seasonal decomposition, and Statsmodels Exponential Smoothing with 95% intervals.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              <Select value={dateCol} onChange={(e) => setDateCol(e.target.value)}>
                <option value="">Select Date Column</option>
                {(dtCols.length ? dtCols : allCols).map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
              <Select value={fcTarget} onChange={(e) => setFcTarget(e.target.value)}>
                <option value="">Select Numeric Metric</option>
                {numCols.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
              <Input type="number" min={1} max={36} value={fcPeriods} onChange={(e) => setFcPeriods(Number(e.target.value))} placeholder="Periods" />
              <Button onClick={runForecast} disabled={busy || !dateCol || !fcTarget}>{busy ? 'Computing...' : 'Analyze & Forecast'}</Button>
            </div>

            {fcRes && !fcRes.available && <p className="text-sm text-amber-400">{fcRes.reason}</p>}
            {fcRes?.available && (
              <div className="space-y-4">
                <div className="flex flex-wrap gap-2 text-xs">
                  <Badge variant="default">Trend: {fcRes.trend_direction.toUpperCase()}</Badge>
                  <Badge variant="secondary">Observations: {fcRes.observations} ({fcRes.frequency})</Badge>
                  {fcRes.average_period_growth_pct !== null && (
                    <Badge variant="outline">Avg Period Growth: {fcRes.average_period_growth_pct}%</Badge>
                  )}
                </div>

                <PlotlyChart
                  theme={theme}
                  title={`${fcRes.target_column} Historical & Forecast`}
                  explanation={fcRes.uncertainty_note}
                  figure={{
                    data: [
                      {
                        x: fcRes.historical.map((h: any) => h.date),
                        y: fcRes.historical.map((h: any) => h.value),
                        type: 'scatter',
                        mode: 'lines+markers',
                        name: 'Observed',
                        line: { color: '#6366f1' },
                      },
                      ...(fcRes.forecast?.length
                        ? [
                            {
                              x: fcRes.forecast.map((f: any) => f.date),
                              y: fcRes.forecast.map((f: any) => f.forecast),
                              type: 'scatter',
                              mode: 'lines+markers',
                              name: 'Forecast',
                              line: { color: '#22d3ee', dash: 'dot' },
                            },
                            {
                              x: [...fcRes.forecast.map((f: any) => f.date), ...fcRes.forecast.map((f: any) => f.date).reverse()],
                              y: [...fcRes.forecast.map((f: any) => f.upper_95), ...fcRes.forecast.map((f: any) => f.lower_95).reverse()],
                              fill: 'toself',
                              fillcolor: 'rgba(34,211,238,0.15)',
                              line: { color: 'transparent' },
                              name: '95% Interval',
                            },
                          ]
                        : []),
                    ],
                    layout: { xaxis: { title: fcRes.date_column }, yaxis: { title: fcRes.target_column } },
                  }}
                />
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* D. Predictive ML & Clustering */}
      {activeTab === 'ml' && (
        <Card>
          <CardHeader>
            <CardTitle>Predictive Analytics &amp; Segmentation</CardTitle>
            <CardDescription>Train held-out regression, classification, or K-Means clustering models with leakage prevention.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              <Select
                value={mlTask}
                onChange={(e) => {
                  const t = e.target.value as any
                  setMlTask(t)
                  if (t === 'regression') setMlAlgo('random_forest')
                  if (t === 'classification') setMlAlgo('logistic_regression')
                  if (t === 'clustering') setMlAlgo('kmeans')
                }}
              >
                <option value="regression">Regression (Predict Numeric)</option>
                <option value="classification">Classification (Predict Category)</option>
                <option value="clustering">Clustering (K-Means)</option>
              </Select>

              {mlTask !== 'clustering' ? (
                <Select value={mlAlgo} onChange={(e) => setMlAlgo(e.target.value)}>
                  {mlTask === 'regression' && <option value="linear_regression">Linear Regression</option>}
                  {mlTask === 'classification' && <option value="logistic_regression">Logistic Regression</option>}
                  <option value="decision_tree">Decision Tree</option>
                  <option value="random_forest">Random Forest</option>
                  <option value="gradient_boosting">Gradient Boosting</option>
                </Select>
              ) : (
                <Input type="number" min={2} max={12} value={nClusters} onChange={(e) => setNClusters(Number(e.target.value))} placeholder="Clusters (K)" />
              )}

              {mlTask !== 'clustering' && (
                <Select value={mlTarget} onChange={(e) => setMlTarget(e.target.value)}>
                  <option value="">Target Column</option>
                  {(mlTask === 'regression' ? numCols : catCols).map((c) => <option key={c} value={c}>Target: {c}</option>)}
                </Select>
              )}

              <Button onClick={runPredictive} disabled={busy || mlFeatures.length === 0}>
                {busy ? 'Training...' : 'Train & Evaluate'}
              </Button>
            </div>

            <div className="space-y-1.5">
              <p className="text-xs font-medium text-muted-foreground">Select Feature Columns:</p>
              <div className="flex flex-wrap gap-1.5">
                {allCols.filter((c) => c !== mlTarget || mlTask === 'clustering').map((col) => {
                  const selected = mlFeatures.includes(col)
                  return (
                    <button
                      key={col}
                      type="button"
                      onClick={() =>
                        setMlFeatures((prev) => (prev.includes(col) ? prev.filter((x) => x !== col) : [...prev, col]))
                      }
                      className={`rounded-full border px-2.5 py-1 text-xs transition ${
                        selected ? 'border-primary bg-primary/20 text-primary' : 'border-border text-muted-foreground'
                      }`}
                    >
                      {col}
                    </button>
                  )
                })}
              </div>
            </div>

            {mlRes && !mlRes.available && <p className="text-sm text-amber-400">{mlRes.reason}</p>}
            {mlRes?.available && (
              <div className="space-y-4 rounded-xl border border-border bg-secondary/20 p-4">
                <div className="flex flex-wrap gap-2">
                  {Object.entries(mlRes.metrics || {}).map(([k, v]) => (
                    <Badge key={k} variant="secondary" className="text-xs">
                      {k.toUpperCase()}: {v === null ? 'N/A' : String(v)}
                    </Badge>
                  ))}
                </div>
                <p className="text-xs font-medium text-amber-300">{mlRes.reliability_assessment}</p>
                {mlRes.leakage_prevention && <p className="text-[11px] text-muted-foreground">{mlRes.leakage_prevention}</p>}

                {mlRes.feature_importance?.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="text-xs font-semibold">Top Feature Importances</p>
                    {mlRes.feature_importance.slice(0, 8).map((fi: any) => (
                      <div key={fi.feature} className="flex items-center gap-3 text-xs">
                        <span className="w-44 truncate">{fi.feature}</span>
                        <div className="h-2 flex-1 rounded-full bg-secondary">
                          <div
                            className="h-full rounded-full bg-primary"
                            style={{ width: `${Math.min(100, fi.importance * 100)}%` }}
                          />
                        </div>
                        <span className="w-14 text-right font-mono">{fi.importance}</span>
                      </div>
                    ))}
                  </div>
                )}

                {mlRes.cluster_distribution?.length > 0 && (
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                    {mlRes.cluster_distribution.map((cl: any) => (
                      <div key={cl.cluster} className="rounded-lg border border-border bg-background/50 p-3 text-xs">
                        <p className="font-semibold">{cl.cluster}</p>
                        <p className="text-muted-foreground">{cl.count} records ({cl.percentage}%)</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* E. Comparative Analysis */}
      {activeTab === 'compare' && (
        <Card>
          <CardHeader>
            <CardTitle>Segment &amp; Group Comparative Analysis</CardTitle>
            <CardDescription>Compare categories, regions, or groups with Welch's t-test or one-way ANOVA.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              <Select value={cmpGroup} onChange={(e) => setCmpGroup(e.target.value)}>
                <option value="">Group By Column</option>
                {allCols.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
              <Select value={cmpMetric} onChange={(e) => setCmpMetric(e.target.value)}>
                <option value="">Metric Column</option>
                {numCols.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
              <Select value={cmpAgg} onChange={(e) => setCmpAgg(e.target.value)}>
                <option value="mean">Mean</option>
                <option value="sum">Sum</option>
                <option value="median">Median</option>
                <option value="count">Count</option>
              </Select>
              <Button onClick={runCompare} disabled={busy || !cmpGroup || !cmpMetric}>Compare Groups</Button>
            </div>

            {cmpRes?.available && (
              <div className="space-y-3">
                {cmpRes.statistical_test && (
                  <Badge variant={cmpRes.statistical_test.significant_at_0_05 ? 'success' : 'outline'}>
                    {cmpRes.statistical_test.test}: p = {cmpRes.statistical_test.p_value}
                  </Badge>
                )}
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-border text-muted-foreground">
                        <th className="py-2 pr-3">Group</th>
                        <th className="py-2 pr-3">Count</th>
                        <th className="py-2">{cmpMetric} ({cmpAgg})</th>
                      </tr>
                    </thead>
                    <tbody>
                      {cmpRes.comparison_table.map((row: any) => (
                        <tr key={row.group} className="border-b border-border/50">
                          <td className="py-2 pr-3 font-medium">{row.group}</td>
                          <td className="py-2 pr-3">{row.count}</td>
                          <td className="py-2 font-mono">{formatNumber(row[cmpMetric])}</td>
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

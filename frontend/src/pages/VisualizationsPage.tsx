import React, { useEffect, useState } from 'react'
import { BarChart3, Pin, Plus, Trash2 } from 'lucide-react'
import { PlotlyChart } from '@/components/PlotlyChart'
import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState, Input, Select, Skeleton } from '@/components/ui/primitives'
import { api } from '@/services/api'
import type { ChartPayload, Dataset, NavSection } from '@/types'

interface VisualizationsPageProps {
  dataset: Dataset | null
  columns: string[]
  theme: 'dark' | 'light'
  onNavigate: (tab: NavSection) => void
}

const CHART_TYPES = [
  { value: 'bar', label: 'Bar Chart' },
  { value: 'horizontal_bar', label: 'Horizontal Bar' },
  { value: 'line', label: 'Line Chart' },
  { value: 'area', label: 'Area Chart' },
  { value: 'pie', label: 'Pie Chart' },
  { value: 'donut', label: 'Donut Chart' },
  { value: 'histogram', label: 'Histogram' },
  { value: 'box', label: 'Box Plot' },
  { value: 'violin', label: 'Violin Plot' },
  { value: 'scatter', label: 'Scatter Plot' },
  { value: 'bubble', label: 'Bubble Chart' },
  { value: 'heatmap', label: '2D Heatmap' },
  { value: 'correlation_matrix', label: 'Correlation Matrix' },
  { value: 'treemap', label: 'Treemap' },
  { value: 'funnel', label: 'Funnel Chart' },
  { value: 'waterfall', label: 'Waterfall Chart' },
  { value: 'geo_map', label: 'Geographic Map' },
]

export const VisualizationsPage: React.FC<VisualizationsPageProps> = ({ dataset, columns, theme, onNavigate }) => {
  const [recommended, setRecommended] = useState<ChartPayload[]>([])
  const [pinned, setPinned] = useState<ChartPayload[]>([])
  const [customChart, setCustomChart] = useState<ChartPayload | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [chartType, setChartType] = useState('bar')
  const [xCol, setXCol] = useState(columns[0] || '')
  const [yCol, setYCol] = useState(columns[1] || '')
  const [colorCol, setColorCol] = useState('')
  const [sizeCol, setSizeCol] = useState('')
  const [agg, setAgg] = useState('sum')
  const [title, setTitle] = useState('')

  useEffect(() => {
    if (!dataset) return
    setLoading(true)
    api
      .getRecommendedCharts(dataset.id, 6)
      .then((res) => setRecommended(res.charts || []))
      .finally(() => setLoading(false))
  }, [dataset?.id, dataset?.is_cleaned_active, dataset?.active_filters])

  const handleBuild = async () => {
    if (!dataset) return
    setError(null)
    try {
      const ch = await api.buildChart(dataset.id, {
        chart_type: chartType,
        x_column: xCol || columns[0] || undefined,
        y_column: yCol || undefined,
        color_column: colorCol || undefined,
        size_column: sizeCol || undefined,
        aggregation: agg,
        title: title || undefined,
      })
      setCustomChart(ch)
    } catch (err: any) {
      setError(err?.message || 'Unable to generate chart with selected columns')
    }
  }

  if (!dataset) {
    return (
      <EmptyState
        icon={<BarChart3 className="h-6 w-6" />}
        title="No active dataset selected"
        description="Select a dataset to view auto-recommended charts or build custom interactive visualizations."
        action={<Button onClick={() => onNavigate('upload')}>Upload Dataset</Button>}
      />
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold">Interactive Visualization Studio</h2>
        <p className="text-sm text-muted-foreground">
          Auto-recommended charts plus custom Plotly builder for <strong>{dataset.name}</strong>.
        </p>
      </div>

      {/* Custom Chart Builder */}
      <Card>
        <CardHeader>
          <CardTitle>Custom Chart Builder</CardTitle>
          <CardDescription>Select chart type, columns, aggregation, and pin charts to your custom dashboard.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <Select value={chartType} onChange={(e) => setChartType(e.target.value)}>
              {CHART_TYPES.map((ct) => (
                <option key={ct.value} value={ct.value}>{ct.label}</option>
              ))}
            </Select>
            <Select value={xCol || columns[0] || ''} onChange={(e) => setXCol(e.target.value)}>
              <option value="">X / Category Column</option>
              {columns.map((c) => <option key={c} value={c}>X: {c}</option>)}
            </Select>
            <Select value={yCol} onChange={(e) => setYCol(e.target.value)}>
              <option value="">Y / Metric (optional)</option>
              {columns.map((c) => <option key={c} value={c}>Y: {c}</option>)}
            </Select>
            <Select value={colorCol} onChange={(e) => setColorCol(e.target.value)}>
              <option value="">Color By (optional)</option>
              {columns.map((c) => <option key={c} value={c}>Color: {c}</option>)}
            </Select>
            <Select value={agg} onChange={(e) => setAgg(e.target.value)}>
              <option value="sum">Sum</option>
              <option value="mean">Average (Mean)</option>
              <option value="median">Median</option>
              <option value="count">Count</option>
              <option value="min">Min</option>
              <option value="max">Max</option>
              <option value="none">No Aggregation</option>
            </Select>
            <Input placeholder="Custom Title (optional)" value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>

          {chartType === 'bubble' && (
            <div className="max-w-xs">
              <Select value={sizeCol} onChange={(e) => setSizeCol(e.target.value)}>
                <option value="">Bubble Size Column</option>
                {columns.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            </div>
          )}

          <div className="flex gap-2">
            <Button onClick={handleBuild}>
              <Plus className="h-4 w-4" /> Generate Chart
            </Button>
            {customChart && (
              <Button variant="secondary" onClick={() => setPinned((p) => [customChart, ...p])}>
                <Pin className="h-4 w-4" /> Pin to Dashboard
              </Button>
            )}
          </div>

          {error && <p className="text-xs text-rose-400">{error}</p>}

          {customChart && (
            <div className="rounded-xl border border-primary/30 bg-background/40 p-4">
              <PlotlyChart
                figure={customChart.plotly_figure}
                title={customChart.title}
                explanation={customChart.explanation}
                theme={theme}
                height={380}
              />
            </div>
          )}
        </CardContent>
      </Card>

      {/* Pinned Dashboard */}
      {pinned.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-base font-semibold">My Pinned Dashboard</h3>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {pinned.map((ch, idx) => (
              <Card key={idx}>
                <CardContent className="p-4">
                  <div className="flex justify-end">
                    <Button variant="ghost" size="sm" onClick={() => setPinned(pinned.filter((_, i) => i !== idx))}>
                      <Trash2 className="h-3.5 w-3.5 text-rose-400" />
                    </Button>
                  </div>
                  <PlotlyChart figure={ch.plotly_figure} title={ch.title} explanation={ch.explanation} theme={theme} />
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Auto-Recommended Charts */}
      <div className="space-y-3">
        <h3 className="text-base font-semibold">Automatically Recommended Visualizations</h3>
        {loading ? (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Skeleton className="h-80" />
            <Skeleton className="h-80" />
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {recommended.map((ch, idx) => (
              <Card key={idx}>
                <CardContent className="p-4">
                  <PlotlyChart figure={ch.plotly_figure} title={ch.title} explanation={ch.explanation} theme={theme} />
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

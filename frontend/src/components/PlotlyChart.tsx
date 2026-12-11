import React, { useEffect, useRef } from 'react'
import Plotly from 'plotly.js-dist-min'
import { Download } from 'lucide-react'
import { Button } from '@/components/ui/primitives'

interface PlotlyChartProps {
  figure: { data: any[]; layout: any }
  title?: string
  explanation?: string
  height?: number
  theme?: 'dark' | 'light'
}

export const PlotlyChart: React.FC<PlotlyChartProps> = ({
  figure,
  title,
  explanation,
  height = 360,
  theme = 'dark',
}) => {
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el || !figure) return

    const isLight = theme === 'light'
    const layout = {
      ...figure.layout,
      autosize: true,
      height,
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: isLight ? 'rgba(241,245,249,0.75)' : 'rgba(15,23,42,0.45)',
      font: {
        ...(figure.layout?.font || {}),
        color: isLight ? '#0f172a' : '#e2e8f0',
      },
      xaxis: {
        ...(figure.layout?.xaxis || {}),
        gridcolor: isLight ? 'rgba(148,163,184,0.28)' : 'rgba(148,163,184,0.14)',
      },
      yaxis: {
        ...(figure.layout?.yaxis || {}),
        gridcolor: isLight ? 'rgba(148,163,184,0.28)' : 'rgba(148,163,184,0.14)',
      },
    }

    Plotly.react(el, figure.data || [], layout, {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ['lasso2d', 'select2d'],
    })

    const onResize = () => {
      if (el) Plotly.Plots.resize(el)
    }
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
    }
  }, [figure, height, theme])

  const handleDownload = async () => {
    if (!containerRef.current) return
    await Plotly.downloadImage(containerRef.current, {
      format: 'png',
      filename: (title || 'datamind-chart').toLowerCase().replace(/\s+/g, '_'),
      width: 1100,
      height: 640,
    })
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        {title && <h4 className="text-sm font-semibold">{title}</h4>}
        <Button variant="ghost" size="sm" onClick={handleDownload} title="Download PNG">
          <Download className="h-3.5 w-3.5" />
          PNG
        </Button>
      </div>
      <div ref={containerRef} className="w-full overflow-hidden rounded-lg" style={{ minHeight: height }} />
      {explanation && <p className="text-xs leading-relaxed text-muted-foreground">{explanation}</p>}
    </div>
  )
}

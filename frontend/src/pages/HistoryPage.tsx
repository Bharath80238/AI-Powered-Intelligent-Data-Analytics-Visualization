import React, { useEffect, useState } from 'react'
import { History, Trash2 } from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/primitives'
import { api } from '@/services/api'
import type { NavSection } from '@/types'

interface HistoryPageProps {
  onSelectDataset: (id: string) => void
  onNavigate: (tab: NavSection) => void
}

export const HistoryPage: React.FC<HistoryPageProps> = ({ onSelectDataset, onNavigate }) => {
  const [sessions, setSessions] = useState<any[]>([])

  const load = () => {
    api.listSessions().then((r) => setSessions(r.sessions || [])).catch(() => {})
  }

  useEffect(() => {
    load()
  }, [])

  const handleDelete = async (id: string) => {
    await api.deleteSession(id)
    load()
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold">Analysis History</h2>
        <p className="text-sm text-muted-foreground">
          Revisit previous dataset ingestions, predictive model runs, and analytical sessions.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <History className="h-4 w-4 text-primary" />
            Saved Analytical Sessions
          </CardTitle>
          <CardDescription>{sessions.length} recorded session(s)</CardDescription>
        </CardHeader>
        <CardContent>
          {sessions.length === 0 ? (
            <p className="py-8 text-center text-xs text-muted-foreground">No analytical sessions recorded yet.</p>
          ) : (
            <div className="space-y-2.5">
              {sessions.map((s) => (
                <div key={s.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-secondary/25 p-3">
                  <div>
                    <p className="text-sm font-semibold">{s.title}</p>
                    <p className="text-xs text-muted-foreground">
                      {new Date(s.created_at).toLocaleString()}
                      {s.summary ? ` • ${JSON.stringify(s.summary)}` : ''}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="success">{s.status}</Badge>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        onSelectDataset(s.dataset_id)
                        onNavigate('explorer')
                      }}
                    >
                      Reopen Dataset
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => handleDelete(s.id)}>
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

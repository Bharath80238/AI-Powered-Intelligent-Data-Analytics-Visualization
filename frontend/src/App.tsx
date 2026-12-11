import React, { useEffect, useMemo, useState } from 'react'
import {
  BarChart3,
  Bot,
  Brain,
  BrainCircuit,
  Database,
  FileBarChart,
  History,
  Home,
  Menu,
  Moon,
  Settings,
  ShieldCheck,
  Sun,
  Table as TableIcon,
  Upload,
  X,
} from 'lucide-react'
import { AuthScreen } from '@/components/AuthScreen'
import { FilterBar } from '@/components/FilterBar'
import { Badge, Button, Select } from '@/components/ui/primitives'
import { AdvancedAnalyticsPage } from '@/pages/AdvancedAnalyticsPage'
import { AnalysisPage } from '@/pages/AnalysisPage'
import { ChatAnalystPage } from '@/pages/ChatAnalystPage'
import { DatasetsPage } from '@/pages/DatasetsPage'
import { ExplorerPage } from '@/pages/ExplorerPage'
import { HistoryPage } from '@/pages/HistoryPage'
import { OverviewPage } from '@/pages/OverviewPage'
import { QualityPage } from '@/pages/QualityPage'
import { ReportsPage } from '@/pages/ReportsPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { UploadPage } from '@/pages/UploadPage'
import { VisualizationsPage } from '@/pages/VisualizationsPage'
import { api, getStoredToken, setStoredToken } from '@/services/api'
import type { Dataset, DatasetProfile, FilterGroup, NavSection, User } from '@/types'

const NAV_ITEMS: { id: NavSection; label: string; icon: React.ReactNode }[] = [
  { id: 'overview', label: 'Overview', icon: <Home className="h-4 w-4" /> },
  { id: 'upload', label: 'Upload Dataset', icon: <Upload className="h-4 w-4" /> },
  { id: 'datasets', label: 'My Datasets', icon: <Database className="h-4 w-4" /> },
  { id: 'explorer', label: 'Data Explorer', icon: <TableIcon className="h-4 w-4" /> },
  { id: 'quality', label: 'Data Quality', icon: <ShieldCheck className="h-4 w-4" /> },
  { id: 'analysis', label: 'AI Analysis', icon: <Brain className="h-4 w-4" /> },
  { id: 'visualizations', label: 'Visualizations', icon: <BarChart3 className="h-4 w-4" /> },
  { id: 'advanced', label: 'Advanced Analytics', icon: <BrainCircuit className="h-4 w-4" /> },
  { id: 'chat', label: 'AI Chat Analyst', icon: <Bot className="h-4 w-4" /> },
  { id: 'reports', label: 'Report Center', icon: <FileBarChart className="h-4 w-4" /> },
  { id: 'history', label: 'Analysis History', icon: <History className="h-4 w-4" /> },
  { id: 'settings', label: 'Settings', icon: <Settings className="h-4 w-4" /> },
]

export function App() {
  const [user, setUser] = useState<User | null>(null)
  const [authChecking, setAuthChecking] = useState(true)
  const [activeTab, setActiveTab] = useState<NavSection>('overview')
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')

  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [activeDatasetId, setActiveDatasetId] = useState<string | null>(null)
  const [activeProfile, setActiveProfile] = useState<DatasetProfile | null>(null)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
  }, [theme])

  useEffect(() => {
    const token = getStoredToken()
    if (!token) {
      setAuthChecking(false)
      return
    }
    api
      .me()
      .then((u) => {
        setUser(u)
        if (u.preferences?.theme) setTheme(u.preferences.theme)
      })
      .catch(() => {
        setStoredToken(null)
      })
      .finally(() => setAuthChecking(false))
  }, [])

  const refreshDatasets = async () => {
    if (!user) return
    const list = await api.listDatasets()
    setDatasets(list)
    if (list.length > 0 && (!activeDatasetId || !list.some((d) => d.id === activeDatasetId))) {
      setActiveDatasetId(list[0].id)
    } else if (list.length === 0) {
      setActiveDatasetId(null)
    }
  }

  useEffect(() => {
    if (user) {
      refreshDatasets()
    }
  }, [user?.id])

  const activeDataset = useMemo(
    () => datasets.find((d) => d.id === activeDatasetId) || null,
    [datasets, activeDatasetId],
  )

  useEffect(() => {
    if (!activeDataset) {
      setActiveProfile(null)
      return
    }
    api.getProfile(activeDataset.id).then(setActiveProfile).catch(() => {})
  }, [activeDataset?.id, activeDataset?.is_cleaned_active])

  const columns = useMemo(
    () => activeProfile?.columns.map((c) => c.name) || [],
    [activeProfile],
  )

  const handleToggleTheme = async (next: 'dark' | 'light') => {
    setTheme(next)
    if (user) {
      await api.updatePreferences({ theme: next }).catch(() => {})
    }
  }

  const handleApplyGlobalFilter = async (filters: FilterGroup | null) => {
    if (!activeDataset) return
    await api.setFilters(activeDataset.id, filters)
    await refreshDatasets()
  }

  const handleLogout = () => {
    setStoredToken(null)
    setUser(null)
    setDatasets([])
    setActiveDatasetId(null)
  }

  if (authChecking) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-sm text-muted-foreground">
        Initializing DataMind AI workspace...
      </div>
    )
  }

  if (!user) {
    return (
      <AuthScreen
        onAuthenticated={(u) => {
          setUser(u)
          if (u.preferences?.theme) setTheme(u.preferences.theme)
        }}
      />
    )
  }

  const showFilterBar =
    activeDataset &&
    columns.length > 0 &&
    ['explorer', 'analysis', 'visualizations', 'advanced', 'chat'].includes(activeTab)

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-border bg-card/60 lg:flex">
        <div className="flex items-center gap-2.5 border-b border-border px-5 py-4">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/20 text-primary">
            <BarChart3 className="h-5 w-5" />
          </div>
          <div>
            <p className="text-sm font-bold tracking-tight">DataMind AI</p>
            <p className="text-[10px] text-muted-foreground">Intelligent Analytics</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          {NAV_ITEMS.map((item) => {
            const active = activeTab === item.id
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  active
                    ? 'bg-primary text-primary-foreground shadow-sm'
                    : 'text-muted-foreground hover:bg-accent hover:text-foreground'
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            )
          })}
        </nav>

        <div className="border-t border-border p-3 text-xs text-muted-foreground">
          <p className="truncate font-medium text-foreground">{user.full_name}</p>
          <p className="truncate">{user.email}</p>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/60" onClick={() => setMobileMenuOpen(false)} />
          <aside className="relative z-10 flex w-64 flex-col bg-card p-3">
            <div className="flex items-center justify-between border-b border-border pb-3">
              <span className="font-bold">DataMind AI</span>
              <button onClick={() => setMobileMenuOpen(false)}><X className="h-5 w-5" /></button>
            </div>
            <nav className="mt-3 space-y-1">
              {NAV_ITEMS.map((item) => (
                <button
                  key={item.id}
                  onClick={() => {
                    setActiveTab(item.id)
                    setMobileMenuOpen(false)
                  }}
                  className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${
                    activeTab === item.id ? 'bg-primary text-primary-foreground' : 'text-muted-foreground'
                  }`}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </button>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-border bg-background/85 px-4 py-3 backdrop-blur lg:px-6">
          <div className="flex items-center gap-3">
            <button
              className="rounded-lg border border-border p-1.5 lg:hidden"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2">
              <span className="hidden text-xs font-medium text-muted-foreground sm:inline">Active Dataset:</span>
              <Select
                value={activeDatasetId || ''}
                onChange={(e) => setActiveDatasetId(e.target.value || null)}
                className="h-8 w-52 text-xs sm:w-64"
              >
                {datasets.length === 0 ? (
                  <option value="">No datasets uploaded</option>
                ) : (
                  datasets.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} ({d.row_count.toLocaleString()} rows)
                    </option>
                  ))
                )}
              </Select>
              {activeDataset?.is_cleaned_active && <Badge variant="success">Cleaned</Badge>}
              {activeDataset?.is_sample && <Badge variant="warning">Sample</Badge>}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => handleToggleTheme(theme === 'dark' ? 'light' : 'dark')}
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
          </div>
        </header>

        {/* Global Filter Bar when inspecting dataset */}
        {showFilterBar && (
          <div className="border-b border-border bg-card/40 px-4 py-2.5 lg:px-6">
            <FilterBar
              columns={columns}
              activeFilters={activeDataset.active_filters || null}
              onApply={handleApplyGlobalFilter}
            />
          </div>
        )}

        {/* Active Page */}
        <main className="flex-1 p-4 lg:p-6">
          {activeTab === 'overview' && (
            <OverviewPage
              onNavigate={setActiveTab}
              onSelectDataset={(id) => setActiveDatasetId(id)}
            />
          )}
          {activeTab === 'upload' && (
            <UploadPage
              onDatasetUploaded={async (ds) => {
                await refreshDatasets()
                setActiveDatasetId(ds.id)
              }}
              onNavigate={setActiveTab}
            />
          )}
          {activeTab === 'datasets' && (
            <DatasetsPage
              datasets={datasets}
              activeDatasetId={activeDatasetId}
              onSelectDataset={(id) => setActiveDatasetId(id)}
              onRefreshDatasets={refreshDatasets}
              onNavigate={setActiveTab}
            />
          )}
          {activeTab === 'explorer' && <ExplorerPage dataset={activeDataset} onNavigate={setActiveTab} />}
          {activeTab === 'quality' && (
            <QualityPage
              dataset={activeDataset}
              columns={columns}
              onDatasetMutated={refreshDatasets}
              onNavigate={setActiveTab}
            />
          )}
          {activeTab === 'analysis' && <AnalysisPage dataset={activeDataset} onNavigate={setActiveTab} />}
          {activeTab === 'visualizations' && (
            <VisualizationsPage
              dataset={activeDataset}
              columns={columns}
              theme={theme}
              onNavigate={setActiveTab}
            />
          )}
          {activeTab === 'advanced' && (
            <AdvancedAnalyticsPage dataset={activeDataset} theme={theme} onNavigate={setActiveTab} />
          )}
          {activeTab === 'chat' && (
            <ChatAnalystPage dataset={activeDataset} theme={theme} onNavigate={setActiveTab} />
          )}
          {activeTab === 'reports' && <ReportsPage dataset={activeDataset} onNavigate={setActiveTab} />}
          {activeTab === 'history' && (
            <HistoryPage
              onSelectDataset={(id) => setActiveDatasetId(id)}
              onNavigate={setActiveTab}
            />
          )}
          {activeTab === 'settings' && (
            <SettingsPage
              user={user}
              theme={theme}
              onToggleTheme={handleToggleTheme}
              onLogout={handleLogout}
            />
          )}
        </main>
      </div>
    </div>
  )
}

export default App

import React, { useEffect, useState } from 'react'
import { Bot, Moon, Shield, Sun } from 'lucide-react'
import { Badge, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/primitives'
import { api } from '@/services/api'
import type { User } from '@/types'

interface SettingsPageProps {
  user: User
  theme: 'dark' | 'light'
  onToggleTheme: (next: 'dark' | 'light') => Promise<void>
  onLogout: () => void
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ user, theme, onToggleTheme, onLogout }) => {
  const [aiStatus, setAiStatus] = useState<any>(null)

  useEffect(() => {
    api.getAiStatus().then(setAiStatus).catch(() => {})
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold">Settings &amp; Governance</h2>
        <p className="text-sm text-muted-foreground">Manage appearance, AI provider status, account details, and data privacy controls.</p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Appearance &amp; Workspace Preferences</CardTitle>
            <CardDescription>Dark-first professional analytics interface with light theme support.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between rounded-lg border border-border p-3">
              <div>
                <p className="text-sm font-medium">Interface Theme</p>
                <p className="text-xs text-muted-foreground">Currently using {theme} mode</p>
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant={theme === 'dark' ? 'default' : 'outline'} onClick={() => onToggleTheme('dark')}>
                  <Moon className="h-4 w-4" /> Dark
                </Button>
                <Button size="sm" variant={theme === 'light' ? 'default' : 'outline'} onClick={() => onToggleTheme('light')}>
                  <Sun className="h-4 w-4" /> Light
                </Button>
              </div>
            </div>

            <div className="rounded-lg border border-border p-3 text-xs space-y-1">
              <p className="text-sm font-medium">Analyst Account</p>
              <p className="text-muted-foreground">Name: <strong>{user.full_name}</strong></p>
              <p className="text-muted-foreground">Email: <strong>{user.email}</strong></p>
              <div className="pt-2">
                <Button size="sm" variant="destructive" onClick={onLogout}>Sign Out</Button>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Bot className="h-4 w-4 text-primary" /> AI Provider &amp; Security</CardTitle>
            <CardDescription>Backend-isolated LLM configuration and deterministic analytical fallback.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="rounded-lg border border-border p-3 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-medium text-sm">LLM Integration Status</span>
                <Badge variant={aiStatus?.llm_configured ? 'success' : 'secondary'}>
                  {aiStatus?.llm_configured ? 'Active' : 'Deterministic Fallback'}
                </Badge>
              </div>
              <p className="text-muted-foreground">{aiStatus?.note || 'Checking AI provider...'}</p>
              <p className="text-muted-foreground">
                Configure <code>GEMINI_API_KEY</code> in the backend <code>.env</code> file to enable Gemini narrative synthesis. Keys are never exposed to the browser.
              </p>
            </div>

            <div className="rounded-lg border border-border p-3 space-y-1.5">
              <p className="flex items-center gap-1.5 text-sm font-medium">
                <Shield className="h-4 w-4 text-emerald-400" /> Data Retention &amp; Isolation Policy
              </p>
              <p className="text-muted-foreground">
                • Every uploaded dataset is isolated strictly to your authenticated user ID.<br />
                • Uploaded files are treated as untrusted data; macros and scripts are never executed.<br />
                • Raw files remain immutable; deleting a dataset removes its raw file, cleaned copy, insights, chat logs, and generated reports from storage.
              </p>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

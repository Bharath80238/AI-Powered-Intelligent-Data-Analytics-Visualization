import React, { useEffect, useState } from 'react'
import { Bot, MessageSquarePlus, Send, Sparkles, User as UserIcon } from 'lucide-react'
import { PlotlyChart } from '@/components/PlotlyChart'
import { Badge, Button, Card, CardContent, EmptyState, Input } from '@/components/ui/primitives'
import { api } from '@/services/api'
import type { ChatMessageItem, Dataset, NavSection } from '@/types'

interface ChatAnalystPageProps {
  dataset: Dataset | null
  theme: 'dark' | 'light'
  onNavigate: (tab: NavSection) => void
}

const SUGGESTED_QUESTIONS = [
  'Explain this dataset',
  'What are the most important insights?',
  'Which category performs best?',
  'Find relationships between numerical columns',
  'Identify unusual records',
  'What are the limitations of this dataset?',
]

export const ChatAnalystPage: React.FC<ChatAnalystPageProps> = ({ dataset, theme, onNavigate }) => {
  const [messages, setMessages] = useState<ChatMessageItem[]>([])
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [conversations, setConversations] = useState<string[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [aiStatus, setAiStatus] = useState<any>(null)

  useEffect(() => {
    api.getAiStatus().then(setAiStatus).catch(() => {})
  }, [])

  useEffect(() => {
    if (!dataset) return
    api.getChatHistory(dataset.id).then((res) => {
      setConversations(res.conversations || [])
      const msgs = res.messages || []
      setMessages(msgs)
      if (msgs.length > 0) {
        setConversationId(msgs[msgs.length - 1].conversation_id || null)
      } else {
        setConversationId(null)
      }
    })
  }, [dataset?.id])

  const sendQuestion = async (q: string) => {
    if (!dataset || !q.trim() || sending) return
    const userMsg: ChatMessageItem = {
      id: `tmp-${Date.now()}`,
      role: 'user',
      content: q,
      created_at: new Date().toISOString(),
    }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setSending(true)
    try {
      const res = await api.chatQuery(dataset.id, {
        question: q,
        conversation_id: conversationId,
      })
      setConversationId(res.conversation_id)
      if (!conversations.includes(res.conversation_id)) {
        setConversations((prev) => [...prev, res.conversation_id])
      }
      setMessages((prev) => [...prev, res.message])
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: `Error executing query: ${err?.message || 'Unknown error'}`,
          created_at: new Date().toISOString(),
        },
      ])
    } finally {
      setSending(false)
    }
  }

  const startNewConversation = () => {
    setConversationId(null)
    setMessages([])
  }

  if (!dataset) {
    return (
      <EmptyState
        icon={<Bot className="h-6 w-6" />}
        title="No active dataset selected"
        description="Upload or select a dataset to ask natural-language questions backed by real Python computations."
        action={<Button onClick={() => onNavigate('upload')}>Upload Dataset</Button>}
      />
    )
  }

  return (
    <div className="flex h-[calc(100vh-11rem)] flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold">Conversational AI Data Analyst</h2>
          <p className="text-xs text-muted-foreground">
            Queries execute validated Python analytics on <strong>{dataset.name}</strong> — zero fabricated numbers.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {aiStatus && (
            <Badge variant={aiStatus.llm_configured ? 'success' : 'secondary'}>
              {aiStatus.llm_configured ? `Gemini Connected (${aiStatus.provider})` : 'Deterministic Analytics Mode'}
            </Badge>
          )}
          <Button size="sm" variant="outline" onClick={startNewConversation}>
            <MessageSquarePlus className="h-4 w-4" /> New Chat
          </Button>
        </div>
      </div>

      {/* Suggested Prompts */}
      <div className="flex flex-wrap gap-1.5">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            onClick={() => sendQuestion(q)}
            className="rounded-full border border-border bg-secondary/40 px-3 py-1 text-xs transition hover:border-primary/50 hover:bg-primary/10"
          >
            <Sparkles className="mr-1 inline h-3 w-3 text-primary" />
            {q}
          </button>
        ))}
      </div>

      {/* Chat Messages */}
      <Card className="flex-1 overflow-y-auto">
        <CardContent className="space-y-4 p-4">
          {messages.length === 0 ? (
            <div className="py-16 text-center text-sm text-muted-foreground">
              Ask any question about <strong>{dataset.name}</strong> — averages, top segments, correlations, anomalies, forecasts, or limitations.
            </div>
          ) : (
            messages.map((m) => (
              <div key={m.id} className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                {m.role === 'assistant' && (
                  <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/15 text-primary">
                    <Bot className="h-4 w-4" />
                  </div>
                )}
                <div
                  className={`max-w-3xl space-y-2 rounded-xl px-4 py-3 text-sm ${
                    m.role === 'user'
                      ? 'bg-primary text-primary-foreground'
                      : 'border border-border bg-secondary/40 text-foreground'
                  }`}
                >
                  <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>

                  {m.chart_spec?.plotly_figure && (
                    <div className="mt-2 rounded-lg border border-border bg-card p-3">
                      <PlotlyChart
                        figure={m.chart_spec.plotly_figure}
                        title={m.chart_spec.title}
                        explanation={m.chart_spec.explanation}
                        theme={theme}
                        height={300}
                      />
                    </div>
                  )}

                  {m.operation_spec && (
                    <details className="pt-1 text-[11px] text-muted-foreground">
                      <summary className="cursor-pointer hover:text-foreground">
                        Verified Calculation Evidence ({m.operation_spec.operation})
                      </summary>
                      <pre className="mt-1 max-h-48 overflow-auto rounded bg-background/80 p-2 font-mono text-[10px]">
                        {JSON.stringify({ operation: m.operation_spec, result: m.computed_result }, null, 2)}
                      </pre>
                    </details>
                  )}
                </div>
                {m.role === 'user' && (
                  <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-secondary text-foreground">
                    <UserIcon className="h-4 w-4" />
                  </div>
                )}
              </div>
            ))
          )}
          {sending && (
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Bot className="h-4 w-4 animate-pulse text-primary" />
              Running validated calculation on dataset...
            </div>
          )}
        </CardContent>
      </Card>

      {/* Input Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          sendQuestion(input)
        }}
        className="flex gap-2"
      >
        <Input
          placeholder={`Ask DataMind AI about ${dataset.name}...`}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
          className="h-11"
        />
        <Button type="submit" size="lg" disabled={sending || !input.trim()} className="h-11 px-5">
          <Send className="h-4 w-4" />
          Ask
        </Button>
      </form>
    </div>
  )
}

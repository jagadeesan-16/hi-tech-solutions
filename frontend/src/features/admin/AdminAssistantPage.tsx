import { useMutation, useQuery } from '@tanstack/react-query'
import { ArrowLeft, Bot, Loader2, Send } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { apiRequest } from '@/lib/api-client'

interface AssistantMetric {
  label: string
  value: string
}

interface AssistantRow {
  title: string
  subtitle: string
  badge: string | null
}

interface AssistantResponse {
  intent: string
  title: string
  answer: string
  metrics: AssistantMetric[]
  rows: AssistantRow[]
  suggestions: string[]
}

interface ChatEntry {
  id: string
  question: string
  response: AssistantResponse
}

const QUICK_PROMPTS = [
  'Show business summary',
  'Low stock items',
  'Open repair tickets',
  'Pending guest orders',
  'CCTV inquiries',
  'Recent audit log',
  'How to upload a product',
  'Image upload rules',
  'How to adjust stock',
  'Admin security rules',
]

function AssistantCard({ response }: { response: AssistantResponse }) {
  return (
    <Card className="border-primary/20 bg-card">
      <CardHeader className="pb-2">
        <div className="flex items-center gap-2">
          <Bot className="size-4 text-primary" aria-hidden="true" />
          <CardTitle className="text-base">{response.title}</CardTitle>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <p className="text-muted-foreground">{response.answer}</p>

        {response.metrics.length > 0 ? (
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            {response.metrics.map((m) => (
              <div key={m.label} className="rounded-md border border-border bg-muted/40 p-3">
                <p className="text-[11px] font-medium uppercase text-muted-foreground">{m.label}</p>
                <p className="mt-1 text-lg font-bold text-foreground">{m.value}</p>
              </div>
            ))}
          </div>
        ) : null}

        {response.rows.length > 0 ? (
          <ul className="divide-y divide-border rounded-md border border-border">
            {response.rows.map((r, i) => (
              <li key={i} className="flex flex-wrap items-start justify-between gap-2 px-3 py-2.5">
                <div>
                  <p className="font-medium text-foreground">{r.title}</p>
                  <p className="text-xs text-muted-foreground">{r.subtitle}</p>
                </div>
                {r.badge ? <Badge variant="outline">{r.badge}</Badge> : null}
              </li>
            ))}
          </ul>
        ) : null}
      </CardContent>
    </Card>
  )
}

export function AdminAssistantPage() {
  const [input, setInput] = useState('')
  const [entries, setEntries] = useState<ChatEntry[]>([])
  const [error, setError] = useState<string | null>(null)

  const overviewQuery = useQuery({
    queryKey: ['admin-assistant-overview'],
    queryFn: ({ signal }) =>
      apiRequest<AssistantResponse>('/admin/assistant/overview', { authenticated: true, signal }),
    retry: false,
  })

  const askMut = useMutation({
    mutationFn: (message: string) =>
      apiRequest<AssistantResponse>('/admin/assistant/query', {
        method: 'POST',
        authenticated: true,
        body: { message },
      }),
    onSuccess: (response, question) => {
      setError(null)
      setEntries((prev) => [{ id: crypto.randomUUID(), question, response }, ...prev])
      setInput('')
    },
    onError: (err) => setError(err instanceof Error ? err.message : 'Assistant request failed.'),
  })

  const send = (message: string) => {
    const trimmed = message.trim()
    if (!trimmed || askMut.isPending) return
    askMut.mutate(trimmed)
  }

  return (
    <section className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
      <Link
        to="/admin"
        className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden="true" />
        Admin Console
      </Link>

      <div className="mt-2 flex flex-wrap items-center gap-2">
        <h1 className="text-3xl font-bold tracking-tight text-foreground">
          Internal Admin Assistant
        </h1>
        <Badge variant="outline">Built-in • No External API • ADMIN Only</Badge>
      </div>
      <p className="mt-1 text-sm text-muted-foreground">
        Queries your live HI-Tech Solutions PostgreSQL database directly and provides built-in
        operational guides. Zero data leaves your system.
      </p>

      <Card className="mt-6">
        <CardContent className="space-y-4 pt-6">
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              send(input)
            }}
          >
            <Input
              aria-label="Ask the internal assistant"
              placeholder='Ask e.g. "low stock items", "find charger", or "how to upload a product"'
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
            <Button type="submit" disabled={askMut.isPending || !input.trim()}>
              {askMut.isPending ? (
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
              ) : (
                <Send className="size-4" aria-hidden="true" />
              )}
              <span>Ask</span>
            </Button>
          </form>

          {error ? (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          ) : null}

          <div className="flex flex-wrap gap-1.5">
            {QUICK_PROMPTS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                onClick={() => send(prompt)}
                className="rounded-full border border-border bg-background px-3 py-1 text-xs font-medium text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground"
              >
                {prompt}
              </button>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="mt-6 space-y-5">
        {entries.map((entry) => (
          <div key={entry.id} className="space-y-2">
            <p className="text-xs font-semibold uppercase text-muted-foreground">
              You asked: <span className="text-foreground normal-case">{entry.question}</span>
            </p>
            <AssistantCard response={entry.response} />
          </div>
        ))}

        {overviewQuery.isError ? (
          <p role="alert" className="text-sm text-destructive">
            Could not load live summary. Ensure your account has the ADMIN role.
          </p>
        ) : overviewQuery.data ? (
          <AssistantCard response={overviewQuery.data} />
        ) : null}
      </div>
    </section>
  )
}

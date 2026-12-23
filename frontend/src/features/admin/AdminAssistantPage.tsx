import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, BookOpen, Bot, Loader2, Pencil, Plus, Send, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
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

interface KnowledgeDoc {
  id: string
  title: string
  category: KnowledgeCategory
  content: string
  tags: string | null
  is_published: boolean
  created_at: string
  updated_at: string
}

type KnowledgeCategory = 'SOP' | 'PRODUCT_GUIDE' | 'WARRANTY' | 'POLICY' | 'SUPPLIER' | 'FAQ' | 'OTHER'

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

const KNOWLEDGE_CATEGORIES: KnowledgeCategory[] = [
  'SOP',
  'PRODUCT_GUIDE',
  'WARRANTY',
  'POLICY',
  'SUPPLIER',
  'FAQ',
  'OTHER',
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
                  <p className="whitespace-pre-line text-xs text-muted-foreground">{r.subtitle}</p>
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
  const qc = useQueryClient()
  const [tab, setTab] = useState<'ask' | 'knowledge'>('ask')

  const [input, setInput] = useState('')
  const [entries, setEntries] = useState<ChatEntry[]>([])
  const [error, setError] = useState<string | null>(null)

  const [editingId, setEditingId] = useState<string | null>(null)
  const [docTitle, setDocTitle] = useState('')
  const [docCategory, setDocCategory] = useState<KnowledgeCategory>('SOP')
  const [docTags, setDocTags] = useState('')
  const [docContent, setDocContent] = useState('')
  const [docPublished, setDocPublished] = useState(true)
  const [docError, setDocError] = useState<string | null>(null)

  const overviewQuery = useQuery({
    queryKey: ['admin-assistant-overview'],
    queryFn: ({ signal }) =>
      apiRequest<AssistantResponse>('/admin/assistant/overview', { authenticated: true, signal }),
    retry: false,
  })

  const docsQuery = useQuery({
    queryKey: ['admin-knowledge-docs'],
    queryFn: ({ signal }) =>
      apiRequest<KnowledgeDoc[]>('/admin/assistant/knowledge', { authenticated: true, signal }),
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

  const saveDocMut = useMutation({
    mutationFn: () => {
      const body = {
        title: docTitle.trim(),
        category: docCategory,
        tags: docTags.trim() || null,
        content: docContent.trim(),
        is_published: docPublished,
      }
      if (editingId) {
        return apiRequest<KnowledgeDoc>(`/admin/assistant/knowledge/${editingId}`, {
          method: 'PATCH',
          authenticated: true,
          body,
        })
      }
      return apiRequest<KnowledgeDoc>('/admin/assistant/knowledge', {
        method: 'POST',
        authenticated: true,
        body,
      })
    },
    onSuccess: async () => {
      setDocError(null)
      setEditingId(null)
      setDocTitle('')
      setDocCategory('SOP')
      setDocTags('')
      setDocContent('')
      setDocPublished(true)
      await qc.invalidateQueries({ queryKey: ['admin-knowledge-docs'] })
    },
    onError: (err) => setDocError(err instanceof Error ? err.message : 'Could not save note.'),
  })

  const deleteDocMut = useMutation({
    mutationFn: (id: string) =>
      apiRequest<void>(`/admin/assistant/knowledge/${id}`, {
        method: 'DELETE',
        authenticated: true,
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['admin-knowledge-docs'] }),
  })

  const send = (message: string) => {
    const trimmed = message.trim()
    if (!trimmed || askMut.isPending) return
    askMut.mutate(trimmed)
  }

  const startEdit = (doc: KnowledgeDoc) => {
    setEditingId(doc.id)
    setDocTitle(doc.title)
    setDocCategory(doc.category)
    setDocTags(doc.tags ?? '')
    setDocContent(doc.content)
    setDocPublished(doc.is_published)
    setDocError(null)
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
        <Badge variant="outline">PostgreSQL FTS • Free Tier • Zero External API</Badge>
      </div>
      <p className="mt-1 text-sm text-muted-foreground">
        Live reports update automatically from PostgreSQL. Add your own SOPs, warranty rules, and
        shop notes under <strong>Knowledge Base</strong> so the assistant can search them immediately.
      </p>

      <div className="mt-6 flex gap-2">
        <Button variant={tab === 'ask' ? 'default' : 'outline'} onClick={() => setTab('ask')}>
          <Bot className="size-4" aria-hidden="true" />
          Ask Assistant
        </Button>
        <Button
          variant={tab === 'knowledge' ? 'default' : 'outline'}
          onClick={() => setTab('knowledge')}
        >
          <BookOpen className="size-4" aria-hidden="true" />
          Knowledge Base ({docsQuery.data?.length ?? 0})
        </Button>
      </div>

      {tab === 'ask' ? (
        <>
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
                  placeholder='Ask e.g. "low stock items", "find charger", or search your saved SOP notes'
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
        </>
      ) : (
        <div className="mt-6 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">
                {editingId ? 'Edit Internal Note / SOP' : 'Add Internal Note / SOP'}
              </CardTitle>
              <CardDescription>
                Published notes are indexed automatically by PostgreSQL Full-Text Search (zero external API).
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form
                className="space-y-4"
                onSubmit={(e) => {
                  e.preventDefault()
                  if (docTitle.trim().length < 3 || docContent.trim().length < 10) {
                    setDocError('Title (min 3 chars) and content (min 10 chars) are required.')
                    return
                  }
                  setDocError(null)
                  saveDocMut.mutate()
                }}
              >
                {docError ? (
                  <p role="alert" className="text-sm text-destructive">
                    {docError}
                  </p>
                ) : null}

                <div className="grid gap-3 sm:grid-cols-3">
                  <Input
                    className="sm:col-span-2"
                    placeholder="Title (e.g., Tempered Glass Warranty Policy)"
                    value={docTitle}
                    onChange={(e) => setDocTitle(e.target.value)}
                    required
                  />
                  <select
                    aria-label="Category"
                    value={docCategory}
                    onChange={(e) => setDocCategory(e.target.value as KnowledgeCategory)}
                    className="h-9 rounded-md border border-border bg-background px-2.5 text-sm"
                  >
                    {KNOWLEDGE_CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c.replace('_', ' ')}</option>
                    ))}
                  </select>
                </div>

                <Input
                  placeholder="Tags (optional, e.g., warranty, screen, supplier)"
                  value={docTags}
                  onChange={(e) => setDocTags(e.target.value)}
                />

                <textarea
                  rows={4}
                  required
                  minLength={10}
                  placeholder="Write your internal instruction, policy, pricing note, or SOP here…"
                  value={docContent}
                  onChange={(e) => setDocContent(e.target.value)}
                  className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />

                <div className="flex flex-wrap items-center justify-between gap-3">
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={docPublished}
                      onChange={(e) => setDocPublished(e.target.checked)}
                    />
                    Published (searchable by assistant)
                  </label>
                  <div className="flex gap-2">
                    {editingId ? (
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => {
                          setEditingId(null)
                          setDocTitle('')
                          setDocTags('')
                          setDocContent('')
                          setDocPublished(true)
                        }}
                      >
                        Cancel
                      </Button>
                    ) : null}
                    <Button type="submit" disabled={saveDocMut.isPending}>
                      <Plus className="size-4" aria-hidden="true" />
                      <span>{editingId ? 'Save Changes' : 'Save Note'}</span>
                    </Button>
                  </div>
                </div>
              </form>
            </CardContent>
          </Card>

          <div className="space-y-3">
            {docsQuery.data?.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No internal notes yet. Add your first SOP, warranty rule, or supplier guide above.
              </p>
            ) : (
              docsQuery.data?.map((doc) => (
                <Card key={doc.id}>
                  <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <CardTitle className="text-base">{doc.title}</CardTitle>
                        <Badge variant="outline">{doc.category.replace('_', ' ')}</Badge>
                        {!doc.is_published ? <Badge variant="secondary">Draft</Badge> : null}
                      </div>
                      <div className="flex gap-1">
                        <Button size="sm" variant="outline" onClick={() => startEdit(doc)}>
                          <Pencil className="size-3.5" aria-hidden="true" />
                          Edit
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          aria-label={`Delete ${doc.title}`}
                          onClick={() => deleteDocMut.mutate(doc.id)}
                        >
                          <Trash2 className="size-3.5 text-destructive" aria-hidden="true" />
                        </Button>
                      </div>
                    </div>
                    {doc.tags ? (
                      <CardDescription className="text-xs">Tags: {doc.tags}</CardDescription>
                    ) : null}
                  </CardHeader>
                  <CardContent>
                    <p className="whitespace-pre-line text-sm text-muted-foreground">{doc.content}</p>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </div>
      )}
    </section>
  )
}

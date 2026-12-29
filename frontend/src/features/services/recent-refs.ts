export interface RecentReference {
  ref: string
  kind: 'order' | 'repair' | 'cctv'
  label: string
  createdAt: string
}

const STORAGE_KEY = 'hitech_recent_refs'
const MAX_ITEMS = 8

/**
 * Stores ONLY non-sensitive reference numbers on the customer's own device
 * (no phone number, email, or address) so they can quickly prefill /track.
 */
export function loadRecentReferences(): RecentReference[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed
      .filter(
        (item): item is RecentReference =>
          typeof item?.ref === 'string' &&
          typeof item?.kind === 'string' &&
          typeof item?.label === 'string' &&
          typeof item?.createdAt === 'string'
      )
      .slice(0, MAX_ITEMS)
  } catch {
    return []
  }
}

export function saveRecentReference(entry: Omit<RecentReference, 'createdAt'>): void {
  try {
    const existing = loadRecentReferences().filter((item) => item.ref !== entry.ref)
    const next: RecentReference[] = [
      { ...entry, createdAt: new Date().toISOString() },
      ...existing,
    ].slice(0, MAX_ITEMS)
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // Ignore storage quota or private-browsing errors cleanly.
  }
}

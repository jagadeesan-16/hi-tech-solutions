import { useSyncExternalStore } from 'react'

export interface OrderBagItem {
  product_id: string
  name: string
  sku: string
  price_paise: number
  image_url: string | null
  quantity: number
}

const STORAGE_KEY = 'hitech_multi_order_bag'
const MAX_LINES = 20
const MAX_QTY = 50

const listeners = new Set<() => void>()
let memoryItems: OrderBagItem[] | null = null

function readInitial(): OrderBagItem[] {
  if (memoryItems !== null) return memoryItems
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY)
    if (!raw) {
      memoryItems = []
      return memoryItems
    }
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) {
      memoryItems = []
      return memoryItems
    }
    memoryItems = parsed
      .filter(
        (x): x is OrderBagItem =>
          typeof x?.product_id === 'string' &&
          typeof x?.name === 'string' &&
          typeof x?.sku === 'string' &&
          typeof x?.price_paise === 'number' &&
          typeof x?.quantity === 'number' &&
          x.quantity >= 1
      )
      .slice(0, MAX_LINES)
  } catch {
    memoryItems = []
  }
  return memoryItems
}

function commit(next: OrderBagItem[]) {
  memoryItems = next
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // Ignore sessionStorage errors cleanly.
  }
  for (const listener of listeners) listener()
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function addToOrderBag(item: Omit<OrderBagItem, 'quantity'>, quantity = 1): void {
  const current = readInitial()
  const idx = current.findIndex((i) => i.product_id === item.product_id)
  if (idx >= 0) {
    const updated = [...current]
    updated[idx] = {
      ...updated[idx],
      quantity: Math.min(MAX_QTY, updated[idx].quantity + Math.max(1, quantity)),
    }
    commit(updated)
    return
  }
  if (current.length >= MAX_LINES) return
  commit([...current, { ...item, quantity: Math.min(MAX_QTY, Math.max(1, quantity)) }])
}

export function updateOrderBagQty(productId: string, quantity: number): void {
  const current = readInitial()
  if (quantity <= 0) {
    commit(current.filter((i) => i.product_id !== productId))
    return
  }
  commit(
    current.map((i) =>
      i.product_id === productId ? { ...i, quantity: Math.min(MAX_QTY, quantity) } : i
    )
  )
}

export function removeFromOrderBag(productId: string): void {
  commit(readInitial().filter((i) => i.product_id !== productId))
}

export function clearOrderBag(): void {
  commit([])
}

export function useOrderBag(): OrderBagItem[] {
  return useSyncExternalStore(subscribe, readInitial, () => [])
}

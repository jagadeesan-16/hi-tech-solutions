import { beforeEach, describe, expect, it } from 'vitest'
import {
  addToOrderBag,
  clearOrderBag,
  removeFromOrderBag,
  updateOrderBagQty,
  useOrderBag,
} from './order-bag'
import { renderHook, act } from '@testing-library/react'

describe('order-bag cart state integrity', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
    clearOrderBag()
  })

  it('merges duplicate additions, caps qty at 50, caps lines at 20, and updates cleanly', () => {
    const { result } = renderHook(() => useOrderBag())
    expect(result.current).toHaveLength(0)

    act(() => {
      addToOrderBag(
        { product_id: 'p1', name: 'Cable', sku: 'C1', price_paise: 39900, image_url: null },
        2
      )
      // Adding the same product again merges quantity instead of creating duplicate row
      addToOrderBag(
        { product_id: 'p1', name: 'Cable', sku: 'C1', price_paise: 39900, image_url: null },
        3
      )
    })
    expect(result.current).toHaveLength(1)
    expect(result.current[0].quantity).toBe(5)

    // Quantity cap enforced at 50
    act(() => {
      updateOrderBagQty('p1', 99)
    })
    expect(result.current[0].quantity).toBe(50)

    // Max 20 distinct product lines enforced
    act(() => {
      for (let i = 2; i <= 25; i += 1) {
        addToOrderBag(
          { product_id: `p${i}`, name: `Item ${i}`, sku: `S${i}`, price_paise: 10000, image_url: null },
          1
        )
      }
    })
    expect(result.current).toHaveLength(20)

    // Setting qty to 0 removes item cleanly
    act(() => {
      updateOrderBagQty('p2', 0)
      removeFromOrderBag('p3')
    })
    expect(result.current).toHaveLength(18)

    // Clear resets cart completely
    act(() => {
      clearOrderBag()
    })
    expect(result.current).toHaveLength(0)
  })
})

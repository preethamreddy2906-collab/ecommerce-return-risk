import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { getCustomerProfiles } from '../api/client'
import type { CartLine, CustomerProfile, PlacedOrder, Product } from '../types/api'

interface Ctx {
  lines: CartLine[]
  count: number
  subtotal: number
  add: (p: Product, q?: number) => void
  setQty: (id: string, q: number) => void
  clear: () => void
  orders: PlacedOrder[]
  record: (o: PlacedOrder) => void
  profiles: CustomerProfile[]
  activeProfile: CustomerProfile | null
  setActiveProfile: (p: CustomerProfile) => void
  refreshProfiles: () => Promise<void>
}

const C = createContext<Ctx | null>(null)
export const useCart = () => { const c = useContext(C); if (!c) throw new Error('CartProvider missing'); return c }

const PROFILE_KEY = 'merchantiq_active_profile_id'

export function CartProvider({ children }: { children: ReactNode }) {
  const [lines, setLines] = useState<CartLine[]>([])
  const [orders, setOrders] = useState<PlacedOrder[]>([])
  const [profiles, setProfiles] = useState<CustomerProfile[]>([])
  const [activeId, setActiveId] = useState<string>(() => localStorage.getItem(PROFILE_KEY) ?? '')

  const refreshProfiles = useCallback(async () => {
    try {
      const list = await getCustomerProfiles()
      setProfiles(list)
      if (list.length > 0) {
        setActiveId(prev => (prev && list.some(p => p.id === prev) ? prev : list[0].id))
      }
    } catch {
      // ignore if backend unavailable
    }
  }, [])

  useEffect(() => {
    void refreshProfiles()
  }, [refreshProfiles])

  const activeProfile = useMemo(
    () => profiles.find(p => p.id === activeId) ?? profiles[0] ?? null,
    [profiles, activeId]
  )

  const setActiveProfile = useCallback((p: CustomerProfile) => {
    setActiveId(p.id)
    localStorage.setItem(PROFILE_KEY, p.id)
  }, [])

  const v = useMemo<Ctx>(() => ({
    lines,
    orders,
    count: lines.reduce((s, l) => s + l.quantity, 0),
    subtotal: lines.reduce((s, l) => s + l.quantity * l.product.price, 0),
    add: (p, q = 1) => setLines(ls => ls.some(l => l.product.id === p.id) ? ls.map(l => l.product.id === p.id ? { ...l, quantity: l.quantity + q } : l) : [...ls, { product: p, quantity: q }]),
    setQty: (id, q) => setLines(ls => q <= 0 ? ls.filter(l => l.product.id !== id) : ls.map(l => l.product.id === id ? { ...l, quantity: q } : l)),
    clear: () => setLines([]),
    record: o => setOrders(os => [o, ...os]),
    profiles,
    activeProfile,
    setActiveProfile,
    refreshProfiles,
  }), [lines, orders, profiles, activeProfile, setActiveProfile, refreshProfiles])

  return <C.Provider value={v}>{children}</C.Provider>
}

import type { AgentResponse, Customer, CustomerHistory, CustomerProfile, OrderShippingResponse, ShipmentTracking, UserOrder, WeeklyReport, DashboardAnalytics, Order, OrderInput, MerchantOrder, Product, ProductStat, RiskPrediction } from '../types/api'
import { mockAgent, mockCustomers, mockReport, mockDashboard, mockOrders, mockProducts } from '../mock/data'

const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const USE_MOCK_FALLBACK = false

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json() as Promise<T>
}
async function withFallback<T>(call: () => Promise<T>, fallback: () => T): Promise<T> {
  try { return await call() } catch (e) { if (USE_MOCK_FALLBACK) return fallback(); throw e }
}

// Adapter layer: map backend shapes to frontend types here, nowhere else.
export const getDashboardAnalytics = (range = 'Last 30 days') =>
  withFallback<DashboardAnalytics>(async () => {
    const data = await http<DashboardAnalytics>(`/analytics/dashboard?range=${encodeURIComponent(range)}`)
    return {
      kpis: data.kpis ?? [],
      series: (data.series ?? []).map(s => ({
        date: String(s.date),
        revenue: Number(s.revenue) || 0,
        orders: Number(s.orders) || 0,
        profit: Number(s.profit) || 0,
        returnRate: Number(s.returnRate) || 0,
      })),
      products: (data.products ?? []).map(p => ({
        id: String(p.id),
        name: p.name ?? 'Unknown',
        category: p.category ?? 'Unknown',
        brand: p.brand ?? 'Unknown',
        revenue: Number(p.revenue) || 0,
        orders: Number(p.orders) || 0,
        returnRate: Number(p.returnRate) || 0,
        profit: Number(p.profit) || 0,
        risk: p.risk ?? 'LOW',
        returnProbability: Number(p.returnProbability ?? p.returnRate) || 0,
        potentialLoss: Number(p.potentialLoss) || 0,
      })),
    }
  }, () => mockDashboard)

export const predictReturnRisk = (orderId: string) =>
  withFallback<RiskPrediction>(async () => {
    const res = await http<any>('/prediction/return-risk', {
      method: 'POST',
      body: JSON.stringify({ order_id: Number(orderId) }),
    })
    return {
      probability: Number(res.probability ?? res.returnProbability ?? 0),
      risk: res.risk ?? 'LOW',
    }
  }, () => ({ probability: 0.734, risk: 'HIGH' }))

export const askAIAnalyst = (question: string) =>
  withFallback<AgentResponse>(
    () => http('/agent/query', { method: 'POST', body: JSON.stringify({ question }) }),
    () => mockAgent(question)
  )

export const createOrder = (input: OrderInput) =>
  withFallback<Order>(
    () => http('/orders/', { method: 'POST', body: JSON.stringify(input) }),
    () => ({ id: `ORD-${Date.now().toString().slice(-6)}`, total: input.total, status: 'Processing', estimatedDelivery: '3–5 days' })
  )

export const getProducts = () =>
  withFallback<ProductStat[]>(
    async () => {
      const data = await http<any[]>('/products/')
      return data.map(p => ({
        id: String(p.id),
        name: p.name ?? 'Unknown',
        category: p.category ?? 'Unknown',
        brand: p.brand ?? 'Unknown',
        revenue: Number(p.revenue) || 0,
        orders: Number(p.orders) || 0,
        returnRate: Number(p.returnRate ?? p.returnrate ?? p.return_rate) || 0,
        profit: Number(p.profit ?? p.gross_profit) || 0,
        risk: p.risk ?? 'LOW',
      }))
    },
    () => []
  )

export const getShopProducts = () =>
  withFallback<Product[]>(
    async () => {
      const data = await http<any[]>('/products/')
      return data.map(p => {
        const orders = Number(p.orders) || 0
        const returnRate = Number(p.returnRate ?? p.returnrate ?? p.return_rate) || 0
        const rating = +(Math.max(3.5, Math.min(4.9, 4.7 - returnRate * 1.5))).toFixed(1)
        const popularity = Math.min(100, Math.max(20, orders * 10))
        return {
          id: String(p.id),
          name: p.name ?? 'Unknown',
          brand: p.brand ?? 'Unknown',
          category: p.category ?? 'Unknown',
          price: Number(p.price ?? p.retail_price) || 0,
          rating,
          description: `${p.brand ?? 'Brand'} ${p.name ?? 'item'} in ${p.category ?? 'General'}.`,
          returnRate,
          popularity,
          stock: 50,
        }
      })
    },
    () => mockProducts
  )

export const getOrders = () =>
  withFallback<MerchantOrder[]>(async () => {
    const data = await http<any[]>('/orders/')
    return data.map(o => ({
      id: String(o.id),
      customer: o.customer ?? 'Unknown',
      email: o.email ?? '',
      date: o.date ?? '',
      items: Array.isArray(o.items)
        ? o.items.map((it: any) => ({
            name: String(it.name ?? 'Item'),
            quantity: Number(it.quantity) || 1,
            price: Number(it.price) || 0,
          }))
        : [],
      revenue: Number(o.revenue) || 0,
      status: o.status ?? 'Processing',
      risk: o.risk ?? 'LOW',
      returnProbability: o.returnProbability != null ? Number(o.returnProbability) : null,
      customerReturnRate: Number(o.customerReturnRate ?? o.customer_return_rate) || 0,
      customerOrders: Number(o.customerOrders ?? o.customer_orders) || 0,
    }))
  }, () => mockOrders)

export const getCustomers = () =>
  withFallback<Customer[]>(async () => {
    const data = await http<any[]>('/users/')
    return data.map(u => ({
      id: String(u.id),
      name: u.name ?? 'Unknown',
      orders: Number(u.orders) || 0,
      revenue: Number(u.revenue) || 0,
      returnRate: Number(u.returnRate ?? u.return_rate) || 0,
      risk: u.risk ?? 'LOW',
      returningCustomer: Boolean(u.returningCustomer),
      favoriteCategories: Array.isArray(u.favoriteCategories) ? u.favoriteCategories : [],
      history: Array.isArray(u.history) ? u.history : [],
    }))
  }, () => mockCustomers)

export const getUserHistory = (userId: string) =>
  withFallback<CustomerHistory>(async () => {
    const data = await http<any>(`/users/${userId}`)
    return {
      favoriteCategories: Array.isArray(data.favoriteCategories) ? data.favoriteCategories : [],
      history: Array.isArray(data.history)
        ? data.history.map((h: any) => ({
            orderId: String(h.orderId),
            date: String(h.date),
            amount: Number(h.amount) || 0,
            returned: Boolean(h.returned),
          }))
        : [],
    }
  }, () => ({ favoriteCategories: [], history: [] }))

export const getWeeklyReport = () =>
  withFallback<WeeklyReport>(
    () => http<WeeklyReport>('/reports/weekly'),
    () => ({ ...mockReport, generatedAt: new Date().toISOString().slice(0, 10) })
  )

export const getCustomerProfiles = () =>
  withFallback<CustomerProfile[]>(
    () => http<CustomerProfile[]>('/users/profiles'),
    () => []
  )

export const getCustomerOrders = (userId: string) =>
  withFallback<UserOrder[]>(
    () => http<UserOrder[]>(`/orders/user/${userId}`),
    () => []
  )

export const getOrderShipping = (orderId: string) =>
  withFallback<OrderShippingResponse>(
    () => http<OrderShippingResponse>(`/shipping/order/${orderId}`),
    () => ({ order_id: Number(orderId), pickup_pincode: '110001', delivery_pincode: '560001', weight: 0.5, cod: 0, couriers: [] })
  )

export const trackOrderShipment = (orderId: string, awb?: string) =>
  withFallback<ShipmentTracking>(
    () => http<ShipmentTracking>(`/shipping/track/${orderId}${awb ? `?awb=${encodeURIComponent(awb)}` : ''}`),
    () => ({ order_id: Number(orderId), source: 'order_fulfillment', awb_code: null, courier_name: null, current_status: 'Processing', origin: null, destination: null, etd: null, track_url: null, activities: [] })
  )

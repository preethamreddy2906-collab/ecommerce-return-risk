import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  askAIAnalyst,
  createOrder,
  getCustomerOrders,
  getCustomerProfiles,
  getCustomers,
  getDashboardAnalytics,
  getOrders,
  getOrderShipping,
  getProducts,
  getShopProducts,
  getUserHistory,
  getWeeklyReport,
  predictReturnRisk,
  trackOrderShipment,
} from './api/client'
import type { OrderInput } from './types/api'

export const queryKeys = {
  dashboard: (range: string) => ['dashboard', range] as const,
  orders: ['orders'] as const,
  products: ['products'] as const,
  shopProducts: ['shopProducts'] as const,
  customers: ['customers'] as const,
  userHistory: (userId: string) => ['userHistory', userId] as const,
  weeklyReport: ['weeklyReport'] as const,
  customerProfiles: ['customerProfiles'] as const,
  customerOrders: (userId: string) => ['customerOrders', userId] as const,
  returnRisk: (orderId: string) => ['returnRisk', orderId] as const,
  orderShipping: (orderId: string) => ['orderShipping', orderId] as const,
  shipmentTracking: (orderId: string, awb?: string) => ['shipmentTracking', orderId, awb ?? ''] as const,
  aiAnalyst: (question: string) => ['aiAnalyst', question.trim().toLowerCase()] as const,
}

function toMessage(err: unknown): string | null {
  if (!err) return null
  return err instanceof Error ? err.message : String(err)
}

export function useDashboardAnalyticsQuery(range: string) {
  const q = useQuery({
    queryKey: queryKeys.dashboard(range),
    queryFn: () => getDashboardAnalytics(range),
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useOrdersQuery() {
  const q = useQuery({
    queryKey: queryKeys.orders,
    queryFn: getOrders,
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useProductsQuery() {
  const q = useQuery({
    queryKey: queryKeys.products,
    queryFn: getProducts,
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useShopProductsQuery() {
  const q = useQuery({
    queryKey: queryKeys.shopProducts,
    queryFn: getShopProducts,
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useCustomersQuery() {
  const q = useQuery({
    queryKey: queryKeys.customers,
    queryFn: getCustomers,
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useUserHistoryQuery(userId: string | null) {
  const q = useQuery({
    queryKey: queryKeys.userHistory(userId ?? ''),
    queryFn: () => getUserHistory(userId!),
    enabled: Boolean(userId),
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useWeeklyReportQuery() {
  const q = useQuery({
    queryKey: queryKeys.weeklyReport,
    queryFn: getWeeklyReport,
  })
  return {
    data: q.data ?? null,
    loading: q.isLoading,
    fetching: q.isFetching,
    error: toMessage(q.error),
    refetch: q.refetch,
  }
}

export function useCustomerProfilesQuery() {
  return useQuery({
    queryKey: queryKeys.customerProfiles,
    queryFn: getCustomerProfiles,
  })
}

export function useCustomerOrdersQuery(userId: string | undefined) {
  const q = useQuery({
    queryKey: queryKeys.customerOrders(userId ?? ''),
    queryFn: () => getCustomerOrders(userId!),
    enabled: Boolean(userId),
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useReturnRiskQuery(orderId: string) {
  const q = useQuery({
    queryKey: queryKeys.returnRisk(orderId),
    queryFn: () => predictReturnRisk(orderId),
    staleTime: 30 * 60 * 1000,
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useOrderShippingQuery(orderId: string) {
  const q = useQuery({
    queryKey: queryKeys.orderShipping(orderId),
    queryFn: () => getOrderShipping(orderId),
    staleTime: 10 * 60 * 1000,
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useShipmentTrackingQuery(orderId: string, awb?: string) {
  const q = useQuery({
    queryKey: queryKeys.shipmentTracking(orderId, awb),
    queryFn: () => trackOrderShipment(orderId, awb),
  })
  return { data: q.data ?? null, loading: q.isLoading, error: toMessage(q.error) }
}

export function useCreateOrderMutation() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (input: OrderInput) => createOrder(input),
    onSuccess: (_data, variables) => {
      void qc.invalidateQueries({ queryKey: queryKeys.orders })
      void qc.invalidateQueries({ queryKey: queryKeys.customerOrders(variables.customerId) })
      void qc.invalidateQueries({ queryKey: queryKeys.customerProfiles })
      void qc.invalidateQueries({ queryKey: queryKeys.customers })
      void qc.invalidateQueries({ queryKey: queryKeys.products })
      void qc.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}

export function useAskAIAnalyst() {
  const qc = useQueryClient()
  return (question: string) =>
    qc.fetchQuery({
      queryKey: queryKeys.aiAnalyst(question),
      queryFn: () => askAIAnalyst(question),
      staleTime: 10 * 60 * 1000,
    })
}

import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useCustomerOrdersQuery } from '../../hooks'
import { useCart } from '../../context/CartContext'
import { RiskBadge } from '../../components/ui/Badge'
import { Modal } from '../../components/ui/Modal'
import { ShipmentTrackerCard } from '../../components/orders/ShipmentTrackerCard'
import { ShipmentOptionsCard } from '../../components/orders/ShipmentOptionsCard'
import type { UserOrder } from '../../types/api'
import { inr } from '../../utils'

export default function Orders() {
  const { activeProfile } = useCart()
  const [selectedOrder, setSelectedOrder] = useState<UserOrder | null>(null)
  const { data: orders, loading, error } = useCustomerOrdersQuery(activeProfile?.id)

  return (
    <div className="space-y-6">
      {activeProfile && (
        <section className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-slate-200 bg-white p-4">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-semibold">{activeProfile.name}</h1>
              <RiskBadge risk={activeProfile.risk} />
            </div>
            <p className="text-sm text-slate-500">
              {activeProfile.city ? `${activeProfile.city}, ` : ''}{activeProfile.country} · {activeProfile.email}
            </p>
          </div>
          <dl className="flex gap-6 text-sm">
            <div><dt className="text-slate-500">Orders</dt><dd className="font-semibold tabular-nums">{activeProfile.orders}</dd></div>
            <div><dt className="text-slate-500">Total spend</dt><dd className="font-semibold tabular-nums">{inr(activeProfile.revenue)}</dd></div>
            <div><dt className="text-slate-500">Return rate</dt><dd className="font-semibold tabular-nums">{(activeProfile.returnRate * 100).toFixed(1)}%</dd></div>
          </dl>
        </section>
      )}

      <h2 className="text-2xl font-semibold">My orders</h2>
      {error && <p role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-700">Couldn't load orders: {error}</p>}
      {loading ? (
        <div className="h-40 animate-pulse rounded-lg bg-white" />
      ) : !orders || orders.length === 0 ? (
        <p className="py-12 text-center text-slate-500">
          No orders yet for this profile. <Link to="/shop" className="text-brand-600 underline">Start shopping</Link>
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">
              <tr>{['Order ID', 'Date', 'Items', 'Amount', 'Status', 'Predicted risk', 'Shipment'].map(h => <th key={h} className="px-4 py-2 font-medium">{h}</th>)}</tr>
            </thead>
            <tbody>
              {orders.map(o => (
                <tr key={o.id} className="border-b border-slate-100">
                  <td className="px-4 py-2 font-medium">{o.id}</td>
                  <td className="px-4 py-2">{new Date(o.date).toLocaleDateString('en-IN')}</td>
                  <td className="px-4 py-2">{o.items.map(l => `${l.name} ×${l.quantity}`).join(', ')}</td>
                  <td className="px-4 py-2 tabular-nums">{inr(o.total)}</td>
                  <td className="px-4 py-2">{o.status}</td>
                  <td className="px-4 py-2">
                    {o.risk ? (
                      <span className="inline-flex items-center gap-2">
                        <RiskBadge risk={o.risk} />
                        {o.returnProbability != null && <span className="text-xs text-slate-500">{(o.returnProbability * 100).toFixed(1)}%</span>}
                      </span>
                    ) : (
                      <span className="text-xs text-slate-400">Historical</span>
                    )}
                  </td>
                  <td className="px-4 py-2">
                    <button
                      type="button"
                      onClick={() => setSelectedOrder(o)}
                      className="text-xs font-medium text-brand-600 hover:underline"
                    >
                      Track &amp; options
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selectedOrder && (
        <Modal title={`Order ${selectedOrder.id}`} onClose={() => setSelectedOrder(null)}>
          <ShipmentTrackerCard orderId={selectedOrder.id} />
          <ShipmentOptionsCard orderId={selectedOrder.id} />
        </Modal>
      )}
    </div>
  )
}

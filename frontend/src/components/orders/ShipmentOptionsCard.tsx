import { Sparkles, Star, Truck } from 'lucide-react'
import { useOrderShippingQuery } from '../../hooks'

export function ShipmentOptionsCard({ orderId }: { orderId: string }) {
  const { data, loading, error } = useOrderShippingQuery(orderId)

  return (
    <section className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 text-left">
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <Truck size={15} className="text-brand-600" />
          <h3 className="text-sm font-semibold text-slate-900">
            Available shipping options{data ? ` (${data.couriers.length})` : ''}
          </h3>
        </div>
        {data && (
          <span className="text-xs text-slate-500">
            {data.pickup_pincode} → {data.delivery_pincode} · {data.weight} kg
          </span>
        )}
      </div>

      {loading ? (
        <div className="space-y-2">
          {[0, 1].map(i => (
            <div key={i} className="h-20 animate-pulse rounded-md bg-white" />
          ))}
        </div>
      ) : error ? (
        <p role="alert" className="text-xs text-red-700">
          Shipment options unavailable: {error}
        </p>
      ) : !data || data.couriers.length === 0 ? (
        <p className="text-xs text-slate-500">No courier options available for this route.</p>
      ) : (
        <ul className="space-y-2.5">
          {data.couriers.map(c => {
            const rec = c.is_shiprocket_recommended
            return (
              <li
                key={c.courier_id}
                className={`rounded-md border p-3 transition-colors ${
                  rec
                    ? 'border-brand-600 bg-indigo-50/75 shadow-sm ring-1 ring-brand-600/20'
                    : 'border-slate-200 bg-white'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-sm font-semibold text-slate-900">{c.courier_name}</span>
                      {rec && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-brand-600 px-2 py-0.5 text-[11px] font-medium text-white">
                          <Sparkles size={10} />
                          Recommended
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {c.is_surface ? 'Surface' : 'Air'} · {c.is_international ? 'International' : 'Domestic'} · Zone {c.zone || 'N/A'} · {c.charge_weight} kg
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-semibold tabular-nums text-slate-900">₹{Number(c.cost).toFixed(2)}</p>
                    <p className="flex items-center justify-end gap-0.5 text-xs text-slate-500">
                      <Star size={11} className="fill-amber-400 text-amber-400" />
                      {Number(c.courier_rating).toFixed(1)}
                    </p>
                  </div>
                </div>

                <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 border-t border-slate-200/70 pt-2 text-[11px] text-slate-600 sm:grid-cols-3">
                  <span>Delivery: <strong className="text-slate-800">{c.delivery_days} days</strong></span>
                  <span>ETA: <strong className="text-slate-800">{c.estimated_delivery}</strong></span>
                  <span>Freight: <strong className="text-slate-800">₹{Number(c.freight_charge).toFixed(2)}</strong></span>
                  <span>RTO charge: <strong className="text-slate-800">₹{Number(c.rto_charge).toFixed(2)}</strong></span>
                  <span>COD charge: <strong className="text-slate-800">₹{Number(c.cod_charges).toFixed(2)}</strong></span>
                  <span>Tracking: <strong className="text-slate-800">{c.realtime_tracking || 'Standard'}</strong></span>
                </div>

                <div className="mt-2 flex flex-wrap gap-1.5 text-[11px] text-slate-600">
                  <span className="rounded bg-slate-100 px-1.5 py-0.5">Del perf: {c.delivery_performance}/5</span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5">Pickup perf: {c.pickup_performance}/5</span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5">Track perf: {c.tracking_performance}/5</span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5">RTO perf: {c.rto_performance}/5</span>
                  <span className={`rounded px-1.5 py-0.5 ${c.cod_available ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'}`}>
                    {c.cod_available ? 'COD available' : 'Prepaid only'}
                  </span>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

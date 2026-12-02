import { useState } from 'react'
import { MapPin, Navigation, PackageCheck } from 'lucide-react'
import { useShipmentTrackingQuery } from '../../hooks'

export function ShipmentTrackerCard({ orderId }: { orderId: string }) {
  const [awbInput, setAwbInput] = useState('')
  const [awbQuery, setAwbQuery] = useState<string | undefined>(undefined)
  const { data, loading, error } = useShipmentTrackingQuery(orderId, awbQuery)

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-3.5 text-left">
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <Navigation size={15} className="text-brand-600" />
          <h3 className="text-sm font-semibold text-slate-900">Shipment tracker</h3>
        </div>
        {data && (
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
            {data.current_status}
          </span>
        )}
      </div>

      <form
        onSubmit={e => {
          e.preventDefault()
          setAwbQuery(awbInput.trim() || undefined)
        }}
        className="mb-3 flex gap-2"
      >
        <input
          value={awbInput}
          onChange={e => setAwbInput(e.target.value)}
          placeholder="Optional AWB code to track live"
          aria-label="AWB tracking code"
          className="flex-1 rounded border border-slate-300 px-2.5 py-1 text-xs"
        />
        <button
          type="submit"
          className="rounded bg-slate-800 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-700"
        >
          Track
        </button>
      </form>

      {loading ? (
        <div className="h-20 animate-pulse rounded bg-slate-100" />
      ) : error ? (
        <p role="alert" className="text-xs text-red-700">
          Tracking unavailable: {error}
        </p>
      ) : !data ? (
        <p className="text-xs text-slate-500">No tracking events found.</p>
      ) : (
        <div className="space-y-2.5 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 text-slate-500">
            <span className="flex items-center gap-1">
              <MapPin size={12} />
              {data.origin || 'Warehouse'} → {data.destination || 'Destination'}
            </span>
            {data.courier_name && (
              <span className="font-medium text-slate-700">
                {data.courier_name}{data.awb_code ? ` · AWB ${data.awb_code}` : ''}
              </span>
            )}
          </div>

          {data.etd && (
            <p className="flex items-center gap-1 text-emerald-700">
              <PackageCheck size={12} /> Estimated delivery: {data.etd}
            </p>
          )}

          {data.activities.length === 0 ? (
            <p className="text-slate-500">Awaiting first carrier scan.</p>
          ) : (
            <ol className="space-y-2 border-l-2 border-slate-200 pl-3">
              {data.activities.map((a, idx) => (
                <li key={idx} className="relative">
                  <span
                    className={`absolute -left-[17px] top-1 h-2 w-2 rounded-full ${
                      idx === 0 ? 'bg-brand-600' : 'bg-slate-300'
                    }`}
                  />
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="font-medium text-slate-800">{a.status || 'Update'}</span>
                    {a.date && (
                      <span className="text-[11px] text-slate-400">
                        {new Date(a.date).toLocaleDateString('en-IN')}
                      </span>
                    )}
                  </div>
                  {a.activity && <p className="text-slate-600">{a.activity}</p>}
                  {a.location && <p className="text-[11px] text-slate-400">{a.location}</p>}
                </li>
              ))}
            </ol>
          )}

          {data.track_url && (
            <a
              href={data.track_url}
              target="_blank"
              rel="noreferrer"
              className="inline-block text-xs font-medium text-brand-600 hover:underline"
            >
              Open carrier tracking link
            </a>
          )}
        </div>
      )}
    </section>
  )
}

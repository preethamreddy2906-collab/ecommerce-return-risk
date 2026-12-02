import { useMemo, useState } from 'react'
import { useCustomersQuery, useUserHistoryQuery } from '../../hooks'
import { RiskBadge } from '../../components/ui/Badge'
import { Modal } from '../../components/ui/Modal'
import type { Customer } from '../../types/api'
import { inr } from '../../utils'

const PAGE = 15

export default function Customers() {
  const { data, loading, error } = useCustomersQuery()

  const [search, setSearch] = useState('')
  const [riskFilter, setRiskFilter] = useState('All')
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState<Customer | null>(null)
  const historyQuery = useUserHistoryQuery(selected?.id ?? null)
  const open = selected
    ? {
        ...selected,
        favoriteCategories: historyQuery.data?.favoriteCategories ?? selected.favoriteCategories,
        history: historyQuery.data?.history ?? selected.history,
      }
    : null
  const historyLoading = historyQuery.loading

  const filtered = useMemo(
    () =>
      (data ?? []).filter(
        c =>
          (riskFilter === 'All' || c.risk === riskFilter) &&
          (!search.trim() || c.name.toLowerCase().includes(search.trim().toLowerCase()))
      ),
    [data, riskFilter, search]
  )
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE))
  const view = filtered.slice(page * PAGE, page * PAGE + PAGE)

  const n = data?.length ?? 0

  const orders =
    data?.reduce((s, c) => s + c.orders, 0) ?? 0

  const rev =
    data?.reduce((s, c) => s + c.revenue, 0) ?? 0

  const stats = n
    ? [
        [
          'Total customers',
          String(n)
        ],
        [
          'Returning customers',
          String(
            data!.filter(c => c.returningCustomer).length
          )
        ],
        [
          'Avg customer value',
          inr(Math.round(rev / n))
        ],
        [
          'Avg order value',
          orders > 0
            ? inr(Math.round(rev / orders))
            : '$0'
        ],
        [
          'Customer return rate',
          orders > 0
            ? `${(
                data!.reduce(
                  (s, c) =>
                    s + c.returnRate * c.orders,
                  0
                ) /
                orders *
                100
              ).toFixed(1)}%`
            : '0%'
        ]
      ]
    : []

  const handleCustomerClick = (customer: Customer) => {
    setSelected(customer)
  }

  return (
    <div className="space-y-6">

      {/* PAGE HEADER */}
      <div>
        <h1 className="text-2xl font-semibold">
          Customers
        </h1>

        <p className="text-slate-500">
          Who buys, how much, and who returns.
        </p>
      </div>


      {/* ERROR */}
      {error && (
        <p
          role="alert"
          className="rounded-md bg-red-50 p-3 text-sm text-red-700"
        >
          Couldn't load customers: {error}
        </p>
      )}


      {/* STAT CARDS */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">

        {loading
          ? [0, 1, 2, 3, 4].map(i => (
              <div
                key={i}
                className="h-20 animate-pulse rounded-lg bg-white"
              />
            ))
          : stats.map(([k, v]) => (
              <div
                key={k}
                className="rounded-lg border border-slate-200 bg-white p-4"
              >
                <p className="text-sm text-slate-500">
                  {k}
                </p>

                <p className="text-xl font-semibold tabular-nums">
                  {v}
                </p>
              </div>
            ))}
      </div>


      {/* FILTERS */}
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="search"
          aria-label="Search customers"
          placeholder="Search customer name…"
          value={search}
          onChange={e => {
            setSearch(e.target.value)
            setPage(0)
          }}
          className="w-64 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
        />
        <select
          aria-label="Risk filter"
          value={riskFilter}
          onChange={e => {
            setRiskFilter(e.target.value)
            setPage(0)
          }}
          className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
        >
          {['All', 'LOW', 'MEDIUM', 'HIGH'].map(r => (
            <option key={r} value={r}>
              {r === 'All' ? 'All risk levels' : `${r} risk`}
            </option>
          ))}
        </select>
      </div>

      {/* CUSTOMER TABLE */}
      <div className="overflow-x-auto rounded-xl border border-slate-200/80 bg-white shadow-sm">

        <table className="w-full text-left text-sm">

          <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">

            <tr>
              {[
                'Customer',
                'Orders',
                'Revenue',
                'AOV',
                'Return rate',
                'Risk'
              ].map(h => (
                <th
                  key={h}
                  className="px-4 py-2 font-medium"
                >
                  {h}
                </th>
              ))}
            </tr>

          </thead>


          <tbody>

            {view.map(c => (
              <tr
                key={c.id}
                tabIndex={0}

                onClick={() =>
                  handleCustomerClick(c)
                }

                onKeyDown={e => {
                  if (e.key === 'Enter') {
                    handleCustomerClick(c)
                  }
                }}

                className="cursor-pointer border-b border-slate-100 hover:bg-slate-50"
              >

                {/* CUSTOMER */}
                <td className="px-4 py-2 font-medium">
                  {c.name}
                </td>


                {/* ORDERS */}
                <td className="px-4 py-2">
                  {c.orders}
                </td>


                {/* REVENUE */}
                <td className="px-4 py-2 tabular-nums">
                  {inr(c.revenue)}
                </td>


                {/* AOV */}
                <td className="px-4 py-2 tabular-nums">
                  {c.orders > 0
                    ? inr(
                        Math.round(
                          c.revenue / c.orders
                        )
                      )
                    : '$0'}
                </td>


                {/* RETURN RATE */}
                <td className="px-4 py-2">
                  {(c.returnRate * 100).toFixed(0)}%
                </td>


                {/* RISK */}
                <td className="px-4 py-2">
                  <RiskBadge risk={c.risk} />
                </td>

              </tr>
            ))}

          </tbody>

        </table>

      </div>

      <div className="flex items-center justify-between text-sm">
        <span className="text-slate-500">
          Showing {filtered.length === 0 ? 0 : page * PAGE + 1}–{Math.min((page + 1) * PAGE, filtered.length)} of {filtered.length} customers
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={page === 0}
            onClick={() => setPage(p => p - 1)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1 disabled:opacity-40"
          >
            Previous
          </button>
          <span className="text-slate-500">
            Page {page + 1} of {pages}
          </span>
          <button
            type="button"
            disabled={page >= pages - 1}
            onClick={() => setPage(p => p + 1)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>


      {/* CUSTOMER DETAILS MODAL */}

      {open && (
        <Modal
          title={open.name}
          onClose={() => {
            setSelected(null)
          }}
        >

          {/* CUSTOMER SUMMARY */}

          <dl className="grid grid-cols-3 gap-3 text-sm">

            <div>
              <dt className="text-slate-500">
                Total spending
              </dt>

              <dd className="font-medium">
                {inr(open.revenue)}
              </dd>
            </div>


            <div>
              <dt className="text-slate-500">
                Orders
              </dt>

              <dd className="font-medium">
                {open.orders}
              </dd>
            </div>


            <div>
              <dt className="text-slate-500">
                Return rate
              </dt>

              <dd className="font-medium">
                {(open.returnRate * 100).toFixed(0)}%
              </dd>
            </div>

          </dl>


          {/* RISK */}

          <div className="flex items-center gap-2 text-sm">

            <span className="text-slate-500">
              Risk:
            </span>

            <RiskBadge risk={open.risk} />

          </div>


          {/* FAVORITE CATEGORIES */}

          <p className="text-sm">

            <span className="text-slate-500">
              Favorite categories:{' '}
            </span>

            {historyLoading ? (
              'Loading...'
            ) : open.favoriteCategories.length > 0 ? (
              open.favoriteCategories.join(', ')
            ) : (
              'No data'
            )}

          </p>


          {/* PURCHASE HISTORY */}

          <h3 className="text-sm font-semibold">
            Recent purchases
          </h3>


          {historyLoading ? (

            <div className="py-4 text-sm text-slate-500">
              Loading purchase history...
            </div>

          ) : open.history.length === 0 ? (

            <div className="py-4 text-sm text-slate-500">
              No purchases found.
            </div>

          ) : (

            <ul className="divide-y divide-slate-100 text-sm">

              {open.history.map((h, idx) => (

                <li
                  key={`${h.orderId}-${idx}`}
                  className="flex justify-between py-1.5"
                >

                  <span>
                    {h.orderId}
                    {' · '}
                    {new Date(
                      h.date
                    ).toLocaleDateString('en-IN')}
                  </span>


                  <span>

                    {inr(h.amount)}

                    {h.returned && (
                      <span className="ml-2 text-red-600">
                        Returned
                      </span>
                    )}

                  </span>

                </li>

              ))}

            </ul>

          )}

        </Modal>
      )}

    </div>
  )
}

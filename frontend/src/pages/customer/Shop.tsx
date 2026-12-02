import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ShoppingBag, Sparkles, Star } from 'lucide-react'
import { useShopProductsQuery } from '../../hooks'
import { useCart } from '../../context/CartContext'
import { ProductImage } from '../../components/products/ProductImage'
import { inr } from '../../utils'

const PAGE = 12

export default function Shop() {
  const { data, loading, error } = useShopProductsQuery(); const { add } = useCart()
  const [q, setQ] = useState(''); const [cat, setCat] = useState('All'); const [max, setMax] = useState(1000); const [sort, setSort] = useState('popular'); const [page, setPage] = useState(0)
  const cats = ['All', ...Array.from(new Set(data?.map(p => p.category) ?? []))]
  const list = useMemo(() => (data ?? []).filter(p => (cat === 'All' || p.category === cat) && p.price <= max && `${p.name} ${p.brand}`.toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => sort === 'low' ? a.price - b.price : sort === 'high' ? b.price - a.price : b.popularity - a.popularity), [data, q, cat, max, sort])
  const pages = Math.max(1, Math.ceil(list.length / PAGE))
  const view = list.slice(page * PAGE, page * PAGE + PAGE)
  const field = 'rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-brand-600 focus:outline-none'
  return (<div className="space-y-6">
    <section className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-navy-900 via-[#162447] to-indigo-950 p-8 text-white shadow-lg md:p-10">
      <div className="relative z-10 max-w-2xl space-y-2">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-indigo-200 ring-1 ring-white/15">
          <Sparkles size={12} /> Live Catalog · Real-Time Return Intelligence
        </span>
        <h1 className="text-3xl font-semibold tracking-tight md:text-4xl">Shop smarter. Discover better products.</h1>
        <p className="text-sm text-slate-300 md:text-base">Browse the live store catalog across apparel, outerwear, footwear, and accessories.</p>
      </div>
    </section>
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200/80 bg-white p-3 shadow-sm">
      <input aria-label="Search products" placeholder="Search products or brands…" value={q} onChange={e => { setQ(e.target.value); setPage(0) }} className={`${field} w-full sm:w-64`} />
      <select aria-label="Category" value={cat} onChange={e => { setCat(e.target.value); setPage(0) }} className={field}>{cats.map(c => <option key={c}>{c}</option>)}</select>
      <select aria-label="Maximum price" value={max} onChange={e => { setMax(+e.target.value); setPage(0) }} className={field}>{[50, 200, 1000].map(v => <option key={v} value={v}>Up to {inr(v)}</option>)}</select>
      <select aria-label="Sort" value={sort} onChange={e => { setSort(e.target.value); setPage(0) }} className={field}><option value="popular">Most popular</option><option value="low">Price: low to high</option><option value="high">Price: high to low</option></select>
      <span className="ml-auto text-xs text-slate-500">{list.length} products</span>
    </div>
    {error && <p role="alert" className="text-red-700">Couldn't load products: {error}</p>}
    {loading ? <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2, 3, 4, 5].map(i => <div key={i} className="h-72 animate-pulse rounded-xl bg-white" />)}</div>
      : view.length === 0 ? <p className="py-12 text-center text-slate-500">No products match these filters. Try a higher price limit or clear the search.</p>
      : <>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{view.map(p => (
            <article key={p.id} className="group flex flex-col overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-sm transition-all hover:-translate-y-0.5 hover:shadow-md">
              <Link to={`/product/${p.id}`}><ProductImage name={p.name} id={p.id} /></Link>
              <div className="flex flex-1 flex-col justify-between space-y-3 p-4">
                <div>
                  <p className="text-xs font-medium text-slate-500">{p.brand} · {p.category}</p>
                  <Link to={`/product/${p.id}`} className="mt-0.5 line-clamp-2 font-medium text-slate-900 group-hover:text-brand-600">{p.name}</Link>
                </div>
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-lg font-semibold tabular-nums text-slate-900">{inr(p.price)}</span>
                    <span className="flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700"><Star size={12} className="fill-amber-400 text-amber-400" />{p.rating}</span>
                  </div>
                  <button onClick={() => add(p)} className="flex w-full items-center justify-center gap-2 rounded-lg bg-brand-600 py-2 text-sm font-medium text-white transition-colors hover:bg-brand-700">
                    <ShoppingBag size={15} /> Add to cart
                  </button>
                </div>
              </div>
            </article>))}
          </div>
          {pages > 1 && (
            <div className="flex items-center justify-between pt-2 text-sm">
              <span className="text-slate-500">Showing {page * PAGE + 1}–{Math.min((page + 1) * PAGE, list.length)} of {list.length}</span>
              <div className="flex items-center gap-2">
                <button type="button" disabled={page === 0} onClick={() => setPage(p => p - 1)} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 disabled:opacity-40">Previous</button>
                <span className="text-slate-500">Page {page + 1} of {pages}</span>
                <button type="button" disabled={page >= pages - 1} onClick={() => setPage(p => p + 1)} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 disabled:opacity-40">Next</button>
              </div>
            </div>
          )}
        </>}
  </div>)
}

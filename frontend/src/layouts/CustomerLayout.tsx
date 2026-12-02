import { Link, Outlet } from 'react-router-dom'
import { ShoppingCart, UserCheck } from 'lucide-react'
import { useCart } from '../context/CartContext'
import { RiskBadge } from '../components/ui/Badge'

export default function CustomerLayout() {
  const { count, profiles, activeProfile, setActiveProfile } = useCart()
  return (<div className="min-h-screen">
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-6 py-3">
      <Link to="/shop" className="font-semibold text-brand-600">MerchantIQ Store</Link>
      <div className="flex flex-wrap items-center gap-4 text-sm">
        {profiles.length > 0 && (
          <div className="flex items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1">
            <UserCheck size={15} className="text-slate-500" />
            <label htmlFor="customer-profile-select" className="sr-only">Active customer profile</label>
            <select
              id="customer-profile-select"
              value={activeProfile?.id ?? ''}
              onChange={e => {
                const found = profiles.find(p => p.id === e.target.value)
                if (found) setActiveProfile(found)
              }}
              className="bg-transparent text-xs font-medium text-slate-700 focus:outline-none"
            >
              {profiles.map(p => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.country} · {p.persona})
                </option>
              ))}
            </select>
            {activeProfile && <RiskBadge risk={activeProfile.risk} />}
          </div>
        )}
        <nav className="flex items-center gap-5">
          <Link to="/orders" className="hover:underline">My orders</Link>
          <Link to="/cart" aria-label={`Cart, ${count} items`} className="relative"><ShoppingCart size={18} />{count > 0 && <span className="absolute -right-2 -top-2 rounded-full bg-brand-600 px-1.5 text-xs text-white">{count}</span>}</Link>
          <Link to="/merchant" className="text-slate-500 hover:underline">Merchant view</Link>
        </nav>
      </div>
    </header><main className="mx-auto max-w-6xl p-6"><Outlet /></main></div>)
}

import { useState } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { BarChart3, ExternalLink, FileText, Menu, Package, ReceiptText, Sparkles, Users } from 'lucide-react'
const nav = [['/merchant', 'Overview', BarChart3], ['/merchant/orders', 'Orders', ReceiptText], ['/merchant/products', 'Products', Package],
  ['/merchant/customers', 'Customers', Users], ['/merchant/reports', 'Reports', FileText], ['/merchant/ai-analyst', 'AI Analyst', Sparkles]] as const
export default function MerchantLayout() {
  const [open, setOpen] = useState(false)
  return (
    <div className="min-h-screen bg-slate-50/80 lg:pl-64">
      <aside className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col bg-gradient-to-b from-navy-900 to-[#0b1222] text-slate-300 shadow-xl transition-transform lg:translate-x-0 ${open ? '' : '-translate-x-full'}`}>
        <div className="border-b border-white/10 px-5 py-5">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-brand-600 text-xs font-bold text-white shadow-sm">M</span>
            <p className="text-lg font-semibold tracking-tight text-white">MerchantIQ</p>
          </div>
          <p className="mt-1 text-xs text-slate-400">AI return intelligence &amp; analytics</p>
        </div>
        <nav className="flex-1 space-y-1 px-3 py-4">
          {nav.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === '/merchant'} onClick={() => setOpen(false)}
              className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${isActive ? 'bg-brand-600 text-white shadow-sm' : 'text-slate-300 hover:bg-white/5 hover:text-white'}`}>
              <Icon size={16} aria-hidden />{label}</NavLink>))}
        </nav>
        <div className="space-y-1 border-t border-white/10 p-3 text-sm">
          <Link to="/shop" className="flex items-center justify-between rounded-lg px-3 py-2 text-slate-300 transition-colors hover:bg-white/5 hover:text-white">
            <span>Customer Storefront</span>
            <ExternalLink size={14} aria-hidden />
          </Link>
          <p className="px-3 pt-1 text-xs text-slate-500">Merchant · Admin</p>
        </div>
      </aside>
      <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
        <button aria-label="Open menu" onClick={() => setOpen(o => !o)}><Menu size={20} /></button><span className="font-semibold">MerchantIQ</span></header>
      <main className="mx-auto max-w-7xl p-4 lg:p-8"><Outlet /></main>
    </div>)
}

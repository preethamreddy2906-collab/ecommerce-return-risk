import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import type { Kpi } from '../../types/api'
export function KpiCard({ k }: { k: Kpi }) {
  const good = k.invertGood ? k.change < 0 : k.change > 0
  const Icon = k.change >= 0 ? ArrowUpRight : ArrowDownRight
  return (
    <div className="rounded-xl border border-slate-200/80 bg-white p-4 shadow-sm transition-shadow hover:shadow-md">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{k.label}</p>
      <p className="mt-1.5 text-2xl font-semibold tabular-nums text-slate-900">{k.value}</p>
      <p className={`mt-1 flex items-center gap-1 text-xs font-medium ${good ? 'text-emerald-600' : 'text-red-600'}`}>
        <Icon size={14} aria-hidden />{Math.abs(k.change)}% <span className="font-normal text-slate-400">vs previous</span></p>
    </div>)
}
export const KpiSkeleton = () => <div className="h-[104px] animate-pulse rounded-xl border border-slate-200/80 bg-white" />

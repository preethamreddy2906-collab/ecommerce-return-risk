const tints = [
  'bg-gradient-to-br from-indigo-50 to-indigo-100/90 text-indigo-700',
  'bg-gradient-to-br from-sky-50 to-sky-100/90 text-sky-700',
  'bg-gradient-to-br from-emerald-50 to-emerald-100/90 text-emerald-700',
  'bg-gradient-to-br from-amber-50 to-amber-100/90 text-amber-700',
  'bg-gradient-to-br from-rose-50 to-rose-100/90 text-rose-700',
]
export function ProductImage({ name, id, large }: { name: string; id: string; large?: boolean }) {
  const words = name.trim().split(/\s+/)
  const initials = words.length >= 2 ? `${words[0][0]}${words[1][0]}`.toUpperCase() : name.slice(0, 2).toUpperCase()
  return (
    <div
      role="img"
      aria-label={name}
      className={`flex items-center justify-center font-semibold tracking-wider ${tints[Number(id.replace(/\D/g, '')) % tints.length]} ${large ? 'aspect-square rounded-xl text-6xl' : 'aspect-[4/3] rounded-t-xl text-3xl'}`}
    >
      {initials}
    </div>
  )
}

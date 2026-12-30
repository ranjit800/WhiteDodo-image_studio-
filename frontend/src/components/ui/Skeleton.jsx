import { useAdminTheme } from "../layout/AdminThemeContext"

export default function Skeleton({ className = "" }) {
  const adminTheme = useAdminTheme()
  const base = adminTheme ? "bg-admin-surface-sunken" : "bg-cream-100"
  return <div className={`animate-pulse rounded-md ${base} ${className}`} />
}

export function SkeletonStatCards({ count = 3 }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="space-y-2 p-1">
          <Skeleton className="h-3 w-16" />
          <Skeleton className="h-6 w-20" />
        </div>
      ))}
    </div>
  )
}

export function SkeletonTable({ rows = 5, columns = 4 }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, rowIndex) => (
        <div key={rowIndex} className="flex items-center gap-4">
          {Array.from({ length: columns }).map((_, colIndex) => (
            <Skeleton key={colIndex} className={`h-4 ${colIndex === 0 ? "w-1/4" : "flex-1"}`} />
          ))}
        </div>
      ))}
    </div>
  )
}

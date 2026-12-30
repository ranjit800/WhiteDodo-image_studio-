import { useAdminTheme } from "../layout/AdminThemeContext"

export default function Card({ className = "", children }) {
  const adminTheme = useAdminTheme()
  const base = adminTheme
    ? "rounded-2xl border border-admin-border bg-admin-surface p-5 shadow-sm"
    : "rounded-2xl border border-border-warm bg-surface p-5 shadow-sm"
  return <div className={`${base} ${className}`}>{children}</div>
}

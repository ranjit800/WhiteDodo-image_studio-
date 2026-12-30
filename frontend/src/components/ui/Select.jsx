import { useAdminTheme } from "../layout/AdminThemeContext"

export default function Select({ className = "", children, ...props }) {
  const adminTheme = useAdminTheme()
  const invalid = props["aria-invalid"] === true || props["aria-invalid"] === "true"
  const base = adminTheme
    ? "w-full rounded-lg border border-admin-border bg-admin-surface px-3 py-2 text-sm text-admin-ink focus:border-admin-accent focus:outline-none focus:ring-2 focus:ring-admin-accent-ring/40 disabled:opacity-50"
    : "w-full rounded-md border border-border-warm px-3 py-2 text-sm text-ink focus:border-ink focus:outline-none disabled:opacity-50"
  return (
    <select className={`${base} ${invalid ? "border-admin-danger focus:border-admin-danger focus:ring-admin-danger/30" : ""} ${className}`} {...props}>
      {children}
    </select>
  )
}

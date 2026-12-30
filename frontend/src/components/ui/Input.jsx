import { useAdminTheme } from "../layout/AdminThemeContext"

export default function Input({ className = "", ...props }) {
  const adminTheme = useAdminTheme()
  const invalid = props["aria-invalid"] === true || props["aria-invalid"] === "true"
  const base = adminTheme
    ? "w-full rounded-lg border border-admin-border bg-admin-surface px-3 py-2 text-sm text-admin-ink placeholder:text-admin-ink-faint focus:border-admin-accent focus:outline-none focus:ring-2 focus:ring-admin-accent-ring/40"
    : "w-full rounded-md border border-border-warm px-3 py-2 text-sm text-ink placeholder:text-ink-400 focus:border-ink focus:outline-none"
  const invalidClasses = invalid
    ? adminTheme
      ? "border-admin-danger focus:border-admin-danger focus:ring-admin-danger/30"
      : "border-coral-dark focus:border-coral-dark"
    : ""
  return <input className={`${base} ${invalidClasses} ${className}`} {...props} />
}

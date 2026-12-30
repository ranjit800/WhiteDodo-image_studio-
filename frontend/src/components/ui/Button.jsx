import { useAdminTheme } from "../layout/AdminThemeContext"

const WARM_VARIANTS = {
  primary: "rounded-full bg-ink text-cream hover:bg-ink-600 disabled:bg-ink-400",
  secondary:
    "rounded-full bg-surface text-ink border border-border-warm hover:bg-cream-100 disabled:text-ink-400",
  danger: "rounded-full bg-coral text-white hover:bg-coral-dark disabled:bg-coral/40",
  ghost: "rounded-full text-ink-600 hover:bg-cream-100 disabled:text-ink-400",
}

const ADMIN_VARIANTS = {
  primary: "rounded-full bg-admin-accent text-admin-accent-foreground hover:bg-admin-accent-strong disabled:opacity-40",
  secondary:
    "rounded-full bg-admin-surface text-admin-ink border border-admin-border hover:bg-admin-surface-sunken disabled:opacity-40",
  danger: "rounded-full bg-admin-danger text-white hover:opacity-90 disabled:opacity-40",
  ghost: "rounded-full text-admin-ink-muted hover:bg-admin-surface-sunken disabled:opacity-40",
}

export default function Button({
  variant = "primary",
  className = "",
  disabled,
  title,
  children,
  ...props
}) {
  const adminTheme = useAdminTheme()
  const variants = adminTheme ? ADMIN_VARIANTS : WARM_VARIANTS
  return (
    <button
      className={`inline-flex items-center justify-center gap-1.5 px-4 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      disabled={disabled}
      title={title}
      {...props}
    >
      {children}
    </button>
  )
}

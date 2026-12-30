import { createContext, useContext, useEffect, useState } from "react"

// Which numbered sections of a long page (the Work Lot page) are folded away. A page opts
// in by providing this context; without it every NumberedSection renders as it always has.
export const CollapsibleSectionsContext = createContext(null)

const readCollapsed = (storageKey) => {
  try {
    const stored = JSON.parse(window.localStorage.getItem(storageKey) || "[]")
    return new Set(Array.isArray(stored) ? stored.filter((id) => typeof id === "string") : [])
  } catch {
    // Storage unavailable (private mode, blocked): every section starts open.
    return new Set()
  }
}

// The collapsed section ids, remembered in this browser under `storageKey`.
export function useCollapsibleSectionsState(storageKey) {
  const [collapsed, setCollapsed] = useState(() => readCollapsed(storageKey))

  useEffect(() => {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify([...collapsed]))
    } catch {
      // The choice then lasts for this visit only.
    }
  }, [storageKey, collapsed])

  const toggle = (id) => setCollapsed((current) => {
    const next = new Set(current)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    return next
  })
  const expand = (id) => setCollapsed((current) => {
    if (!current.has(id)) return current
    const next = new Set(current)
    next.delete(id)
    return next
  })

  return { isCollapsed: (id) => collapsed.has(id), toggle, expand }
}

// `{ collapsed, toggle }` for one section, or null when the page doesn't collapse sections.
export function useCollapsibleSection(id) {
  const sections = useContext(CollapsibleSectionsContext)
  if (!sections || !id) return null
  return { collapsed: sections.isCollapsed(id), toggle: () => sections.toggle(id) }
}

// Opens a section (when the page collapses sections) before something scrolls to it.
export function useSectionExpander() {
  return useContext(CollapsibleSectionsContext)?.expand ?? null
}

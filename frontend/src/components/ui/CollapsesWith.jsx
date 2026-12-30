import { useCollapsibleSection } from "./collapsibleSections"

// A card that belongs to a numbered section but sits outside it, folded away together
// with that section. Without collapsible sections it renders its children unchanged.
export default function CollapsesWith({ sectionId, children }) {
  const section = useCollapsibleSection(sectionId)
  if (!section) return children
  return <div hidden={section.collapsed}>{children}</div>
}

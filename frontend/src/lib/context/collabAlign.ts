'use client'

export function alignCollaboratorsHeader(root: ParentNode = document) {
  const targets = Array.from(root.querySelectorAll('button, [role="button"]')).filter((el) =>
    (el.textContent || '').includes('Professeurs collaborateurs')
  )
  for (const btn of targets) {
    const htmlBtn = btn as HTMLElement
    htmlBtn.style.display = 'flex'
    htmlBtn.style.alignItems = 'center'
    htmlBtn.style.justifyContent = 'space-between'
    htmlBtn.style.width = '100%'

    if (htmlBtn.querySelector('.eq-collab-meta-group')) continue
    const children = Array.from(htmlBtn.children) as HTMLElement[]
    if (children.length >= 3) {
      const countEl = children[children.length - 2]
      const arrowEl = children[children.length - 1]
      const group = document.createElement('span')
      group.className = 'eq-collab-meta-group'
      group.appendChild(countEl)
      group.appendChild(arrowEl)
      htmlBtn.appendChild(group)
    }
  }
}

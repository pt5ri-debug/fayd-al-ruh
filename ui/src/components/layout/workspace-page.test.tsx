import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { WorkspacePage } from '@/components/layout/workspace-page'

describe('WorkspacePage', () => {
  it('owns the workspace marker, the page header, and the page rhythm', () => {
    render(
      <WorkspacePage
        id="memory"
        eyebrow="Knowledge"
        title="Memory and knowledge"
        description="A shared page scaffold."
        actions={<button type="button">Refresh</button>}
      >
        <section aria-label="Status">Status body</section>
      </WorkspacePage>,
    )

    const root = document.querySelector('[data-workspace="memory"]')
    expect(root).not.toBeNull()
    expect(root).toHaveAttribute('id', 'memory')
    expect(root).toHaveAttribute('data-slot', 'workspace-page')
    expect(root?.className).toContain('space-y-8')
    expect(document.querySelector('[data-slot="page-header"]')).not.toBeNull()
    expect(screen.getByRole('heading', { level: 1, name: 'Memory and knowledge' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Status' })).toBeInTheDocument()
  })
})

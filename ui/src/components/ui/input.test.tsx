import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

describe('Input field contract', () => {
  it('keeps the normal input rendering and never marks it invalid by default', () => {
    const { container } = render(
      <Input className="max-w-sm" type="search" placeholder="Search the workspace" />,
    )

    const input = screen.getByPlaceholderText('Search the workspace')
    expect(container.firstChild?.nodeName).toBe('INPUT')
    expect(input).toHaveClass('max-w-sm')
    expect(input).toHaveAttribute('type', 'search')
    expect(input).not.toHaveAttribute('aria-invalid')
    expect(input).not.toHaveAttribute('aria-describedby')
  })

  it('associates its label, hint, and error while preserving keyboard use', async () => {
    const user = userEvent.setup()

    render(
      <>
        <Label htmlFor="workspace-name">Workspace name</Label>
        <Input
          id="workspace-name"
          hint="Use a short local name."
          error="A workspace name is required."
        />
      </>,
    )

    const input = screen.getByLabelText('Workspace name')
    const hint = screen.getByText('Use a short local name.')
    const error = screen.getByText('A workspace name is required.')

    expect(input).toHaveAttribute('aria-describedby', 'workspace-name-hint workspace-name-error')
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAccessibleDescription(
      'Use a short local name. A workspace name is required.',
    )
    expect(hint).toHaveAttribute('id', 'workspace-name-hint')
    expect(error).toHaveAttribute('id', 'workspace-name-error')
    expect(screen.getAllByText('A workspace name is required.')).toHaveLength(1)
    expect(error).not.toHaveAttribute('role')
    expect(error).not.toHaveAttribute('aria-live')

    await user.click(input)
    await user.type(input, 'Local study')
    expect(input).toHaveValue('Local study')
  })

  it('keeps a hint while leaving the input valid when there is no error', () => {
    render(<Input id="workspace-name" hint="Use a short local name." />)

    const input = screen.getByRole('textbox')
    expect(input).not.toHaveAttribute('aria-invalid')
    expect(input).toHaveAttribute('aria-describedby', 'workspace-name-hint')
    expect(input).toHaveAccessibleDescription('Use a short local name.')
    expect(screen.queryByText('A workspace name is required.')).not.toBeInTheDocument()
  })

  it('does not treat an empty error as invalid', () => {
    render(<Input id="workspace-name" error="" hint="Use a short local name." />)

    const input = screen.getByRole('textbox')
    expect(input).not.toHaveAttribute('aria-invalid')
    expect(input).toHaveAttribute('aria-describedby', 'workspace-name-hint')
  })

  it('clears invalid state when the error is removed', () => {
    const { rerender } = render(<Input id="workspace-name" error="A workspace name is required." />)
    const input = screen.getByRole('textbox')
    expect(input).toHaveAttribute('aria-invalid', 'true')

    rerender(<Input id="workspace-name" hint="Use a short local name." />)

    expect(input).not.toHaveAttribute('aria-invalid')
    expect(input).toHaveAttribute('aria-describedby', 'workspace-name-hint')
    expect(screen.queryByText('A workspace name is required.')).not.toBeInTheDocument()
  })

  it('merges caller-described IDs without duplicating generated IDs', () => {
    render(
      <Input
        id="workspace-name"
        aria-describedby="external-help workspace-name-hint"
        hint="Use a short local name."
        error="A workspace name is required."
      />,
    )

    expect(screen.getByRole('textbox')).toHaveAttribute(
      'aria-describedby',
      'external-help workspace-name-hint workspace-name-error',
    )
  })

  it('keeps generated hint IDs stable across rerenders', () => {
    const { rerender } = render(<Input hint="First hint" />)
    const input = screen.getByRole('textbox')
    const firstDescription = input.getAttribute('aria-describedby')

    rerender(<Input hint="Updated hint" />)

    expect(input).toHaveAttribute('aria-describedby', firstDescription)
    expect(screen.getByText('Updated hint')).toBeInTheDocument()
  })

  it('preserves disabled and required behavior without inventing invalid state', () => {
    render(<Input id="workspace-name" disabled required />)

    const input = screen.getByRole('textbox')
    expect(input).toBeDisabled()
    expect(input).toBeRequired()
    expect(input).not.toHaveAttribute('aria-invalid')
  })

  it('renders Arabic hint and error text in an RTL context', () => {
    render(
      <div dir="rtl">
        <Label htmlFor="arabic-name">اسم المساحة</Label>
        <Input
          id="arabic-name"
          hint="استخدم اسماً محلياً قصيراً."
          error="اسم المساحة مطلوب."
        />
      </div>,
    )

    const input = screen.getByLabelText('اسم المساحة')
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAccessibleDescription('استخدم اسماً محلياً قصيراً. اسم المساحة مطلوب.')
    expect(screen.getByText('اسم المساحة مطلوب.')).toBeInTheDocument()
    expect(input.closest('[dir="rtl"]')).not.toBeNull()
  })
})

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'

describe('Textarea field contract', () => {
  it('keeps the normal textarea rendering and never marks it invalid by default', () => {
    const { container } = render(
      <Textarea className="min-h-32" placeholder="Describe the local study" />,
    )

    const textarea = screen.getByPlaceholderText('Describe the local study')
    expect(container.firstChild?.nodeName).toBe('TEXTAREA')
    expect(textarea).toHaveClass('min-h-32')
    expect(textarea).not.toHaveAttribute('aria-invalid')
    expect(textarea).not.toHaveAttribute('aria-describedby')
  })

  it('associates its label, hint, and error while preserving keyboard use', async () => {
    const user = userEvent.setup()

    render(
      <>
        <Label htmlFor="study-notes">Study notes</Label>
        <Textarea
          id="study-notes"
          hint="Notes stay in this local view."
          error="Notes cannot be empty."
        />
      </>,
    )

    const textarea = screen.getByLabelText('Study notes')
    expect(textarea).toHaveAttribute('aria-describedby', 'study-notes-hint study-notes-error')
    expect(textarea).toHaveAttribute('aria-invalid', 'true')
    expect(textarea).toHaveAccessibleDescription(
      'Notes stay in this local view. Notes cannot be empty.',
    )
    expect(screen.getByText('Notes stay in this local view.')).toHaveAttribute(
      'id',
      'study-notes-hint',
    )
    expect(screen.getByText('Notes cannot be empty.')).toHaveAttribute(
      'id',
      'study-notes-error',
    )

    await user.click(textarea)
    await user.type(textarea, 'First local observation')
    expect(textarea).toHaveValue('First local observation')
  })

  it('keeps a hint while leaving the textarea valid when there is no error', () => {
    render(<Textarea id="study-notes" hint="Notes stay in this local view." />)

    const textarea = screen.getByRole('textbox')
    expect(textarea).not.toHaveAttribute('aria-invalid')
    expect(textarea).toHaveAttribute('aria-describedby', 'study-notes-hint')
    expect(textarea).toHaveAccessibleDescription('Notes stay in this local view.')
  })

  it('preserves disabled and required behavior without inventing invalid state', () => {
    render(<Textarea id="study-notes" disabled required />)

    const textarea = screen.getByRole('textbox')
    expect(textarea).toBeDisabled()
    expect(textarea).toBeRequired()
    expect(textarea).not.toHaveAttribute('aria-invalid')
  })
})

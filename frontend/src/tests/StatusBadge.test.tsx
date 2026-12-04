import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { StatusBadge } from '@/components/StatusBadge'

describe('StatusBadge', () => {
  it('renders all four official PRD statuses with text', () => {
    const { rerender } = render(<StatusBadge status="VÁLIDO NO PERFIL" />)
    expect(screen.getByText('VÁLIDO NO PERFIL')).toBeInTheDocument()

    rerender(<StatusBadge status="CONDICIONAL" />)
    expect(screen.getByText('CONDICIONAL')).toBeInTheDocument()

    rerender(<StatusBadge status="INVÁLIDO" />)
    expect(screen.getByText('INVÁLIDO')).toBeInTheDocument()

    rerender(<StatusBadge status="INCONCLUSIVO" />)
    expect(screen.getByText('INCONCLUSIVO')).toBeInTheDocument()
  })
})

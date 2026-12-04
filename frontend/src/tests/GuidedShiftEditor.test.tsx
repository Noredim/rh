import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { GuidedShiftEditor } from '@/features/calculator/GuidedShiftEditor'

describe('GuidedShiftEditor', () => {
  it('shows Art. 71 CLT alert and applies suggested break on 12x36 without break', () => {
    const onChangeTimes = vi.fn()
    render(
      <GuidedShiftEditor
        scaleType="12x36"
        onSelectScaleType={vi.fn()}
        start="07:00"
        end="19:00"
        endDayOffset={0}
        breakStart=""
        breakEnd=""
        onChangeTimes={onChangeTimes}
      />,
    )

    expect(screen.getByText(/intervalo mínimo de 1h obrigatório/i)).toBeInTheDocument()
    const btn = screen.getByRole('button', { name: /Aplicar intervalo sugerido \(13:00 – 14:00\)/i })
    fireEvent.click(btn)
    expect(onChangeTimes).toHaveBeenCalledWith({ breakStart: '13:00', breakEnd: '14:00' })
  })

  it('displays live night hour reduction (Art. 73 CLT) for 19:00-07:00+1', () => {
    render(
      <GuidedShiftEditor
        scaleType="12x36"
        onSelectScaleType={vi.fn()}
        start="19:00"
        end="07:00"
        endDayOffset={1}
        breakStart="01:00"
        breakEnd="02:00"
        onChangeTimes={vi.fn()}
      />,
    )

    expect(screen.getByText(/06:00 noturna\(s\) reais → 06:51 legais/i)).toBeInTheDocument()
    expect(screen.getByText('11:00')).toBeInTheDocument()
  })
})

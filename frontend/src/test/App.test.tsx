import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import App from '../App'
import { FilterBar } from '../components/FilterBar'
import { formatBytes, formatNumber } from '../lib/utils'

describe('DataMind AI Frontend', () => {
  it('formats bytes and numbers accurately', () => {
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(1024)).toBe('1 KB')
    expect(formatNumber(null)).toBe('—')
    expect(formatNumber(1234.5678)).toContain('1,234.568')
  })

  it('renders authentication screen when unauthenticated', () => {
    localStorage.clear()
    render(<App />)
    expect(screen.getByText('DataMind AI')).toBeInTheDocument()
    expect(screen.getByText('Sign in to your workspace')).toBeInTheDocument()
  })

  it('toggles global filter builder and resets filters', async () => {
    const onApply = vi.fn()
    render(
      <FilterBar
        columns={['region', 'revenue']}
        activeFilters={{ logic: 'AND', conditions: [{ column: 'region', operator: 'eq', value: 'North' }] }}
        onApply={onApply}
      />,
    )
    expect(screen.getByText(/Global Filters \(1\)/)).toBeInTheDocument()
    fireEvent.click(screen.getByText('Reset'))
    expect(onApply).toHaveBeenCalledWith(null)
  })
})

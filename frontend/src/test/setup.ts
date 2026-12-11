import '@testing-library/jest-dom'
import { vi } from 'vitest'

if (typeof window.URL.createObjectURL !== 'function') {
  window.URL.createObjectURL = vi.fn(() => 'blob:mock')
}

vi.mock('plotly.js-dist-min', () => ({
  default: {
    react: vi.fn(),
    downloadImage: vi.fn(),
    Plots: { resize: vi.fn() },
  },
}))

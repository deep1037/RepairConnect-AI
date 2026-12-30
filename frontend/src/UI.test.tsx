import { describe, expect, it } from 'vitest'
import { StatusBadge, VoiceWaveform } from './components/UI'
import React from 'react'

describe('RepairConnect UI primitives', () => {
  it('StatusBadge creates valid React element with formatted status text', () => {
    const el = StatusBadge({ status: 'pending_confirmation' })
    expect(el).toBeTruthy()
    expect(el.props.children).toBe('pending confirmation')
  })

  it('VoiceWaveform renders 24 animated bars', () => {
    const el = VoiceWaveform({ mode: 'listening' })
    expect(React.Children.count(el.props.children)).toBe(24)
  })
})

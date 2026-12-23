import { useState, useEffect, useCallback } from 'react'
import type { VoteOverride, OverridePreview, RecencyWeight } from '../types'
import { PARTY_COLORS } from '../types'
import * as api from '../api/client'

interface Props {
  acList: { id: string; name: string; district: string }[]
  parties: string[]
  overrides: Record<string, VoteOverride>
  electionWeights: RecencyWeight[]
  onOverridesChange: (overrides: Record<string, VoteOverride>) => void
}

const MAJOR_PARTIES = ['AITC', 'BJP', 'INC', 'CPIM', 'AIFB', 'RSP', 'ISF']

export default function VoteOverridePanel({ acList, parties, overrides, electionWeights, onOverridesChange }: Props) {
  const [selectedAc, setSelectedAc] = useState('')
  const [deltas, setDeltas] = useState<Record<string, number>>({})
  const [preview, setPreview] = useState<OverridePreview | null>(null)
  const [expanded, setExpanded] = useState(false)

  const displayParties = MAJOR_PARTIES.filter(p => parties.includes(p))

  const deltaSum = Object.values(deltas).reduce((a, b) => a + b, 0)

  const fetchPreview = useCallback(async () => {
    if (!selectedAc) return
    const nonZeroDeltas: Record<string, number> = {}
    for (const [p, d] of Object.entries(deltas)) {
      if (d !== 0) nonZeroDeltas[p] = d
    }
    try {
      const result = await api.previewOverride({
        ac_id: selectedAc,
        override: {
          mode: 'delta',
          delta_shares: nonZeroDeltas,
          absolute_shares: {},
        },
        election_weights: electionWeights,
      })
      setPreview(result)
    } catch {
      setPreview(null)
    }
  }, [selectedAc, deltas, electionWeights])

  useEffect(() => {
    if (selectedAc) fetchPreview()
  }, [selectedAc, fetchPreview])

  const handleAddOverride = () => {
    if (!selectedAc || Math.abs(deltaSum) > 0.5) return
    const nonZeroDeltas: Record<string, number> = {}
    for (const [p, d] of Object.entries(deltas)) {
      if (d !== 0) nonZeroDeltas[p] = d
    }
    if (Object.keys(nonZeroDeltas).length === 0) return
    onOverridesChange({
      ...overrides,
      [selectedAc]: {
        mode: 'delta',
        delta_shares: nonZeroDeltas,
        absolute_shares: {},
      },
    })
    setDeltas({})
    setSelectedAc('')
    setPreview(null)
  }

  const handleRemoveOverride = (acId: string) => {
    const next = { ...overrides }
    delete next[acId]
    onOverridesChange(next)
  }

  const overrideCount = Object.keys(overrides).length

  return (
    <div style={{ marginTop: 16, borderTop: '1px solid var(--border)', paddingTop: 16 }}>
      <div
        className="section-collapse-header"
        onClick={() => setExpanded(!expanded)}
      >
        <span className="title">
          Vote overrides {overrideCount > 0 && <span style={{ color: 'var(--accent-text)', fontWeight: 400, fontSize: 12 }}>({overrideCount})</span>}
        </span>
        <span className="arrow" style={{ transform: expanded ? 'rotate(90deg)' : 'rotate(0deg)' }}>▶</span>
      </div>

      {expanded && (
        <div style={{ paddingTop: 8 }}>
          {/* Existing overrides */}
          {overrideCount > 0 && (
            <div style={{ marginBottom: 12 }}>
              {Object.entries(overrides).map(([acId, ov]) => {
                const ac = acList.find(a => a.id === acId)
                return (
                  <div key={acId} style={{
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                    padding: '8px 12px', marginBottom: 4, background: 'var(--bg-inset)',
                    borderRadius: 'var(--radius-sm)', fontSize: 12,
                  }}>
                    <span style={{ flex: 1 }}>
                      <strong>{ac?.name ?? acId}</strong>
                      {Object.entries(ov.delta_shares).map(([p, d]) => (
                        <span key={p} style={{
                          marginLeft: 8,
                          color: d > 0 ? 'var(--success)' : 'var(--danger)',
                          fontWeight: 500,
                        }}>
                          {p}: {d > 0 ? '+' : ''}{d}%
                        </span>
                      ))}
                    </span>
                    <button
                      style={{ background: 'none', border: 'none', color: 'var(--danger)', cursor: 'pointer', padding: '0 4px', fontSize: 14 }}
                      onClick={() => handleRemoveOverride(acId)}
                    >✕</button>
                  </div>
                )
              })}
            </div>
          )}

          {/* Add new override */}
          <div style={{ marginBottom: 12 }}>
            <label className="form-label">Select AC</label>
            <select
              value={selectedAc}
              onChange={e => {
                setSelectedAc(e.target.value)
                setDeltas({})
                setPreview(null)
              }}
              className="form-select"
            >
              <option value="">-- Choose an AC --</option>
              {acList.map(ac => (
                <option key={ac.id} value={ac.id}>
                  {ac.name} ({ac.district})
                </option>
              ))}
            </select>
          </div>

          {selectedAc && (
            <>
              <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 8 }}>
                Delta mode: adjust vote share % (must sum to 0)
              </div>
              {displayParties.map(party => (
                <div key={party} style={{
                  display: 'flex', alignItems: 'center', gap: 8,
                  marginBottom: 6, fontSize: 12,
                }}>
                  <span style={{
                    width: 46,
                    color: PARTY_COLORS[party] || '#78909c',
                    fontWeight: 600,
                  }}>{party}</span>
                  <input
                    type="number"
                    step={0.5}
                    value={deltas[party] ?? 0}
                    onChange={e => setDeltas(prev => ({
                      ...prev,
                      [party]: parseFloat(e.target.value) || 0,
                    }))}
                    className="form-input"
                    style={{ width: 70, padding: '6px 10px' }}
                  />
                  <span style={{ color: 'var(--text-muted)' }}>%</span>
                  {preview && (
                    <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>
                      {((preview.historical_shares[party] ?? 0) * 100).toFixed(1)} →{' '}
                      <strong style={{
                        color: (preview.projected_shares[party] ?? 0) > (preview.historical_shares[party] ?? 0)
                          ? 'var(--success)' : (preview.projected_shares[party] ?? 0) < (preview.historical_shares[party] ?? 0)
                          ? 'var(--danger)' : 'var(--text-muted)',
                      }}>
                        {((preview.projected_shares[party] ?? 0) * 100).toFixed(1)}%
                      </strong>
                    </span>
                  )}
                </div>
              ))}
              <div style={{
                fontSize: 12, marginTop: 8,
                color: Math.abs(deltaSum) > 0.5 ? 'var(--danger)' : 'var(--text-muted)',
              }}>
                Net: {deltaSum > 0 ? '+' : ''}{deltaSum.toFixed(1)}%
                {Math.abs(deltaSum) > 0.5 && ' (must be 0)'}
              </div>
              <button
                className="btn-primary"
                style={{ marginTop: 12, padding: '8px 16px', fontSize: 13 }}
                onClick={handleAddOverride}
                disabled={Math.abs(deltaSum) > 0.5 || Object.values(deltas).every(d => d === 0)}
              >
                Add override
              </button>
            </>
          )}
        </div>
      )}
    </div>
  )
}

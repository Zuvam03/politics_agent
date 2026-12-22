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
    <div className="section">
      <div
        className="section-title"
        style={{ cursor: 'pointer', userSelect: 'none' }}
        onClick={() => setExpanded(!expanded)}
      >
        Vote Overrides {overrideCount > 0 && `(${overrideCount})`} {expanded ? '▾' : '▸'}
      </div>

      {expanded && (
        <>
          {/* Existing overrides */}
          {overrideCount > 0 && (
            <div style={{ marginBottom: 8 }}>
              {Object.entries(overrides).map(([acId, ov]) => {
                const ac = acList.find(a => a.id === acId)
                return (
                  <div key={acId} style={{
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                    padding: '3px 6px', marginBottom: 2, background: 'rgba(255,255,255,0.05)',
                    borderRadius: 4, fontSize: 11,
                  }}>
                    <span style={{ flex: 1 }}>
                      <strong>{ac?.name ?? acId}</strong>
                      {Object.entries(ov.delta_shares).map(([p, d]) => (
                        <span key={p} style={{
                          marginLeft: 6,
                          color: d > 0 ? '#4caf50' : '#f44336',
                        }}>
                          {p}: {d > 0 ? '+' : ''}{d}%
                        </span>
                      ))}
                    </span>
                    <button
                      style={{ background: 'none', border: 'none', color: '#f44336', cursor: 'pointer', padding: '0 4px' }}
                      onClick={() => handleRemoveOverride(acId)}
                    >✕</button>
                  </div>
                )
              })}
            </div>
          )}

          {/* Add new override */}
          <div className="field">
            <label>Select AC</label>
            <select
              value={selectedAc}
              onChange={e => {
                setSelectedAc(e.target.value)
                setDeltas({})
                setPreview(null)
              }}
              style={{ fontSize: 11 }}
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
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 4 }}>
                Delta mode: adjust vote share % (must sum to 0)
              </div>
              {displayParties.map(party => (
                <div key={party} style={{
                  display: 'flex', alignItems: 'center', gap: 6,
                  marginBottom: 2, fontSize: 11,
                }}>
                  <span style={{
                    width: 40,
                    color: PARTY_COLORS[party] || '#9e9e9e',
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
                    style={{
                      width: 60, padding: '2px 4px',
                      background: 'var(--bg-secondary)', border: '1px solid var(--border)',
                      color: 'var(--text-primary)', borderRadius: 3, fontSize: 11,
                    }}
                  />
                  <span style={{ color: 'var(--text-secondary)' }}>%</span>
                  {preview && (
                    <span style={{ color: 'var(--text-secondary)' }}>
                      {((preview.historical_shares[party] ?? 0) * 100).toFixed(1)}→
                      <strong style={{
                        color: (preview.projected_shares[party] ?? 0) > (preview.historical_shares[party] ?? 0)
                          ? '#4caf50' : (preview.projected_shares[party] ?? 0) < (preview.historical_shares[party] ?? 0)
                          ? '#f44336' : 'var(--text-secondary)',
                      }}>
                        {((preview.projected_shares[party] ?? 0) * 100).toFixed(1)}%
                      </strong>
                    </span>
                  )}
                </div>
              ))}
              <div style={{
                fontSize: 11, marginTop: 4,
                color: Math.abs(deltaSum) > 0.5 ? '#f44336' : 'var(--text-secondary)',
              }}>
                Net: {deltaSum > 0 ? '+' : ''}{deltaSum.toFixed(1)}%
                {Math.abs(deltaSum) > 0.5 && ' (must be 0)'}
              </div>
              <button
                className="btn"
                style={{ marginTop: 4, padding: '3px 10px', fontSize: 11 }}
                onClick={handleAddOverride}
                disabled={Math.abs(deltaSum) > 0.5 || Object.values(deltas).every(d => d === 0)}
              >
                Add Override
              </button>
            </>
          )}
        </>
      )}
    </div>
  )
}

import { useState, useEffect, useCallback } from 'react'
import type { AllianceSimResult } from '../types'
import { PARTY_COLORS } from '../types'
import * as api from '../api/client'

interface Props {
  parties: string[]
}

const PRESETS: Record<string, string[]> = {
  'INDIA Bloc': ['INC', 'CPIM', 'AIFB', 'RSP', 'CPI'],
  'NDA': ['BJP'],
  'Left Front': ['CPIM', 'AIFB', 'RSP', 'CPI'],
}

function SeatBar({ label, seats, total, color }: { label: string; seats: number; total: number; color: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11 }}>
      <span style={{ width: 60, color: 'var(--text-secondary)' }}>{label}</span>
      <div style={{ flex: 1, height: 14, background: 'rgba(255,255,255,0.06)', borderRadius: 3, overflow: 'hidden' }}>
        <div style={{ width: `${(seats / Math.max(total, 1)) * 100}%`, height: '100%', background: color, borderRadius: 3, transition: 'width 0.3s' }} />
      </div>
      <span style={{ width: 30, textAlign: 'right', fontWeight: 600 }}>{seats}</span>
    </div>
  )
}

export default function AlliancePanel({ parties }: Props) {
  const [selectedParties, setSelectedParties] = useState<string[]>(PRESETS['INDIA Bloc'])
  const [transferRate, setTransferRate] = useState(80)
  const [sim, setSim] = useState<AllianceSimResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [activePreset, setActivePreset] = useState<string>('INDIA Bloc')
  const [showFlipped, setShowFlipped] = useState(true)
  const [showRecommendations, setShowRecommendations] = useState(false)

  const runSim = useCallback(async () => {
    if (selectedParties.length === 0) return
    setLoading(true)
    try {
      const result = await api.simulateAlliance({
        parties: selectedParties,
        transfer_rate: transferRate / 100,
      })
      setSim(result)
    } finally {
      setLoading(false)
    }
  }, [selectedParties, transferRate])

  useEffect(() => { runSim() }, [runSim])

  const toggleParty = (p: string) => {
    setActivePreset('')
    setSelectedParties(prev =>
      prev.includes(p) ? prev.filter(x => x !== p) : [...prev, p]
    )
  }

  const selectPreset = (name: string) => {
    setActivePreset(name)
    setSelectedParties(PRESETS[name] || [])
  }

  const majorParties = parties.filter(p => PARTY_COLORS[p] && p !== 'NOTA' && p !== 'IND')

  const totalSeats = sim?.total_acs ?? 294
  const seatEntries = sim ? Object.entries(sim.seats_with_alliance).sort((a, b) => b[1] - a[1]) : []
  const seatEntriesOld = sim ? Object.entries(sim.seats_without_alliance).sort((a, b) => b[1] - a[1]) : []
  const flippedAcs = sim?.acs.filter(a => a.flipped) ?? []
  const recommendedAcs = sim?.acs.filter(a => a.alliance_candidate && selectedParties.includes(a.alliance_candidate))
    .sort((a, b) => b.alliance_combined_share - a.alliance_combined_share) ?? []

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
      {/* Alliance builder */}
      <div style={{ padding: '10px 12px', borderBottom: '1px solid var(--border)' }}>
        <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>Alliance Simulator</div>

        {/* Presets */}
        <div style={{ display: 'flex', gap: 4, marginBottom: 8 }}>
          {Object.keys(PRESETS).map(name => (
            <button key={name} onClick={() => selectPreset(name)} style={{
              padding: '3px 10px', borderRadius: 4, fontSize: 11, fontWeight: 600, cursor: 'pointer',
              border: activePreset === name ? '1px solid var(--accent)' : '1px solid var(--border)',
              background: activePreset === name ? 'var(--accent)' : 'transparent',
              color: activePreset === name ? '#fff' : 'var(--text-secondary)',
            }}>
              {name}
            </button>
          ))}
          <button onClick={() => { setActivePreset(''); setSelectedParties([]) }} style={{
            padding: '3px 10px', borderRadius: 4, fontSize: 11, cursor: 'pointer',
            border: !activePreset ? '1px solid var(--accent)' : '1px solid var(--border)',
            background: !activePreset ? 'var(--accent)' : 'transparent',
            color: !activePreset ? '#fff' : 'var(--text-secondary)',
          }}>
            Custom
          </button>
        </div>

        {/* Party chips */}
        <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', marginBottom: 8 }}>
          {majorParties.map(p => {
            const selected = selectedParties.includes(p)
            const color = PARTY_COLORS[p] || '#999'
            return (
              <button key={p} onClick={() => toggleParty(p)} style={{
                padding: '2px 8px', borderRadius: 12, fontSize: 10, fontWeight: 600, cursor: 'pointer',
                border: `1px solid ${selected ? color : 'var(--border)'}`,
                background: selected ? `${color}22` : 'transparent',
                color: selected ? color : 'var(--text-secondary)',
              }}>
                {p}
              </button>
            )
          })}
        </div>

        {/* Transfer rate */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontSize: 11, color: 'var(--text-secondary)', whiteSpace: 'nowrap' }}>Transfer Rate:</span>
          <input type="range" min={50} max={100} value={transferRate}
            onChange={e => setTransferRate(Number(e.target.value))}
            style={{ flex: 1, accentColor: 'var(--accent)' }} />
          <span style={{ fontSize: 12, fontWeight: 600, width: 36, textAlign: 'right' }}>{transferRate}%</span>
        </div>
      </div>

      {/* Results */}
      <div style={{ flex: 1, overflow: 'auto', padding: 12 }}>
        {loading ? (
          <div style={{ textAlign: 'center', color: 'var(--text-secondary)', marginTop: 24 }}>Simulating...</div>
        ) : !sim ? (
          <div style={{ textAlign: 'center', color: 'var(--text-secondary)', marginTop: 24 }}>Select parties to simulate</div>
        ) : (
          <>
            {/* Summary cards */}
            <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
              <div style={{ flex: 1, background: 'var(--bg-secondary)', borderRadius: 8, padding: 10, textAlign: 'center' }}>
                <div style={{ fontSize: 24, fontWeight: 700, color: sim.summary.seat_gain > 0 ? '#4caf50' : sim.summary.seat_gain < 0 ? '#f44336' : 'var(--text-primary)' }}>
                  {sim.summary.seat_gain > 0 ? '+' : ''}{sim.summary.seat_gain}
                </div>
                <div style={{ fontSize: 10, color: 'var(--text-secondary)' }}>Seat Change</div>
              </div>
              <div style={{ flex: 1, background: 'var(--bg-secondary)', borderRadius: 8, padding: 10, textAlign: 'center' }}>
                <div style={{ fontSize: 24, fontWeight: 700 }}>{sim.summary.projected_alliance_seats}</div>
                <div style={{ fontSize: 10, color: 'var(--text-secondary)' }}>Alliance Seats</div>
              </div>
              <div style={{ flex: 1, background: 'var(--bg-secondary)', borderRadius: 8, padding: 10, textAlign: 'center' }}>
                <div style={{ fontSize: 24, fontWeight: 700, color: '#4caf50' }}>{sim.summary.flipped_seats}</div>
                <div style={{ fontSize: 10, color: 'var(--text-secondary)' }}>Flipped</div>
              </div>
              <div style={{ flex: 1, background: 'var(--bg-secondary)', borderRadius: 8, padding: 10, textAlign: 'center' }}>
                <div style={{ fontSize: 24, fontWeight: 700, color: '#f44336' }}>{sim.summary.lost_seats}</div>
                <div style={{ fontSize: 10, color: 'var(--text-secondary)' }}>Lost</div>
              </div>
            </div>

            {/* Seat comparison */}
            <div style={{ display: 'flex', gap: 12, marginBottom: 16 }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 11, fontWeight: 600, marginBottom: 4, color: 'var(--text-secondary)' }}>Without Alliance</div>
                {seatEntriesOld.slice(0, 6).map(([p, s]) => (
                  <SeatBar key={p} label={p} seats={s} total={totalSeats} color={PARTY_COLORS[p] || '#666'} />
                ))}
              </div>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 11, fontWeight: 600, marginBottom: 4, color: 'var(--text-secondary)' }}>With Alliance</div>
                {seatEntries.slice(0, 6).map(([p, s]) => (
                  <SeatBar key={p} label={p === 'Alliance' ? 'ALLIANCE' : p} seats={s} total={totalSeats}
                    color={p === 'Alliance' ? '#66bb6a' : (PARTY_COLORS[p] || '#666')} />
                ))}
              </div>
            </div>

            {/* Toggle tabs */}
            <div style={{ display: 'flex', gap: 4, marginBottom: 8 }}>
              <button onClick={() => { setShowFlipped(true); setShowRecommendations(false) }} style={{
                padding: '4px 12px', borderRadius: 4, fontSize: 11, fontWeight: 600, cursor: 'pointer',
                border: '1px solid var(--border)',
                background: showFlipped && !showRecommendations ? 'var(--accent)' : 'transparent',
                color: showFlipped && !showRecommendations ? '#fff' : 'var(--text-secondary)',
              }}>
                Flipped ACs ({flippedAcs.length})
              </button>
              <button onClick={() => { setShowFlipped(false); setShowRecommendations(true) }} style={{
                padding: '4px 12px', borderRadius: 4, fontSize: 11, fontWeight: 600, cursor: 'pointer',
                border: '1px solid var(--border)',
                background: showRecommendations ? 'var(--accent)' : 'transparent',
                color: showRecommendations ? '#fff' : 'var(--text-secondary)',
              }}>
                Candidate Recs ({recommendedAcs.length})
              </button>
            </div>

            {/* Flipped ACs table */}
            {showFlipped && !showRecommendations && (
              <div>
                {flippedAcs.length === 0 ? (
                  <div style={{ fontSize: 11, color: 'var(--text-secondary)', padding: 8 }}>No seats flipped at {transferRate}% transfer rate</div>
                ) : (
                  flippedAcs.map(ac => (
                    <div key={ac.ac_id} style={{ padding: '5px 0', borderBottom: '1px solid rgba(255,255,255,0.04)', fontSize: 11 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <div>
                          <span style={{ fontWeight: 600 }}>{ac.name}</span>
                          <span style={{ color: 'var(--text-secondary)', marginLeft: 6, fontSize: 10 }}>{ac.district}</span>
                        </div>
                        <span style={{ color: '#4caf50', fontWeight: 600, fontSize: 10 }}>FLIP</span>
                      </div>
                      <div style={{ display: 'flex', gap: 8, marginTop: 2, alignItems: 'center' }}>
                        <span style={{ color: PARTY_COLORS[ac.original_winner] || '#999' }}>{ac.original_winner}</span>
                        <span style={{ color: 'var(--text-secondary)' }}>&rarr;</span>
                        <span style={{ color: '#66bb6a', fontWeight: 600 }}>Alliance ({ac.alliance_candidate})</span>
                        <span style={{ marginLeft: 'auto', color: 'var(--text-secondary)', fontSize: 10 }}>
                          {ac.alliance_combined_share}% combined &middot; +{ac.projected_margin}% margin
                        </span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {/* Candidate recommendations */}
            {showRecommendations && (
              <div>
                {recommendedAcs.slice(0, 30).map(ac => (
                  <div key={ac.ac_id} style={{ padding: '5px 0', borderBottom: '1px solid rgba(255,255,255,0.04)', fontSize: 11 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <div>
                        <span style={{ fontWeight: 600 }}>{ac.name}</span>
                        <span style={{ color: 'var(--text-secondary)', marginLeft: 6, fontSize: 10 }}>{ac.district}</span>
                      </div>
                      <span style={{
                        padding: '1px 6px', borderRadius: 3, fontSize: 9, fontWeight: 600,
                        background: `${PARTY_COLORS[ac.alliance_candidate] || '#666'}22`,
                        color: PARTY_COLORS[ac.alliance_candidate] || '#666',
                      }}>
                        Field {ac.alliance_candidate}
                      </span>
                    </div>
                    <div style={{ display: 'flex', gap: 12, marginTop: 2, fontSize: 10, color: 'var(--text-secondary)' }}>
                      <span>Combined: <strong style={{ color: 'var(--text-primary)' }}>{ac.alliance_combined_share}%</strong></span>
                      <span>vs {ac.original_winner}: {(ac.original_margin + ac.alliance_combined_share - (ac.projected_margin || 0)).toFixed(1)}%</span>
                      <span style={{ marginLeft: 'auto', color: ac.projected_winner.startsWith('Alliance') ? '#4caf50' : '#f44336' }}>
                        {ac.projected_winner.startsWith('Alliance') ? 'Win' : 'Lose'}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}

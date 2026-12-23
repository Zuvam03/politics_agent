import { useState, useEffect, useCallback } from 'react'
import type { AllianceSimResult } from '../types'
import { PARTY_COLORS } from '../types'
import * as api from '../api/client'

interface Props {
  parties: string[]
}

const REGION_MAP: Record<string, string> = {
  'DARJILING': 'North Bengal', 'JALPAIGURI': 'North Bengal', 'KOCH BIHAR': 'North Bengal',
  'UTTAR DINAJPUR': 'North Bengal', 'DAKSHIN DINAJPUR': 'North Bengal', 'MALDAH': 'North Bengal',
  'ALIPURDUAR': 'North Bengal', 'KALIMPONG': 'North Bengal',
  'MURSHIDABAD': 'Central Bengal', 'BIRBHUM': 'Central Bengal', 'BARDDHAMAN': 'Central Bengal',
  'NADIA': 'Central Bengal', 'PURBA BARDHAMAN': 'Central Bengal', 'PASCHIM BARDHAMAN': 'Central Bengal',
  'NORTH 24 PARGANAS': 'South Bengal', 'SOUTH 24 PARGANAS': 'South Bengal',
  'HAORA': 'South Bengal', 'HUGLI': 'South Bengal', 'PURBA MEDINIPUR': 'South Bengal',
  'PASCHIM MEDINIPUR': 'South Bengal', 'JHARGRAM': 'South Bengal',
  'KOLKATA': 'Kolkata',
  'BANKURA': 'Western Bengal', 'PURULIA': 'Western Bengal',
}

function resolveRegion(district: string): string {
  const d = district.toUpperCase().replace(/\s*\*$/, '')
  for (const [key, region] of Object.entries(REGION_MAP)) {
    if (d.includes(key) || key.includes(d)) return region
  }
  return 'Other'
}

const REGION_ORDER = ['North Bengal', 'Central Bengal', 'South Bengal', 'Kolkata', 'Western Bengal', 'Other']

const PRESETS: Record<string, string[]> = {
  'INDIA Bloc': ['INC', 'CPIM', 'AIFB', 'RSP', 'CPI'],
  'NDA': ['BJP'],
  'Left Front': ['CPIM', 'AIFB', 'RSP', 'CPI'],
}

function SeatBar({ label, seats, total, color }: { label: string; seats: number; total: number; color: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 11, marginBottom: 4 }}>
      <span style={{ width: 60, color: 'var(--text-secondary)', fontWeight: 500, fontSize: 10 }}>{label}</span>
      <div style={{ display: 'flex', flex: 1, height: 14, borderRadius: 3, overflow: 'hidden' }}>
        <div style={{ width: `${(seats / Math.max(total, 1)) * 100}%`, height: '100%', background: color, transition: 'width 0.3s' }} />
        <div style={{ flex: 1, height: '100%', background: `${color}15` }} />
      </div>
      <span style={{ width: 28, textAlign: 'right', fontWeight: 600, fontSize: 12 }}>{seats}</span>
    </div>
  )
}

function MiniGauge({ value, max, color, size }: { value: number; max: number; color: string; size: number }) {
  const r = (size - 4) / 2
  const circumference = Math.PI * r
  const pct = Math.min(Math.abs(value) / max, 1)
  const offset = circumference * (1 - pct)
  return (
    <svg width={size} height={size / 2 + 4} style={{ overflow: 'visible' }}>
      <path d={`M ${2} ${size / 2} A ${r} ${r} 0 0 1 ${size - 2} ${size / 2}`}
        fill="none" stroke={`${color}20`} strokeWidth={3} strokeLinecap="round" />
      <path d={`M ${2} ${size / 2} A ${r} ${r} 0 0 1 ${size - 2} ${size / 2}`}
        fill="none" stroke={color} strokeWidth={3} strokeLinecap="round"
        strokeDasharray={circumference} strokeDashoffset={offset} />
    </svg>
  )
}

const DISC_COLORS: Record<string, string> = {
  strength: '#66bb6a', weakness: '#ef5350', opportunity: '#5b8def', threat: '#ffa726',
}
const DISC_ICONS: Record<string, string> = {
  strength: 'S', weakness: 'W', opportunity: 'O', threat: 'T',
}

export default function AlliancePanel({ parties }: Props) {
  const [selectedParties, setSelectedParties] = useState<string[]>(PRESETS['INDIA Bloc'])
  const [transferRate, setTransferRate] = useState(80)
  const [sim, setSim] = useState<AllianceSimResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [activePreset, setActivePreset] = useState<string>('INDIA Bloc')
  const [activeTab, setActiveTab] = useState<'flipped' | 'competitive' | 'recs'>('flipped')
  const [oppFilter, setOppFilter] = useState<string>('all')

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
  const allCompetitiveLosses = sim?.competitive_losses ?? []
  const competitiveLosses = oppFilter === 'all' ? allCompetitiveLosses : allCompetitiveLosses.filter(a => a.winner === oppFilter)
  const demoAnalysis = sim?.demographic_consolidation ?? []
  const discoveries = sim?.key_discoveries ?? []
  const recommendedAcs = sim?.acs.filter(a => a.alliance_candidate && selectedParties.includes(a.alliance_candidate))
    .sort((a, b) => b.alliance_combined_share - a.alliance_combined_share) ?? []

  const compOpponents = sim?.summary?.comp_by_opponent ? Object.keys(sim.summary.comp_by_opponent) : []
  const marginHist = sim?.summary?.margin_histogram ?? {}
  const maxHistVal = Math.max(...Object.values(marginHist), 1)

  return (
    <div style={{ flex: 1, overflow: 'auto', padding: '16px 20px' }}>
      {/* Compact config row */}
      <div style={{ background: 'var(--bg-card, #1e2235)', borderRadius: 8, padding: '12px 16px', marginBottom: 16 }}>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
          {Object.keys(PRESETS).map(name => (
            <button key={name} onClick={() => selectPreset(name)}
              className={`preset-btn ${activePreset === name ? 'active' : ''}`}
              style={{ fontSize: 10, padding: '2px 8px' }}>
              {name}
            </button>
          ))}
          <button onClick={() => { setActivePreset(''); setSelectedParties([]) }}
            className={`preset-btn ${!activePreset ? 'active' : ''}`}
            style={{ fontSize: 10, padding: '2px 8px' }}>
            Custom
          </button>
          <div style={{ width: 1, height: 16, background: 'var(--border)', margin: '0 2px' }} />
          {majorParties.map(p => {
            const selected = selectedParties.includes(p)
            const color = PARTY_COLORS[p] || '#78909c'
            return (
              <button key={p} onClick={() => toggleParty(p)}
                className="party-chip"
                style={{
                  borderColor: selected ? color : undefined,
                  background: selected ? `${color}18` : undefined,
                  color: selected ? color : undefined,
                  fontSize: 10, padding: '2px 7px',
                }}>
                {p}
              </button>
            )
          })}
          <div style={{ width: 1, height: 16, background: 'var(--border)', margin: '0 2px' }} />
          <span style={{ fontSize: 10, color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>Transfer</span>
          <input type="range" min={50} max={100} value={transferRate}
            onChange={e => setTransferRate(Number(e.target.value))}
            style={{ width: 80, margin: 0 }} />
          <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--accent-text)', minWidth: 28 }}>{transferRate}%</span>
        </div>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: 32 }}>
          <div className="spinner" style={{ margin: '0 auto 12px' }} />
          <div style={{ color: 'var(--text-muted)', fontSize: 12 }}>Simulating...</div>
        </div>
      ) : !sim ? (
        <div className="empty-state"><div>Select parties to simulate</div></div>
      ) : (
        <>
          {/* Summary stat cards with opponent breakdown */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 10, marginBottom: 16 }}>
            <div style={{ background: 'var(--bg-card, #1e2235)', borderRadius: 8, padding: '10px 12px' }}>
              <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 2 }}>Seat change</div>
              <div style={{ fontSize: 24, fontWeight: 700, color: sim.summary.seat_gain > 0 ? '#66bb6a' : sim.summary.seat_gain < 0 ? '#ef5350' : undefined }}>
                {sim.summary.seat_gain > 0 ? '+' : ''}{sim.summary.seat_gain}
              </div>
            </div>
            <div style={{ background: 'var(--bg-card, #1e2235)', borderRadius: 8, padding: '10px 12px' }}>
              <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 2 }}>Alliance seats</div>
              <div style={{ fontSize: 24, fontWeight: 700 }}>{sim.summary.projected_alliance_seats}</div>
            </div>
            <div style={{ background: 'var(--bg-card, #1e2235)', borderRadius: 8, padding: '10px 12px' }}>
              <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 2 }}>Flipped</div>
              <div style={{ fontSize: 24, fontWeight: 700, color: '#66bb6a' }}>{sim.summary.flipped_seats}</div>
              {sim.summary.flip_by_opponent && Object.entries(sim.summary.flip_by_opponent).length > 0 && (
                <div style={{ display: 'flex', gap: 6, marginTop: 4, flexWrap: 'wrap' }}>
                  {Object.entries(sim.summary.flip_by_opponent).sort((a, b) => b[1] - a[1]).map(([p, n]) => (
                    <span key={p} style={{ fontSize: 9, color: PARTY_COLORS[p] || '#78909c' }}>
                      {n} from {p}
                    </span>
                  ))}
                </div>
              )}
            </div>
            <div style={{ background: 'var(--bg-card, #1e2235)', borderRadius: 8, padding: '10px 12px' }}>
              <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 2 }}>Close fights</div>
              <div style={{ fontSize: 24, fontWeight: 700, color: '#ffa726' }}>{sim.summary.competitive_losses}</div>
              {sim.summary.comp_by_opponent && Object.entries(sim.summary.comp_by_opponent).length > 0 && (
                <div style={{ display: 'flex', gap: 6, marginTop: 4, flexWrap: 'wrap' }}>
                  {Object.entries(sim.summary.comp_by_opponent).sort((a, b) => b[1] - a[1]).map(([p, n]) => (
                    <span key={p} style={{ fontSize: 9, color: PARTY_COLORS[p] || '#78909c' }}>
                      {n} vs {p}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Seat comparison + margin histogram side by side */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 16 }}>
            <div style={{ background: 'var(--bg-card, #1e2235)', borderRadius: 8, padding: '10px 14px' }}>
              <div style={{ fontSize: 11, fontWeight: 600, marginBottom: 8, color: 'var(--text-secondary)' }}>Without alliance</div>
              {seatEntriesOld.slice(0, 5).map(([p, s]) => (
                <SeatBar key={p} label={p} seats={s} total={totalSeats} color={PARTY_COLORS[p] || '#666'} />
              ))}
            </div>
            <div style={{ background: 'var(--bg-card, #1e2235)', borderRadius: 8, padding: '10px 14px' }}>
              <div style={{ fontSize: 11, fontWeight: 600, marginBottom: 8, color: 'var(--text-secondary)' }}>With alliance</div>
              {seatEntries.slice(0, 5).map(([p, s]) => (
                <SeatBar key={p} label={p === 'Alliance' ? 'ALLIANCE' : p} seats={s} total={totalSeats}
                  color={p === 'Alliance' ? '#66bb6a' : (PARTY_COLORS[p] || '#666')} />
              ))}
            </div>
          </div>

          {/* Demographic consolidation — compact grid */}
          {demoAnalysis.length > 0 && (
            <div style={{ marginBottom: 16 }}>
              <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 8, color: 'var(--text-secondary)' }}>Voter consolidation by segment</div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
                {demoAnalysis.map(d => {
                  const vsColor = d.vs_overall >= 0 ? '#66bb6a' : '#ef5350'
                  return (
                    <div key={d.segment} style={{
                      background: 'var(--bg-card, #1e2235)', borderRadius: 8, padding: '10px 12px',
                      borderLeft: `3px solid ${vsColor}`,
                    }}>
                      <div style={{ fontSize: 11, fontWeight: 600, marginBottom: 6, lineHeight: 1.2 }}>{d.segment}</div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                        <MiniGauge value={d.avg_alliance_share} max={50} color="#66bb6a" size={36} />
                        <div>
                          <div style={{ fontSize: 16, fontWeight: 700 }}>{d.avg_alliance_share}%</div>
                          <div style={{ fontSize: 9, color: 'var(--text-muted)' }}>vote share</div>
                        </div>
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, color: 'var(--text-muted)' }}>
                        <span>Win <strong style={{ color: '#5b8def' }}>{d.win_rate}%</strong></span>
                        <span style={{ fontWeight: 600, color: vsColor }}>
                          {d.vs_overall >= 0 ? '+' : ''}{d.vs_overall}%
                        </span>
                      </div>
                      <div style={{ display: 'flex', gap: 8, fontSize: 9, color: 'var(--text-muted)', marginTop: 3 }}>
                        <span>{d.alliance_wins}W</span>
                        <span style={{ color: '#66bb6a' }}>{d.flipped}F</span>
                        <span style={{ color: '#ffa726' }}>{d.competitive_losses}C</span>
                        <span style={{ marginLeft: 'auto' }}>{d.total_acs} ACs</span>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          {/* Key Discoveries */}
          {discoveries.length > 0 && (
            <div style={{ marginBottom: 16 }}>
              <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 8, color: 'var(--text-secondary)' }}>Key discoveries</div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: 8 }}>
                {discoveries.map((d, i) => (
                  <div key={i} style={{
                    background: `${DISC_COLORS[d.type]}08`,
                    border: `1px solid ${DISC_COLORS[d.type]}30`,
                    borderRadius: 8, padding: '10px 12px',
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
                      <span style={{
                        fontSize: 10, fontWeight: 700, width: 18, height: 18, borderRadius: 4,
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        background: `${DISC_COLORS[d.type]}20`, color: DISC_COLORS[d.type],
                      }}>{DISC_ICONS[d.type]}</span>
                      <span style={{ fontSize: 11, fontWeight: 600, color: DISC_COLORS[d.type] }}>{d.title}</span>
                    </div>
                    <div style={{ fontSize: 10, color: 'var(--text-secondary)', lineHeight: 1.4 }}>{d.detail}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Tabbed detail card — close calls margin histogram + opponent filter */}
          <div style={{ background: 'var(--bg-card, #1e2235)', borderRadius: 8, marginBottom: 16 }}>
            <div style={{ display: 'flex', gap: 4, padding: '8px 12px', borderBottom: '1px solid var(--border)', alignItems: 'center' }}>
              <button onClick={() => setActiveTab('flipped')}
                className={`btn-sm ${activeTab === 'flipped' ? 'active' : ''}`}
                style={{ fontSize: 10 }}>
                Flipped ({flippedAcs.length})
              </button>
              <button onClick={() => setActiveTab('competitive')}
                className={`btn-sm ${activeTab === 'competitive' ? 'active' : ''}`}
                style={{ fontSize: 10 }}>
                Close fights ({allCompetitiveLosses.length})
              </button>
              <button onClick={() => setActiveTab('recs')}
                className={`btn-sm ${activeTab === 'recs' ? 'active' : ''}`}
                style={{ fontSize: 10 }}>
                Candidates ({recommendedAcs.length})
              </button>
            </div>

            {/* Compact margin histogram + opponent filter for close fights */}
            {activeTab === 'competitive' && allCompetitiveLosses.length > 0 && (
              <div style={{ padding: '6px 12px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: 12 }}>
                <span style={{ fontSize: 9, color: 'var(--text-muted)', whiteSpace: 'nowrap' }}>Margin</span>
                <div style={{ display: 'flex', gap: 2, alignItems: 'flex-end', height: 24, width: 150, flexShrink: 0 }}>
                  {Object.entries(marginHist).map(([bucket, count]) => {
                    const bucketColor = bucket === '0-1%' ? '#ef5350' : bucket === '1-2%' ? '#ffa726' : '#5b8def'
                    return (
                      <div key={bucket} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 1 }}>
                        <span style={{ fontSize: 7, fontWeight: 600, color: count > 0 ? bucketColor : 'transparent' }}>{count}</span>
                        <div style={{
                          width: '100%', borderRadius: 2,
                          height: Math.max(count / maxHistVal * 16, 1),
                          background: count > 0 ? bucketColor : 'var(--border)',
                        }} />
                      </div>
                    )
                  })}
                </div>
                <div style={{ width: 1, height: 16, background: 'var(--border)', flexShrink: 0 }} />
                <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', alignItems: 'center' }}>
                  <span style={{ fontSize: 9, color: 'var(--text-muted)' }}>vs</span>
                  <button onClick={() => setOppFilter('all')} className="party-chip"
                    style={{
                      fontSize: 9, padding: '1px 6px',
                      borderColor: oppFilter === 'all' ? 'var(--accent)' : undefined,
                      background: oppFilter === 'all' ? 'var(--accent-light)' : undefined,
                      color: oppFilter === 'all' ? 'var(--accent-text)' : undefined,
                    }}>All</button>
                  {compOpponents.map(p => {
                    const c = PARTY_COLORS[p] || '#78909c'
                    return (
                      <button key={p} onClick={() => setOppFilter(p === oppFilter ? 'all' : p)}
                        className="party-chip"
                        style={{
                          fontSize: 9, padding: '1px 6px',
                          borderColor: oppFilter === p ? c : undefined,
                          background: oppFilter === p ? `${c}18` : undefined,
                          color: oppFilter === p ? c : undefined,
                        }}>{p}</button>
                    )
                  })}
                </div>
              </div>
            )}

            <div style={{ padding: '8px 14px' }}>
              {activeTab === 'flipped' && (
                flippedAcs.length === 0 ? (
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', padding: 12, textAlign: 'center' }}>
                    No seats flipped at {transferRate}% transfer
                  </div>
                ) : (
                  flippedAcs.map(ac => (
                    <div key={ac.ac_id} style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '3px 0', borderBottom: '1px solid var(--border)', fontSize: 10 }}>
                      <span style={{ fontSize: 7, fontWeight: 700, padding: '1px 4px', borderRadius: 2, background: '#66bb6a18', color: '#66bb6a', flexShrink: 0, width: 30, textAlign: 'center' }}>FLIP</span>
                      <span style={{ fontWeight: 600, flex: '0 0 140px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{ac.name}</span>
                      <span style={{ color: 'var(--text-muted)', flex: 1 }}>
                        <span style={{ color: '#66bb6a', fontWeight: 600 }}>{ac.alliance_candidate}</span>
                        {' beats '}
                        <span style={{ color: PARTY_COLORS[ac.original_winner] || '#78909c', fontWeight: 600 }}>{ac.original_winner}</span>
                        {' · '}{ac.alliance_combined_share}%
                      </span>
                      <span style={{ fontWeight: 700, color: '#66bb6a', flexShrink: 0, width: 36, textAlign: 'right' }}>+{ac.projected_margin}%</span>
                    </div>
                  ))
                )
              )}

              {activeTab === 'competitive' && (
                competitiveLosses.length === 0 ? (
                  <div style={{ fontSize: 12, color: 'var(--text-muted)', padding: 12, textAlign: 'center' }}>
                    {oppFilter !== 'all' ? `No close fights vs ${oppFilter}` : 'No competitive losses'}
                  </div>
                ) : (() => {
                  const grouped: Record<string, typeof competitiveLosses> = {}
                  for (const ac of competitiveLosses) {
                    const r = resolveRegion(ac.district)
                    ;(grouped[r] ??= []).push(ac)
                  }
                  return REGION_ORDER.filter(r => grouped[r]?.length).map(region => (
                    <div key={region}>
                      <div style={{ fontSize: 9, fontWeight: 600, color: 'var(--text-muted)', padding: '6px 0 3px', textTransform: 'uppercase', letterSpacing: 1, borderBottom: '1px solid var(--border)' }}>
                        {region} ({grouped[region].length})
                      </div>
                      {grouped[region].map(ac => {
                        const allianceIsContender = ac.runner_up?.startsWith('Alliance') || ac.alliance_rank <= 2
                        const cleanRunner = (ac.runner_up || '').replace(/^Alliance \((.+)\)$/, '$1')
                        const cleanWinner = (ac.winner || '').replace(/^Alliance \((.+)\)$/, '$1')
                        const badgeColor = allianceIsContender
                          ? (ac.margin < 2 ? '#ef5350' : '#ffa726')
                          : '#5b8def'
                        const badgeLabel = allianceIsContender
                          ? (ac.margin < 2 ? 'NEAR' : 'COMP')
                          : 'SPLIT'
                        return (
                          <div key={ac.ac_id} style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '3px 0', borderBottom: '1px solid var(--border)', fontSize: 10 }}>
                            <span style={{ fontSize: 7, fontWeight: 700, padding: '1px 4px', borderRadius: 2, background: `${badgeColor}18`, color: badgeColor, flexShrink: 0, width: 30, textAlign: 'center' }}>
                              {badgeLabel}
                            </span>
                            <span style={{ fontWeight: 600, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', flex: '0 0 140px' }}>{ac.name}</span>
                            {allianceIsContender ? (
                              <span style={{ color: 'var(--text-muted)', flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                Alliance ({ac.alliance_candidate}) {ac.alliance_share}% → lost to <span style={{ color: PARTY_COLORS[cleanWinner] || '#78909c', fontWeight: 600 }}>{cleanWinner}</span>
                              </span>
                            ) : (
                              <span style={{ color: 'var(--text-muted)', flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                <span style={{ color: PARTY_COLORS[cleanWinner] || '#78909c', fontWeight: 600 }}>{cleanWinner}</span>
                                {' vs '}
                                <span style={{ color: PARTY_COLORS[cleanRunner] || '#78909c', fontWeight: 600 }}>{cleanRunner}</span>
                                {' · '}{ac.alliance_candidate} {ac.alliance_share}% splits
                              </span>
                            )}
                            <span style={{ fontWeight: 700, color: badgeColor, flexShrink: 0, width: 36, textAlign: 'right' }}>
                              {ac.margin.toFixed(1)}%
                            </span>
                          </div>
                        )
                      })}
                    </div>
                  ))
                })()
              )}

              {activeTab === 'recs' && (
                recommendedAcs.slice(0, 30).map(ac => {
                  const wins = ac.projected_winner.startsWith('Alliance')
                  return (
                    <div key={ac.ac_id} style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '3px 0', borderBottom: '1px solid var(--border)', fontSize: 10 }}>
                      <span style={{ fontSize: 7, fontWeight: 700, padding: '1px 4px', borderRadius: 2, background: `${PARTY_COLORS[ac.alliance_candidate] || '#666'}18`, color: PARTY_COLORS[ac.alliance_candidate] || '#666', flexShrink: 0, width: 30, textAlign: 'center' }}>
                        {ac.alliance_candidate}
                      </span>
                      <span style={{ fontWeight: 600, flex: '0 0 140px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{ac.name}</span>
                      <span style={{ color: 'var(--text-muted)', flex: 1 }}>{ac.district}</span>
                      <span style={{ fontWeight: 600, flexShrink: 0 }}>{ac.alliance_combined_share}%</span>
                      <span style={{ fontWeight: 700, color: wins ? '#66bb6a' : '#ef5350', flexShrink: 0, width: 30, textAlign: 'right' }}>
                        {wins ? 'W' : 'L'}
                      </span>
                    </div>
                  )
                })
              )}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

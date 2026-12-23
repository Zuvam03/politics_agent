import { useState, useEffect } from 'react'
import type { PartyIntelligence } from '../types'
import { PARTY_COLORS } from '../types'
import * as api from '../api/client'

interface Props {
  parties: string[]
}

function HBar({ value, max, color, label, suffix }: { value: number; max: number; color: string; label?: string; suffix?: string }) {
  const pct = Math.min(Math.abs(value) / max * 100, 100)
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      {label && <span style={{ fontSize: 10, color: 'var(--text-muted)', width: 56, flexShrink: 0 }}>{label}</span>}
      <div style={{ display: 'flex', flex: 1, height: 7, borderRadius: 4, overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, transition: 'width 0.3s' }} />
        <div style={{ flex: 1, height: '100%', background: `${color}18` }} />
      </div>
      <span style={{ fontSize: 11, fontWeight: 600, minWidth: 42, textAlign: 'right', color: value < 0 ? 'var(--danger, #ef5350)' : undefined }}>
        {value > 0 && suffix !== '%' ? '+' : ''}{value}{suffix || '%'}
      </span>
    </div>
  )
}

function SwotQuadrant({ title, items, icon, bgColor, textColor }: {
  title: string; items: { label: string; metric: number; detail: string }[];
  icon: string; bgColor: string; textColor: string
}) {
  if (!items.length) return null
  return (
    <div style={{ background: bgColor, borderRadius: 8, padding: '10px 12px', minHeight: 60 }}>
      <div style={{ fontSize: 11, fontWeight: 600, color: textColor, marginBottom: 6, display: 'flex', alignItems: 'center', gap: 4 }}>
        <span>{icon}</span> {title}
      </div>
      {items.map((item, i) => (
        <div key={i} style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 3, lineHeight: 1.4 }}>
          <strong style={{ color: 'var(--text-primary)' }}>{item.label}</strong>
          <span style={{ color: 'var(--text-muted)', marginLeft: 4, fontSize: 10 }}>{item.detail}</span>
        </div>
      ))}
    </div>
  )
}

function MiniDonut({ value, max, color, size }: { value: number; max: number; color: string; size: number }) {
  const r = (size - 4) / 2
  const circumference = 2 * Math.PI * r
  const pct = Math.min(value / max, 1)
  const offset = circumference * (1 - pct)
  return (
    <svg width={size} height={size} style={{ transform: 'rotate(-90deg)' }}>
      <circle cx={size/2} cy={size/2} r={r} fill="none" stroke={`${color}18`} strokeWidth={3} />
      <circle cx={size/2} cy={size/2} r={r} fill="none" stroke={color} strokeWidth={3}
        strokeDasharray={circumference} strokeDashoffset={offset} strokeLinecap="round" />
    </svg>
  )
}

export default function PartyIntelPanel({ parties }: Props) {
  const [selectedParty, setSelectedParty] = useState<string>('')
  const [data, setData] = useState<PartyIntelligence | null>(null)
  const [loading, setLoading] = useState(false)

  const majorParties = parties.filter(p => PARTY_COLORS[p] && p !== 'NOTA' && p !== 'IND')

  useEffect(() => {
    if (!selectedParty) return
    setLoading(true)
    api.getPartyIntelligence(selectedParty).then(d => {
      setData(d)
      setLoading(false)
    }).catch(() => setLoading(false))
  }, [selectedParty])

  const pc = selectedParty ? (PARTY_COLORS[selectedParty] || '#78909c') : '#78909c'

  return (
    <div style={{ borderBottom: '1px solid var(--border)', flexShrink: 0 }}>
      {/* Party chips */}
      <div style={{ padding: '12px 20px 0', display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
        <span style={{ fontSize: 14, fontWeight: 600, marginRight: 6 }}>Party intelligence</span>
        {majorParties.map(p => {
          const c = PARTY_COLORS[p] || '#78909c'
          const active = selectedParty === p
          return (
            <button key={p} onClick={() => setSelectedParty(active ? '' : p)}
              className="party-chip"
              style={{
                borderColor: active ? c : undefined,
                background: active ? `${c}18` : undefined,
                color: active ? c : undefined,
                fontSize: 10, padding: '2px 8px',
              }}>{p}</button>
          )
        })}
      </div>

      {selectedParty && (
        loading ? (
          <div style={{ padding: 24, textAlign: 'center' }}>
            <div className="spinner" style={{ margin: '0 auto 8px' }} />
            <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>Loading...</div>
          </div>
        ) : data ? (
          <div style={{ padding: '12px 20px 16px', maxHeight: 500, overflow: 'auto' }}>
            {/* Summary stat tiles */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 8, marginBottom: 14 }}>
              <div style={{ background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6, padding: '8px 10px', textAlign: 'center' }}>
                <div style={{ fontSize: 20, fontWeight: 700, color: pc }}>{data.summary.seats_won}</div>
                <div style={{ fontSize: 9, color: 'var(--text-muted)', marginTop: 2 }}>seats</div>
              </div>
              <div style={{ background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6, padding: '8px 10px', textAlign: 'center' }}>
                <div style={{ fontSize: 20, fontWeight: 700, color: data.summary.seat_change > 0 ? '#66bb6a' : data.summary.seat_change < 0 ? '#ef5350' : undefined }}>
                  {data.summary.seat_change > 0 ? '+' : ''}{data.summary.seat_change}
                </div>
                <div style={{ fontSize: 9, color: 'var(--text-muted)', marginTop: 2 }}>change</div>
              </div>
              <div style={{ background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6, padding: '8px 10px', textAlign: 'center' }}>
                <div style={{ fontSize: 20, fontWeight: 700 }}>{data.summary.avg_share}%</div>
                <div style={{ fontSize: 9, color: 'var(--text-muted)', marginTop: 2 }}>avg vote</div>
              </div>
              <div style={{ background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6, padding: '8px 10px', textAlign: 'center' }}>
                <div style={{ fontSize: 20, fontWeight: 700, color: data.summary.avg_swing > 0 ? '#66bb6a' : '#ef5350' }}>
                  {data.summary.avg_swing > 0 ? '+' : ''}{data.summary.avg_swing}%
                </div>
                <div style={{ fontSize: 9, color: 'var(--text-muted)', marginTop: 2 }}>swing</div>
              </div>
              <div style={{ background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6, padding: '8px 10px', textAlign: 'center' }}>
                <div style={{ fontSize: 20, fontWeight: 700, color: '#ffa726' }}>{data.summary.close_losses}</div>
                <div style={{ fontSize: 9, color: 'var(--text-muted)', marginTop: 2 }}>near wins</div>
              </div>
            </div>

            {/* Voter recovery - visual */}
            <div style={{ display: 'flex', gap: 10, marginBottom: 14, alignItems: 'center', padding: '8px 12px', background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <MiniDonut value={data.voter_recovery.held_seats} max={Math.max(data.summary.seats_won, 1)} color={pc} size={32} />
                <div>
                  <div style={{ fontSize: 14, fontWeight: 700 }}>{data.voter_recovery.held_seats}</div>
                  <div style={{ fontSize: 9, color: 'var(--text-muted)' }}>held</div>
                </div>
              </div>
              <div style={{ width: 1, height: 24, background: 'var(--border)' }} />
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <MiniDonut value={data.voter_recovery.recovered_seats} max={Math.max(data.summary.seats_won, 1)} color="#66bb6a" size={32} />
                <div>
                  <div style={{ fontSize: 14, fontWeight: 700, color: '#66bb6a' }}>+{data.voter_recovery.recovered_seats}</div>
                  <div style={{ fontSize: 9, color: 'var(--text-muted)' }}>gained</div>
                </div>
              </div>
              <div style={{ width: 1, height: 24, background: 'var(--border)' }} />
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <MiniDonut value={data.voter_recovery.lost_seats} max={Math.max(data.summary.seats_prev, 1)} color="#ef5350" size={32} />
                <div>
                  <div style={{ fontSize: 14, fontWeight: 700, color: '#ef5350' }}>-{data.voter_recovery.lost_seats}</div>
                  <div style={{ fontSize: 9, color: 'var(--text-muted)' }}>lost</div>
                </div>
              </div>
              <div style={{ width: 1, height: 24, background: 'var(--border)' }} />
              <div style={{ fontSize: 10, color: 'var(--text-muted)', lineHeight: 1.3 }}>
                <span style={{ color: '#66bb6a' }}>{data.voter_recovery.grew_share}</span> ACs grew &middot; <span style={{ color: '#ef5350' }}>{data.voter_recovery.shrunk_share}</span> shrunk
              </div>
            </div>

            {/* SWOT Grid */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 14 }}>
              <SwotQuadrant title="Strengths" items={data.swot.strengths} icon="S"
                bgColor="rgba(102,187,106,0.08)" textColor="#66bb6a" />
              <SwotQuadrant title="Weaknesses" items={data.swot.weaknesses} icon="W"
                bgColor="rgba(239,83,80,0.08)" textColor="#ef5350" />
              <SwotQuadrant title="Opportunities" items={data.swot.opportunities} icon="O"
                bgColor="rgba(91,141,239,0.08)" textColor="#5b8def" />
              <SwotQuadrant title="Threats" items={data.swot.threats} icon="T"
                bgColor="rgba(255,167,38,0.08)" textColor="#ffa726" />
            </div>

            {/* Regional & Demographic performance side by side */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 14 }}>
              {/* Regional */}
              <div>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}>By region</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {data.regional_performance.map(r => (
                    <div key={r.region} style={{ background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6, padding: '7px 10px' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                        <span style={{ fontSize: 11, fontWeight: 600 }}>{r.region}</span>
                        <span style={{ fontSize: 10, color: 'var(--text-muted)' }}>{r.wins}/{r.acs}</span>
                      </div>
                      <HBar value={r.avg_share} max={70} color={pc} label="Share" suffix="%" />
                      <div style={{ marginTop: 3 }}>
                        <HBar value={r.swing} max={20} color={r.swing >= 0 ? '#66bb6a' : '#ef5350'} label="Swing" suffix="%" />
                      </div>
                      {r.top_rival && (
                        <div style={{ fontSize: 9, color: 'var(--text-muted)', marginTop: 3 }}>
                          vs <span style={{ color: PARTY_COLORS[r.top_rival] || '#78909c', fontWeight: 600 }}>{r.top_rival}</span> wins {r.top_rival_wins}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Demographic */}
              <div>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}>By voter segment</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {data.demographic_performance.slice(0, 8).map(d => (
                    <div key={d.segment} style={{ background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6, padding: '7px 10px' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                        <span style={{ fontSize: 11, fontWeight: 600 }}>{d.segment}</span>
                        <span style={{ fontSize: 10, color: 'var(--text-muted)' }}>{d.wins}/{d.acs}</span>
                      </div>
                      <HBar value={d.avg_share} max={70} color={pc} label="Share" suffix="%" />
                      <div style={{ marginTop: 3 }}>
                        <HBar value={d.swing} max={20} color={d.swing >= 0 ? '#66bb6a' : '#ef5350'} label="Swing" suffix="%" />
                      </div>
                      {d.top_rival && (
                        <div style={{ fontSize: 9, color: 'var(--text-muted)', marginTop: 3 }}>
                          vs <span style={{ color: PARTY_COLORS[d.top_rival] || '#78909c', fontWeight: 600 }}>{d.top_rival}</span> wins {d.top_rival_wins}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Outperformed - where party does OK but rival wins more */}
            {data.outperformed.length > 0 && (
              <div style={{ marginBottom: 10 }}>
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--text-secondary)', marginBottom: 6 }}>Outperformed by rival</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {data.outperformed.map((o, i) => (
                    <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 8, background: 'var(--bg-inset, #1a1f2e)', borderRadius: 6, padding: '7px 10px' }}>
                      <span style={{ fontSize: 11, fontWeight: 600, flex: 1 }}>{o.segment}</span>
                      <span style={{ fontSize: 11, color: pc }}>{selectedParty}: {o.party_wins}W</span>
                      <span style={{ fontSize: 10, color: 'var(--text-muted)' }}>vs</span>
                      <span style={{ fontSize: 11, color: PARTY_COLORS[o.rival] || '#78909c', fontWeight: 600 }}>{o.rival}: {o.rival_wins}W</span>
                      <span style={{ fontSize: 10, color: 'var(--text-muted)' }}>/ {o.total_acs} ACs</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : null
      )}
    </div>
  )
}

import { useState, useEffect } from 'react'
import type { ACFragility, ACProfile, PatternInsight } from '../types'
import { PARTY_COLORS } from '../types'
import * as api from '../api/client'
import AlliancePanel from './AlliancePanel'

interface Props {
  districts: string[]
  parties: string[]
}

function Tooltip({ text, children }: { text: string; children: React.ReactNode }) {
  const [show, setShow] = useState(false)
  return (
    <span
      style={{ position: 'relative', cursor: 'help' }}
      onMouseEnter={() => setShow(true)}
      onMouseLeave={() => setShow(false)}
    >
      {children}
      {show && (
        <div style={{
          position: 'absolute', bottom: '100%', left: '50%', transform: 'translateX(-50%)',
          background: '#1a1a2e', border: '1px solid var(--border)', borderRadius: 6,
          padding: '8px 12px', fontSize: 11, lineHeight: 1.4, color: 'var(--text-primary)',
          whiteSpace: 'pre-line', zIndex: 100, minWidth: 220, maxWidth: 340,
          boxShadow: '0 4px 16px rgba(0,0,0,0.5)', pointerEvents: 'none',
          marginBottom: 6,
        }}>
          {text}
        </div>
      )}
    </span>
  )
}

function FragilityBar({ score }: { score: number }) {
  const color = score >= 70 ? '#f44336' : score >= 40 ? '#ff9800' : '#4caf50'
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
      <div style={{ width: 60, height: 6, background: 'rgba(255,255,255,0.1)', borderRadius: 3 }}>
        <div style={{ width: `${score}%`, height: '100%', background: color, borderRadius: 3 }} />
      </div>
      <span style={{ fontSize: 11, color, fontWeight: 600 }}>{score}</span>
    </div>
  )
}

function CompBadge({ comp }: { comp: string }) {
  const colors: Record<string, string> = {
    Swing: '#f44336', Competitive: '#ff9800', Comfortable: '#2196f3', Safe: '#4caf50',
  }
  return (
    <span style={{
      padding: '1px 6px', borderRadius: 3, fontSize: 10, fontWeight: 600,
      background: `${colors[comp] || '#666'}22`, color: colors[comp] || '#666',
      border: `1px solid ${colors[comp] || '#666'}44`,
    }}>{comp}</span>
  )
}

function TrendChart({ profile }: { profile: ACProfile }) {
  const elections = profile.trends.elections
  if (elections.length === 0) return null

  const topParties = Object.entries(profile.trends.party_trends)
    .map(([p, pts]) => ({ party: p, maxShare: Math.max(...pts.map(pt => pt.share)) }))
    .sort((a, b) => b.maxShare - a.maxShare)
    .slice(0, 5)
    .map(x => x.party)

  const W = 280, H = 120, PAD = 30, RIGHT_PAD = 10
  const plotW = W - PAD - RIGHT_PAD, plotH = H - 30
  const maxY = Math.max(
    ...topParties.flatMap(p =>
      (profile.trends.party_trends[p] || []).map(pt => pt.share)
    ),
    10
  )

  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', height: 'auto' }}>
      {[0, 25, 50, 75].filter(v => v <= maxY + 10).map(v => (
        <g key={v}>
          <line x1={PAD} y1={H - 20 - (v / maxY) * plotH} x2={W - RIGHT_PAD}
            y2={H - 20 - (v / maxY) * plotH} stroke="rgba(255,255,255,0.08)" />
          <text x={PAD - 4} y={H - 17 - (v / maxY) * plotH} fontSize="7"
            fill="rgba(255,255,255,0.4)" textAnchor="end">{v}%</text>
        </g>
      ))}
      {elections.map((e, i) => (
        <text key={e.year} x={PAD + (i / Math.max(elections.length - 1, 1)) * plotW}
          y={H - 6} fontSize="7" fill="rgba(255,255,255,0.5)" textAnchor="middle">
          {e.year}
        </text>
      ))}
      {topParties.map(party => {
        const pts = profile.trends.party_trends[party] || []
        if (pts.length < 2) return null
        const color = PARTY_COLORS[party] || '#999'
        const path = pts.map((pt, i) => {
          const x = PAD + (i / Math.max(pts.length - 1, 1)) * plotW
          const y = H - 20 - (pt.share / maxY) * plotH
          return `${i === 0 ? 'M' : 'L'} ${x} ${y}`
        }).join(' ')
        return (
          <g key={party}>
            <path d={path} fill="none" stroke={color} strokeWidth="1.5" />
            {pts.map((pt, i) => (
              <circle key={i} cx={PAD + (i / Math.max(pts.length - 1, 1)) * plotW}
                cy={H - 20 - (pt.share / maxY) * plotH} r="2.5" fill={color} />
            ))}
            <text x={PAD + plotW + 3}
              y={H - 20 - ((pts[pts.length - 1]?.share ?? 0) / maxY) * plotH + 3}
              fontSize="7" fill={color}>{party}</text>
          </g>
        )
      })}
    </svg>
  )
}

export default function IntelPage({ districts, parties }: Props) {
  const [intelView, setIntelView] = useState<'fragility' | 'alliance'>('fragility')
  const [fragilityData, setFragilityData] = useState<ACFragility[]>([])
  const [patterns, setPatterns] = useState<PatternInsight[]>([])
  const [selectedAcId, setSelectedAcId] = useState<string | null>(null)
  const [profile, setProfile] = useState<ACProfile | null>(null)
  const [filterDistrict, setFilterDistrict] = useState('')
  const [filterParty, setFilterParty] = useState('')
  const [filterComp, setFilterComp] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [sortBy, setSortBy] = useState<'fragility' | 'margin' | 'name'>('fragility')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    Promise.all([api.getFragility(), api.getPatterns()])
      .then(([frag, pat]) => {
        setFragilityData(frag.acs)
        setPatterns(pat.patterns)
      })
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    if (!selectedAcId) { setProfile(null); return }
    api.getACProfile(selectedAcId).then(setProfile)
  }, [selectedAcId])

  const filtered = fragilityData.filter(ac => {
    if (filterDistrict && ac.district !== filterDistrict) return false
    if (filterParty && ac.winner !== filterParty) return false
    if (filterComp && ac.competitiveness !== filterComp) return false
    if (searchTerm && !ac.name.toLowerCase().includes(searchTerm.toLowerCase())) return false
    return true
  })

  const sorted = [...filtered].sort((a, b) => {
    if (sortBy === 'fragility') return b.fragility_score - a.fragility_score
    if (sortBy === 'margin') return a.margin - b.margin
    return a.name.localeCompare(b.name)
  })

  if (loading) {
    return <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-secondary)' }}>Loading intelligence data...</div>
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
      {/* Sub-tabs */}
      <div style={{ display: 'flex', gap: 2, padding: '4px 10px', borderBottom: '1px solid var(--border)', flexShrink: 0 }}>
        {(['fragility', 'alliance'] as const).map(v => (
          <button key={v} onClick={() => setIntelView(v)} style={{
            padding: '4px 14px', fontSize: 12, fontWeight: 600, cursor: 'pointer',
            background: intelView === v ? 'var(--accent)' : 'transparent',
            color: intelView === v ? '#fff' : 'var(--text-secondary)',
            border: 'none', borderRadius: 4,
          }}>
            {v === 'fragility' ? 'AC Analysis' : 'Alliance Simulator'}
          </button>
        ))}
      </div>

      {intelView === 'alliance' ? (
        <AlliancePanel parties={parties} />
      ) : (

      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
      {/* Left: AC list */}
      <div style={{ width: 380, borderRight: '1px solid var(--border)', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        {/* Filters */}
        <div style={{ padding: '8px 10px', borderBottom: '1px solid var(--border)', fontSize: 11 }}>
          <input
            type="text" placeholder="Search ACs..."
            value={searchTerm} onChange={e => setSearchTerm(e.target.value)}
            style={{ width: '100%', marginBottom: 4, padding: '4px 8px', background: 'var(--bg-secondary)', border: '1px solid var(--border)', color: 'var(--text-primary)', borderRadius: 4, fontSize: 11 }}
          />
          <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
            <select value={filterDistrict} onChange={e => setFilterDistrict(e.target.value)}
              style={{ flex: 1, fontSize: 10, padding: '2px 4px', background: 'var(--bg-secondary)', border: '1px solid var(--border)', color: 'var(--text-primary)', borderRadius: 3 }}>
              <option value="">All Districts</option>
              {districts.map(d => <option key={d} value={d}>{d}</option>)}
            </select>
            <select value={filterParty} onChange={e => setFilterParty(e.target.value)}
              style={{ flex: 1, fontSize: 10, padding: '2px 4px', background: 'var(--bg-secondary)', border: '1px solid var(--border)', color: 'var(--text-primary)', borderRadius: 3 }}>
              <option value="">All Parties</option>
              {parties.filter(p => PARTY_COLORS[p]).map(p => <option key={p} value={p}>{p}</option>)}
            </select>
            <select value={filterComp} onChange={e => setFilterComp(e.target.value)}
              style={{ flex: 1, fontSize: 10, padding: '2px 4px', background: 'var(--bg-secondary)', border: '1px solid var(--border)', color: 'var(--text-primary)', borderRadius: 3 }}>
              <option value="">All Types</option>
              <option value="Swing">Swing</option>
              <option value="Competitive">Competitive</option>
              <option value="Comfortable">Comfortable</option>
              <option value="Safe">Safe</option>
            </select>
          </div>
          <div style={{ display: 'flex', gap: 4, marginTop: 4 }}>
            <span style={{ color: 'var(--text-secondary)', fontSize: 10 }}>Sort:</span>
            {(['fragility', 'margin', 'name'] as const).map(s => (
              <button key={s} onClick={() => setSortBy(s)}
                style={{ fontSize: 10, padding: '1px 6px', borderRadius: 3, border: '1px solid var(--border)', cursor: 'pointer', background: sortBy === s ? 'var(--accent)' : 'transparent', color: sortBy === s ? '#fff' : 'var(--text-secondary)' }}>
                {s === 'fragility' ? 'Fragility' : s === 'margin' ? 'Margin' : 'Name'}
              </button>
            ))}
            <span style={{ marginLeft: 'auto', color: 'var(--text-secondary)', fontSize: 10 }}>{sorted.length} ACs</span>
          </div>
        </div>

        {/* AC rows */}
        <div style={{ flex: 1, overflow: 'auto' }}>
          {sorted.map(ac => (
            <div key={ac.ac_id}
              onClick={() => setSelectedAcId(ac.ac_id)}
              style={{
                padding: '6px 10px', cursor: 'pointer', borderBottom: '1px solid rgba(255,255,255,0.04)',
                background: selectedAcId === ac.ac_id ? 'rgba(33,150,243,0.1)' : 'transparent',
              }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <span style={{ fontSize: 12, fontWeight: 600 }}>{ac.name}</span>
                  <span style={{ fontSize: 10, color: 'var(--text-secondary)', marginLeft: 6 }}>{ac.district}</span>
                </div>
                <CompBadge comp={ac.competitiveness} />
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 2 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontSize: 11, color: PARTY_COLORS[ac.winner] || '#999' }}>{ac.winner}</span>
                  <span style={{ fontSize: 10, color: 'var(--text-secondary)' }}>+{ac.margin}%</span>
                </div>
                <Tooltip text={ac.fragility_explanation}>
                  <FragilityBar score={ac.fragility_score} />
                </Tooltip>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Center: Patterns + details */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        {/* Pattern insights bar */}
        <div style={{ padding: '8px 12px', borderBottom: '1px solid var(--border)', maxHeight: 160, overflow: 'auto' }}>
          <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>Pattern Insights</div>
          {patterns.slice(0, 8).map((p, i) => (
            <div key={i} style={{ fontSize: 11, padding: '3px 0', borderBottom: '1px solid rgba(255,255,255,0.04)', display: 'flex', gap: 8, alignItems: 'flex-start' }}>
              <span style={{
                padding: '1px 5px', borderRadius: 3, fontSize: 9, fontWeight: 600, whiteSpace: 'nowrap',
                background: p.type === 'party_surge' ? '#4caf5022' : p.type === 'party_decline' ? '#f4433622' : p.type === 'flipped_seats' ? '#ff980022' : '#2196f322',
                color: p.type === 'party_surge' ? '#4caf50' : p.type === 'party_decline' ? '#f44336' : p.type === 'flipped_seats' ? '#ff9800' : '#2196f3',
              }}>
                {p.type === 'party_surge' ? 'SURGE' : p.type === 'party_decline' ? 'DECLINE' : p.type === 'flipped_seats' ? 'FLIPS' : p.type === 'close_losses' ? 'TARGET' : 'INFO'}
              </span>
              <span style={{ color: 'var(--text-primary)' }}>
                {p.description}
                {p.flips && (
                  <span style={{ color: 'var(--text-secondary)', marginLeft: 4 }}>
                    ({Object.entries(p.flips).map(([k, v]) => `${k}: ${v}`).join(', ')})
                  </span>
                )}
              </span>
            </div>
          ))}
        </div>

        {/* AC detail panel */}
        <div style={{ flex: 1, overflow: 'auto', padding: 12 }}>
          {!profile ? (
            <div style={{ color: 'var(--text-secondary)', textAlign: 'center', marginTop: 40, fontSize: 13 }}>
              Select an AC from the list to see its full profile
            </div>
          ) : (
            <>
              <div style={{ marginBottom: 12 }}>
                <div style={{ fontSize: 18, fontWeight: 700 }}>{profile.name}</div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                  {profile.district} &middot; PC: {profile.current_pc} &middot; Pop: {profile.population.toLocaleString()}
                </div>
              </div>

              {/* Scores side-by-side */}
              <div style={{ display: 'flex', gap: 12, marginBottom: 16 }}>
                <div style={{ flex: 1, background: 'var(--bg-secondary)', borderRadius: 8, padding: 12 }}>
                  <Tooltip text={profile.fragility.explanation}>
                    <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 4 }}>Fragility Index</div>
                  </Tooltip>
                  <div style={{ fontSize: 28, fontWeight: 700, color: profile.fragility.score >= 70 ? '#f44336' : profile.fragility.score >= 40 ? '#ff9800' : '#4caf50' }}>
                    {profile.fragility.score}<span style={{ fontSize: 14 }}>/100</span>
                  </div>
                  {Object.entries(profile.fragility.factors).map(([k, v]) => (
                    <Tooltip key={k} text={v.detail}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, marginTop: 2 }}>
                        <span style={{ color: 'var(--text-secondary)', textTransform: 'capitalize' }}>{k.replace('_', ' ')}</span>
                        <span>{v.score}/{v.max}</span>
                      </div>
                    </Tooltip>
                  ))}
                </div>
                <div style={{ flex: 1, background: 'var(--bg-secondary)', borderRadius: 8, padding: 12 }}>
                  <Tooltip text={profile.consolidation.explanation}>
                    <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginBottom: 4 }}>Consolidation</div>
                  </Tooltip>
                  <div style={{ fontSize: 28, fontWeight: 700, color: profile.consolidation.score >= 70 ? '#4caf50' : profile.consolidation.score >= 40 ? '#ff9800' : '#f44336' }}>
                    {profile.consolidation.score}<span style={{ fontSize: 14 }}>/100</span>
                  </div>
                  {Object.entries(profile.consolidation.factors).map(([k, v]) => (
                    <Tooltip key={k} text={v.detail}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, marginTop: 2 }}>
                        <span style={{ color: 'var(--text-secondary)', textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</span>
                        <span>{v.score}/{v.max}</span>
                      </div>
                    </Tooltip>
                  ))}
                </div>
              </div>

              {/* Latest result */}
              <div style={{ marginBottom: 16 }}>
                <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>Latest Result</div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ color: PARTY_COLORS[profile.latest_winner] || '#fff', fontWeight: 700, fontSize: 16 }}>
                    {profile.latest_winner}
                  </span>
                  <CompBadge comp={profile.competitiveness} />
                  <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>+{profile.latest_margin}% margin</span>
                </div>
              </div>

              {/* Trend chart */}
              <div style={{ marginBottom: 16 }}>
                <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>Vote Share Trends</div>
                <div style={{ background: 'var(--bg-secondary)', borderRadius: 8, padding: '8px 4px' }}>
                  <TrendChart profile={profile} />
                </div>
              </div>

              {/* Election history */}
              <div style={{ marginBottom: 16 }}>
                <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>Election History</div>
                {profile.trends.elections.map(e => (
                  <div key={e.election_id} style={{ padding: '4px 0', borderBottom: '1px solid rgba(255,255,255,0.04)', fontSize: 11 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ fontWeight: 600 }}>{e.name}</span>
                      <span style={{ color: PARTY_COLORS[e.winner] || '#999' }}>
                        {e.winner} +{e.margin}%
                      </span>
                    </div>
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 2 }}>
                      {Object.entries(e.shares)
                        .sort(([, a], [, b]) => b - a)
                        .slice(0, 5)
                        .map(([p, s]) => (
                          <span key={p} style={{ color: PARTY_COLORS[p] || '#999', fontSize: 10 }}>
                            {p}: {s}%
                          </span>
                        ))}
                    </div>
                  </div>
                ))}
              </div>

              {/* Swing analysis */}
              {profile.trends.swings.length > 0 && (
                <div style={{ marginBottom: 16 }}>
                  <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>Inter-Election Swings</div>
                  {profile.trends.swings.map((s, i) => (
                    <div key={i} style={{ padding: '4px 0', borderBottom: '1px solid rgba(255,255,255,0.04)', fontSize: 11 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span>{s.from_election} → {s.to_election}</span>
                        {s.winner_changed && (
                          <span style={{ color: '#ff9800', fontSize: 10, fontWeight: 600 }}>FLIPPED</span>
                        )}
                      </div>
                      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 2 }}>
                        {Object.entries(s.party_swings)
                          .sort(([, a], [, b]) => Math.abs(b) - Math.abs(a))
                          .slice(0, 5)
                          .map(([p, d]) => (
                            <span key={p} style={{ fontSize: 10, color: d > 0 ? '#4caf50' : '#f44336' }}>
                              {p}: {d > 0 ? '+' : ''}{d}%
                            </span>
                          ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Demographics */}
              {Object.keys(profile.demographics).length > 0 && (
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 6 }}>Demographics (Census 2011)</div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '2px 12px', fontSize: 11 }}>
                    {[
                      ['hindu_pct', 'Hindu'], ['muslim_pct', 'Muslim'], ['christian_pct', 'Christian'],
                      ['sc_pct', 'SC'], ['st_pct', 'ST'], ['literacy_pct', 'Literacy'],
                      ['urban_pct', 'Urban'], ['sex_ratio', 'Sex Ratio'],
                    ].map(([key, label]) => {
                      const val = profile.demographics[key]
                      if (val == null) return null
                      return (
                        <div key={key} style={{ display: 'flex', justifyContent: 'space-between', padding: '2px 0' }}>
                          <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
                          <span>{key === 'sex_ratio' ? Math.round(val) : val.toFixed(1)}
                            {key !== 'sex_ratio' ? '%' : ''}</span>
                        </div>
                      )
                    })}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>

      )}
    </div>
  )
}

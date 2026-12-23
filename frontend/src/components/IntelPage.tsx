import { useState, useEffect } from 'react'
import type { ACFragility, ACProfile, PatternInsight } from '../types'
import { PARTY_COLORS } from '../types'
import * as api from '../api/client'
import AlliancePanel from './AlliancePanel'
import PartyIntelPanel from './PartyIntelPanel'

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
          background: 'var(--bg-card)', border: '1px solid var(--border-strong)', borderRadius: 'var(--radius)',
          padding: '10px 14px', fontSize: 11, lineHeight: 1.5, color: 'var(--text-primary)',
          whiteSpace: 'pre-line', zIndex: 100, minWidth: 220, maxWidth: 340,
          boxShadow: '0 8px 32px rgba(0,0,0,0.5)', pointerEvents: 'none',
          marginBottom: 8,
        }}>
          {text}
        </div>
      )}
    </span>
  )
}

function FragilityBar({ score }: { score: number }) {
  const color = score >= 70 ? 'var(--danger)' : score >= 40 ? 'var(--warning)' : 'var(--success)'
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <div style={{ width: 60, height: 5, background: 'var(--bg-inset)', borderRadius: 3 }}>
        <div style={{ width: `${score}%`, height: '100%', background: color, borderRadius: 3 }} />
      </div>
      <span style={{ fontSize: 11, color, fontWeight: 600 }}>{score}</span>
    </div>
  )
}

function CompBadge({ comp }: { comp: string }) {
  const colors: Record<string, string> = {
    Swing: '#ef5350', Competitive: '#ffa726', Comfortable: '#5b8def', Safe: '#4caf50',
  }
  const c = colors[comp] || '#78909c'
  return (
    <span className="comp-badge" style={{
      background: `${c}18`, color: c, border: `1px solid ${c}30`,
    }}>{comp}</span>
  )
}

function MiniPie({ slices, size = 56 }: { slices: { value: number; color: string }[]; size?: number }) {
  const r = size / 2 - 4
  const circumference = 2 * Math.PI * r
  const strokeWidth = size * 0.125
  let offset = 0
  return (
    <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size}>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--border)" strokeWidth={strokeWidth} />
      {slices.filter(s => s.value > 0).map((s, i) => {
        const dash = (s.value / 100) * circumference
        const el = (
          <circle key={i} cx={size / 2} cy={size / 2} r={r} fill="none"
            stroke={s.color} strokeWidth={strokeWidth}
            strokeDasharray={`${dash} ${circumference - dash}`}
            strokeDashoffset={-offset}
            transform={`rotate(-90 ${size / 2} ${size / 2})`} />
        )
        offset += dash
        return el
      })}
    </svg>
  )
}

function HorizontalGauge({ value, max = 100, color, label, suffix = '%', displayValue }: {
  value: number; max?: number; color: string; label: string; suffix?: string; displayValue?: string
}) {
  const pct = Math.min((value / max) * 100, 100)
  return (
    <div style={{ marginBottom: 8 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, marginBottom: 3 }}>
        <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
        <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
          {displayValue ?? (suffix === '' ? Math.round(value) : value.toFixed(1) + suffix)}
        </span>
      </div>
      <div style={{ display: 'flex', height: 6, borderRadius: 3, overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, transition: 'width 0.3s' }} />
        <div style={{ flex: 1, height: '100%', background: `${color}25` }} />
      </div>
    </div>
  )
}

function getDensityInfo(density: number): { pct: number; label: string } {
  const normalized = Math.min(100, (Math.sqrt(density) / Math.sqrt(5000)) * 100)
  let label: string
  if (density > 5000) label = 'Very High'
  else if (density > 2000) label = 'High'
  else if (density > 800) label = 'Moderate'
  else if (density > 300) label = 'Low'
  else label = 'Very Low'
  return { pct: Math.min(normalized, 100), label }
}

function getCompLabel(margin: number): { label: string; color: string } {
  if (margin > 20) return { label: 'Safe', color: '#4caf50' }
  if (margin > 10) return { label: 'Comfortable', color: '#5b8def' }
  if (margin > 5) return { label: 'Competitive', color: '#ffa726' }
  return { label: 'Swing', color: '#ef5350' }
}

function ElectoralBarChart({ profile }: { profile: ACProfile }) {
  const [selectedParties, setSelectedParties] = useState<Set<string>>(new Set())

  const elections = profile.trends.elections
  if (elections.length === 0) return null

  const allParties = new Set<string>()
  elections.forEach(e => Object.keys(e.shares).forEach(p => allParties.add(p)))

  const topParties = [...allParties]
    .map(p => ({ party: p, maxShare: Math.max(...elections.map(e => e.shares[p] || 0)) }))
    .sort((a, b) => b.maxShare - a.maxShare)
    .slice(0, 6)
    .map(x => x.party)

  const visibleParties = selectedParties.size > 0
    ? topParties.filter(p => selectedParties.has(p))
    : topParties

  const toggleParty = (party: string) => {
    setSelectedParties(prev => {
      const next = new Set(prev)
      if (next.has(party)) next.delete(party)
      else next.add(party)
      return next
    })
  }

  const maxShare = Math.max(
    ...elections.flatMap(e => visibleParties.map(p => e.shares[p] || 0)),
    10
  )
  const yMax = Math.ceil(maxShare / 10) * 10 + 5

  const swingMap = new Map<string, { party_swings: Record<string, number>; winner_changed: boolean }>()
  for (const s of profile.trends.swings) {
    swingMap.set(s.to_election, s)
  }

  const BAR_HEIGHT = 180

  return (
    <div>
      {/* Party filter chips */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 14 }}>
        {topParties.map(party => {
          const color = PARTY_COLORS[party] || '#78909c'
          const active = selectedParties.size === 0 || selectedParties.has(party)
          return (
            <button key={party} onClick={() => toggleParty(party)}
              style={{
                display: 'flex', alignItems: 'center', gap: 5,
                padding: '4px 12px', borderRadius: 16,
                border: `1.5px solid ${color}`, background: 'transparent',
                color, fontSize: 11, fontWeight: 600, cursor: 'pointer',
                opacity: active ? 1 : 0.3, transition: 'opacity 0.15s',
                fontFamily: 'var(--font-sans)',
              }}>
              <span style={{ width: 8, height: 8, borderRadius: 2, background: color }} />
              {party}
            </button>
          )
        })}
        {selectedParties.size > 0 && (
          <button onClick={() => setSelectedParties(new Set())}
            style={{
              padding: '4px 10px', borderRadius: 16, border: '1px solid var(--border)',
              background: 'transparent', color: 'var(--text-muted)', fontSize: 10,
              cursor: 'pointer', fontFamily: 'var(--font-sans)',
            }}>
            Show all
          </button>
        )}
      </div>

      {/* Chart */}
      <div style={{ background: 'var(--bg-inset)', borderRadius: 'var(--radius)', padding: '16px 12px 8px' }}>
        <div style={{ display: 'flex', gap: 0 }}>
          {/* Y axis labels */}
          <div style={{ width: 32, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: BAR_HEIGHT, paddingRight: 4 }}>
            {[yMax, Math.round(yMax * 0.75), Math.round(yMax * 0.5), Math.round(yMax * 0.25), 0].map(v => (
              <span key={v} style={{ fontSize: 9, color: 'var(--text-muted)', textAlign: 'right' }}>{v}%</span>
            ))}
          </div>

          {/* Election columns */}
          <div style={{ flex: 1, display: 'flex', justifyContent: 'space-around', position: 'relative' }}>
            {/* Grid lines */}
            <div style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }}>
              {[0, 0.25, 0.5, 0.75, 1].map(pct => (
                <div key={pct} style={{
                  position: 'absolute', top: `${pct * 100}%`, left: 0, right: 0,
                  borderTop: '1px solid rgba(255,255,255,0.04)',
                }} />
              ))}
            </div>

            {elections.map(e => {
              const swing = swingMap.get(e.name)
              const comp = getCompLabel(e.margin)
              return (
                <div key={e.election_id} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', flex: 1 }}>
                  {/* Bars */}
                  <div style={{ display: 'flex', gap: 2, alignItems: 'flex-end', height: BAR_HEIGHT, padding: '0 4px' }}>
                    {visibleParties.map(party => {
                      const share = e.shares[party] || 0
                      const isWinner = party === e.winner
                      const barH = (share / yMax) * BAR_HEIGHT
                      const color = PARTY_COLORS[party] || '#78909c'
                      return (
                        <div key={party} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', position: 'relative' }}>
                          {share > 0 && (
                            <span style={{
                              fontSize: 8, fontWeight: 600, color, marginBottom: 2, whiteSpace: 'nowrap',
                            }}>
                              {share.toFixed(1)}
                            </span>
                          )}
                          {isWinner && (
                            <span style={{
                              fontSize: 7, background: 'var(--accent-light)', color: 'var(--accent-text)',
                              padding: '1px 4px', borderRadius: 3, marginBottom: 1, whiteSpace: 'nowrap',
                            }}>Won</span>
                          )}
                          <div style={{
                            width: Math.max(16, Math.min(28, 120 / visibleParties.length)),
                            height: Math.max(2, barH),
                            background: color,
                            borderRadius: '3px 3px 0 0',
                            opacity: isWinner ? 1 : 0.75,
                            transition: 'height 0.3s',
                          }} />
                        </div>
                      )
                    })}
                  </div>

                  {/* Election label */}
                  <div style={{
                    borderTop: '1px solid var(--border)', paddingTop: 6, marginTop: 2,
                    textAlign: 'center', width: '100%',
                  }}>
                    <div style={{ fontSize: 10, fontWeight: 600, color: 'var(--text-primary)' }}>
                      {e.year}
                    </div>
                    <div style={{ fontSize: 8, color: 'var(--text-muted)', lineHeight: 1.3 }}>
                      {e.type === 'assembly' ? 'Assembly' : 'Lok Sabha'}
                    </div>
                  </div>

                  {/* Annotations */}
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 3, justifyContent: 'center', marginTop: 4 }}>
                    <span style={{
                      fontSize: 8, fontWeight: 600, padding: '1px 6px', borderRadius: 4,
                      background: `${comp.color}18`, color: comp.color,
                    }}>
                      {comp.label} +{e.margin.toFixed(1)}%
                    </span>
                    {swing?.winner_changed && (
                      <span style={{
                        fontSize: 8, fontWeight: 600, padding: '1px 6px', borderRadius: 4,
                        background: 'var(--warning-bg)', color: 'var(--warning)',
                      }}>Flipped</span>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </div>
    </div>
  )
}

function DemographicsSection({ demographics }: { demographics: Record<string, number> }) {
  if (Object.keys(demographics).length === 0) return null

  const hindu = demographics.hindu_pct || 0
  const muslim = demographics.muslim_pct || 0
  const christian = demographics.christian_pct || 0
  const otherRel = demographics.other_religion_pct || 0
  const sc = demographics.sc_pct || 0
  const st = demographics.st_pct || 0
  const literate = demographics.literacy_pct || 0
  const urban = demographics.urban_pct || 0

  return (
    <div>
      <div style={{ fontSize: 15, fontWeight: 600, marginBottom: 12 }}>Demographics</div>

      {/* Pie chart cards */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 16 }}>
        {/* Religion */}
        <div style={{ background: 'var(--bg-inset)', borderRadius: 'var(--radius-sm)', padding: 12, display: 'flex', alignItems: 'center', gap: 12 }}>
          <MiniPie slices={[
            { value: hindu, color: '#ff9800' },
            { value: muslim, color: '#2196f3' },
            { value: christian, color: '#4caf50' },
            { value: otherRel, color: '#78909c' },
          ]} />
          <div style={{ fontSize: 11, lineHeight: 1.7 }}>
            <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 2, textTransform: 'uppercase', letterSpacing: '0.5px' }}>Religion</div>
            {hindu > 1 && <div><span style={{ display: 'inline-block', width: 7, height: 7, borderRadius: 2, background: '#ff9800', marginRight: 5, verticalAlign: 'middle' }} />Hindu <span style={{ fontWeight: 600 }}>{hindu.toFixed(1)}%</span></div>}
            {muslim > 1 && <div><span style={{ display: 'inline-block', width: 7, height: 7, borderRadius: 2, background: '#2196f3', marginRight: 5, verticalAlign: 'middle' }} />Muslim <span style={{ fontWeight: 600 }}>{muslim.toFixed(1)}%</span></div>}
            {christian > 1 && <div><span style={{ display: 'inline-block', width: 7, height: 7, borderRadius: 2, background: '#4caf50', marginRight: 5, verticalAlign: 'middle' }} />Christian <span style={{ fontWeight: 600 }}>{christian.toFixed(1)}%</span></div>}
            {otherRel > 1 && <div><span style={{ display: 'inline-block', width: 7, height: 7, borderRadius: 2, background: '#78909c', marginRight: 5, verticalAlign: 'middle' }} />Other <span style={{ fontWeight: 600 }}>{otherRel.toFixed(1)}%</span></div>}
          </div>
        </div>

        {/* Caste */}
        <div style={{ background: 'var(--bg-inset)', borderRadius: 'var(--radius-sm)', padding: 12, display: 'flex', alignItems: 'center', gap: 12 }}>
          <MiniPie slices={[
            { value: sc, color: '#7c4dff' },
            { value: st, color: '#00bfa5' },
            { value: 100 - sc - st, color: 'rgba(255,255,255,0.08)' },
          ]} />
          <div style={{ fontSize: 11, lineHeight: 1.7 }}>
            <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 2, textTransform: 'uppercase', letterSpacing: '0.5px' }}>Caste</div>
            <div><span style={{ display: 'inline-block', width: 7, height: 7, borderRadius: 2, background: '#7c4dff', marginRight: 5, verticalAlign: 'middle' }} />SC <span style={{ fontWeight: 600 }}>{sc.toFixed(1)}%</span></div>
            <div><span style={{ display: 'inline-block', width: 7, height: 7, borderRadius: 2, background: '#00bfa5', marginRight: 5, verticalAlign: 'middle' }} />ST <span style={{ fontWeight: 600 }}>{st.toFixed(1)}%</span></div>
          </div>
        </div>

        {/* Literacy */}
        <div style={{ background: 'var(--bg-inset)', borderRadius: 'var(--radius-sm)', padding: 12, display: 'flex', alignItems: 'center', gap: 12 }}>
          <MiniPie slices={[
            { value: literate, color: '#2196f3' },
            { value: 100 - literate, color: 'rgba(255,255,255,0.08)' },
          ]} />
          <div style={{ fontSize: 11, lineHeight: 1.7 }}>
            <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 2, textTransform: 'uppercase', letterSpacing: '0.5px' }}>Literacy</div>
            <div><span style={{ fontWeight: 600 }}>{literate.toFixed(1)}%</span> literate</div>
            {demographics.male_literacy_pct && (
              <div style={{ color: 'var(--text-muted)', fontSize: 10 }}>
                M: {demographics.male_literacy_pct.toFixed(1)}% / F: {(demographics.female_literacy_pct || 0).toFixed(1)}%
              </div>
            )}
          </div>
        </div>

        {/* Urbanization */}
        <div style={{ background: 'var(--bg-inset)', borderRadius: 'var(--radius-sm)', padding: 12, display: 'flex', alignItems: 'center', gap: 12 }}>
          <MiniPie slices={[
            { value: urban, color: '#ffa726' },
            { value: 100 - urban, color: 'rgba(255,255,255,0.08)' },
          ]} />
          <div style={{ fontSize: 11, lineHeight: 1.7 }}>
            <div style={{ fontSize: 10, color: 'var(--text-muted)', marginBottom: 2, textTransform: 'uppercase', letterSpacing: '0.5px' }}>Urbanization</div>
            <div><span style={{ fontWeight: 600 }}>{urban.toFixed(1)}%</span> urban</div>
          </div>
        </div>
      </div>

      {/* Socioeconomic indicators as gauges */}
      <div style={{ background: 'var(--bg-inset)', borderRadius: 'var(--radius-sm)', padding: 14 }}>
        <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 10, color: 'var(--text-secondary)' }}>Socioeconomic profile</div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 16px' }}>
          {demographics.worker_participation_pct != null && (
            <HorizontalGauge value={demographics.worker_participation_pct} color="#5b8def" label="Worker participation" />
          )}
          {demographics.cultivator_pct != null && (
            <HorizontalGauge value={demographics.cultivator_pct} color="#4caf50" label="Cultivators (of workers)" />
          )}
          {demographics.agri_labourer_pct != null && (
            <HorizontalGauge value={demographics.agri_labourer_pct} color="#ffa726" label="Agri labourers (of workers)" />
          )}
          {demographics.other_worker_pct != null && (
            <HorizontalGauge value={demographics.other_worker_pct} color="#00bcd4" label="Services/industry workers" />
          )}
          {demographics.household_industry_pct != null && (
            <HorizontalGauge value={demographics.household_industry_pct} max={20} color="#e91e63" label="Household industry" />
          )}
          {demographics.graduate_pct != null && (
            <HorizontalGauge value={demographics.graduate_pct} max={20} color="#7c4dff" label="Graduate+" />
          )}
          {demographics.sex_ratio != null && (
            <HorizontalGauge value={(demographics.sex_ratio / 1100) * 100} max={100} color="#ef5350"
              label="Sex ratio (F per 1000 M)" displayValue={`${Math.round(demographics.sex_ratio)}`} />
          )}
          {demographics.pop_density != null && (() => {
            const d = getDensityInfo(demographics.pop_density)
            return <HorizontalGauge value={d.pct} max={100} color="#78909c"
              label={`Pop density — ${d.label}`}
              displayValue={`${Math.round(demographics.pop_density).toLocaleString()}/km²`} />
          })()}
          {demographics.child_0_6_pct != null && (
            <HorizontalGauge value={demographics.child_0_6_pct} max={20} color="#ffa726" label="Children (0-6 yrs)" />
          )}
          {demographics.non_worker_pct != null && (
            <HorizontalGauge value={demographics.non_worker_pct} color="#ef5350" label="Non-workers" />
          )}
        </div>
      </div>
    </div>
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
  const [leftPanelVisible, setLeftPanelVisible] = useState(true)
  const [patternsCollapsed, setPatternsCollapsed] = useState(true)
  const [patternPartyFilter, setPatternPartyFilter] = useState<string>('all')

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
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', flexDirection: 'column', gap: 12 }}>
        <div className="spinner" />
        <div style={{ color: 'var(--text-muted)', fontSize: 14 }}>Loading intelligence data...</div>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
      {/* Sub-tabs */}
      <div className="intel-tabs">
        <button className={`intel-tab ${intelView === 'fragility' ? 'active' : ''}`}
          onClick={() => setIntelView('fragility')}>
          AC Analysis
        </button>
        <button className={`intel-tab ${intelView === 'alliance' ? 'active' : ''}`}
          onClick={() => setIntelView('alliance')}>
          Alliance Simulator
        </button>
      </div>

      {intelView === 'alliance' ? (
        <AlliancePanel parties={parties} />
      ) : (

      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
        {/* Left: AC list — collapsible */}
        {leftPanelVisible && (
          <div style={{ width: 380, borderRight: '1px solid var(--border)', display: 'flex', flexDirection: 'column', overflow: 'hidden', background: 'var(--bg-card)', flexShrink: 0 }}>
            {/* Search + filters */}
            <div style={{ padding: '14px 18px', borderBottom: '1px solid var(--border)' }}>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 8 }}>
                <input
                  type="text" placeholder="Search ACs..."
                  value={searchTerm} onChange={e => setSearchTerm(e.target.value)}
                  className="form-input"
                  style={{ flex: 1 }}
                />
                <button onClick={() => setLeftPanelVisible(false)}
                  title="Hide panel"
                  style={{
                    padding: '8px 10px', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)',
                    background: 'transparent', color: 'var(--text-muted)', cursor: 'pointer', fontSize: 14,
                    fontFamily: 'var(--font-sans)', flexShrink: 0,
                  }}>
                  ◀
                </button>
              </div>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <select value={filterDistrict} onChange={e => setFilterDistrict(e.target.value)} className="form-select" style={{ flex: 1 }}>
                  <option value="">All districts</option>
                  {districts.map(d => <option key={d} value={d}>{d}</option>)}
                </select>
                <select value={filterParty} onChange={e => setFilterParty(e.target.value)} className="form-select" style={{ flex: 1 }}>
                  <option value="">All parties</option>
                  {parties.filter(p => PARTY_COLORS[p]).map(p => <option key={p} value={p}>{p}</option>)}
                </select>
                <select value={filterComp} onChange={e => setFilterComp(e.target.value)} className="form-select" style={{ flex: 1 }}>
                  <option value="">All types</option>
                  <option value="Swing">Swing</option>
                  <option value="Competitive">Competitive</option>
                  <option value="Comfortable">Comfortable</option>
                  <option value="Safe">Safe</option>
                </select>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 8 }}>
                <span style={{ color: 'var(--text-muted)', fontSize: 11 }}>Sort:</span>
                {(['fragility', 'margin', 'name'] as const).map(s => (
                  <button key={s} onClick={() => setSortBy(s)}
                    className={`btn-sm ${sortBy === s ? 'active' : ''}`}
                    style={{ padding: '3px 10px', fontSize: 11 }}>
                    {s === 'fragility' ? 'Fragility' : s === 'margin' ? 'Margin' : 'Name'}
                  </button>
                ))}
                <span style={{ marginLeft: 'auto', color: 'var(--text-muted)', fontSize: 11 }}>{sorted.length} ACs</span>
              </div>
            </div>

            {/* AC rows */}
            <div style={{ flex: 1, overflow: 'auto' }}>
              {sorted.map(ac => (
                <div key={ac.ac_id}
                  onClick={() => setSelectedAcId(ac.ac_id)}
                  style={{
                    padding: '9px 18px', cursor: 'pointer', borderBottom: '1px solid var(--border)',
                    background: selectedAcId === ac.ac_id ? 'var(--accent-light)' : 'transparent',
                    transition: 'background 0.1s',
                  }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div>
                      <span style={{ fontSize: 12, fontWeight: 600 }}>{ac.name}</span>
                      <span style={{ fontSize: 10, color: 'var(--text-muted)', marginLeft: 6 }}>{ac.district}</span>
                    </div>
                    <CompBadge comp={ac.competitiveness} />
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 3 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span style={{ fontSize: 11, color: PARTY_COLORS[ac.winner] || '#78909c', fontWeight: 500 }}>{ac.winner}</span>
                      <span style={{ fontSize: 10, color: 'var(--text-muted)' }}>+{ac.margin}%</span>
                    </div>
                    <Tooltip text={ac.fragility_explanation}>
                      <FragilityBar score={ac.fragility_score} />
                    </Tooltip>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Right: Patterns + detail */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
          {/* Show panel button when hidden */}
          {!leftPanelVisible && (
            <div style={{ padding: '8px 16px', borderBottom: '1px solid var(--border)', flexShrink: 0 }}>
              <button onClick={() => setLeftPanelVisible(true)}
                style={{
                  padding: '5px 14px', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)',
                  background: 'transparent', color: 'var(--text-secondary)', cursor: 'pointer',
                  fontSize: 12, fontFamily: 'var(--font-sans)',
                }}>
                ▶ Show AC list
              </button>
            </div>
          )}

          {/* Party Intelligence Panel */}
          <PartyIntelPanel parties={parties} />

          {/* Pattern insights — collapsible */}
          <div style={{ borderBottom: '1px solid var(--border)', flexShrink: 0 }}>
            <div
              onClick={() => setPatternsCollapsed(!patternsCollapsed)}
              style={{
                padding: '10px 20px', cursor: 'pointer', display: 'flex',
                justifyContent: 'space-between', alignItems: 'center',
              }}>
              <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--text-secondary)' }}>Election patterns</span>
              <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                {patterns.length} {patternsCollapsed ? '▸' : '▾'}
              </span>
            </div>
            {!patternsCollapsed && (
              <div style={{ padding: '0 20px 10px', maxHeight: 120, overflow: 'auto' }}>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {patterns.slice(0, 10).map((p, i) => (
                    <div key={i} style={{ fontSize: 11, display: 'flex', gap: 6, alignItems: 'flex-start' }}>
                      {p.party && (
                        <span style={{
                          fontSize: 9, fontWeight: 700, padding: '1px 5px', borderRadius: 3, flexShrink: 0,
                          background: `${PARTY_COLORS[p.party] || '#78909c'}18`,
                          color: PARTY_COLORS[p.party] || '#78909c',
                        }}>{p.party}</span>
                      )}
                      <span className="pattern-badge" style={{
                        fontSize: 9,
                        background: p.type === 'party_surge' ? 'var(--success-bg)' : p.type === 'party_decline' ? 'var(--danger-bg)' : p.type === 'flipped_seats' ? 'var(--warning-bg)' : 'var(--accent-light)',
                        color: p.type === 'party_surge' ? 'var(--success)' : p.type === 'party_decline' ? 'var(--danger)' : p.type === 'flipped_seats' ? 'var(--warning)' : 'var(--accent-text)',
                      }}>
                        {p.type === 'party_surge' ? 'SURGE' : p.type === 'party_decline' ? 'DECLINE' : p.type === 'flipped_seats' ? 'FLIPS' : p.type === 'close_losses' ? 'TARGET' : 'INFO'}
                      </span>
                      <span style={{ color: 'var(--text-muted)', lineHeight: 1.3 }}>{p.description}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* AC detail panel */}
          <div style={{ flex: 1, overflow: 'auto', padding: 20 }}>
            {!profile ? (
              <div className="empty-state">
                <div className="icon" style={{ fontSize: 48 }}>&#128202;</div>
                <div>Select an AC from the list to see its full profile</div>
              </div>
            ) : (
              <>
                {/* Header */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 18 }}>
                  <div>
                    <div style={{ fontSize: 20, fontWeight: 700, letterSpacing: '-0.02em' }}>{profile.name}</div>
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 3 }}>
                      {profile.district} &middot; PC: {profile.current_pc} &middot; Pop: {profile.population.toLocaleString()}
                    </div>
                  </div>
                  {leftPanelVisible && (
                    <button onClick={() => setLeftPanelVisible(false)}
                      style={{
                        padding: '5px 12px', border: '1px solid var(--border)', borderRadius: 'var(--radius-sm)',
                        background: 'transparent', color: 'var(--text-muted)', cursor: 'pointer',
                        fontSize: 11, fontFamily: 'var(--font-sans)',
                      }}>
                      ◀ Hide panel
                    </button>
                  )}
                </div>

                {/* Scores */}
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 20 }}>
                  <div style={{ background: 'var(--bg-inset)', borderRadius: 'var(--radius)', padding: 14 }}>
                    <Tooltip text={profile.fragility.explanation}>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 4, fontWeight: 500 }}>Fragility index</div>
                    </Tooltip>
                    <div style={{ fontSize: 28, fontWeight: 700, letterSpacing: '-0.03em', color: profile.fragility.score >= 70 ? 'var(--danger)' : profile.fragility.score >= 40 ? 'var(--warning)' : 'var(--success)' }}>
                      {profile.fragility.score}<span style={{ fontSize: 14, color: 'var(--text-muted)' }}>/100</span>
                    </div>
                    <div style={{ marginTop: 6 }}>
                      {Object.entries(profile.fragility.factors).map(([k, v]) => (
                        <Tooltip key={k} text={v.detail}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, marginTop: 3, color: 'var(--text-secondary)' }}>
                            <span style={{ textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</span>
                            <span style={{ fontWeight: 500 }}>{v.score}/{v.max}</span>
                          </div>
                        </Tooltip>
                      ))}
                    </div>
                  </div>
                  <div style={{ background: 'var(--bg-inset)', borderRadius: 'var(--radius)', padding: 14 }}>
                    <Tooltip text={profile.consolidation.explanation}>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 4, fontWeight: 500 }}>Consolidation</div>
                    </Tooltip>
                    <div style={{ fontSize: 28, fontWeight: 700, letterSpacing: '-0.03em', color: profile.consolidation.score >= 70 ? 'var(--success)' : profile.consolidation.score >= 40 ? 'var(--warning)' : 'var(--danger)' }}>
                      {profile.consolidation.score}<span style={{ fontSize: 14, color: 'var(--text-muted)' }}>/100</span>
                    </div>
                    <div style={{ marginTop: 6 }}>
                      {Object.entries(profile.consolidation.factors).map(([k, v]) => (
                        <Tooltip key={k} text={v.detail}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, marginTop: 3, color: 'var(--text-secondary)' }}>
                            <span style={{ textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</span>
                            <span style={{ fontWeight: 500 }}>{v.score}/{v.max}</span>
                          </div>
                        </Tooltip>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Latest result */}
                <div style={{ marginBottom: 20 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <span style={{ color: PARTY_COLORS[profile.latest_winner] || '#fff', fontWeight: 700, fontSize: 18 }}>
                      {profile.latest_winner}
                    </span>
                    <CompBadge comp={profile.competitiveness} />
                    <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>+{profile.latest_margin}% margin</span>
                  </div>
                </div>

                {/* Combined electoral bar chart */}
                <div style={{ marginBottom: 24 }}>
                  <div style={{ fontSize: 15, fontWeight: 600, marginBottom: 10 }}>Electoral performance</div>
                  <ElectoralBarChart profile={profile} />
                </div>

                {/* Demographics */}
                <div style={{ marginBottom: 24 }}>
                  <DemographicsSection demographics={profile.demographics} />
                </div>
              </>
            )}
          </div>
        </div>
      </div>

      )}
    </div>
  )
}

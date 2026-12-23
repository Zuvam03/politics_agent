import { PARTY_COLORS } from '../types'
import type { ScenarioConfig, SolutionSummary } from '../types'
import ParetoChart from './ParetoChart'

interface Props {
  scenario: ScenarioConfig | null
  solutions: SolutionSummary[]
  selectedSolutionId: string | null
  changedCount: { total: number; changed: number } | null
  onSelectSolution: (id: string) => void
}

export default function ComparisonPanel({ scenario, solutions, selectedSolutionId, changedCount, onSelectSolution }: Props) {
  if (!scenario || solutions.length === 0) return null

  const selected = solutions.find(s => s.id === selectedSolutionId) ?? solutions[0]
  const totalSeats = Object.values(selected.seats_by_party).reduce((a, b) => a + b, 0)

  return (
    <div className="dash-card">
      <div className="dash-card-header">
        <span className="icon">📋</span>
        Results — {scenario.name}
        {changedCount && (
          <span style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--warning)', fontWeight: 500 }}>
            {changedCount.changed}/{changedCount.total} ACs changed
          </span>
        )}
      </div>
      <div className="dash-card-body">
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
          {/* Left: seat distribution + quality */}
          <div>
            <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>Seat distribution</div>
            <div className="party-bar" style={{ height: 28, marginBottom: 14 }}>
              {Object.entries(selected.seats_by_party)
                .sort(([, a], [, b]) => b - a)
                .map(([party, seats]) => (
                  <div
                    key={party}
                    className="party-bar-segment"
                    style={{
                      background: PARTY_COLORS[party] || '#666',
                      width: `${(seats / totalSeats) * 100}%`,
                    }}
                    title={`${party}: ${seats}`}
                  >
                    {seats >= 3 ? seats : ''}
                  </div>
                ))}
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px 20px', marginBottom: 20 }}>
              {Object.entries(selected.seats_by_party)
                .sort(([, a], [, b]) => b - a)
                .map(([party, seats]) => (
                  <div key={party} style={{ fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
                    <span style={{ width: 10, height: 10, borderRadius: 2, background: PARTY_COLORS[party] || '#666', display: 'inline-block' }} />
                    {party}: <strong>{seats}</strong>
                  </div>
                ))}
            </div>

            <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>Map quality</div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              <div className="metric-card">
                <div className="metric-value">{selected.avg_compactness.toFixed(2)}</div>
                <div className="metric-label">Compactness</div>
              </div>
              <div className="metric-card">
                <div className="metric-value">{selected.admin_fragmentation}</div>
                <div className="metric-label">District splits</div>
              </div>
              <div className="metric-card">
                <div className="metric-value">{(selected.population_std / 1000).toFixed(0)}K</div>
                <div className="metric-label">Pop. std dev</div>
              </div>
              <div className="metric-card">
                <div className="metric-value">{selected.n_constituencies || totalSeats}</div>
                <div className="metric-label">Constituencies</div>
              </div>
            </div>
          </div>

          {/* Right: Pareto + solution list */}
          <div>
            <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>Pareto front</div>
            <div style={{ marginBottom: 20 }}>
              <ParetoChart solutions={solutions} selectedId={selectedSolutionId} />
            </div>

            <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>
              All solutions ({solutions.length})
            </div>
            <div style={{ maxHeight: 240, overflow: 'auto' }}>
              {solutions.map((sol, idx) => (
                <div
                  key={sol.id}
                  className={`solution-card ${sol.id === selectedSolutionId ? 'active' : ''}`}
                  onClick={() => onSelectSolution(sol.id)}
                >
                  <div className="sol-header">
                    <span className="sol-title">Solution {idx + 1}</span>
                    {sol.is_pareto_optimal && <span className="pareto-badge">Pareto</span>}
                  </div>
                  <div className="party-bar" style={{ height: 16 }}>
                    {Object.entries(sol.seats_by_party)
                      .sort(([, a], [, b]) => b - a)
                      .map(([party, seats]) => {
                        const total = Object.values(sol.seats_by_party).reduce((a, b) => a + b, 0)
                        return (
                          <div
                            key={party}
                            className="party-bar-segment"
                            style={{
                              background: PARTY_COLORS[party] || '#666',
                              width: `${(seats / total) * 100}%`,
                              fontSize: 9,
                            }}
                          />
                        )
                      })}
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--text-secondary)', display: 'flex', gap: 16 }}>
                    <span>Compact: {sol.avg_compactness.toFixed(2)}</span>
                    <span>Splits: {sol.admin_fragmentation}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

import { PARTY_COLORS } from '../types'
import type { ScenarioConfig, SolutionSummary } from '../types'
import ParetoChart from './ParetoChart'

interface Props {
  scenario: ScenarioConfig | null
  solutions: SolutionSummary[]
  selectedSolutionId: string | null
  onSelectSolution: (id: string) => void
}

export default function ComparisonPanel({ scenario, solutions, selectedSolutionId, onSelectSolution }: Props) {
  if (!scenario || solutions.length === 0) {
    return (
      <div className="panel">
        <div className="panel-header">Results</div>
        <div className="empty-state">
          <div style={{ fontSize: 32, marginBottom: 8, opacity: 0.3 }}>&#9881;</div>
          <div>Configure parameters and<br/>click Generate Maps</div>
        </div>
      </div>
    )
  }

  const selected = solutions.find(s => s.id === selectedSolutionId) ?? solutions[0]
  const totalSeats = Object.values(selected.seats_by_party).reduce((a, b) => a + b, 0)

  return (
    <div className="panel">
      <div className="panel-header">Results — {scenario.name}</div>

      <div className="section">
        <div className="section-title">Seat Distribution</div>
        <div className="party-bar">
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
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px 16px', marginBottom: 12 }}>
          {Object.entries(selected.seats_by_party)
            .sort(([, a], [, b]) => b - a)
            .map(([party, seats]) => (
              <div key={party} style={{ fontSize: 12 }}>
                <span style={{
                  display: 'inline-block',
                  width: 8,
                  height: 8,
                  borderRadius: 2,
                  background: PARTY_COLORS[party] || '#666',
                  marginRight: 4,
                }} />
                {party}: <strong>{seats}</strong>
              </div>
            ))}
        </div>
      </div>

      <div className="section">
        <div className="section-title">Map Quality</div>
        <div className="stat-grid">
          <div className="stat-card">
            <div className="value">{selected.avg_compactness.toFixed(2)}</div>
            <div className="label">Compactness</div>
          </div>
          <div className="stat-card">
            <div className="value">{selected.admin_fragmentation}</div>
            <div className="label">District Splits</div>
          </div>
          <div className="stat-card">
            <div className="value">{(selected.population_std / 1000).toFixed(0)}K</div>
            <div className="label">Pop. Std Dev</div>
          </div>
          <div className="stat-card">
            <div className="value">{selected.n_constituencies || totalSeats}</div>
            <div className="label">Constituencies</div>
          </div>
        </div>
      </div>

      <div className="section">
        <div className="section-title">Pareto Front</div>
        <ParetoChart solutions={solutions} selectedId={selectedSolutionId} />
      </div>

      <div className="section">
        <div className="section-title">
          All Solutions ({solutions.length})
        </div>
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
            <div style={{ fontSize: 11, color: 'var(--text-secondary)', display: 'flex', gap: 12 }}>
              <span>Compact: {sol.avg_compactness.toFixed(2)}</span>
              <span>Splits: {sol.admin_fragmentation}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

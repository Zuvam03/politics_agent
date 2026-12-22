import { ScatterChart, Scatter, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import type { SolutionSummary } from '../types'

interface Props {
  solutions: SolutionSummary[]
  selectedId: string | null
}

export default function ParetoChart({ solutions, selectedId }: Props) {
  const data = solutions.map((sol, idx) => ({
    id: sol.id,
    name: `Sol ${idx + 1}`,
    seats: sol.fitness?.target_party_seats ?? 0,
    popImbalance: sol.fitness?.population_imbalance ?? 0,
    compactness: sol.avg_compactness,
    isPareto: sol.is_pareto_optimal,
    isSelected: sol.id === selectedId,
  }))

  return (
    <div className="chart-container" style={{ height: 200 }}>
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ top: 10, right: 10, bottom: 20, left: 10 }}>
          <XAxis
            type="number"
            dataKey="seats"
            name="Target Party Seats"
            tick={{ fill: '#9aa0a6', fontSize: 10 }}
            label={{ value: 'Target Seats', position: 'bottom', offset: 0, fill: '#9aa0a6', fontSize: 10 }}
          />
          <YAxis
            type="number"
            dataKey="popImbalance"
            name="Pop Imbalance"
            tick={{ fill: '#9aa0a6', fontSize: 10 }}
            label={{ value: 'Pop Imbalance', angle: -90, position: 'insideLeft', fill: '#9aa0a6', fontSize: 10 }}
          />
          <Tooltip
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null
              const d = payload[0].payload
              return (
                <div style={{
                  background: 'var(--bg-secondary)',
                  border: '1px solid var(--border)',
                  borderRadius: 6,
                  padding: '6px 10px',
                  fontSize: 11,
                  color: 'var(--text-primary)',
                }}>
                  <strong>{d.name}</strong><br />
                  Seats: {d.seats}<br />
                  Pop Imbalance: {d.popImbalance.toFixed(3)}<br />
                  Compactness: {d.compactness.toFixed(3)}
                </div>
              )
            }}
          />
          <Scatter data={data}>
            {data.map((entry, idx) => (
              <Cell
                key={idx}
                fill={entry.isSelected ? '#6c8cff' : entry.isPareto ? '#81c995' : '#5f6368'}
                r={entry.isSelected ? 7 : entry.isPareto ? 5 : 4}
                stroke={entry.isSelected ? '#fff' : 'none'}
                strokeWidth={entry.isSelected ? 2 : 0}
              />
            ))}
          </Scatter>
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  )
}

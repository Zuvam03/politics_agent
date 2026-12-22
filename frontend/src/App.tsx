import { useState, useEffect, useCallback } from 'react'
import type { StateInfo, ScenarioConfig, SolutionSummary, RecencyWeight, PartyObjective, PCInfo, VoteOverride } from './types'
import { PARTY_COLORS } from './types'
import * as api from './api/client'
import MapView from './components/MapView'
import ComparisonPanel from './components/ComparisonPanel'
import VoteOverridePanel from './components/VoteOverridePanel'
import IntelPage from './components/IntelPage'

export default function App() {
  const [activeTab, setActiveTab] = useState<'optimizer' | 'intelligence'>('optimizer')
  const [stateInfo, setStateInfo] = useState<StateInfo | null>(null)
  const [geoData, setGeoData] = useState<GeoJSON.FeatureCollection | null>(null)

  const [scenarioName, setScenarioName] = useState('Scenario 1')
  const [targetSeats, setTargetSeats] = useState(55)
  const [maxDeviation, setMaxDeviation] = useState(0.10)
  const [contiguity, setContiguity] = useState(true)
  const [electionWeights, setElectionWeights] = useState<RecencyWeight[]>([])
  const [partyObjectives, setPartyObjectives] = useState<PartyObjective[]>([])

  const [frozenDistricts, setFrozenDistricts] = useState<string[]>([])
  const [frozenPCs, setFrozenPCs] = useState<string[]>([])
  const [pcList, setPcList] = useState<PCInfo[]>([])
  const [voteOverrides, setVoteOverrides] = useState<Record<string, VoteOverride>>({})

  const [popSize, setPopSize] = useState(40)
  const [generations, setGenerations] = useState(60)

  const [scenario, setScenario] = useState<ScenarioConfig | null>(null)
  const [solutions, setSolutions] = useState<SolutionSummary[]>([])
  const [selectedSolutionId, setSelectedSolutionId] = useState<string | null>(null)
  const [solutionGeojson, setSolutionGeojson] = useState<GeoJSON.FeatureCollection | null>(null)
  const [acChanges, setAcChanges] = useState<GeoJSON.FeatureCollection | null>(null)
  const [changedCount, setChangedCount] = useState<{ total: number; changed: number } | null>(null)

  const [loading, setLoading] = useState(false)
  const [optimizing, setOptimizing] = useState(false)

  const [mapLayer, setMapLayer] = useState<'ac' | 'constituency'>('ac')

  useEffect(() => {
    setLoading(true)
    Promise.all([api.getStateInfo(), api.getGeography(), api.getPCs()])
      .then(([info, geo, pcs]) => {
        setPcList(pcs)
        setStateInfo(info)
        setGeoData(geo)
        const sorted = [...info.elections].sort((a, b) => b.year - a.year)
        const defaults = [0.45, 0.25, 0.20, 0.10]
        setElectionWeights(sorted.map((e, i) => ({
          election_id: e.id,
          weight: defaults[i] ?? 0,
        })))
        const majorParties = ['AITC', 'BJP', 'INC', 'CPIM', 'AIFB']
          .filter(p => info.parties.includes(p))
        const defaultParties = majorParties.length > 0 ? majorParties : info.parties.slice(0, 5)
        setPartyObjectives(defaultParties.map((p, i) => ({
          party: p,
          weight: i === 0 ? 0.6 : 0.1,
          maximize: i === 0,
        })))
      })
      .finally(() => setLoading(false))
  }, [])

  const handleOptimize = useCallback(async () => {
    setOptimizing(true)
    try {
      const sc = await api.createScenario({
        name: scenarioName,
        target_seats: targetSeats,
        max_population_deviation: maxDeviation,
        require_contiguity: contiguity,
        frozen_districts: frozenDistricts,
        frozen_pc_names: frozenPCs,
        vote_overrides: Object.keys(voteOverrides).length > 0 ? voteOverrides : undefined,
        election_weights: electionWeights,
        party_objectives: partyObjectives,
      })
      setScenario(sc)

      const sols = await api.runOptimization(sc.id, {
        population_size: popSize,
        generations: generations,
      })
      setSolutions(sols)
      setSelectedSolutionId(null)
      setSolutionGeojson(null)
      setAcChanges(null)
      setChangedCount(null)
      if (sols.length > 0) {
        await handleSelectSolution(sc.id, sols[0].id)
      }
    } catch (err) {
      console.error('Optimization failed:', err)
      alert(`Optimization failed: ${err}`)
    } finally {
      setOptimizing(false)
    }
  }, [scenarioName, targetSeats, maxDeviation, contiguity, frozenDistricts, frozenPCs, voteOverrides, electionWeights, partyObjectives, popSize, generations])

  const handleSelectSolution = async (scenarioId: string, solutionId: string) => {
    setSelectedSolutionId(solutionId)
    const [geo, changes] = await Promise.all([
      api.getSolutionGeojson(scenarioId, solutionId),
      api.getAcChanges(scenarioId, solutionId),
    ])
    setSolutionGeojson(geo)
    setAcChanges(changes)
    setChangedCount((changes as any).summary ?? null)
    setMapLayer('constituency')
  }

  const updateElectionWeight = (idx: number, weight: number) => {
    setElectionWeights(prev => {
      const updated = [...prev]
      updated[idx] = { ...updated[idx], weight }
      return updated
    })
  }

  const updatePartyWeight = (idx: number, weight: number) => {
    setPartyObjectives(prev => {
      const updated = [...prev]
      updated[idx] = { ...updated[idx], weight }
      return updated
    })
  }

  if (loading || !stateInfo) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
        <div className="spinner" />
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      {/* Top navigation tabs */}
      <div style={{
        display: 'flex', alignItems: 'center', padding: '0 16px', height: 40,
        background: 'var(--bg-secondary)', borderBottom: '1px solid var(--border)', flexShrink: 0,
      }}>
        <span style={{ fontWeight: 700, fontSize: 15, marginRight: 24, color: 'var(--accent)' }}>BoundaryLab</span>
        {(['optimizer', 'intelligence'] as const).map(tab => (
          <button key={tab} onClick={() => setActiveTab(tab)} style={{
            padding: '8px 16px', fontSize: 13, fontWeight: 600, cursor: 'pointer',
            background: 'transparent', border: 'none',
            color: activeTab === tab ? 'var(--accent)' : 'var(--text-secondary)',
            borderBottom: activeTab === tab ? '2px solid var(--accent)' : '2px solid transparent',
            marginBottom: -1,
          }}>
            {tab === 'optimizer' ? 'Optimizer' : 'Intelligence'}
          </button>
        ))}
      </div>

      {activeTab === 'intelligence' ? (
        <IntelPage districts={stateInfo.districts} parties={stateInfo.parties} />
      ) : (

      <div className="app-layout" style={{ flex: 1 }}>
      {/* Left panel - Configuration */}
      <div className="panel">
        <div className="panel-header">Configuration</div>

        <div className="section">
          <div className="section-title">State Overview</div>
          <div className="stat-grid">
            <div className="stat-card">
              <div className="value">{stateInfo.total_assembly_constituencies}</div>
              <div className="label">Assembly Seats</div>
            </div>
            <div className="stat-card">
              <div className="value">{stateInfo.existing_lok_sabha_seats}</div>
              <div className="label">Current LS Seats</div>
            </div>
            <div className="stat-card">
              <div className="value">{(stateInfo.total_population / 1e7).toFixed(1)}Cr</div>
              <div className="label">Population</div>
            </div>
            <div className="stat-card">
              <div className="value">{stateInfo.districts.length}</div>
              <div className="label">Districts</div>
            </div>
          </div>
        </div>

        <div className="section">
          <div className="section-title">Scenario</div>
          <div className="field">
            <label>Name</label>
            <input value={scenarioName} onChange={e => setScenarioName(e.target.value)} />
          </div>
          <div className="field">
            <label>Target LS Seats: {targetSeats}</label>
            <input
              type="range"
              min={20}
              max={80}
              value={targetSeats}
              onChange={e => setTargetSeats(+e.target.value)}
            />
          </div>
          <div className="field">
            <label>Max Population Deviation: {(maxDeviation * 100).toFixed(0)}%</label>
            <input
              type="range"
              min={0.05}
              max={0.30}
              step={0.01}
              value={maxDeviation}
              onChange={e => setMaxDeviation(+e.target.value)}
            />
          </div>
        </div>

        <div className="section">
          <div className="section-title">Freeze Constraints</div>
          <div className="field">
            <label>Freeze Districts</label>
            <select
              multiple
              value={frozenDistricts}
              onChange={e => {
                const selected = Array.from(e.target.selectedOptions, o => o.value)
                setFrozenDistricts(selected)
              }}
              style={{ height: 80, fontSize: 11 }}
            >
              {stateInfo.districts.map(d => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Freeze PCs</label>
            <select
              multiple
              value={frozenPCs}
              onChange={e => {
                const selected = Array.from(e.target.selectedOptions, o => o.value)
                setFrozenPCs(selected)
              }}
              style={{ height: 80, fontSize: 11 }}
            >
              {pcList.map(pc => (
                <option key={pc.pc_name} value={pc.pc_name}>
                  {pc.pc_name} ({pc.ac_count} ACs)
                </option>
              ))}
            </select>
          </div>
          {(frozenDistricts.length > 0 || frozenPCs.length > 0) && (
            <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 4 }}>
              {frozenDistricts.length > 0 && <div>Districts: {frozenDistricts.join(', ')}</div>}
              {frozenPCs.length > 0 && <div>PCs: {frozenPCs.join(', ')}</div>}
              <button
                className="btn"
                style={{ marginTop: 4, padding: '2px 8px', fontSize: 11 }}
                onClick={() => { setFrozenDistricts([]); setFrozenPCs([]) }}
              >
                Clear All
              </button>
            </div>
          )}
        </div>

        <VoteOverridePanel
          acList={geoData ? geoData.features.map(f => ({
            id: f.properties!.id as string,
            name: f.properties!.name as string,
            district: f.properties!.district as string,
          })) : []}
          parties={stateInfo.parties}
          overrides={voteOverrides}
          electionWeights={electionWeights}
          onOverridesChange={setVoteOverrides}
        />

        <div className="section">
          <div className="section-title">Election Weights</div>
          {stateInfo.elections
            .sort((a, b) => b.year - a.year)
            .map((elec, idx) => (
              <div className="weight-row" key={elec.id}>
                <span className="party-name">{elec.year}</span>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.05}
                  value={electionWeights[idx]?.weight ?? 0}
                  onChange={e => updateElectionWeight(idx, +e.target.value)}
                />
                <span className="weight-val">
                  {((electionWeights[idx]?.weight ?? 0) * 100).toFixed(0)}%
                </span>
              </div>
            ))}
        </div>

        <div className="section">
          <div className="section-title">Party Objectives</div>
          {partyObjectives.map((obj, idx) => (
            <div className="weight-row" key={obj.party}>
              <span
                className="party-name"
                style={{ color: PARTY_COLORS[obj.party] || '#9e9e9e' }}
              >
                {obj.party}
              </span>
              <input
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={obj.weight}
                onChange={e => updatePartyWeight(idx, +e.target.value)}
              />
              <span className="weight-val">{(obj.weight * 100).toFixed(0)}%</span>
            </div>
          ))}
        </div>

        <div className="section">
          <div className="section-title">Optimizer Settings</div>
          <div className="field">
            <label>Population Size: {popSize}</label>
            <input
              type="range"
              min={20}
              max={200}
              step={10}
              value={popSize}
              onChange={e => setPopSize(+e.target.value)}
            />
          </div>
          <div className="field">
            <label>Generations: {generations}</label>
            <input
              type="range"
              min={20}
              max={300}
              step={10}
              value={generations}
              onChange={e => setGenerations(+e.target.value)}
            />
          </div>
        </div>

        <button
          className="btn btn-primary"
          onClick={handleOptimize}
          disabled={optimizing}
        >
          {optimizing ? 'Optimising…' : 'Generate Maps'}
        </button>
      </div>

      {/* Center - Map */}
      <div className="map-container">
        {optimizing && (
          <div className="loading-overlay">
            <div style={{ textAlign: 'center' }}>
              <div className="spinner" style={{ margin: '0 auto 12px' }} />
              <div style={{ color: 'var(--text-secondary)', fontSize: 13 }}>
                Running NSGA-II optimisation…
              </div>
            </div>
          </div>
        )}
        <MapView
          geoData={geoData}
          solutionGeojson={solutionGeojson}
          acChanges={acChanges}
          mapLayer={mapLayer}
          onLayerChange={setMapLayer}
          hasSolutions={solutions.length > 0}
        />
      </div>

      {/* Right panel - Results */}
      <ComparisonPanel
        scenario={scenario}
        solutions={solutions}
        selectedSolutionId={selectedSolutionId}
        onSelectSolution={(id) => {
          if (scenario) handleSelectSolution(scenario.id, id)
        }}
      />
      {changedCount && (
        <div style={{
          position: 'absolute', bottom: 8, right: 8, padding: '4px 10px',
          background: 'rgba(0,0,0,0.75)', borderRadius: 4, fontSize: 11,
          color: '#ff9800', zIndex: 10,
        }}>
          {changedCount.changed}/{changedCount.total} ACs changed
        </div>
      )}
    </div>

      )}
    </div>
  )
}

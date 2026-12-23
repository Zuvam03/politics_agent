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

  const [showConstraints, setShowConstraints] = useState(false)
  const [showWeights, setShowWeights] = useState(false)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [configPanelVisible, setConfigPanelVisible] = useState(true)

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
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh', flexDirection: 'column', gap: 16 }}>
        <div className="spinner" />
        <div style={{ color: 'var(--text-muted)', fontSize: 14 }}>Loading BoundaryLab...</div>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      {/* Top navigation */}
      <div className="top-nav">
        <span className="brand">BoundaryLab</span>
        <span className="state-badge">West Bengal</span>
        <div className="nav-tabs">
          <button
            className={`nav-tab ${activeTab === 'optimizer' ? 'active' : ''}`}
            onClick={() => setActiveTab('optimizer')}
          >
            Redistricting optimizer
          </button>
          <button
            className={`nav-tab ${activeTab === 'intelligence' ? 'active' : ''}`}
            onClick={() => setActiveTab('intelligence')}
          >
            Political intelligence
          </button>
        </div>
      </div>

      {activeTab === 'intelligence' ? (
        <IntelPage districts={stateInfo.districts} parties={stateInfo.parties} />
      ) : (

      <div style={{ flex: 1, overflow: 'auto', padding: 28 }}>
        {/* Stat cards row */}
        <div className="stat-row">
          <div className="stat-card">
            <div className="label">Assembly seats</div>
            <div className="value">{stateInfo.total_assembly_constituencies}</div>
          </div>
          <div className="stat-card">
            <div className="label">Current LS seats</div>
            <div className="value">{stateInfo.existing_lok_sabha_seats}</div>
          </div>
          <div className="stat-card">
            <div className="label">Population</div>
            <div className="value">{(stateInfo.total_population / 1e7).toFixed(1)} Cr</div>
          </div>
          <div className="stat-card">
            <div className="label">Districts</div>
            <div className="value">{stateInfo.districts.length}</div>
          </div>
        </div>

        {/* Main content: config + map side by side */}
        <div style={{ display: 'grid', gridTemplateColumns: configPanelVisible ? '1fr 1.6fr' : '1fr', gap: 20, marginBottom: 20 }}>

          {/* Left column: config cards — collapsible */}
          {configPanelVisible && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

            {/* Scenario setup card */}
            <div className="dash-card">
              <div className="dash-card-header">
                <span className="icon">⚙</span>
                Scenario setup
              </div>
              <div className="dash-card-body">
                <div style={{ marginBottom: 18 }}>
                  <label className="form-label">Name</label>
                  <input className="form-input" value={scenarioName} onChange={e => setScenarioName(e.target.value)} />
                </div>
                <div style={{ marginBottom: 18 }}>
                  <label className="form-label">
                    Target LS seats
                    <span className="value-display">{targetSeats}</span>
                  </label>
                  <input type="range" min={20} max={80} value={targetSeats} onChange={e => setTargetSeats(+e.target.value)} />
                </div>
                <div style={{ marginBottom: 24 }}>
                  <label className="form-label">
                    Population deviation
                    <span className="value-display">{(maxDeviation * 100).toFixed(0)}%</span>
                  </label>
                  <input type="range" min={0.05} max={0.30} step={0.01} value={maxDeviation} onChange={e => setMaxDeviation(+e.target.value)} />
                </div>
                <button className="btn-primary" onClick={handleOptimize} disabled={optimizing}>
                  {optimizing ? (
                    <>
                      <div className="spinner" style={{ width: 16, height: 16, borderWidth: 2 }} />
                      Optimising...
                    </>
                  ) : (
                    <>▶ Generate maps</>
                  )}
                </button>
              </div>
            </div>

            {/* Constraints card */}
            <div className="dash-card">
              <div className="dash-card-header" style={{ cursor: 'pointer' }} onClick={() => setShowConstraints(!showConstraints)}>
                <span className="icon">🔒</span>
                Constraints
                <span style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--text-muted)' }}>
                  {showConstraints ? '▾' : '▸'}
                </span>
              </div>
              {showConstraints && (
                <div className="dash-card-body">
                  <div style={{ marginBottom: 16 }}>
                    <label className="form-label">Freeze districts</label>
                    <select
                      className="form-select"
                      multiple
                      value={frozenDistricts}
                      onChange={e => setFrozenDistricts(Array.from(e.target.selectedOptions, o => o.value))}
                      style={{ height: 100 }}
                    >
                      {stateInfo.districts.map(d => <option key={d} value={d}>{d}</option>)}
                    </select>
                  </div>
                  <div style={{ marginBottom: 16 }}>
                    <label className="form-label">Freeze PCs</label>
                    <select
                      className="form-select"
                      multiple
                      value={frozenPCs}
                      onChange={e => setFrozenPCs(Array.from(e.target.selectedOptions, o => o.value))}
                      style={{ height: 100 }}
                    >
                      {pcList.map(pc => (
                        <option key={pc.pc_name} value={pc.pc_name}>{pc.pc_name} ({pc.ac_count} ACs)</option>
                      ))}
                    </select>
                  </div>
                  {(frozenDistricts.length > 0 || frozenPCs.length > 0) && (
                    <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 12 }}>
                      {frozenDistricts.length > 0 && <div style={{ marginBottom: 4 }}>Districts: {frozenDistricts.join(', ')}</div>}
                      {frozenPCs.length > 0 && <div>PCs: {frozenPCs.join(', ')}</div>}
                      <button className="btn-sm" style={{ marginTop: 8 }} onClick={() => { setFrozenDistricts([]); setFrozenPCs([]) }}>
                        Clear all
                      </button>
                    </div>
                  )}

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
                </div>
              )}
            </div>

            {/* Election weights card */}
            <div className="dash-card">
              <div className="dash-card-header" style={{ cursor: 'pointer' }} onClick={() => setShowWeights(!showWeights)}>
                <span className="icon">📊</span>
                Election weights
                <span style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--text-muted)' }}>
                  {showWeights ? '▾' : '▸'}
                </span>
              </div>
              {showWeights && (
                <div className="dash-card-body">
                  {stateInfo.elections
                    .sort((a, b) => b.year - a.year)
                    .map((elec, idx) => (
                      <div className="weight-row" key={elec.id}>
                        <span className="party-name">{elec.year}</span>
                        <input
                          type="range"
                          min={0} max={1} step={0.05}
                          value={electionWeights[idx]?.weight ?? 0}
                          onChange={e => updateElectionWeight(idx, +e.target.value)}
                        />
                        <span className="weight-val">
                          {((electionWeights[idx]?.weight ?? 0) * 100).toFixed(0)}%
                        </span>
                      </div>
                    ))}

                  <div style={{ borderTop: '1px solid var(--border)', paddingTop: 16, marginTop: 16 }}>
                    <div style={{ fontSize: 14, fontWeight: 600, marginBottom: 12 }}>Party objectives</div>
                    {partyObjectives.map((obj, idx) => (
                      <div className="weight-row" key={obj.party}>
                        <span className="party-name" style={{ color: PARTY_COLORS[obj.party] || '#78909c' }}>
                          {obj.party}
                        </span>
                        <input
                          type="range"
                          min={0} max={1} step={0.05}
                          value={obj.weight}
                          onChange={e => updatePartyWeight(idx, +e.target.value)}
                        />
                        <span className="weight-val">{(obj.weight * 100).toFixed(0)}%</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Advanced settings */}
            <div className="dash-card">
              <div className="dash-card-header" style={{ cursor: 'pointer' }} onClick={() => setShowAdvanced(!showAdvanced)}>
                <span className="icon">🧬</span>
                Advanced settings
                <span style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--text-muted)' }}>
                  {showAdvanced ? '▾' : '▸'}
                </span>
              </div>
              {showAdvanced && (
                <div className="dash-card-body">
                  <div style={{ marginBottom: 16 }}>
                    <label className="form-label">
                      Population size
                      <span className="value-display">{popSize}</span>
                    </label>
                    <input type="range" min={20} max={200} step={10} value={popSize} onChange={e => setPopSize(+e.target.value)} />
                  </div>
                  <div>
                    <label className="form-label">
                      Generations
                      <span className="value-display">{generations}</span>
                    </label>
                    <input type="range" min={20} max={300} step={10} value={generations} onChange={e => setGenerations(+e.target.value)} />
                  </div>
                </div>
              )}
            </div>
          </div>
          )}

          {/* Right column: map */}
          <div className="map-wrapper" style={{ position: 'relative' }}>
            {/* Show/hide config panel toggle */}
            {solutions.length > 0 && (
              <div style={{ position: 'absolute', top: 14, left: 14, zIndex: 10 }}>
                <button onClick={() => setConfigPanelVisible(!configPanelVisible)}
                  style={{
                    padding: '5px 12px', borderRadius: 'var(--radius-sm)',
                    border: '1px solid var(--border)', background: 'var(--bg-card)',
                    color: 'var(--text-secondary)', cursor: 'pointer', fontSize: 11,
                    fontFamily: 'var(--font-sans)', boxShadow: '0 2px 8px rgba(0,0,0,0.3)',
                  }}>
                  {configPanelVisible ? '◀ Hide config' : '▶ Show config'}
                </button>
              </div>
            )}
            {optimizing && (
              <div className="loading-overlay">
                <div style={{ textAlign: 'center' }}>
                  <div className="spinner" style={{ margin: '0 auto 16px' }} />
                  <div style={{ color: 'var(--text-secondary)', fontSize: 14 }}>Running NSGA-II optimisation...</div>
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
        </div>

        {/* Results section */}
        {(solutions.length > 0 || changedCount) && (
          <ComparisonPanel
            scenario={scenario}
            solutions={solutions}
            selectedSolutionId={selectedSolutionId}
            changedCount={changedCount}
            onSelectSolution={(id) => {
              if (scenario) handleSelectSolution(scenario.id, id)
            }}
          />
        )}
      </div>

      )}
    </div>
  )
}

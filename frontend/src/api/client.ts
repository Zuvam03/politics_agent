import type { StateInfo, ScenarioConfig, SolutionSummary, MapSolution, PCInfo, VoteOverride, OverridePreview, ACFragility, ACProfile, PatternInsight, AllianceSimResult, AlliancePresets, PartyIntelligence } from '../types'

const BASE = '/api'

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`API error ${res.status}: ${text}`)
  }
  return res.json()
}

export async function getStateInfo(): Promise<StateInfo> {
  return fetchJson('/state')
}

export async function getGeography(): Promise<GeoJSON.FeatureCollection> {
  return fetchJson('/geography')
}

export async function getStateBoundary(): Promise<GeoJSON.Feature> {
  return fetchJson('/boundary')
}

export async function getPCs(): Promise<PCInfo[]> {
  return fetchJson('/pcs')
}

export async function createScenario(params: {
  name: string
  target_seats: number
  max_population_deviation: number
  require_contiguity: boolean
  frozen_ac_ids?: string[]
  frozen_districts?: string[]
  frozen_pc_names?: string[]
  vote_overrides?: Record<string, VoteOverride>
  election_weights: { election_id: string; weight: number }[]
  party_objectives: { party: string; weight: number; maximize: boolean }[]
}): Promise<ScenarioConfig> {
  return fetchJson('/scenarios', {
    method: 'POST',
    body: JSON.stringify(params),
  })
}

export async function listScenarios(): Promise<ScenarioConfig[]> {
  return fetchJson('/scenarios')
}

export async function runOptimization(
  scenarioId: string,
  params: { population_size: number; generations: number }
): Promise<SolutionSummary[]> {
  return fetchJson(`/scenarios/${scenarioId}/optimize`, {
    method: 'POST',
    body: JSON.stringify(params),
  })
}

export async function getSolutionGeojson(
  scenarioId: string,
  solutionId: string
): Promise<GeoJSON.FeatureCollection> {
  return fetchJson(`/scenarios/${scenarioId}/solutions/${solutionId}/geojson`)
}

export async function getSolution(
  scenarioId: string,
  solutionId: string
): Promise<MapSolution> {
  return fetchJson(`/scenarios/${scenarioId}/solutions/${solutionId}`)
}

export async function previewOverride(params: {
  ac_id: string
  override: VoteOverride
  election_weights?: { election_id: string; weight: number }[]
}): Promise<OverridePreview> {
  return fetchJson('/vote-override/preview', {
    method: 'POST',
    body: JSON.stringify(params),
  })
}

export async function getAcChanges(
  scenarioId: string,
  solutionId: string
): Promise<GeoJSON.FeatureCollection & { summary: { total_acs: number; changed_acs: number } }> {
  return fetchJson(`/scenarios/${scenarioId}/solutions/${solutionId}/ac-changes`)
}

// Intel endpoints
export async function getACProfile(acId: string): Promise<ACProfile> {
  return fetchJson(`/intel/ac/${acId}`)
}

export async function getFragility(params?: {
  min_score?: number; district?: string; party?: string
}): Promise<{ count: number; acs: ACFragility[] }> {
  const qs = new URLSearchParams()
  if (params?.min_score) qs.set('min_score', String(params.min_score))
  if (params?.district) qs.set('district', params.district)
  if (params?.party) qs.set('party', params.party)
  const q = qs.toString()
  return fetchJson(`/intel/fragility${q ? '?' + q : ''}`)
}

export async function getPatterns(): Promise<{ count: number; patterns: PatternInsight[] }> {
  return fetchJson('/intel/patterns')
}

export async function getCorrelation(metric: string, party: string): Promise<{
  metric: string; party: string; correlation: number; point_count: number
  points: { ac_id: string; name: string; demographic_value: number; party_share: number }[]
}> {
  return fetchJson(`/intel/correlation?metric=${metric}&party=${party}`)
}

// Alliance endpoints
export async function getPartyIntelligence(party: string): Promise<PartyIntelligence> {
  return fetchJson(`/intel/party/${encodeURIComponent(party)}`)
}

export async function getAlliancePresets(): Promise<AlliancePresets> {
  return fetchJson('/intel/alliance/presets')
}

export async function simulateAlliance(params: {
  parties: string[]; transfer_rate: number
}): Promise<AllianceSimResult> {
  return fetchJson('/intel/alliance/simulate', {
    method: 'POST',
    body: JSON.stringify(params),
  })
}

export async function getAllianceOpportunities(params: {
  parties: string[]; transfer_rate: number
}): Promise<{ opportunities: { ac_id: string; name: string; district: string; current_winner: string; current_margin: number; alliance_candidate: string; alliance_share: number; projected_margin: number; flip_probability: string }[] }> {
  return fetchJson('/intel/alliance/opportunities', {
    method: 'POST',
    body: JSON.stringify(params),
  })
}

export async function compareSolutions(scenarioId: string): Promise<{
  scenario_id: string
  n_solutions: number
  solutions: SolutionSummary[]
  pareto_front: { id: string; fitness: Record<string, number> }[]
}> {
  return fetchJson(`/scenarios/${scenarioId}/compare`)
}

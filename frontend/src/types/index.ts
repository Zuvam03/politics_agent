export interface StateInfo {
  state: string
  total_assembly_constituencies: number
  existing_lok_sabha_seats: number
  districts: string[]
  elections: ElectionInfo[]
  parties: string[]
  total_population: number
}

export interface ElectionInfo {
  id: string
  name: string
  year: number
  type: string
}

export interface RecencyWeight {
  election_id: string
  weight: number
}

export interface PartyObjective {
  party: string
  weight: number
  maximize: boolean
}

export interface ScenarioConfig {
  id: string
  name: string
  state: string
  constraints: {
    target_seats: number
    max_population_deviation: number
    require_contiguity: boolean
    preserve_districts: boolean
    frozen_ac_ids: string[]
    frozen_districts: string[]
    frozen_pc_names: string[]
  }
  election_weights: RecencyWeight[]
  party_objectives: PartyObjective[]
}

export interface PCInfo {
  pc_name: string
  ac_count: number
  acs: { id: string; name: string; district: string }[]
}

export interface VoteOverride {
  mode: 'delta' | 'absolute'
  delta_shares: Record<string, number>
  absolute_shares: Record<string, number>
}

export interface OverridePreview {
  ac_id: string
  ac_name: string
  historical_shares: Record<string, number>
  projected_shares: Record<string, number>
  delta_applied: Record<string, number>
}

export interface SolutionSummary {
  id: string
  seats_by_party: Record<string, number>
  population_std: number
  population_range?: [number, number]
  avg_compactness: number
  admin_fragmentation: number
  fitness: Record<string, number>
  is_pareto_optimal: boolean
  n_constituencies?: number
}

export interface ConstituencyResult {
  constituency_id: number
  geo_unit_ids: string[]
  population: number
  area_sq_km: number
  districts_spanned: string[]
  votes_by_party: Record<string, number>
  vote_shares: Record<string, number>
  winner: string
  winning_margin: number
  compactness: number
}

export interface MapSolution {
  id: string
  scenario_id: string
  assignment: Record<string, number>
  constituencies: ConstituencyResult[]
  total_seats_by_party: Record<string, number>
  population_std: number
  population_range: [number, number]
  avg_compactness: number
  admin_fragmentation: number
  fitness_values: Record<string, number>
  is_pareto_optimal: boolean
}

export interface FragilityFactor {
  score: number
  max: number
  detail: string
}

export interface ACFragility {
  ac_id: string
  name: string
  district: string
  current_pc: string
  winner: string
  margin: number
  competitiveness: string
  fragility_score: number
  fragility_factors: Record<string, FragilityFactor>
  fragility_explanation: string
}

export interface ACProfile {
  ac_id: string
  name: string
  district: string
  population: number
  current_pc: string
  latest_winner: string
  latest_margin: number
  competitiveness: string
  fragility: {
    score: number
    factors: Record<string, FragilityFactor>
    explanation: string
  }
  consolidation: {
    score: number
    factors: Record<string, FragilityFactor>
    explanation: string
  }
  trends: {
    elections: {
      election_id: string
      year: number
      type: string
      name: string
      winner: string
      margin: number
      turnout: number
      shares: Record<string, number>
    }[]
    party_trends: Record<string, { year: number; type: string; share: number }[]>
    swings: {
      from_year: number
      to_year: number
      from_election: string
      to_election: string
      party_swings: Record<string, number>
      winner_changed: boolean
    }[]
  }
  demographics: Record<string, number>
}

export interface PatternInsight {
  type: string
  description: string
  ac_count: number
  party?: string
  sample_acs?: string[]
  flips?: Record<string, number>
}

export interface PartyIntelligence {
  party: string
  election: string
  prev_election: string | null
  summary: {
    seats_won: number
    seats_prev: number
    seat_change: number
    avg_share: number
    avg_swing: number
    close_losses: number
    close_wins: number
    total_acs: number
  }
  voter_recovery: {
    recovered_seats: number
    lost_seats: number
    held_seats: number
    grew_share: number
    shrunk_share: number
    net_seat_change: number
  }
  demographic_performance: {
    segment: string
    acs: number
    avg_share: number
    swing: number
    wins: number
    win_rate: number
    vs_avg: number
    top_rival: string
    top_rival_wins: number
  }[]
  regional_performance: {
    region: string
    acs: number
    avg_share: number
    swing: number
    wins: number
    win_rate: number
    vs_avg: number
    top_rival: string
    top_rival_wins: number
  }[]
  swot: {
    strengths: { label: string; metric: number; detail: string }[]
    weaknesses: { label: string; metric: number; detail: string }[]
    opportunities: { label: string; metric: number; detail: string }[]
    threats: { label: string; metric: number; detail: string }[]
  }
  outperformed: {
    segment: string
    party_share: number
    party_wins: number
    rival: string
    rival_wins: number
    total_acs: number
  }[]
}

export interface AllianceSimResult {
  alliance_parties: string[]
  transfer_rate: number
  total_acs: number
  summary: {
    original_alliance_seats: number
    projected_alliance_seats: number
    seat_gain: number
    flipped_seats: number
    lost_seats: number
    competitive_losses: number
    flip_by_opponent: Record<string, number>
    comp_by_opponent: Record<string, number>
    margin_histogram: Record<string, number>
  }
  key_discoveries: {
    type: string
    title: string
    detail: string
  }[]
  seats_without_alliance: Record<string, number>
  seats_with_alliance: Record<string, number>
  acs: {
    ac_id: string
    name: string
    district: string
    original_winner: string
    original_margin: number
    alliance_candidate: string
    alliance_combined_share: number
    projected_winner: string
    projected_margin: number
    flipped: boolean
    lost: boolean
  }[]
  competitive_losses: {
    ac_id: string
    name: string
    district: string
    alliance_share: number
    winner: string
    margin: number
    alliance_candidate: string
    runner_up: string
    alliance_rank: number
  }[]
  demographic_consolidation: {
    segment: string
    total_acs: number
    alliance_wins: number
    flipped: number
    competitive_losses: number
    avg_alliance_share: number
    vs_overall: number
    win_rate: number
  }[]
}

export interface AlliancePresets {
  presets: Record<string, { parties: string[]; description: string }>
}

export const PARTY_COLORS: Record<string, string> = {
  AITC: '#00bcd4',
  BJP: '#ff9800',
  INC: '#2196f3',
  CPIM: '#f44336',
  AIFB: '#e91e63',
  RSP: '#8e24aa',
  ISF: '#4caf50',
  BSP: '#3f51b5',
  SUCI: '#d32f2f',
  AJUP: '#795548',
  IND: '#607d8b',
  NOTA: '#bdbdbd',
  Others: '#9e9e9e',
}

from __future__ import annotations

import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ElectionType(str, Enum):
    LOK_SABHA = "lok_sabha"
    ASSEMBLY = "assembly"


class DataConfidence(str, Enum):
    EXACT = "exact"
    ESTIMATED = "estimated"
    SYNTHETIC = "synthetic"


class GeoUnit(BaseModel):
    id: str
    name: str
    district: str
    state: str = "West Bengal"
    population: int
    area_sq_km: float
    geometry: Any  # GeoJSON geometry dict
    sc_reserved: bool = False
    st_reserved: bool = False
    confidence: DataConfidence = DataConfidence.SYNTHETIC
    demographics: dict[str, float] = {}
    current_pc: str = ""


class ElectionRecord(BaseModel):
    election_id: str
    election_type: ElectionType
    year: int
    geo_unit_id: str
    votes_by_party: dict[str, int]  # party_name -> vote_count
    total_votes: int
    turnout_pct: float
    confidence: DataConfidence = DataConfidence.SYNTHETIC


class Election(BaseModel):
    id: str
    name: str
    election_type: ElectionType
    year: int
    state: str = "West Bengal"


class RecencyWeight(BaseModel):
    election_id: str
    weight: float = Field(ge=0.0, le=1.0)


class PartyObjective(BaseModel):
    party: str
    weight: float = Field(ge=0.0, le=1.0)
    maximize: bool = True


class ConstraintConfig(BaseModel):
    target_seats: int
    max_population_deviation: float = 0.10
    require_contiguity: bool = True
    preserve_districts: bool = False
    sc_reservation_seats: int = 0
    st_reservation_seats: int = 0
    frozen_ac_ids: list[str] = []
    frozen_districts: list[str] = []
    frozen_pc_names: list[str] = []


class VoteOverride(BaseModel):
    mode: str = "delta"  # "absolute" or "delta"
    absolute_shares: dict[str, float] = {}  # party -> vote_share % (0-100)
    delta_shares: dict[str, float] = {}  # party -> +/- change %


class ScenarioConfig(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "Untitled Scenario"
    state: str = "West Bengal"
    constraints: ConstraintConfig
    election_weights: list[RecencyWeight] = []
    party_objectives: list[PartyObjective] = []
    vote_overrides: dict[str, VoteOverride] = {}  # ac_id -> override


class ConstituencyResult(BaseModel):
    constituency_id: int
    geo_unit_ids: list[str]
    population: int
    area_sq_km: float
    districts_spanned: list[str]
    votes_by_party: dict[str, float]  # weighted aggregated votes
    vote_shares: dict[str, float]
    winner: str
    winning_margin: float
    compactness: float  # Polsby-Popper score


class MapSolution(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    scenario_id: str
    assignment: dict[str, int]  # geo_unit_id -> constituency_id
    constituencies: list[ConstituencyResult]
    total_seats_by_party: dict[str, int]
    population_std: float
    population_range: tuple[int, int]
    avg_compactness: float
    admin_fragmentation: float
    fitness_values: dict[str, float] = {}
    is_pareto_optimal: bool = False


class ScenarioComparison(BaseModel):
    scenario_id: str
    solutions: list[MapSolution]
    pareto_front_ids: list[str]

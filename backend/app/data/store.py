"""In-memory data store. Loads real or synthetic data on startup."""

from __future__ import annotations

import os

from app.models.types import (
    Election,
    ElectionRecord,
    GeoUnit,
    MapSolution,
    ScenarioConfig,
)


class DataStore:
    def __init__(self):
        self.geo_units: dict[str, GeoUnit] = {}
        self.elections: dict[str, Election] = {}
        self.election_records: list[ElectionRecord] = []
        self.scenarios: dict[str, ScenarioConfig] = {}
        self.solutions: dict[str, list[MapSolution]] = {}  # scenario_id -> solutions
        self.state_boundary: dict | None = None

    def load_data(self):
        use_synthetic = os.environ.get("BOUNDARYLAB_SYNTHETIC", "").lower() in ("1", "true")
        if use_synthetic:
            from app.data.synthetic import generate_west_bengal
        else:
            from app.data.real_data import generate_west_bengal
        data = generate_west_bengal()
        for unit in data["geo_units"]:
            self.geo_units[unit.id] = unit
        for elec in data["elections"]:
            self.elections[elec.id] = elec
        self.election_records = data["election_records"]
        self.state_boundary = data["state_boundary"]

    def get_records_for_election(self, election_id: str) -> list[ElectionRecord]:
        return [r for r in self.election_records if r.election_id == election_id]

    def get_records_for_unit(self, geo_unit_id: str) -> list[ElectionRecord]:
        return [r for r in self.election_records if r.geo_unit_id == geo_unit_id]


store = DataStore()

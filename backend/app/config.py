from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "BoundaryLab"
    state: str = "West Bengal"
    state_code: str = "WB"
    existing_lok_sabha_seats: int = 42
    total_assembly_constituencies: int = 294
    default_target_seats: int = 55
    default_max_population_deviation: float = 0.10
    optimizer_population_size: int = 100
    optimizer_generations: int = 200
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()

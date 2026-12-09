from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml


@dataclass
class AppSection:
    name: str = "aml-transaction-intelligence"
    env: str = "development"
    database_url: str = "sqlite:///./data/aml.db"


@dataclass
class DetectionSection:
    velocity_window_hours: int = 24
    velocity_amount_threshold: float = 5000
    velocity_count_threshold: int = 10
    purpose_business_map: dict[str, list[str]] = field(default_factory=dict)
    required_documentation: list[str] = field(default_factory=lambda: ["transaction_reference", "transaction_purpose"])


@dataclass
class RiskSection:
    weights_file: str = "configs/risk_weights.yaml"


@dataclass
class ReportingSection:
    output_dir: str = "data/reports"


@dataclass
class AppConfig:
    app: AppSection = field(default_factory=AppSection)
    detection: DetectionSection = field(default_factory=DetectionSection)
    risk: RiskSection = field(default_factory=RiskSection)
    reporting: ReportingSection = field(default_factory=ReportingSection)
    base_dir: Path = field(default_factory=lambda: Path.cwd())


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text()) or {}


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    base = Path(os.getenv("AML_CONFIG_DIR", "configs"))
    raw = _load_yaml(base / "settings.yaml")
    cfg = AppConfig(
        app=AppSection(**raw.get("app", {})),
        detection=DetectionSection(**raw.get("detection", {})),
        risk=RiskSection(**raw.get("risk", {})),
        reporting=ReportingSection(**raw.get("reporting", {})),
        base_dir=Path.cwd(),
    )
    # env overrides
    cfg.app.database_url = os.getenv("AML_DATABASE_URL", cfg.app.database_url)
    cfg.app.env = os.getenv("AML_ENV", cfg.app.env)
    return cfg

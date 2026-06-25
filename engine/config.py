"""
engine/config.py
Loads a firm's method as data. The engine reads these flags; it never branches
on a hard-coded firm name. Switching firms == passing a different YAML file
(constraint 5: no engine-code edit).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import yaml


@dataclass(frozen=True)
class FirmConfig:
    firm: str
    non_ig_include_fallen_angels: bool
    gre_aggregation: str            # "issuer" | "parent"
    utilization_format: str         # "percent" | "bps_truncated"
    percent_decimals: int
    duration_decimals: int
    review_confidence_threshold: float
    raw: dict

    @staticmethod
    def load(path: str | Path) -> "FirmConfig":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        nig = data.get("non_ig", {})
        gre = data.get("gre_concentration", {})
        util = data.get("utilization", {})
        rnd = data.get("rounding", {})
        gate = data.get("gates", {})
        return FirmConfig(
            firm=data["firm"],
            non_ig_include_fallen_angels=bool(nig.get("include_fallen_angels", False)),
            gre_aggregation=gre.get("aggregation", "issuer"),
            utilization_format=util.get("format", "percent"),
            percent_decimals=int(rnd.get("percent_decimals", 1)),
            duration_decimals=int(rnd.get("duration_decimals", 2)),
            review_confidence_threshold=float(gate.get("review_confidence_threshold", 0.80)),
            raw=data,
        )

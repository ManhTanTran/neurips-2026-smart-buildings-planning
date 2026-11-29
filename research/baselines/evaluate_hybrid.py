"""Register and invoke the competition evaluator for the local hybrid policy."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

STARTER_ROOT = Path(__file__).resolve().parents[2] / "starter-kit"
sys.path.insert(0, str(STARTER_ROOT))

from smart_buildings import evaluate  # noqa: E402
from smart_buildings.baselines.hybrid_policy import (  # noqa: E402
    HybridControllerConfig,
    HybridHVACPolicy,
)


def _policy_for_environment() -> type[HybridHVACPolicy]:
    """Build the registered policy from a fully recorded optional config."""
    config_json = os.environ.get("SMART_BUILDINGS_HYBRID_CONFIG")
    if not config_json:
        return HybridHVACPolicy
    try:
        values = json.loads(config_json)
    except json.JSONDecodeError as exc:
        raise ValueError("SMART_BUILDINGS_HYBRID_CONFIG must be valid JSON.") from exc
    if not isinstance(values, dict):
        raise ValueError("SMART_BUILDINGS_HYBRID_CONFIG must encode an object.")
    config = HybridControllerConfig(**values)

    class ConfiguredHybridPolicy(HybridHVACPolicy):
        def __init__(self, building_meta_data, action_spec):
            super().__init__(building_meta_data, action_spec, config=config)

    ConfiguredHybridPolicy.__name__ = "ConfiguredHybridPolicy"
    ConfiguredHybridPolicy.__qualname__ = "ConfiguredHybridPolicy"
    return ConfiguredHybridPolicy


def main(argv: Sequence[str] | None = None) -> None:
    """Register the policy without changing the frozen starter-kit evaluator."""
    evaluate.POLICY_MAP["hybrid"] = _policy_for_environment()
    evaluate.main(argv)


if __name__ == "__main__":
    main()

"""ForgeCouncil — Multi-model council for technical decisions."""

from forge_council.calibration import Calibrator, calibrate_session
from forge_council.engine import CouncilEngine, _extract_response_text
from forge_council.evolution import EvolutionEngine, EvolutionReport
from forge_council.memory import RoleMemory
from forge_council.models import (
    AgentRole,
    CouncilMember,
    DiscussionRound,
    DiscussionSession,
    Experience,
    ModelConfig,
    ModelTier,
    Provider,
)
from forge_council.store import DiscussionStore

__version__ = "0.5.0"

__all__ = [
    # Engine
    "CouncilEngine",
    "_extract_response_text",
    # Models
    "AgentRole",
    "CouncilMember",
    "DiscussionRound",
    "DiscussionSession",
    "Experience",
    "ModelConfig",
    "ModelTier",
    "Provider",
    # L1: Memory
    "RoleMemory",
    # L2: Calibration
    "Calibrator",
    "calibrate_session",
    # L3: Evolution
    "EvolutionEngine",
    "EvolutionReport",
    # Store
    "DiscussionStore",
    # Meta
    "__version__",
]

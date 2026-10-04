"""ForgeCouncil — Multi-model council for technical decisions."""

from forge_council.calibration import Calibrator, calibrate_session
from forge_council.engine import CouncilEngine
from forge_council.json_utils import (
    EmptyResponseError,
    extract_json,
    extract_response_text,
    is_empty_response,
)
from forge_council.evolution import EvolutionEngine, EvolutionReport
from forge_council.members import (
    auto_select_roster,
    categorize_topic,
)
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
from forge_council.roles import ROLE_PERSPECTIVES, ROLE_PROMPTS, get_perspective, get_prompt
from forge_council.store import DiscussionStore

__version__ = "0.5.0"

__all__ = [
    # Engine
    "CouncilEngine",
    "EmptyResponseError",
    "extract_response_text",
    "extract_json",
    "is_empty_response",
    # Models
    "AgentRole",
    "CouncilMember",
    "DiscussionRound",
    "DiscussionSession",
    "Experience",
    "ModelConfig",
    "ModelTier",
    "Provider",
    # Roles & Prompts (extracted from engine)
    "ROLE_PERSPECTIVES",
    "ROLE_PROMPTS",
    "get_perspective",
    "get_prompt",
    "auto_select_roster",
    "categorize_topic",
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

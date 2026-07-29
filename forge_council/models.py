"""Models for ForgeCouncil discussion sessions."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

__all__ = [
    "AgentRole",
    "CouncilMember",
    "DiscussionRound",
    "DiscussionSession",
    "Experience",
    "ModelConfig",
    "ModelTier",
    "Provider",
]


class Provider(str, Enum):
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    GEMINI = "gemini"


class ModelTier(str, Enum):
    """Model tiers for ForgeCouncil discussions.

    Primary names match CC Switch model identifiers (haiku, fable, sonnet, opus).
    Backward-compatible aliases FAST/STRONG map to sonnet/opus respectively.
    """

    HAIKU = "haiku"
    FABLE = "fable"
    SONNET = "sonnet"
    OPUS = "opus"

    # Backward-compatible aliases: name differs but maps to same API model
    # _value2member_map_ handles the "fast" → SONNET, "strong" → OPUS mapping
    FAST = "sonnet"     # legacy name for sonnet
    STRONG = "opus"     # legacy name for opus

    @classmethod
    def _missing_(cls, value: str) -> "ModelTier":
        """Allow legacy tier names ('fast', 'strong') as input."""
        mapping = {
            "fast": cls.SONNET,
            "strong": cls.OPUS,
        }
        if value.lower() in mapping:
            return mapping[value.lower()]
        raise ValueError(f"'{value}' is not a valid ModelTier")


class AgentRole(str, Enum):
    """Built-in council member roles."""

    ARCHITECT = "SystemArchitect"
    DEVELOPER = "SoftwareDeveloper"
    SECURITY = "SecurityArchitect"
    REVIEWER = "TheOpponent"
    DEVOPS = "DevOpsEngineer"
    PRODUCT = "ProductManager"
    RESEARCHER = "WebResearcher"
    QA = "QaTester"
    UX_DESIGNER = "UxDesigner"
    DATABASE = "DatabaseEngineer"
    ANALYST = "DataAnalyst"
    FORENSIC = "ForensicAgent"
    DOCUMENTER = "DocumentationWriter"
    TALENT = "TalentAcquisition"
    HIRING_MGR = "HiringManager"
    COMPENSATION = "CompensationAnalyst"
    EXECUTIVE = "ExecutiveAdvisor"
    CZECH_LAW = "CzechLawAdvisor"
    INDUSTRY = "IndustryExpert"


class ModelConfig(BaseModel):
    """A model endpoint configuration."""

    model_id: str
    provider: Provider = Provider.ANTHROPIC
    base_url: str = "http://127.0.0.1:15721"
    api_key: str | None = None

    def model_dump(self, **kwargs) -> dict[str, Any]:
        """Serialize model config, excluding api_key from persistence.

        API keys are runtime credentials, not session data.  They should
        never be written to SQLite or any other persistent store.
        """
        data = super().model_dump(**kwargs)
        data.pop("api_key", None)
        return data


class CouncilMember(BaseModel):
    """A participant in a council discussion."""

    id: str = Field(default_factory=lambda: uuid4().hex[:8])
    role: AgentRole
    model: ModelConfig = Field(description="Model endpoint configuration")
    system_prompt: str
    perspective: str = ""  # Brief description of this member's viewpoint

    model_config = {"populate_by_name": True}


class DiscussionRound(BaseModel):
    """One round of discussion."""

    round_number: int
    responses: dict[str, str] = Field(default_factory=dict)  # member_id -> response
    errors: dict[str, str] = Field(default_factory=dict)    # member_id -> error message
    timestamp: datetime = Field(default_factory=datetime.now)


class DiscussionSession(BaseModel):
    """A complete council discussion session."""

    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    topic: str
    members: list[CouncilMember]
    rounds: list[DiscussionRound] = Field(default_factory=list)
    synthesis: str = ""
    created_at: datetime = Field(default_factory=datetime.now)
    mode: str = "standard"
    model_allocation: dict[str, dict[str, str]] | None = Field(
        default=None,
        description="Per-round model allocation plan: {round_number: {role_value: tier_value}}. "
                    "Serialized as string keys for JSON compatibility.",
    )


OutcomeType = Literal["confirmed", "rejected", "partial", "superseded", "unknown"]


class Experience(BaseModel):
    """A record of a council member's evaluation in a past discussion.

    Tracks what a role argued, what position it took, and what happened
    afterwards (filled in during calibration).
    """

    id: str = Field(default_factory=lambda: uuid4().hex[:8])
    role: AgentRole
    topic: str
    topic_category: str = ""  # e.g. "security", "performance", "architecture"
    position: str  # The member's stated position
    reasoning_summary: str = ""  # 1-2 sentence summary of their key arguments
    outcome: OutcomeType | None = None  # Filled during calibration
    outcome_notes: str = ""  # What actually happened / why
    session_id: str = ""
    created_at: datetime = Field(default_factory=datetime.now)
    calibrated_at: datetime | None = None

    model_config = {"populate_by_name": True}

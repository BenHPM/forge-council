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
    FAST = "fast"
    STRONG = "strong"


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


class ModelConfig(BaseModel):
    """A model endpoint configuration."""

    model_id: str
    provider: Provider = Provider.ANTHROPIC
    base_url: str = "http://127.0.0.1:15721"
    api_key: str | None = None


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
    mode: str = "standard"  # standard | autonomous | quick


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

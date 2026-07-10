"""Council member factory — create members and build discussion sessions."""

from __future__ import annotations

from forge_council.models import AgentRole, CouncilMember, DiscussionSession, ModelConfig, ModelTier
from forge_council.roles import get_perspective, get_prompt

__all__ = [
    "CouncilMemberFactory",
    "create_member",
    "build_session",
    "auto_select_roster",
    "categorize_topic",
]


def create_member(
    role: AgentRole,
    model_id: str,
    proxy_url: str,
    api_key: str,
    tier: ModelTier = ModelTier.FAST,
    perspective: str = "",
    memory_context: str = "",
) -> CouncilMember:
    """Create a council member with the given role and model configuration."""
    perspective = perspective or get_perspective(role)
    base_prompt = get_prompt(role, perspective)

    system_prompt = f"{memory_context}\n{base_prompt}" if memory_context else base_prompt

    return CouncilMember(
        role=role,
        model=ModelConfig(
            model_id=model_id,
            base_url=proxy_url,
            api_key=api_key,
        ),
        system_prompt=system_prompt,
        perspective=perspective,
    )


class CouncilMemberFactory:
    """Creates council members and discussion sessions."""

    def __init__(
        self,
        default_models: dict[ModelTier, str],
        perspectives: dict[AgentRole, str],
        memory_context_builder=None,
    ):
        self.default_models = default_models
        self.perspectives = perspectives
        self._memory_context_builder = memory_context_builder

    def create_member(
        self,
        role: AgentRole,
        tier: ModelTier = ModelTier.FAST,
    ) -> CouncilMember:
        """Create a council member with role-specific prompt."""
        # Subclasses or injected builder handle memory injection
        perspective = self.perspectives.get(role, "")
        prompt = get_prompt(role, perspective)
        return CouncilMember(
            role=role,
            model=ModelConfig(
                model_id=self.default_models[tier],
                base_url="",  # Set by engine
                api_key="",  # Set by engine
            ),
            system_prompt=prompt,
            perspective=perspective,
        )


def auto_select_roster(
    topic: str,
    max_members: int = 4,
) -> tuple[list[AgentRole], int, str]:
    """Automatically select roles and rounds based on topic analysis.

    Uses substring matching against topic keywords to find relevant experts.
    """
    topic_lower = topic.lower()

    strategies: dict[str, tuple] = {
        "security": (
            [AgentRole.SECURITY, AgentRole.ARCHITECT, AgentRole.REVIEWER],
            3,
            "安全议题需要威胁建模+架构审查+反对意见",
        ),
        "auth": (
            [AgentRole.SECURITY, AgentRole.ARCHITECT, AgentRole.REVIEWER, AgentRole.QA],
            3,
            "认证授权涉及安全+架构+测试，需全面评审",
        ),
        "deploy": (
            [AgentRole.DEVOPS, AgentRole.DEVELOPER, AgentRole.REVIEWER],
            2,
            "部署问题关注运维可行性+实现+风险",
        ),
        "performance": (
            [AgentRole.DEVOPS, AgentRole.ARCHITECT, AgentRole.REVIEWER],
            2,
            "性能问题需要架构+运维视角",
        ),
        "database": (
            [AgentRole.DEVELOPER, AgentRole.ARCHITECT, AgentRole.REVIEWER],
            2,
            "数据库设计需要实现+架构+审查",
        ),
        "product": (
            [AgentRole.PRODUCT, AgentRole.DEVELOPER, AgentRole.REVIEWER],
            2,
            "产品决策需要价值+实现+质疑",
        ),
        "test": (
            [AgentRole.QA, AgentRole.DEVELOPER, AgentRole.REVIEWER],
            2,
            "测试策略需要 QA 视角+实现可行性",
        ),
    }

    for keyword, (roles, rounds, reason) in strategies.items():
        if keyword in topic_lower:
            return roles[:max_members], rounds, reason

    return (
        [AgentRole.ARCHITECT, AgentRole.DEVELOPER, AgentRole.REVIEWER],
        3,
        "通用议题：架构+实现+质疑三视角",
    )


def build_session(
    topic: str,
    roles: list[AgentRole],
    model_id: str,
    proxy_url: str,
    api_key: str,
    memory_context_builder=None,
    mode: str = "standard",
    default_tier: ModelTier = ModelTier.FAST,
    auto_roster: bool = False,
) -> DiscussionSession:
    """Create a discussion session with members configured for the given roles."""
    if auto_roster:
        roles, _, _ = auto_select_roster(topic)

    members = []
    for role in roles:
        memory_ctx = ""
        if memory_context_builder is not None:
            memory_ctx = memory_context_builder(role)
        members.append(create_member(role, model_id, proxy_url, api_key, default_tier, memory_ctx=memory_ctx))

    return DiscussionSession(topic=topic, members=members, mode=mode)


def categorize_topic(topic: str) -> str:
    """Categorize a topic for memory grouping."""
    topic_lower = topic.lower()
    keywords: dict[str, list[str]] = {
        "security": ["security", "auth", "vulnerability", "encrypt", "attack", "authn", "authz"],
        "performance": ["performance", "latency", "throughput", "cache", "scale", "slow"],
        "architecture": ["architecture", "design", "refactor", "split", "monolith", "microservice"],
        "devops": ["deploy", "ci/cd", "monitor", "observability", "infra", "pipeline"],
        "product": ["feature", "user", "ux", "product", "roadmap", "release"],
        "testing": ["test", "qa", "coverage", "integration", "e2e"],
        "data": ["database", "schema", "migration", "query", "index"],
    }
    for category, words in keywords.items():
        if any(w in topic_lower for w in words):
            return category
    return "general"

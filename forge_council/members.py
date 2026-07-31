"""Council member utilities — topic analysis and auto-roster selection.

Member creation and session building have been consolidated into
:class:`forge_council.engine.CouncilEngine`.  This module retains only
the topic-analysis functions that the engine delegates to.
"""

from __future__ import annotations

from forge_council.models import AgentRole

__all__ = [
    "auto_select_roster",
    "categorize_topic",
]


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
        "hiring": (
            [AgentRole.TALENT, AgentRole.HIRING_MGR, AgentRole.COMPENSATION, AgentRole.EXECUTIVE, AgentRole.REVIEWER],
            3,
            "招聘议题需要人才获取+用人经理+薪酬+执行层+反对意见",
        ),
        "recruit": (
            [AgentRole.TALENT, AgentRole.HIRING_MGR, AgentRole.COMPENSATION, AgentRole.EXECUTIVE, AgentRole.REVIEWER],
            3,
            "招聘议题需要多维度评审",
        ),
        "jd": (
            [AgentRole.TALENT, AgentRole.HIRING_MGR, AgentRole.CZECH_LAW, AgentRole.REVIEWER],
            3,
            "JD评审需要人才获取+用人经理+法律合规+质疑",
        ),
        "knowledge": (
            [AgentRole.DOCUMENTER, AgentRole.ARCHITECT, AgentRole.RESEARCHER],
            2,
            "知识管理需要文档+架构+调研视角",
        ),
        "research": (
            [AgentRole.RESEARCHER, AgentRole.INDUSTRY, AgentRole.ANALYST, AgentRole.REVIEWER],
            3,
            "调研议题需要多源验证+质疑",
        ),
        # ── Execution reliability keywords ──
        # Triggers when the topic involves automated task chains, cron jobs,
        # or operational reliability concerns.
        # NOTE: "audit" and "reliability" are NOT included here because they
        # are too broad — "data audit", "data reliability" etc. would false-
        # trigger. Use the `reliability` category in categorize_topic instead,
        # which has more precise multi-word matching.
        "cron": (
            [AgentRole.DEVOPS, AgentRole.ARCHITECT, AgentRole.DEVELOPER, AgentRole.REVIEWER],
            3,
            "定时任务/自动化链路需要运维+架构+实现+质疑，关注执行可靠性",
        ),
        "idempoten": (
            [AgentRole.DEVOPS, AgentRole.DEVELOPER, AgentRole.REVIEWER],
            2,
            "幂等性/可重入性需要运维+实现+质疑视角",
        ),
        "scheduled task": (
            [AgentRole.DEVOPS, AgentRole.ARCHITECT, AgentRole.DEVELOPER, AgentRole.REVIEWER],
            3,
            "计划任务需要运维+架构+实现+质疑，关注执行可靠性",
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
        "hiring": ["hiring", "recruit", "jd", "compensation", "job posting", "招聘", "职位"],
        "research": ["research", "investigate", "evidence", "调研", "验证"],
        "knowledge": ["knowledge", "vault", "note", "memory", "知识", "笔记"],
        "reliability": [
            "cron", "scheduled task", "idempoten", "missed run", "silent failure",
            "execution reliability", "replay", "fault tolerance",
            "可靠性", "容错", "幂等", "补跑", "漏跑", "挂了怎么办",
            "执行记录", "静默失败",
        ],
    }
    for category, words in keywords.items():
        if any(w in topic_lower for w in words):
            return category
    return "general"

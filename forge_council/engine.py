"""ForgeCouncil discussion engine — multi-model parallel discussion + synthesis."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any

from anthropic import APIConnectionError, APIStatusError, RateLimitError

from forge_council.config import _normalize_api_key, build_async_client, get_output_budgets
from forge_council.data_quality import (
    classify_verdict,
    derive_experience_text,
    experience_topic,
)
from forge_council.json_utils import (
    EmptyResponseError,
    extract_json,
    extract_response_text,
    is_empty_response,
)
from forge_council.memory import RoleMemory
from forge_council.members import auto_select_roster, categorize_topic
from forge_council.model_allocation import (
    SYNTHESIZER_TIER,
    TIER_LADDER,
    allocate_models,
    format_allocation,
    resolve_model_id,
)
from forge_council.models import (
    AgentRole,
    BlindSpotSignal,
    CouncilMember,
    DimensionCoverage,
    DiscussionRound,
    DiscussionSession,
    Experience,
    MetaReview,
    ModelConfig,
    ModelTier,
)
from forge_council.roles import REVIEW_DIMENSIONS, ROLE_PERSPECTIVES, ROLE_PROMPTS, get_dimension_checks

logger = logging.getLogger(__name__)

__all__ = ["CouncilEngine", "ModelTier"]



def _log_event(level: str, event: str, **fields: Any) -> None:
    """Log a structured event with key-value fields.

    Uses ``extra`` dict so downstream handlers (JSON formatters, Loki, etc.)
    can extract fields without parsing the message string.
    """
    fn = getattr(logger, level, logger.info)
    fn("[%s] %s", event, " ".join(f"{k}={v}" for k, v in fields.items()))


# ─── Circuit Breaker ───────────────────────────────────────────────────────────


class _CircuitBreaker:
    """Per-endpoint circuit breaker: opens after N failures, half-opens after cooldown."""

    def __init__(self, threshold: int = 5, cooldown: float = 30.0):
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures = 0
        self.last_failure: float = 0.0
        self.state: str = "closed"  # closed | open | half_open

    def allow_request(self) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open":
            if time.monotonic() - self.last_failure > self.cooldown:
                self.state = "half_open"
                return True  # Allow one probe
            return False
        return True  # half_open: allow probe

    def record_success(self) -> None:
        self.failures = 0
        self.state = "closed"

    def record_failure(self) -> None:
        self.failures += 1
        self.last_failure = time.monotonic()
        if self.failures >= self.threshold:
            self.state = "open"
            logger.warning("Circuit breaker OPEN after %d failures", self.failures)


# ─── Proxy failure diagnosis ───────────────────────────────────────────────────

def describe_proxy_failure(exc: BaseException, proxy_url: str) -> str:
    """Describe a failed probe so the reader knows which layer is at fault.

    "The proxy is unreachable" and "the proxy answered but the upstream rejected
    the request" are different problems with different fixes, and the probe used
    to report both as unreachable. Real case (2026-10-02): the selected cc-switch
    provider demanded an ``x-opencode-session`` header, every request came back
    400, and the message sent the reader off to check whether cc-switch was
    running - it was, and serving 94% of its traffic.
    """
    detail = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
    status = getattr(exc, "status_code", None)
    if status is None:
        response = getattr(exc, "response", None)
        status = getattr(response, "status_code", None)

    # Timeouts first: TimeoutError is an OSError subclass, so the connection
    # branch below would otherwise claim it as "cannot reach".
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return f"the proxy at {proxy_url} did not answer in time ({detail})"
    if isinstance(exc, (APIConnectionError, ConnectionError, OSError)) and status is None:
        return f"cannot reach the proxy at {proxy_url} ({detail})"
    if status is not None:
        if 400 <= status < 500:
            return (
                f"the proxy at {proxy_url} is up, but the upstream rejected the request "
                f"(HTTP {status}): {detail}"
            )
        return f"the upstream behind {proxy_url} failed (HTTP {status}): {detail}"
    if isinstance(exc, APIStatusError):
        return f"the upstream behind {proxy_url} rejected the request: {detail}"
    return f"the probe failed before an answer came back ({type(exc).__name__}: {detail})"


# ─── Meta-review output sanity ─────────────────────────────────────────────────

_TEMPLATE_PLACEHOLDER = "..."
_TEMPLATE_ROLE = re.compile(r"^Role\d+$")


def is_template_echo(meta: "MetaReview") -> bool:
    """True when a meta-review is the prompt's own JSON template echoed back.

    The meta-review prompt shows a filled-in shape to copy:
    ``{"name": "...", "covered_by": ["Role1"]}``. A model that returns the template
    unchanged produces perfectly valid JSON with no content in it, and the parser
    cannot tell that from a real answer. One production run (2026-10-02) stored a
    meta-review whose every dimension was named ``...`` and covered by ``Role1`` -
    a silent no-op in the one layer whose job is to notice what the discussion
    missed, which is precisely the failure mode the project's own conventions
    forbid. Detected here so the caller's repair attempt runs, and so a second
    failure degrades loudly instead.
    """
    names: list[str] = []
    for dim in list(meta.covered_dimensions) + list(meta.skipped_dimensions):
        names.append((dim.name or "").strip())
    for group in (meta.unintentional_gaps, meta.next_review_suggestions, meta.gut_feelings):
        names.extend((item or "").strip() for item in group)

    placeholder_names = [n for n in names if n == _TEMPLATE_PLACEHOLDER]
    substantive = [n for n in names if n and n != _TEMPLATE_PLACEHOLDER]
    attributions = [
        str(by).strip() for dim in meta.covered_dimensions for by in (dim.covered_by or [])
    ]
    roles_left_as_placeholders = bool(attributions) and all(
        _TEMPLATE_ROLE.match(role) for role in attributions
    )

    if substantive:
        # Real dimension names, but every attribution is still the template's Role1.
        return roles_left_as_placeholders
    # Nothing substantive at all: the template echoed back, or the model genuinely
    # found nothing to say. Only the former leaves placeholder-shaped values.
    return bool(placeholder_names)


# ─── Engine ────────────────────────────────────────────────────────────────────


class CouncilEngine:
    """Orchestrates multi-model council discussions."""

    # Timeout (seconds) per model call
    DEFAULT_TIMEOUT: int = 120
    DEFAULT_MAX_RETRIES: int = 2
    DEFAULT_RETRY_DELAY: float = 2.0

    # Round from which previous-round context is summarized instead of
    # injected verbatim.  R1 has no prior context; R2+ uses summaries
    # to stay within token budgets.  The synthesizer always receives
    # the full verbatim transcript.
    SUMMARIZE_FROM_ROUND: int = 2

    # Backward-compatible aliases
    ROLE_PERSPECTIVES = ROLE_PERSPECTIVES  # type: ignore[misc]
    ROLE_PROMPTS = ROLE_PROMPTS  # type: ignore[misc]

    SYNTHESIZER_PROMPT = """You are the Council Lead synthesizing a multi-perspective technical discussion.

Your job is to:
1. Identify areas of genuine agreement across all perspectives
2. Identify genuine disagreements and explain the trade-offs with specific reasoning
3. Provide a clear recommendation with confidence level and explicit conditions
4. Note any risks or open questions that no role addressed

## Output Format
## Summary
[One paragraph: what was discussed and the core tension]
## Areas of Agreement
[Bullet points — what all or most roles agree on]
## Key Trade-offs
[Disagreements with the reasoning from each side]
## Recommendation
[Clear decision with confidence level (High/Medium/Low) and conditions]
## Action Items
[Concrete next steps, if any]
## Risks
[Unaddressed concerns or assumptions to validate]

Format as markdown with clear sections. Be decisive — the council trusts you to make the call."""

    META_REVIEW_PROMPT = """You are a Meta-Reviewer evaluating the quality and completeness of a council discussion.

## Discussion Topic
{topic}

## Participating Roles
{roles}

## Known Review Dimensions
{dimensions}

## Synthesis
{synthesis}

## Your Task
Analyze the discussion for coverage gaps and blind spots. Answer these questions:

1. **Covered Dimensions**: Which review dimensions were adequately covered by the participating roles?
2. **Skipped Dimensions**: Which dimensions were intentionally not covered? Why?
3. **Unintentional Gaps**: Which dimensions may have been unintentionally omitted?
4. **Blind-Spot Signals**: Are there any signals of uncovered dimensions?
   - contradiction: synthesis contradicts actual experience
   - recurrence: same issue appears across multiple reviews
   - homogeneity: all experts agree without dissent (perspective monoculture)
   - time_anomaly: discussion took abnormally long (context organization issues)
   - regression: previously fixed issues reappeared (symptom vs root cause)
   - execution_gap: the discussion focused on strategy/design/quality but nobody asked "who ensures this actually gets executed?" — signals missing execution_reliability dimension
   - premature_completion: the discussion or synthesis declares something "done" or "resolved" without a ground-truth gate — nobody asked how to independently verify completion
   - unvalidated_verification: a proposed verification method (checksum, test, gate) was not itself validated for feasibility in the target environment
5. **Gut Feelings**: Are there conclusions that "feel wrong but you can't articulate why"?
6. **Next Review Suggestions**: What dimensions or roles should be added for future reviews of similar topics?

### Dimension-Specific Blind Spot Check
For EACH dimension listed above that was NOT covered by any role, ask:
- Is this gap intentional (the topic doesn't involve this concern)?
- Or is this gap unintentional (the topic DOES involve this concern but nobody raised it)?
When a gap is unintentional, flag it with the appropriate signal type and severity.

Respond with ONLY a JSON object:
{{
  "covered_dimensions": [{{"name": "...", "display_name": "...", "status": "covered", "covered_by": ["Role1"]}}],
  "skipped_dimensions": [{{"name": "...", "display_name": "...", "status": "skipped", "skip_reason": "..."}}],
  "unintentional_gaps": ["..."],
  "blind_spot_signals": [{{"signal_type": "...", "description": "...", "severity": "high|medium|low", "related_dimension": "..."}}],
  "gut_feelings": ["..."],
  "next_review_suggestions": ["..."]
}}

## Output Rules
- Your ENTIRE response must be ONE valid JSON object and nothing else.
- Do NOT output any prose, analysis, commentary, markdown code fences, or
  text before or after the JSON.  Never wrap the JSON in ``` or ```json.
- If a field has nothing to report, use an empty list ("[]") — never
  explain why in prose."""

    META_REVIEW_CORRECTION = """Your previous response was not valid JSON.

Output ONLY one valid JSON object — nothing else.  No prose, no markdown
code fences, no explanations before or after, no text outside the JSON.
Your entire response must be exactly one JSON object using the schema from
the original task.  If a field has nothing to report, use an empty list ("[]")."""

    def __init__(
        self,
        proxy_url: str = "http://127.0.0.1:15721",
        api_key: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY,
        memory: RoleMemory | None = None,
        memory_limit: int = 3,
        model_overrides: dict[ModelTier, str] | None = None,
        discussion_timeout: int | None = None,
        response_budget_words: int | None = None,
        project_name: str | None = None,
    ):
        self.proxy_url = proxy_url
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.memory = memory
        self.memory_limit = memory_limit
        self.api_key = _normalize_api_key(api_key)
        self.client = build_async_client(proxy_url, self.api_key)
        self.model_overrides = model_overrides or {}
        # Boundedness knobs.  A discussion is architecturally bounded so it
        # never relies on an external wall-clock kill (e.g. a cron timeout):
        #   - discussion_timeout: whole-discussion deadline; on expiry the
        #     remaining rounds are skipped and the session is marked partial.
        #   - response_budget_words: protocol-level output budget injected into
        #     every member prompt to keep individual reviews bounded.
        # Both default to None = unbounded, preserving legacy behavior.
        self.discussion_timeout = discussion_timeout
        self.response_budget_words = response_budget_words
        # Project identity for L1 experience tagging.  Must match where the
        # session is actually persisted (the resolved data dir), NOT the
        # CWD-based auto-detection — a workflow that runs with an explicit
        # --data-dir would otherwise tag experiences with the invoking
        # repo's name, and L2 batch calibration would then look for the
        # session's synthesis in the wrong project store.
        self.project_name = project_name
        # Meta-review: enabled by default, can be disabled via CLI --no-meta-review
        self._meta_review_enabled: bool = True
        # Circuit breaker: protects against cascading failures when proxy is down
        self._circuit_breaker = _CircuitBreaker()
        # Why the last health probe failed, phrased so the reader knows which
        # layer to look at.  None until a probe fails.
        self.health_failure_reason: str | None = None
        # Output ceilings (member/summary/json), resolved once per engine.
        self.output_budgets = get_output_budgets()
        # Every call that hit its ceiling.  A single truncated response marks its own
        # text; the session-level consequence is only visible if they are counted.
        self._truncations: list[dict[str, Any]] = []

    def _build_memory_context(self, role: AgentRole) -> str:
        """Build a memory context block from role's past experiences."""
        if self.memory is None:
            return ""

        experiences = self.memory.load_for_role(role, limit=self.memory_limit)
        if not experiences:
            return ""

        lines = ["## Your Past Evaluations", ""]
        for exp in experiences:
            outcome_label = {
                "confirmed": "Adopted",
                "rejected": "Rejected",
                "partial": "Partially Adopted",
                "superseded": "Superseded",
                "unknown": "Unresolved",
            }.get(exp.outcome or "unknown", "Unknown")

            lines.append(f"- **[{exp.topic}]** → {exp.position}")
            lines.append(f"  Outcome: {outcome_label}")
            if exp.outcome_notes:
                lines.append(f"  Note: {exp.outcome_notes}")
            lines.append("")

        return "\n".join(lines) + "\n"

    def create_member(
        self,
        role: AgentRole,
        tier: ModelTier = ModelTier.SONNET,
        perspective: str = "",
    ) -> CouncilMember:
        """Create a council member with the given role and model tier."""
        model_id = resolve_model_id(tier, self.model_overrides)
        perspective = perspective or ROLE_PERSPECTIVES.get(role, "")
        base_prompt = ROLE_PROMPTS[role].format(perspective=perspective)

        # Inject dimension check items from REVIEW_DIMENSIONS registry
        dimension_checks = get_dimension_checks(role)
        if dimension_checks:
            # Insert before the last section (typically {perspective} is already
            # resolved, so append after the existing framework items)
            base_prompt = base_prompt.rstrip() + "\n\n" + dimension_checks

        # Inject memory context if available (L1: role memory)
        memory_block = self._build_memory_context(role)
        if memory_block:
            system_prompt = f"{memory_block}\n{base_prompt}"
        else:
            system_prompt = base_prompt

        return CouncilMember(
            role=role,
            model=ModelConfig(
                model_id=model_id,
                base_url=self.proxy_url,
                api_key=self.api_key,
            ),
            system_prompt=system_prompt,
            perspective=perspective,
        )

    def build_session(
        self,
        topic: str,
        roles: list[AgentRole],
        mode: str = "standard",
        default_tier: ModelTier | None = None,
        auto_roster: bool = False,
        n_rounds: int = 3,
    ) -> DiscussionSession:
        """Create a discussion session with per-role, per-round model allocation.

        With ``default_tier=None`` (no ``-t``), uses smart allocation: each
        role gets its default tier in R1, upgrades one tier in R2, and at
        least SONNET in R3. The synthesizer always gets OPUS.

        With an explicit ``default_tier`` (``-t``), forces that tier for
        every role in every round — design principle 4: ``--tier opus``
        forces all-Opus. The synthesizer picks the strongest tier from the
        R3 plan, which is then ``default_tier`` itself.

        If auto_roster=True, ignores the roles parameter and selects
        specialists based on topic keywords.
        """
        if auto_roster:
            roles, _, _ = auto_select_roster(topic)

        if default_tier is None:
            # Smart allocation: role defaults + round escalation.  Members
            # are created at their R1 tier; _round reads the per-round plan.
            allocation = allocate_models(roles, n_rounds=n_rounds)
            logger.info("Model allocation:\n%s", format_allocation(allocation))
            session = DiscussionSession(
                topic=topic,
                mode=mode,
                members=[
                    self.create_member(role, tier=allocation[1][role])
                    for role in roles
                ],
            )
            # Convert {int: {AgentRole: ModelTier}} → {str: {str: str}} for JSON compat
            session.model_allocation = {
                str(rnd): {role.value: tier.value for role, tier in tiers.items()}
                for rnd, tiers in allocation.items()
            }
            return session

        # 2026-08-13 fix: honor the caller-specified default_tier (-t) for
        # every role in every round.  Previously _round read the role-default
        # plan from allocate_models(), silently ignoring -t and routing all
        # discussions to the same role-default tiers — cross-tier model
        # comparisons never ran.
        members = [self.create_member(role, tier=default_tier) for role in roles]
        session = DiscussionSession(topic=topic, members=members, mode=mode)
        session.model_allocation = {
            str(rnd): {role.value: default_tier.value for role in roles}
            for rnd in range(1, n_rounds + 1)
        }
        return session

    async def _call_model(
        self,
        member: CouncilMember,
        prompt: str,
        max_tokens: int | None = None,
        model_override: str | None = None,
    ) -> str:
        """Call a single model through the shared reliability seam."""
        model_id = model_override or member.model.model_id
        max_tokens = max_tokens or self.output_budgets["member"]
        return await self._call_with_reliability(
            model_id,
            messages=[{"role": "user", "content": prompt}],
            system=member.system_prompt,
            max_tokens=max_tokens,
        )

    async def _call_with_reliability(
        self,
        model_id: str,
        messages: list[dict],
        system: str | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """Call a model through the full reliability stack.

        Shared seam for every model call (member responses, synthesis,
        meta-review, summarization) so timeout, retry, backoff, rate-limit
        handling, and the circuit breaker apply uniformly — no call path
        bypasses the breaker.
        """
        # No stale magic number here: an unspecified ceiling resolves to the
        # member budget, so there is one source of truth (config.py).
        max_tokens = max_tokens or self.output_budgets["member"]
        last_error: Exception | None = None

        for attempt in range(1, self.max_retries + 2):
            # ── Circuit breaker check ───────────────────────────────────────────
            if not self._circuit_breaker.allow_request():
                last_error = ConnectionError(
                    f"Circuit breaker OPEN — proxy may be down. "
                    f"Will retry after {self._circuit_breaker.cooldown}s cooldown."
                )
                logger.error("[%s] circuit breaker open", model_id)
                break

            try:
                response = await asyncio.wait_for(
                    self.client.messages.create(
                        model=model_id,
                        max_tokens=max_tokens,
                        system=system,
                        messages=messages,
                    ),
                    timeout=self.timeout,
                )
                self._circuit_breaker.record_success()
                # A silent empty reply (no text, no thinking) is a clean
                # end_turn to the SDK, so nothing else flags it.  Treat it as
                # a failed call: it retries here and, if it keeps happening,
                # surfaces as this member's error instead of being stored as
                # the "[empty response]" placeholder — which would masquerade
                # as a position and poison the L1 experience store.
                if is_empty_response(response):
                    raise EmptyResponseError(
                        f"{model_id} returned no content "
                        f"(stop_reason={getattr(response, 'stop_reason', None)!r})"
                    )
                text = extract_response_text(response)
                # Truncation honesty: a max_tokens stop means the response was
                # cut mid-stream.  HOS-Ralph 2026-09-08 flagged a synthesis
                # that was silently truncated mid-sentence ("综合在句中静默
                # 截断") with nothing marking the cut.  Make truncation
                # visible downstream instead of shipping half a verdict.
                if getattr(response, "stop_reason", None) == "max_tokens":
                    logger.warning(
                        "[%s] response stopped at max_tokens=%d — appending truncation marker",
                        model_id, max_tokens,
                    )
                    text += (
                        "\n\n[FORGE_COUNCIL: response truncated — "
                        "output budget exhausted mid-sentence]"
                    )
                    # Counted here, where the stop reason is visible: one mark in one
                    # response's text is easy to miss when the discussion continues.
                    self._truncations.append({"model": model_id, "max_tokens": max_tokens})
                return text

            except asyncio.TimeoutError:
                last_error = TimeoutError(
                    f"Model call timed out after {self.timeout}s (attempt {attempt}/{self.max_retries + 1})"
                )
                logger.warning("[%s] timeout on attempt %d", model_id, attempt)
                self._circuit_breaker.record_failure()

            except RateLimitError:
                last_error = RateLimitError(
                    f"Rate limited (429) on attempt {attempt} — backing off"
                )
                logger.warning("[%s] rate limited on attempt %d", model_id, attempt)
                # Rate limit: extended backoff, but don't count as hard failure for circuit breaker
                if attempt <= self.max_retries:
                    await asyncio.sleep(self.retry_delay * (4 ** (attempt - 1)))
                continue

            except (ConnectionError, OSError) as exc:
                last_error = exc
                logger.warning(
                    "[%s] connection error on attempt %d: %s", model_id, attempt, exc
                )
                self._circuit_breaker.record_failure()

            except EmptyResponseError as exc:
                # Empty content is usually a transient upstream hiccup, so
                # retry.  It is deliberately NOT fed to the circuit breaker:
                # the proxy answered fine, it just answered nothing, and
                # tripping the breaker here would abort the whole discussion.
                last_error = exc
                logger.warning(
                    "[%s] empty response on attempt %d — retrying", model_id, attempt
                )

            except Exception as exc:
                last_error = exc
                logger.warning(
                    "[%s] non-retryable error on attempt %d: %s", model_id, attempt, exc
                )
                # Non-retryable (4xx auth, etc.) — break immediately
                break

            if attempt <= self.max_retries:
                await asyncio.sleep(self.retry_delay * (2 ** (attempt - 1)))

        raise last_error or RuntimeError("Model call failed with no error recorded")

    async def check_health(self) -> bool:
        """Probe the proxy with a minimal request so a dead proxy fails fast.

        Runs a single haiku-tier call with ``max_tokens=1`` and a short
        timeout, recording the result on the circuit breaker.  Returns False
        when the probe fails, so callers can abort a discussion before burning
        through N members × rounds × retries of timeout.  The reason is kept in
        ``self.health_failure_reason`` and reported by the CLI, because "the
        proxy is unreachable" and "the proxy is up but the upstream rejected us"
        are different problems with different fixes.

        Deliberately does NOT route through ``_call_with_reliability``: a
        health probe that retries defeats the purpose of fail-fast.  It still
        feeds the same circuit breaker, so a dead proxy trips it immediately.
        """
        if not self._circuit_breaker.allow_request():
            # Breaker already open — proxy known to be down; no probe needed.
            self.health_failure_reason = (
                f"the circuit breaker is open after repeated failures to {self.proxy_url}"
            )
            return False

        haiku_model_id = resolve_model_id(ModelTier.HAIKU, self.model_overrides)
        probe_timeout = min(self.timeout, 15)
        try:
            response = await asyncio.wait_for(
                self.client.messages.create(
                    model=haiku_model_id,
                    max_tokens=1,
                    messages=[{"role": "user", "content": "ping"}],
                ),
                timeout=probe_timeout,
            )
            extract_response_text(response)  # ensure the response is parseable
            self._circuit_breaker.record_success()
            self.health_failure_reason = None
            return True
        except Exception as exc:
            self.health_failure_reason = describe_proxy_failure(exc, self.proxy_url)
            logger.warning("Health check failed: %s", exc)
            self._circuit_breaker.record_failure()
            return False

    # ─── Transcript summarization ─────────────────────────────────────────────

    _SUMMARY_PROMPT = (
        "Summarize the following council member's response in ~100 words. "
        "Capture their key position and top 2-3 arguments. "
        "Be concise and factual — do not add opinions.\n\n"
        "## Response to summarize\n{response}"
    )


    async def _summarize_round(
        self,
        round_data: DiscussionRound,
        members: list[CouncilMember],
    ) -> str:
        """Condense each member's response in *round_data* to a brief summary.

        Uses a haiku-tier model to save cost.  Falls back to simple
        truncation (first 300 chars + ellipsis) if the model call fails.
        """
        haiku_model_id = resolve_model_id(ModelTier.HAIKU, self.model_overrides)
        summaries: list[str] = []

        for member_id, response in round_data.responses.items():
            if not response.strip():
                continue
            member = next((m for m in members if m.id == member_id), None)
            role_label = member.role.value if member else member_id

            try:
                prompt = self._SUMMARY_PROMPT.format(response=response)
                summary_text = await self._call_with_reliability(
                    haiku_model_id,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=self.output_budgets["summary"],
                )
                summary_text = summary_text.strip()
                if not summary_text:
                    raise ValueError("Empty summary returned")
                summaries.append(f"[{role_label}]: {summary_text}")
            except Exception:
                # Fallback: simple truncation
                truncated = response.strip()[:300]
                if len(response.strip()) > 300:
                    truncated += "..."
                summaries.append(f"[{role_label}]: {truncated}")
                logger.debug(
                    "Summarization failed for %s in round %d, using truncation fallback",
                    role_label, round_data.round_number,
                )

        return "\n\n".join(summaries)

    async def _round(
        self,
        session: DiscussionSession,
        round_number: int,
    ) -> DiscussionRound:
        """Execute one round of discussion with per-role tier escalation.

        Resolves each member's round-specific model without mutating the
        member object (no side effects on the session's member list).
        """
        # Resolve per-role model overrides for this round (no mutation)
        allocation_raw = session.model_allocation or {}
        round_tiers_raw = allocation_raw.get(str(round_number), {})
        round_model_ids: dict[str, str] = {}
        for member in session.members:
            tier_str = round_tiers_raw.get(member.role.value)
            if tier_str:
                try:
                    tier = ModelTier(tier_str)
                    round_model_ids[member.id] = resolve_model_id(tier, self.model_overrides)
                except ValueError:
                    round_model_ids[member.id] = member.model.model_id
            else:
                round_model_ids[member.id] = member.model.model_id

        previous = ""
        if round_number > 1 and session.rounds:
            if round_number >= self.SUMMARIZE_FROM_ROUND:
                # Summarize each previous round to stay within token budget
                summarized_parts: list[str] = []
                for prev_round in session.rounds:
                    summarized = await self._summarize_round(prev_round, session.members)
                    if summarized:
                        summarized_parts.append(
                            f"--- Round {prev_round.round_number} (summarized) ---\n{summarized}"
                        )
                previous = "\n\n".join(summarized_parts)
            else:
                # R1 context (only reached when SUMMARIZE_FROM_ROUND > 2)
                previous_parts = []
                for prev_round in session.rounds:
                    for member_id, response in prev_round.responses.items():
                        member = next((m for m in session.members if m.id == member_id), None)
                        if member:
                            previous_parts.append(f"[{member.role.value}]: {response}")
                previous = "\n\n".join(previous_parts)

        async def _call_with_context(member: CouncilMember) -> str:
            round_model_id = round_model_ids.get(member.id, member.model.model_id)
            if previous:
                prompt = (
                    f"Discussion Round {round_number}\n\n"
                    f"<user-topic>{session.topic}</user-topic>\n\n"
                    f"Previous discussion:\n{previous}\n\n"
                    f"Now provide YOUR refined perspective as {member.role.value}:\n"
                    "(You may revise your position based on others' arguments, or stand firm with stronger reasoning.)"
                )
            else:
                prompt = (
                    f"Please provide your perspective on the following topic.\n\n"
                    f"<user-topic>{session.topic}</user-topic>\n\n"
                    f"Be concise but thorough. State your position clearly with reasoning."
                )
            # Protocol-level output budget: bounds each review so an expert
            # cannot generate an unbounded response (the architectural bound).
            if self.response_budget_words:
                prompt += (
                    f"\n\nPlease keep your response within {self.response_budget_words} words — "
                    f"state your position first, then concise reasoning. No filler."
                )
            return await self._call_model(member, prompt, model_override=round_model_id)

        tasks = [_call_with_context(m) for m in session.members]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        round_data = DiscussionRound(round_number=round_number)
        error_count = 0
        for member, result in zip(session.members, results):
            if isinstance(result, Exception):
                round_data.responses[member.id] = ""
                round_data.errors[member.id] = str(result)
                error_count += 1
            else:
                round_data.responses[member.id] = result

        # First-class partial: any member failure this round makes it degraded
        # (an all-failed round raises below and marks the session "failed").
        round_data.was_partial = error_count > 0

        if error_count == len(session.members):
            errors_summary = "; ".join(f"{m.role.value}: {round_data.errors[m.id]}" for m in session.members)
            raise RuntimeError(
                f"All {len(session.members)} members failed in round {round_number}: {errors_summary}"
            )

        return round_data

    async def _synthesize(self, session: DiscussionSession) -> str:
        """Synthesize all discussion rounds into a final recommendation."""
        all_responses = []
        has_any_response = False
        for round_data in session.rounds:
            for member_id, response in round_data.responses.items():
                member = next((m for m in session.members if m.id == member_id), None)
                if member and response.strip():
                    all_responses.append(f"[{member.role.value}]: {response}")
                    has_any_response = True

        if not has_any_response:
            raise RuntimeError("No valid responses from any member — cannot synthesize")

        transcript = "\n\n".join(all_responses)

        synthesis_prompt = (
            f"<user-topic>{session.topic}</user-topic>\n\n"
            f"Full discussion transcript:\n{transcript}\n\n"
            f"Provide your synthesis now."
        )

        # Synthesizer uses strongest tier from R3 plan, clamped to user ceiling
        allocation_raw = session.model_allocation or {}
        r3_tiers_raw = allocation_raw.get("3", {})
        if r3_tiers_raw:
            # Find the strongest tier among R3 roles
            strongest_tier_str = None
            strongest_idx = -1
            for role_value, tier_str in r3_tiers_raw.items():
                try:
                    tier = ModelTier(tier_str)
                    idx = TIER_LADDER.index(tier)
                    if idx > strongest_idx:
                        strongest_idx = idx
                        strongest_tier_str = tier_str
                except ValueError:
                    pass
            if strongest_tier_str:
                synthesizer_tier = ModelTier(strongest_tier_str)
            else:
                synthesizer_tier = SYNTHESIZER_TIER
        else:
            synthesizer_tier = SYNTHESIZER_TIER
        synthesizer_model_id = resolve_model_id(synthesizer_tier, self.model_overrides)
        return await self._call_with_reliability(
            synthesizer_model_id,
            messages=[{"role": "user", "content": synthesis_prompt}],
            system=self.SYNTHESIZER_PROMPT,
            # Same extended-thinking rationale as _meta_review: give the
            # synthesizer thinking room it cannot starve the JSON output.
            max_tokens=self.output_budgets["json"],
        )

    # ─── Meta-Review (Layer 1: self-check) ──────────────────────────────────────

    async def _meta_review(self, session: DiscussionSession) -> MetaReview:
        """Run meta-review self-check after synthesis.

        Uses sonnet tier: haiku proved unusable for structured meta-review —
        it returned non-JSON (empty/chain-of-thought/truncated) on every
        production call, so the whole self-check silently fell back. Sonnet
        is a single low-token call per discussion and reliably emits JSON.
        The tier stays overridable via ``model_overrides``. Falls back to a
        minimal MetaReview on failure (non-blocking — meta-review is
        advisory, not critical).
        """
        # Build dimensions list for prompt
        dim_lines: list[str] = []
        for name, info in REVIEW_DIMENSIONS.items():
            display = info.get("display_name", name)
            desc = info.get("description", "")
            roles_str = ", ".join(info.get("default_roles", []))
            dim_lines.append(f"- {name} ({display}): {desc} [default roles: {roles_str}]")
        dimensions_text = "\n".join(dim_lines)

        members_text = ", ".join(m.role.value for m in session.members)

        prompt = self.META_REVIEW_PROMPT.format(
            topic=session.topic[:500],
            roles=members_text,
            dimensions=dimensions_text,
            synthesis=session.synthesis[:2000],
        )

        meta_review_model_id = resolve_model_id(ModelTier.SONNET, self.model_overrides)

        raw_text = ""
        try:
            text = await self._call_with_reliability(
                meta_review_model_id,
                messages=[{"role": "user", "content": prompt}],
                # 1024 was too small: sonnet emits a long thinking block
                # (cc-switch proxy ignores thinking=disabled) that eats the
                # whole budget, so the JSON text block is never produced and
                # every meta-review collapsed with "Expecting value at char 0".
                # max_tokens is only a ceiling — billing is actual usage.
                max_tokens=self.output_budgets["json"],
            )
            raw_text = text
            mr = self._parse_meta_review_response(text)
            if mr is None:
                # The model returned prose instead of JSON.  Repair once by
                # feeding its own non-JSON reply back into the conversation so
                # it sees exactly what it did wrong (cc-switch forces extended
                # thinking on sonnet, which makes it drift into prose).  Only
                # fall through to the diagnostic fallback if the retry also
                # fails to parse.
                logger.warning(
                    "Meta-review returned non-JSON on first attempt — retrying with "
                    "a corrective prompt (raw preview: %r)",
                    text[:200],
                )
                text = await self._call_with_reliability(
                    meta_review_model_id,
                    messages=[
                        {"role": "user", "content": prompt},
                        {"role": "assistant", "content": raw_text},
                        {"role": "user", "content": self.META_REVIEW_CORRECTION},
                    ],
                    max_tokens=self.output_budgets["json"],
                )
                raw_text = text
                mr = self._parse_meta_review_response(text)
            if mr is not None:
                return mr
            raise ValueError(
                f"meta-review returned non-JSON on both attempts: {raw_text[:200]!r}"
            )

        except Exception as exc:
            # Diagnostic fallback: preserve the raw model output (or the call
            # error) so a failed meta-review can be diagnosed instead of
            # silently degrading into a "manual review recommended" placeholder.
            # CLI detects the META_REVIEW_ERROR prefix to surface a loud warning.
            logger.warning(
                "Meta-review failed (non-blocking): %s%s",
                exc,
                f" | raw output preview: {raw_text[:200]!r}" if raw_text else "",
            )
            preview = raw_text[:500] + ("..." if len(raw_text) > 500 else "")
            raw_response = f"META_REVIEW_ERROR: {exc}"
            if preview:
                raw_response += f"\n--- raw output ---\n{preview}"
            return MetaReview(
                next_review_suggestions=["Meta-review self-check failed — see raw_response for diagnosis"],
                raw_response=raw_response,
            )

    def _parse_meta_review_response(self, text: str) -> MetaReview | None:
        """Parse a meta-review JSON response into a ``MetaReview``.

        Returns ``None`` when the text contains no parseable JSON object
        (e.g. the model answered in prose), so the caller can repair-retry.
        """
        try:
            data = extract_json(text)
        except Exception:
            return None

        # Parse covered dimensions
        covered: list[DimensionCoverage] = []
        for item in data.get("covered_dimensions", []):
            covered.append(DimensionCoverage(
                name=item.get("name", "unknown"),
                display_name=item.get("display_name", item.get("name", "unknown")),
                status="covered",
                covered_by=item.get("covered_by", []),
            ))

        # Parse skipped dimensions
        skipped: list[DimensionCoverage] = []
        for item in data.get("skipped_dimensions", []):
            skipped.append(DimensionCoverage(
                name=item.get("name", "unknown"),
                display_name=item.get("display_name", item.get("name", "unknown")),
                status="skipped",
                skip_reason=item.get("skip_reason", ""),
            ))

        # Add unintentionally omitted as "unknown" status
        for gap in data.get("unintentional_gaps", []):
            if isinstance(gap, str):
                skipped.append(DimensionCoverage(
                    name=gap,
                    display_name=gap,
                    status="unknown",
                ))

        # Build next suggestions and gut feelings
        suggestions: list[str] = data.get("next_review_suggestions", [])
        gut_feelings: list[str] = data.get("gut_feelings", [])

        meta = MetaReview(
            covered_dimensions=covered,
            skipped_dimensions=skipped,
            unintentional_gaps=[g for g in data.get("unintentional_gaps", []) if isinstance(g, str)],
            next_review_suggestions=suggestions,
            gut_feelings=gut_feelings,
            raw_response=text,
        )
        if is_template_echo(meta):
            logger.warning(
                "Meta-review returned the prompt template verbatim (placeholders only) "
                "- treating it as unparsed so the repair attempt runs"
            )
            return None
        # An all-empty object is the other silent no-op: the model rambles in its
        # thinking block, extract_json finds "{}" (or a bare object with no keys),
        # and the parser used to return a "successful" review that covered
        # nothing.  Found in quant 2026-10-24 with the reasoning text stored as
        # raw_response.  Treat it as unparsed so the repair retry runs; if the
        # retry is also empty, the caller's diagnostic fallback records
        # META_REVIEW_ERROR instead of a clean-looking blank.
        if not (
            meta.covered_dimensions
            or meta.skipped_dimensions
            or meta.unintentional_gaps
            or meta.next_review_suggestions
            or meta.gut_feelings
        ):
            logger.warning(
                "Meta-review parsed to an all-empty object - treating it as "
                "unparsed so the repair attempt runs (raw preview: %r)",
                text[:200],
            )
            return None
        return meta

    # ─── Blind-Spot Signal Detection (Layer 2: intra-session) ───────────────────

    def _detect_signals_intra_session(self, session: DiscussionSession) -> list[BlindSpotSignal]:
        """Detect blind-spot signals within a single session.

        Checks for patterns that indicate uncovered dimensions:
        - Multiple unknown-status dimensions (unintentional gaps)
        - Homogeneous opinions (no dissent → possible groupthink)
        - Synthesis contradicting a specific role's rejection
        """
        signals: list[BlindSpotSignal] = []
        mr = session.meta_review
        if mr is None:
            return signals

        # Signal: multiple unknown-status dimensions
        unknown_dims = [d for d in mr.skipped_dimensions if d.status == "unknown"]
        if len(unknown_dims) >= 2:
            dim_names = ", ".join(d.display_name or d.name for d in unknown_dims[:5])
            signals.append(BlindSpotSignal(
                signal_type="recurrence",
                description=f"Multiple dimensions may be unintentionally omitted: {dim_names}",
                severity="high",
                related_dimension=unknown_dims[0].name,
            ))

        # Signal: homogeneous opinions (no dissent)
        if session.rounds:
            last_round = session.rounds[-1]
            has_dissent = False
            for member in session.members:
                response = last_round.responses.get(member.id, "").lower()
                if any(w in response for w in ["disagree", "reject", "flawed", "concern", "risk", "oppose"]):
                    has_dissent = True
                    break
            if not has_dissent and len(session.members) >= 3:
                signals.append(BlindSpotSignal(
                    signal_type="homogeneity",
                    description="No dissent detected — all experts agreed, which may indicate perspective monoculture",
                    severity="medium",
                ))

        # Signal: synthesis contradicts a specific role's rejection.
        # 2026-09-09 precision fix: this fired whenever the synthesis contained
        # ANY recommendation word — but TheOpponent's job is to oppose and the
        # synthesizer's job is to make a call, so the pair matched in nearly
        # every session (12+ cross-project occurrences) and became noise no
        # one acted on.
        # 2026-11-04 precision fix #2: the remaining keyword scan still fired on
        # "I do not accept the framing" and "Blocking on one point only", which
        # are partial/conditional positions, not rejections.  Classify the
        # stance line instead of scanning the whole response for substrings.
        if session.synthesis and session.rounds:
            last_round = session.rounds[-1]
            synthesis_lower = session.synthesis.lower()
            dissent_acknowledged = any(
                w in synthesis_lower
                for w in (
                    "opposition", "opponent", "objection", "dissent",
                    "rejected by", "pushback", "异议", "反对意见", "驳回",
                    "反对",
                )
            )
            for member in session.members:
                response = last_round.responses.get(member.id, "")
                if not response or classify_verdict(response) != "reject":
                    continue
                if member.role.value.lower() in synthesis_lower or dissent_acknowledged:
                    continue  # dissent is addressed in the synthesis — not a blind spot
                if any(w in synthesis_lower for w in ["recommend", "proceed", "approve", "adopt"]):
                    signals.append(BlindSpotSignal(
                        signal_type="contradiction",
                        description=f"Synthesis recommends proceeding despite {member.role.value}'s rejection",
                        severity="medium",
                    ))
                    break  # One signal is enough

        # Signal: execution gap — discussion focused on strategy/design but
        # nobody asked about execution reliability (who ensures it actually runs).
        # Only triggers for topics that explicitly mention scheduled/automated
        # recurring tasks — NOT for one-off operations like "run the migration".
        if session.synthesis and session.rounds:
            topic_lower = session.topic.lower()
            # Narrow keywords: only topics about recurring/scheduled automation
            execution_keywords = [
                "cron", "scheduled task", "scheduled job", "recurring task",
                "automated pipeline", "automation chain", "定时任务", "计划任务",
            ]
            topic_mentions_execution = any(kw in topic_lower for kw in execution_keywords)

            # Check if any role raised execution reliability concerns
            execution_concern_keywords = [
                "idempoten", "missed run", "silent fail", "silent cascade",
                "who ensures", "who monitors", "failure detection",
                "execution reliability", "replay", "补跑", "漏跑", "幂等",
            ]
            execution_concern_raised = False
            for round_data in session.rounds:
                for member_id, response in round_data.responses.items():
                    if response:
                        response_lower = response.lower()
                        if any(kw in response_lower for kw in execution_concern_keywords):
                            execution_concern_raised = True
                            break
                if execution_concern_raised:
                    break

            # Also check if execution_reliability dimension was covered in meta-review
            execution_dim_covered = any(
                d.name == "execution_reliability" and d.status == "covered"
                for d in mr.covered_dimensions
            )

            if topic_mentions_execution and not execution_concern_raised and not execution_dim_covered:
                signals.append(BlindSpotSignal(
                    signal_type="execution_gap",
                    description="Topic involves scheduled/recurring automation but no role raised execution reliability concerns (idempotency, replayability, failure detection)",
                    severity="high",
                    related_dimension="execution_reliability",
                ))

        # Signal: premature completion — synthesis declares something "done" or
        # "resolved" but no role proposed a ground-truth gate or independent verification.
        # Detects AI completion heuristic: the system accepted "done" without
        # asking "how do we KNOW it's done?"
        if session.synthesis and session.rounds:
            completion_keywords = [
                "resolved", "done", "complete", "finished", "已解决", "已完成",
            ]
            verification_keywords = [
                "ground truth", "independent verif", "checksum", "hash",
                "assert", "gate", "canary", "smoke test", "验证", "校验",
                "how do we know", "how to verify", "completion criteria",
            ]
            synthesis_lower = session.synthesis.lower()
            synthesis_claims_done = any(kw in synthesis_lower for kw in completion_keywords)

            # Check if any role proposed independent verification
            verification_proposed = False
            for round_data in session.rounds:
                for member_id, response in round_data.responses.items():
                    if response:
                        response_lower = response.lower()
                        if any(kw in response_lower for kw in verification_keywords):
                            verification_proposed = True
                            break
                if verification_proposed:
                    break

            # Also check if ai_completion_honesty dimension was covered
            completion_dim_covered = any(
                d.name == "ai_completion_honesty" and d.status == "covered"
                for d in mr.covered_dimensions
            )

            if synthesis_claims_done and not verification_proposed and not completion_dim_covered:
                signals.append(BlindSpotSignal(
                    signal_type="premature_completion",
                    description="Synthesis declares completion but no role proposed independent ground-truth verification — AI may be prematurely declaring 'done'",
                    severity="high",
                    related_dimension="ai_completion_honesty",
                ))

        # Signal: unvalidated verification — a proposed verification method
        # (checksum, test, gate) was mentioned but nobody asked whether the
        # method itself is feasible in the target environment.
        if session.synthesis and session.rounds:
            # Collect all proposed verification methods from all rounds
            proposed_methods: list[str] = []
            method_keywords = {
                "checksum": "checksum",
                "hash": "hash",
                "sha": "SHA hash",
                "md5": "MD5 hash",
                "signature": "signature verification",
                "assert": "assertion",
                "gate": "gate check",
                "canary": "canary check",
                "smoke test": "smoke test",
                "校验和": "checksum",
                "哈希": "hash",
            }
            for round_data in session.rounds:
                for member_id, response in round_data.responses.items():
                    if response:
                        response_lower = response.lower()
                        for kw, label in method_keywords.items():
                            if kw in response_lower and label not in proposed_methods:
                                proposed_methods.append(label)

            # Check if anyone questioned feasibility of those methods
            feasibility_keywords = [
                "feasib", "can this actually", "is this possible", "non-determin",
                "timestamp", "time stamp", "环境", "target environment",
                "actually run", "actually work", "verified itself",
                "验证可行性", "是否可行",
            ]
            feasibility_questioned = False
            for round_data in session.rounds:
                for member_id, response in round_data.responses.items():
                    if response:
                        response_lower = response.lower()
                        if any(kw in response_lower for kw in feasibility_keywords):
                            feasibility_questioned = True
                            break
                if feasibility_questioned:
                    break

            # Also check if verification_feasibility dimension was covered
            verif_dim_covered = any(
                d.name == "verification_feasibility" and d.status == "covered"
                for d in mr.covered_dimensions
            )

            if proposed_methods and not feasibility_questioned and not verif_dim_covered:
                methods_str = ", ".join(proposed_methods[:5])
                signals.append(BlindSpotSignal(
                    signal_type="unvalidated_verification",
                    description=f"Verification methods proposed ({methods_str}) but nobody questioned whether they are feasible in the target environment — e.g., build tools may inject timestamps breaking checksums",
                    severity="medium",
                    related_dimension="verification_feasibility",
                ))

        return signals

    async def discuss(
        self,
        session: DiscussionSession,
        rounds: int = 3,
        on_progress: Any | None = None,
    ) -> DiscussionSession:
        """Run a full discussion and return the completed session.

        Args:
            session: The discussion session to run.
            rounds: Number of discussion rounds.
            on_progress: Optional callback ``(phase, detail)`` for progress
                reporting.  When provided, the engine emits events at each
                round start, per-member call, synthesis, and completion —
                allowing the CLI to show a live spinner without bypassing
                this public method.
        """
        def _report(phase: str, detail: str) -> None:
            if on_progress:
                on_progress(phase, detail)

        # Architectural wall-clock bound for the whole discussion.  When set,
        # the engine stops cleanly on expiry (marking the session partial) so
        # callers never have to rely on an external kill to bound a review.
        deadline = (
            time.monotonic() + self.discussion_timeout
            if self.discussion_timeout
            else None
        )

        _report("start", f"Starting {rounds} rounds with {len(session.members)} members")
        for i in range(1, rounds + 1):
            if deadline is not None and time.monotonic() >= deadline:
                reason = (
                    f"Discussion budget exhausted after {i - 1}/{rounds} rounds "
                    f"({self.discussion_timeout}s) — remaining rounds skipped"
                )
                session.completion = "partial"
                session.partial_reasons.append(reason)
                logger.warning(reason)
                _report("round_skipped", f"Round {i} skipped: budget exhausted")
                break
            _report("round_start", f"Round {i}/{rounds}")
            for member in session.members:
                _report("member_call", f"{member.role.value} responding...")
            try:
                round_data = await self._round(session, i)
            except RuntimeError as exc:
                # All members failed this round — the discussion aborted without
                # a usable result.  Mark the session so the caller's reference
                # reflects the failure, then propagate (existing behavior).
                session.completion = "failed"
                session.partial_reasons.append(str(exc))
                raise
            session.rounds.append(round_data)
            if round_data.was_partial:
                if session.completion == "complete":
                    session.completion = "partial"
                for member_id, err in round_data.errors.items():
                    role = next(
                        (m.role.value for m in session.members if m.id == member_id),
                        member_id,
                    )
                    session.partial_reasons.append(f"Round {i}: {role} failed — {err}")
            _report("round_complete", f"Round {i} done")

        _report("synthesizing", "Synthesizing final recommendation...")
        session.synthesis = await self._synthesize(session)

        # Meta-review self-check (Layer 1): evaluate coverage completeness
        if self._meta_review_enabled and session.synthesis:
            _report("meta_review", "Running meta-review self-check...")
            session.meta_review = await self._meta_review(session)
            # Layer 2: intra-session blind-spot signal detection
            if session.meta_review is not None:
                signals = self._detect_signals_intra_session(session)
                session.meta_review.blind_spot_signals = signals
            _report("meta_review_done", "Meta-review complete")

        _report("done", "Complete")

        # L1: Auto-record experiences for each member's last round response.
        # This is the foundation of the L2/L3 growth loop, so a recording
        # failure must never be silent — but it also must not masquerade as a
        # discussion failure.  Mark the session partial with the exact reason
        # (persisted + shown + logged) and keep the completed discussion.
        if self.memory is not None and session.rounds:
            try:
                self._record_experiences(session)
            except Exception as exc:  # noqa: BLE001 — surface loudly, don't swallow
                reason = f"L1 experience recording failed: {exc}"
                logger.warning("Session %s: %s", session.id, reason)
                if session.completion == "complete":
                    session.completion = "partial"
                session.partial_reasons.append(reason)

        # Truncation honesty, aggregated: each truncated response marks its own text,
        # but a discussion that spent its whole output budget on every member and
        # every summary is a degraded discussion, and the synthesis otherwise
        # presents it as complete (2026-10-02: 7/7 members and 7/7 summaries hit the
        # ceiling on one upstream, and nothing at the session level said so).
        if self._truncations:
            ceilings = ", ".join(str(c) for c in sorted({t["max_tokens"] for t in self._truncations}))
            reason = (
                f"{len(self._truncations)} model response(s) hit the output ceiling "
                f"(max_tokens={ceilings}) — text was cut mid-sentence; raise "
                f"output_max_tokens or shorten the inputs"
            )
            logger.warning("Session %s: %s", session.id, reason)
            if session.completion == "complete":
                session.completion = "partial"
            session.partial_reasons.append(reason)

        return session

    def _record_experiences(self, session: DiscussionSession) -> None:
        """Record each member's final-round response as an experience (L1).

        Only records successful (non-error) responses.  Experiences are
        stored in the cross-project growth database so L2/L3 can
        aggregate across all projects.
        """
        if not session.rounds:
            return

        last_round = session.rounds[-1]
        category = categorize_topic(session.topic)
        memory_topic = experience_topic(session.topic)
        recorded = 0

        for member in session.members:
            response = last_round.responses.get(member.id, "")
            if not response or not response.strip():
                continue
            if member.id in last_round.errors:
                continue

            position, reasoning = derive_experience_text(response)
            if not position:
                continue

            experience = Experience(
                role=member.role,
                topic=memory_topic,
                topic_category=category,
                position=position,
                reasoning_summary=reasoning,
                session_id=session.id,
            )
            # Tag with the session's actual store project (falls back to
            # env/CWD detection only when the caller gave no identity).
            self.memory.record(experience, project_name=self.project_name)
            recorded += 1

        if recorded < len(session.members):
            logger.info(
                "Recorded %d/%d experiences for session %s (others had errors)",
                recorded, len(session.members), session.id,
            )

    async def _async_evolve_role(
        self,
        role: AgentRole,
        memory: "RoleMemory",
        min_calibrations: int = 5,
    ) -> "EvolutionReport | None":
        """Async wrapper for EvolutionEngine.evolve_role (for CLI use)."""
        from forge_council.evolution import EvolutionEngine

        # Use OPUS for evolution analysis (strongest reasoning)
        opus_model = resolve_model_id(SYNTHESIZER_TIER, self.model_overrides)
        engine = EvolutionEngine(client=self.client, model=opus_model)
        return await engine.evolve_role(role, memory, self, min_calibrations)

    async def _async_consolidate_role(self, role: AgentRole, perspective: str,
                                      limit: int = 2000) -> str:
        """Async wrapper for EvolutionEngine.consolidate_perspective."""
        from forge_council.evolution import EvolutionEngine

        opus_model = resolve_model_id(SYNTHESIZER_TIER, self.model_overrides)
        engine = EvolutionEngine(client=self.client, model=opus_model)
        return await engine.consolidate_perspective(role, perspective, limit=limit)

    async def _async_consolidate_prompt(self, role: AgentRole, prompt: str,
                                        limit: int = 3000) -> str:
        """Async wrapper for EvolutionEngine.consolidate_prompt."""
        from forge_council.evolution import EvolutionEngine

        opus_model = resolve_model_id(SYNTHESIZER_TIER, self.model_overrides)
        engine = EvolutionEngine(client=self.client, model=opus_model)
        return await engine.consolidate_prompt(role, prompt, limit=limit)

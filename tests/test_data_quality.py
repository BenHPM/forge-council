"""Tests for L1 text quality detection and legacy repair (data_quality.py)."""

from __future__ import annotations

from forge_council.data_quality import (
    derive_experience_text,
    derive_legacy_experience_text,
    looks_like_planning,
)


class TestLooksLikePlanning:
    def test_detects_common_preambles(self) -> None:
        assert looks_like_planning("The user wants my refined perspective as X.")
        assert looks_like_planning("Let me draft tightly.")
        assert looks_like_planning("We need answer JSON only.")
        assert looks_like_planning("  I need to cover five items.")

    def test_real_answer_is_not_planning(self) -> None:
        assert not looks_like_planning("**Verdict:** split it.")
        assert not looks_like_planning("## Position")
        assert not looks_like_planning("结论：有条件通过")


class TestDeriveExperienceText:
    def test_skips_planning_and_fences(self) -> None:
        response = (
            "Let me draft tightly.\n"
            "```markdown\n"
            "## Verdict\n"
            "Split the file at its seams.\n"
            "[FORGE_COUNCIL: response truncated — output budget exhausted mid-sentence]"
        )
        position, reasoning = derive_experience_text(response)
        assert position == "Split the file at its seams."
        assert reasoning == position

    def test_blank(self) -> None:
        assert derive_experience_text("  \n\n") == ("", "")


class TestDeriveLegacyExperienceText:
    def test_finds_answer_start_after_thinking_block(self) -> None:
        response = (
            "Let me produce a decision-first response within ~700 words.\n"
            "Key stance: approve with conditions. P0: item 4.\n"
            "I should give concrete design:\n"
            "- Item 2 minimal: move data.\n"
            "Word budget: 700. Let me write.\n"
            "\n"
            "## Position\n"
            "Approve with conditions — items 4 and 5 are release gates.\n"
            "Conditions: no auto-commit, and a match= sweep.\n"
        )
        position, reasoning = derive_legacy_experience_text(response)
        assert position == "Approve with conditions — items 4 and 5 are release gates."
        assert reasoning.startswith("Conditions:")

    def test_chinese_marker(self) -> None:
        response = (
            "The user wants a review.\n"
            "Let me think.\n"
            "结论：有条件通过\n"
            "理由：证据充分。\n"
        )
        position, _ = derive_legacy_experience_text(response)
        assert position == "结论：有条件通过"

    def test_no_marker_is_unrepairable(self) -> None:
        """Without a judgement marker, thinking and answer are indistinguishable."""
        response = "The user wants a review.\nLet me think.\nA plain substantive sentence."
        assert derive_legacy_experience_text(response) == ("", "")

    def test_template_following_a_label_is_skipped(self) -> None:
        """A planning outline can sketch "## Position" followed by a template."""
        response = (
            "Let me plan.\n"
            "## Position\n"
            "[Reject / Accept with gaps — one sentence]\n"
            "Now the real answer.\n"
            "## Position\n"
            "Approve with conditions — the skeleton is right-sized.\n"
        )
        position, _ = derive_legacy_experience_text(response)
        assert position == "Approve with conditions — the skeleton is right-sized."


class TestRepairBareLabel:
    def test_promotes_first_sentence_from_reasoning(self) -> None:
        from forge_council.data_quality import repair_bare_label_experience

        assert repair_bare_label_experience(
            "## Position", "Approve with conditions. Second sentence."
        ) == ("Approve with conditions.", "Second sentence.")

    def test_chinese_sentence(self) -> None:
        from forge_council.data_quality import repair_bare_label_experience

        position, _ = repair_bare_label_experience(
            "## Position", "有条件通过。理由是证据充分。"
        )
        assert position == "有条件通过。"

    def test_substantive_position_is_left_alone(self) -> None:
        from forge_council.data_quality import repair_bare_label_experience

        assert repair_bare_label_experience(
            "Approve with conditions.", "Reasoning"
        ) is None

    def test_no_reasoning_is_not_repairable(self) -> None:
        from forge_council.data_quality import repair_bare_label_experience

        assert repair_bare_label_experience("## Position", "") is None

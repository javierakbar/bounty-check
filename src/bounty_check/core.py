"""Core logic for bounty-check.

A bug bounty hunter loses more time to bad programs than to hard bugs:
submission fees, payout methods they cannot use, rewards too small to be
worth it, and findings that turn out to be known issues. This module
encodes those checks as a small, transparent scoring function so a hunter
can vet a list of programs in seconds and see *why* each one passed or
was skipped.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

#: Payout methods many hunters cannot practically receive. Configurable
#: per run; PayPal is the default because account creation and withdrawal
#: are restricted in a number of countries.
DEFAULT_BLOCKED_PAYOUTS = ("paypal",)

#: Default minimum reward (USD) for a program to be worth auditing.
DEFAULT_MIN_REWARD = 20.0


@dataclass
class Program:
    """One bug bounty program, as described by the hunter.

    Only ``name`` is required; every other field defaults to "unknown",
    which the evaluator treats as a warning rather than a pass. Unknown
    is not the same as fine.
    """

    name: str
    platform: str = ""
    url: str = ""
    #: Submission fee in USD. ``None`` means unknown.
    fee: float | None = None
    #: Whether identity verification is required. ``None`` = unknown.
    kyc: bool | None = None
    #: How rewards are paid, e.g. "usdc", "eth", "paypal", "bank".
    payout_method: str = ""
    reward_min: float | None = None
    reward_max: float | None = None
    scope: str = ""
    known_issues_url: str = ""
    #: Set once a human has actually read the known-issues list.
    known_issues_checked: bool = False
    #: Evidence the program really pays: payout history, resolved count.
    payout_evidence: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Program":
        """Build a Program from a plain dict, ignoring unknown keys."""
        if not isinstance(data, dict):
            raise ValueError(f"program entry must be an object, got {type(data).__name__}")
        name = data.get("name")
        if not name or not isinstance(name, str):
            raise ValueError("every program needs a non-empty 'name'")
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        kwargs = {k: v for k, v in data.items() if k in known and k != "name"}
        return cls(name=name, **kwargs)


@dataclass
class Verdict:
    """The result of evaluating one program."""

    program: Program
    score: int  # 0-100
    eligible: bool
    reasons: list[str] = field(default_factory=list)   # why it was skipped
    warnings: list[str] = field(default_factory=list)  # verify before auditing
    positives: list[str] = field(default_factory=list) # what looks good

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.program.name,
            "platform": self.program.platform,
            "url": self.program.url,
            "score": self.score,
            "eligible": self.eligible,
            "reasons": self.reasons,
            "warnings": self.warnings,
            "positives": self.positives,
        }


def evaluate(
    program: Program,
    *,
    min_reward: float = DEFAULT_MIN_REWARD,
    blocked_payouts: Iterable[str] = DEFAULT_BLOCKED_PAYOUTS,
    allow_kyc: bool = True,
) -> Verdict:
    """Score one program. Hard failures make it ineligible outright.

    Hard failures: a submission fee above zero, a blocked payout method,
    a maximum reward below ``min_reward``, or KYC when ``allow_kyc`` is
    false. Everything unknown becomes a warning and costs points, so a
    program you have not researched cannot outscore one you have.
    """
    score = 100
    reasons: list[str] = []
    warnings: list[str] = []
    positives: list[str] = []
    blocked = {p.strip().lower() for p in blocked_payouts if p.strip()}

    # --- submission fee -------------------------------------------------
    if program.fee is None:
        score -= 15
        warnings.append("submission fee unknown - verify it is free before auditing")
    elif program.fee > 0:
        reasons.append(f"submission fee ${program.fee:g} (must be free)")
    else:
        positives.append("free to submit")

    # --- payout method --------------------------------------------------
    payout = program.payout_method.strip().lower()
    if not payout:
        score -= 15
        warnings.append("payout method unknown - verify how rewards are paid")
    elif payout in blocked:
        reasons.append(f"payout via {program.payout_method} is blocked")
    else:
        positives.append(f"payout via {program.payout_method}")

    # --- reward size ----------------------------------------------------
    if program.reward_max is None:
        score -= 10
        warnings.append("reward range unknown")
    elif program.reward_max < min_reward:
        reasons.append(
            f"max reward ${program.reward_max:g} is below the ${min_reward:g} floor"
        )
    else:
        positives.append(f"max reward ${program.reward_max:g}")
        if program.reward_min is not None and program.reward_min >= min_reward:
            positives.append(f"even the lowest tier pays ${program.reward_min:g}")

    # --- KYC ------------------------------------------------------------
    if program.kyc is None:
        score -= 5
        warnings.append("KYC requirement unknown")
    elif program.kyc and not allow_kyc:
        reasons.append("KYC required but not allowed by your filters")
    elif program.kyc:
        warnings.append("KYC required - you will need to verify identity")
    else:
        positives.append("no KYC")

    # --- known issues ---------------------------------------------------
    if not program.known_issues_checked:
        score -= 20
        warnings.append(
            "known issues not checked - your finding may already be listed"
            + (f" ({program.known_issues_url})" if program.known_issues_url else "")
        )
    else:
        positives.append("known issues checked")

    # --- evidence the program actually pays -----------------------------
    if program.payout_evidence:
        positives.append(f"payout evidence: {program.payout_evidence}")
    else:
        score -= 10
        warnings.append("no evidence the program actually pays out")

    # --- scope ----------------------------------------------------------
    if not program.scope:
        score -= 5
        warnings.append("scope not recorded - check what is in scope")

    eligible = not reasons
    if not eligible:
        score = min(score, 20)
    return Verdict(
        program=program,
        score=max(0, min(100, score)),
        eligible=eligible,
        reasons=reasons,
        warnings=warnings,
        positives=positives,
    )


def load_programs(path: str | Path) -> list[Program]:
    """Load programs from a JSON file.

    The file may be a list of program objects, or an object with a
    ``"programs"`` list. Raises ``ValueError`` with a readable message
    on malformed input.
    """
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON ({exc})") from exc
    if isinstance(data, dict):
        data = data.get("programs")
    if not isinstance(data, list):
        raise ValueError(
            f"{path}: expected a JSON list of programs, "
            'or an object with a "programs" list'
        )
    programs: list[Program] = []
    for i, entry in enumerate(data):
        try:
            programs.append(Program.from_dict(entry))
        except ValueError as exc:
            raise ValueError(f"{path}: entry {i}: {exc}") from exc
    return programs

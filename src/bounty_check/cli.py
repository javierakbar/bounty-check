"""Command-line interface for bounty-check."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .core import DEFAULT_MIN_REWARD, Program, Verdict, evaluate, load_programs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bounty-check",
        description=(
            "Vet bug bounty programs before you audit them. Checks the "
            "submission fee, payout method, reward floor, KYC, and "
            "whether anyone has read the known-issues list, then scores "
            "each program and explains every skip."
        ),
        epilog=(
            "Examples:\n"
            "  bounty-check programs.json\n"
            "  bounty-check programs.json --min-reward 50 --json\n"
            "  bounty-check --name 'Acme Protocol' --fee 0 --payout usdc "
            "--reward-max 10000\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="JSON file with a list of programs (see examples/programs.json)",
    )
    parser.add_argument(
        "--min-reward",
        type=float,
        default=DEFAULT_MIN_REWARD,
        metavar="USD",
        help=f"skip programs whose max reward is below this (default: {DEFAULT_MIN_REWARD:g})",
    )
    parser.add_argument(
        "--block-payout",
        action="append",
        default=None,
        metavar="METHOD",
        help="payout method to skip; repeatable (default: paypal). "
        "Pass --block-payout '' to block nothing.",
    )
    parser.add_argument(
        "--no-kyc",
        action="store_true",
        help="skip programs that require identity verification",
    )
    parser.add_argument(
        "--eligible-only",
        action="store_true",
        help="only show programs that pass every hard filter",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print machine-readable JSON instead of a table",
    )
    parser.add_argument(
        "--version", action="version", version=f"bounty-check {__version__}"
    )

    single = parser.add_argument_group(
        "single program (instead of a file)",
        "Describe one program directly on the command line.",
    )
    single.add_argument("--name", help="program name")
    single.add_argument("--platform", default="", help="platform, e.g. Remedy, Immunefi, self-hosted")
    single.add_argument("--url", default="", help="program page URL")
    single.add_argument("--fee", type=float, default=None, help="submission fee in USD (0 = free)")
    single.add_argument("--kyc-required", action=argparse.BooleanOptionalAction,
                        default=None, dest="kyc",
                        help="whether KYC is required (--kyc-required / --no-kyc-required)")
    single.add_argument("--payout", default="", help="payout method, e.g. usdc, eth, paypal")
    single.add_argument("--reward-min", type=float, default=None, help="lowest reward tier in USD")
    single.add_argument("--reward-max", type=float, default=None, help="highest reward tier in USD")
    single.add_argument("--scope", default="", help="short scope description")
    single.add_argument("--known-issues-url", default="", help="link to the known-issues list")
    single.add_argument("--known-issues-checked", action="store_true",
                        help="you have actually read the known-issues list")
    single.add_argument("--payout-evidence", default="",
                        help="evidence the program pays, e.g. '12 resolved, $4k paid'")
    return parser


def _program_from_args(args: argparse.Namespace) -> Program:
    return Program(
        name=args.name,
        platform=args.platform,
        url=args.url,
        fee=args.fee,
        kyc=args.kyc,
        payout_method=args.payout,
        reward_min=args.reward_min,
        reward_max=args.reward_max,
        scope=args.scope,
        known_issues_url=args.known_issues_url,
        known_issues_checked=args.known_issues_checked,
        payout_evidence=args.payout_evidence,
    )


def render_table(verdicts: list[Verdict]) -> str:
    """Render verdicts as a compact, readable table plus explanations."""
    if not verdicts:
        return "No programs to show."
    name_w = max(len(v.program.name) for v in verdicts)
    lines = [f"{'PROGRAM':<{name_w}}  SCORE  STATUS"]
    lines.append(f"{'-' * name_w}  -----  ------")
    for v in verdicts:
        status = "OK" if v.eligible else "SKIP"
        lines.append(f"{v.program.name:<{name_w}}  {v.score:>5}  {status}")
    for v in verdicts:
        notes = (
            [f"skip: {r}" for r in v.reasons]
            + [f"warn: {w}" for w in v.warnings]
            + [f"good: {p}" for p in v.positives]
        )
        if notes:
            lines.append("")
            lines.append(v.program.name)
            lines.extend(f"  {n}" for n in notes)
    ok = sum(1 for v in verdicts if v.eligible)
    lines.append("")
    lines.append(f"{ok}/{len(verdicts)} programs pass every hard filter.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.file and args.name:
        parser.error("give either a file or --name, not both")
    if not args.file and not args.name:
        parser.error("give a programs JSON file, or describe one program with --name")

    try:
        programs = load_programs(args.file) if args.file else [_program_from_args(args)]
    except (OSError, ValueError) as exc:
        print(f"bounty-check: {exc}", file=sys.stderr)
        return 2

    blocked = args.block_payout if args.block_payout is not None else ["paypal"]
    verdicts = [
        evaluate(
            p,
            min_reward=args.min_reward,
            blocked_payouts=blocked,
            allow_kyc=not args.no_kyc,
        )
        for p in programs
    ]
    verdicts.sort(key=lambda v: v.score, reverse=True)
    if args.eligible_only:
        verdicts = [v for v in verdicts if v.eligible]

    if args.json:
        print(json.dumps([v.to_dict() for v in verdicts], indent=2))
    else:
        print(render_table(verdicts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# bounty-check

Vet bug bounty programs **before** you spend days auditing them.

Hunters lose more time to bad programs than to hard bugs: a submission fee
you only discover at the upload screen, a payout method you cannot actually
receive, rewards too small to be worth it, a finding that turns out to be a
listed known issue, or a program that has never paid anyone. `bounty-check`
turns those traps into a checklist you can run in seconds.

You describe the programs you are considering in a small JSON file, and the
tool scores each one, flags hard skips, and explains every decision:

```text
$ bounty-check examples/programs.json
PROGRAM                     SCORE  STATUS
--------------------------  -----  ------
Acme Protocol (example)       100  OK
FeeGate Finance (example)      20  SKIP
PayPalOnly DAO (example)       20  SKIP
TinyRewards (example)          20  SKIP
Mystery Protocol (example)     20  OK

FeeGate Finance (example)
  skip: submission fee $15 (must be free)
  warn: KYC required - you will need to verify identity
  warn: known issues not checked - your finding may already be listed
  ...
2/5 programs pass every hard filter.
```

## What it checks

| Check | Rule |
| --- | --- |
| Submission fee | Must be **$0**. Any fee, deposit, or paid verification is a hard skip. |
| Payout method | Methods you cannot receive are hard skips. PayPal is blocked by default (account creation and withdrawal are restricted in many countries); configure with `--block-payout`. |
| Reward floor | Programs whose maximum reward is below the floor (default **$20**) are skipped. Small is fine; pointless is not. |
| KYC | Flagged, not fatal by default. Use `--no-kyc` to skip KYC programs entirely. |
| Known issues | If nobody has read the known-issues list, that is a loud warning and costs 20 points. Checking it first is the cheapest duplicate-avoidance there is. |
| Payout evidence | Programs with no evidence of ever paying anyone lose points. A promised tier is not proof of payment. |
| Unknowns | Unknown fee/payout/reward/scope all warn and cost points. A program you have not researched can never outscore one you have. |

Every verdict comes with reasons, warnings, and positives, so the score is
never a black box.

## Install

Requires Python 3.10+. No dependencies — standard library only.

```bash
git clone https://github.com/javierakbar/bounty-check.git
cd bounty-check
pip install .
```

Or run it without installing:

```bash
PYTHONPATH=src python -m bounty_check examples/programs.json
```

## Usage

Describe programs in JSON (see [`examples/programs.json`](examples/programs.json);
the example data is fictional):

```json
{
  "programs": [
    {
      "name": "Acme Protocol",
      "platform": "self-hosted",
      "url": "https://example.com/security",
      "fee": 0,
      "kyc": false,
      "payout_method": "usdc",
      "reward_min": 100,
      "reward_max": 10000,
      "scope": "core contracts in contracts/",
      "known_issues_url": "https://example.com/security/known-issues",
      "known_issues_checked": true,
      "payout_evidence": "12 reports resolved, $4,200 paid"
    }
  ]
}
```

All fields except `name` are optional; missing fields are treated as
"unknown" and scored accordingly. Verify each field on the program's
official page — aggregator listings are often wrong about fees and KYC.

```bash
bounty-check programs.json                      # table with explanations
bounty-check programs.json --json               # machine-readable output
bounty-check programs.json --eligible-only      # only programs that pass
bounty-check programs.json --min-reward 100     # raise the reward floor
bounty-check programs.json --no-kyc             # skip KYC programs
bounty-check programs.json --block-payout bank  # block another payout method
```

Or vet a single program without a file:

```bash
bounty-check --name "Acme Protocol" --fee 0 --payout usdc \
  --reward-max 10000 --no-kyc-required --known-issues-checked \
  --scope "core contracts" --payout-evidence "12 resolved"
```

Run `bounty-check --help` for the full reference.

## Use as a library

```python
from bounty_check import Program, evaluate

verdict = evaluate(Program(name="Acme", fee=0, payout_method="usdc",
                           reward_max=10000, known_issues_checked=True))
print(verdict.score, verdict.eligible, verdict.warnings)
```

## Development

```bash
python -m unittest discover -s tests -v
```

## Contributing

Issues and pull requests are welcome. Good first contributions: new checks
(e.g. scope freshness, duplicate-report policy, response-time history),
output formats, and translations of the explanations. Please add a test for
any behaviour change and keep the tool dependency-free.

## License

MIT — see [LICENSE](LICENSE).

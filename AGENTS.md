# verifiable-claim-seed — AGENTS.md

Machine-checkable claim contract + zero-dependency gate + real samples.
核心命题：可复现≠可验证 — repro+frozen prove internal consistency; external correctness is carried by the anchor.

**Agent instructions live in `CLAUDE.md` (content fully compatible; this file is the cross-tool entry).**

Cold-start order:
1. Read `ai-catalog.json` (machine-readable manifest) → `CLAUDE.md` → `llms.txt`
2. Run `python3 verifiable_claim_seed/verify_claim.py self-test` and confirm it is green before touching anything.

`AGENTS.md` and `CLAUDE.md` are in sync by design; edit rules in `CLAUDE.md` only.

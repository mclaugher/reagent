# reagent

A single-user, buy-side real estate agent for acquiring a **primary residence** in **State College, PA** (Centre County). It does the work a buyer's agent does — property research, comparative market analysis, offer drafting, negotiation advice, and contract-to-close deadline tracking — through the owner-occupant lens, not an investor's.

The twist: **reagent has no LLM loop of its own and needs no Anthropic API key.** Claude Code is the agent runtime. You run it on your Claude Max subscription.

## How it works

reagent ships as two things:

- a **`reagent` CLI** (Python/[click](https://click.palletsprojects.com/)) — each subcommand performs one capability (pull ATTOM data, run a CMA, save an offer, track deadlines) and prints a single JSON object, and
- a **Claude Code skill** (`.claude/skills/reagent/SKILL.md`) — the buy-side workflow: the six phases, the intake-interview flow, the offer format, and the State College / owner-occupant stance.

Claude Code supplies the reasoning loop; reagent supplies the domain tools and persistence (SQLite). You work with it in a Claude Code session — paste a listing URL or address and it takes over. `docs/adr/0001-claude-code-as-runtime.md` records *why* it's a skill + CLI rather than MCP or a standalone API agent.

## Requirements

- **Python ≥ 3.11** and [uv](https://docs.astral.sh/uv/)
- **Claude Code** with a Claude Max subscription (this is the agent runtime — there is no Anthropic API key)
- An **[ATTOM](https://api.developer.attomdata.com/) API key** — the only external property-data source
- *(optional)* Gmail SMTP app password, for the deadline-alert email digest

## Setup

```bash
uv pip install -e .       # editable install (this repo's venv uses uv, not pip)
cp .env.example .env      # then fill in ATTOM_API_KEY + Gmail SMTP creds
```

`.env` holds `ATTOM_API_KEY`, `SMTP_USER`, `SMTP_APP_PASSWORD`, `ALERT_EMAIL`, and `DEADLINE_ALERT_DAYS` — **no Anthropic key or model setting**; Claude Code owns the model. The SQLite database (`reagent.db`), your `offers/`, and your `reports/` stay local and out of git.

## Usage

The normal way to use reagent is to **open Claude Code in this repo and talk to it.** Paste an address and the skill drives the workflow:

```
> 123 Main St, State College, PA 16801 — what do you think?
```

It runs the research, offers to run the CMA, gives a verdict against the comps, and — when you're ready to bid — interviews you and writes the offer.

### CLI reference

Each subcommand prints one JSON object. The skill normally calls these for you, but they're runnable by hand (`reagent ...`, or `.venv/bin/reagent ...` if it's not on `PATH`):

| Need | Command |
| --- | --- |
| Pull property data (ATTOM, cached) | `reagent research-property "<address>" [--force-refresh]` |
| Comparable market analysis | `reagent run-cma "<address>" [--radius-miles 0.5] [--months-back 6]` |
| Save the offer document | `reagent save-offer --address "<address>" --price <int>` (offer Markdown piped via **stdin**) |
| Record a contract deadline | `reagent save-deadline --address "<address>" --type <type> --due-date YYYY-MM-DD [--notes "..."]` |
| List deadlines (JSON) | `reagent list-deadlines [--address "<address>"] [--days-ahead <n>]` |
| Mark a deadline done | `reagent complete-deadline <id>` |
| Open deadlines (human-readable) | `reagent deadlines [--upcoming] [--plain]` |

`run-cma` depends on `research-property` having run first — it reads the subject's lat/lon from the cache. A JSON result containing an `"error"` key means the call failed.

## The six-phase workflow

The skill works these in order and proactively offers the next ("research done — want the CMA?"):

1. **Search & Filter** — find listings matching your criteria.
2. **Property Research** — beds/baths/sqft, year built, assessed/AVM value, taxes, sales history.
3. **CMA** — comparable sales → fair-value estimate (median $/sqft × subject sqft), with a verdict on whether the price is fair, high, or low.
4. **Offer Sheet** — a structured intake interview (price, earnest money, contingencies, closing date, concessions), then a full offer document modeled on the PAR ASR (PA standard Agreement of Sale).
5. **Negotiation** — analyze counteroffers and draft counter-counter language.
6. **Contract-to-Close** — record each deadline (inspection, financing, appraisal, closing) and track what's coming up.

## Deadline alerting

Two independent, LLM-free surfaces both read the upcoming-deadlines query:

- **Daily cron** — `scripts/deadline_email.py` emails a digest via Gmail SMTP (see the script header for the crontab line). Runs whether or not Claude Code is open.
- **SessionStart hook** — `.claude/settings.json` runs `reagent deadlines --upcoming --plain` at the start of every session in the repo and surfaces anything due (silent when nothing is).

## Project layout

```
reagent/
  cli.py                  # click group — the JSON-emitting tool layer
  config.py               # .env-backed config (no Anthropic key)
  tools/attom.py          # raw ATTOM httpx client
  tools/property_research.py  # flattens ATTOM JSON → flat dict, caches to SQLite
  tools/cma.py            # comps + fair-value estimate
  output/render.py        # offer file naming (offers/<slug>-<date>.md + .html)
  db/schema.py, db/models.py  # DDL + all SQL; single SQLite file
scripts/deadline_email.py # headless daily digest cron
.claude/skills/reagent/SKILL.md  # the buy-side workflow (the agent's "system prompt")
docs/adr/0001-claude-code-as-runtime.md  # why skill + CLI, not MCP
CONTEXT.md                # domain glossary + scope source-of-truth
CLAUDE.md                 # architecture guide for Claude Code
```

## Scope

Single Buyer, owner-occupant, State College / Centre County, primary residence. Multi-tenancy, investor analysis (cap rate / NOI), and direct MLS access are out of scope. See `CONTEXT.md` for the full domain glossary and `CLAUDE.md` for the architecture in depth.

There is no test suite and no configured linter.

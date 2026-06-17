# Domain Glossary

## Buyer
The single human user of the system. Not a product persona — the developer/owner using the agent toolset for their own real estate acquisition. There is one Buyer; multi-tenancy is out of scope.

## Buy-Side Agent (the AI system)
Claude Code orchestrating the reagent skill and CLI to perform the work a traditional buyer's agent does: property research, comparative market analysis, offer sheet generation, and negotiation consulting. Acts on behalf of the Buyer. Claude Code supplies the reasoning loop; reagent supplies the domain tools (CLI) and the workflow (skill).

## Market
State College, PA (Centre County). Served by Bright MLS. College town market with Penn State University dynamics — rental demand, student housing, faculty/staff buyers, and proximity-to-campus pricing gradients all factor in.

## Purchase Intent
Primary residence. The Buyer is acquiring a home to live in, not to rent or flip. Offer sheets, CMA analysis, and negotiation consulting all use the owner-occupant lens: comparable sales, days-on-market, and seller motivation — not cap rate or NOI.

## Data Sources
Property data enters the system via two paths: (1) the Buyer pastes a listing URL or address as the trigger, and (2) the agent pulls structured data via the ATTOM API (tax records, sales history, ownership, flood zone). Active ATTOM API key is in place. The Buyer acts as the human scout; the agent acts as the analyst. Direct MLS access is out of scope — no broker sponsorship required.

## Tech Stack
Python. Primary language for the CLI, integrations, and persistence. No LLM calls in reagent's own code and no agent framework — **Claude Code is the agent runtime**, driving the tools on the Buyer's Claude Max subscription (no Anthropic API key required). reagent ships as two artifacts: a `reagent` CLI that exposes each capability as a JSON-emitting subcommand, and a Claude Code skill that holds the workflow guidance (formerly the system prompt). Model selection is Claude Code's concern, not a reagent config value.

## Contract-to-Close Alerting
Daily cron job checks SQLite for upcoming contingency deadlines and sends an email digest when anything is due within a configurable window (default: 7 days). Email sent via Gmail SMTP using Python's smtplib and a Google app password. A Claude Code SessionStart hook runs `reagent deadlines` and surfaces upcoming deadlines at the start of every session in the repo — a belt-and-suspenders fallback independent of whether the cron actually fired. Standalone `reagent deadlines` command for on-demand checking.

## Offer Document Output
Markdown file saved to disk (`offers/<address>-<date>.md`) and printed to terminal. HTML version generated from the markdown (same base filename, `.html` extension) for browser viewing. Markdown is the source of truth; HTML is derived. PDF is out of scope — convert on demand externally if ever needed.

## Persistence
SQLite. Single local `.db` file. Stores: property records (ATTOM data cached to avoid re-pulling), CMA results, offer drafts, and contract deadline tracking. Persistence is required for contract-to-close phase, which tracks deadlines across days and weeks.

## Interaction Model
Claude Code is the primary interface — the Buyer works with the Buy-Side Agent in a Claude Code session. reagent provides domain tools (the `reagent` CLI, each capability a JSON-emitting subcommand) and workflow guidance (a single Claude Code skill, formerly the system prompt). The tool/persistence layer stays frontend-agnostic, so the reasoning loop — today Claude Code — could be swapped without touching the tools.

Session maps to a property — the skill pulls context from SQLite when a known address is mentioned. Phase transitions are hybrid: agent-driven and proactive ("research done — want me to run the CMA?"), not command-per-phase invocations.

## Agent Scope (the six phases)
1. **Search & Filter** — find listings matching Buyer's criteria via MLS/listing data
2. **Property Research** — tax records, flood zone, school district, price history, days-on-market
3. **CMA** — comparable sales analysis to estimate fair value and flag over/underpricing
4. **Offer Sheet** — an interview-driven flow: the agent conducts a structured intake interview (asking the Buyer about price, contingencies, closing timeline, earnest money, concessions), then generates an offer document modeled on the PAR ASR (PA standard form). The agent plays the role of a buyer's agent interviewing their client, not a static form-fill from CMA output alone.
5. **Negotiation Consulting** — advise on counter-offer strategy and draft counter language
6. **Contract-to-Close Coordination** — track contingency deadlines (inspection period, financing commitment, appraisal), coordinate vendors, alert on upcoming dates

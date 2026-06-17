import json
import sys

import click
from rich.console import Console
from rich.table import Table

from reagent.config import DEADLINE_ALERT_DAYS
from reagent.db.schema import init_db
from reagent.db.models import (
    get_all_deadlines,
    get_upcoming_deadlines,
    save_deadline as _save_deadline,
    complete_deadline as _complete_deadline,
    save_offer as _save_offer_record,
)
from reagent.tools.property_research import research_property as _research
from reagent.tools.cma import run_cma as _cma
from reagent.output.render import save_offer_docs

console = Console()


def _emit(result) -> None:
    """Print a tool result as one JSON object on stdout; exit non-zero if it carries an error."""
    click.echo(json.dumps(result, default=str))
    if isinstance(result, dict) and "error" in result:
        raise SystemExit(1)


def _run(fn) -> None:
    """Run a tool callable, emit its result as JSON, and turn any exception into a JSON error."""
    try:
        result = fn()
    except Exception as e:  # surface failures to the agent as JSON rather than a traceback
        _emit({"error": str(e)})
    else:
        _emit(result)


@click.group()
def cli() -> None:
    """Buy-side real estate agent for State College, PA — CLI tools driven by Claude Code."""
    init_db()


@cli.command("research-property")
@click.argument("address")
@click.option("--force-refresh", is_flag=True, help="Bypass cache and re-fetch from ATTOM")
def research_property_cmd(address: str, force_refresh: bool) -> None:
    """Pull ATTOM property data for ADDRESS (cached in SQLite); emit JSON."""
    _run(lambda: _research(address=address, force_refresh=force_refresh))


@cli.command("run-cma")
@click.argument("address")
@click.option("--radius-miles", type=float, default=0.5, show_default=True)
@click.option("--months-back", type=int, default=6, show_default=True)
def run_cma_cmd(address: str, radius_miles: float, months_back: int) -> None:
    """Run a comparable market analysis for ADDRESS; emit JSON. Needs research-property first."""
    _run(lambda: _cma(address=address, radius_miles=radius_miles, months_back=months_back))


@cli.command("save-offer")
@click.option("--address", required=True)
@click.option("--price", "offer_price", type=int, required=True, help="Offer price in dollars")
def save_offer_cmd(address: str, offer_price: int) -> None:
    """Save an offer doc: reads the offer Markdown from stdin, writes .md + .html, records it; emit JSON."""

    def _do() -> dict:
        markdown_content = sys.stdin.read()
        if not markdown_content.strip():
            return {"error": "No Markdown on stdin — pipe the offer document into this command."}
        md_path, html_path = save_offer_docs(address, markdown_content)
        _save_offer_record(address, offer_price, str(md_path), str(html_path))
        return {"status": "saved", "markdown_path": str(md_path), "html_path": str(html_path)}

    _run(_do)


@cli.command("save-deadline")
@click.option("--address", required=True)
@click.option("--type", "deadline_type", required=True, help="e.g. inspection, financing_commitment, appraisal, closing")
@click.option("--due-date", required=True, help="YYYY-MM-DD")
@click.option("--notes", default="")
def save_deadline_cmd(address: str, deadline_type: str, due_date: str, notes: str) -> None:
    """Record a contract contingency deadline; emit JSON."""
    _run(lambda: {
        "status": "saved",
        "deadline_id": _save_deadline(address=address, deadline_type=deadline_type, due_date=due_date, notes=notes),
    })


@cli.command("list-deadlines")
@click.option("--address", default=None, help="Filter to a property address")
@click.option("--days-ahead", type=int, default=None, help="Only deadlines within this many days")
def list_deadlines_cmd(address: str | None, days_ahead: int | None) -> None:
    """List open contract deadlines; emit JSON."""

    def _do() -> dict:
        if days_ahead is not None:
            return {"deadlines": get_upcoming_deadlines(days_ahead=days_ahead)}
        return {"deadlines": get_all_deadlines(address=address)}

    _run(_do)


@cli.command("complete-deadline")
@click.argument("deadline_id", type=int)
def complete_deadline_cmd(deadline_id: int) -> None:
    """Mark a deadline complete by ID; emit JSON."""

    def _do() -> dict:
        _complete_deadline(deadline_id)
        return {"status": "completed", "deadline_id": deadline_id}

    _run(_do)


@cli.command("deadlines")
@click.option("--upcoming", is_flag=True, help=f"Only deadlines due within {DEADLINE_ALERT_DAYS} days")
@click.option("--plain", is_flag=True, help="Plain text for hooks/pipes; prints nothing when empty")
def deadlines_cmd(upcoming: bool, plain: bool) -> None:
    """Human-readable summary of open contract deadlines (also used by the SessionStart hook)."""
    rows = get_upcoming_deadlines(days_ahead=DEADLINE_ALERT_DAYS) if upcoming else get_all_deadlines()

    if plain:
        if not rows:
            return
        label = f"next {DEADLINE_ALERT_DAYS} days" if upcoming else "all open"
        click.echo(f"Upcoming reagent contract deadlines ({label}):")
        for d in rows:
            note = f" — {d['notes']}" if d.get("notes") else ""
            click.echo(f"  {d['due_date']}  {d['deadline_type']}  {d['property_address']}{note}")
        return

    if not rows:
        console.print("[green]No open deadlines.[/green]")
        return
    title = f"Deadlines due within {DEADLINE_ALERT_DAYS} days" if upcoming else "Open Contract Deadlines"
    table = Table(title=title, show_header=True, header_style="bold")
    table.add_column("ID", style="dim")
    table.add_column("Property", style="cyan")
    table.add_column("Type")
    table.add_column("Due Date", style="bold")
    table.add_column("Notes")
    for d in rows:
        table.add_row(str(d["id"]), d["property_address"], d["deadline_type"], d["due_date"], d.get("notes") or "")
    console.print(table)


if __name__ == "__main__":
    cli()

# Migration plan: ATTOM API → Centre County public records

**Status:** Proposed (not started)
**Scope:** Replace the ATTOM API as reagent's property-data source with Centre County
public records (assessor + PA recorder of deeds) plus a free geocoder, **without**
changing the CLI surface, the skill, the DB schema, or the offer/deadline flows.

## Why

ATTOM is a paid, single-vendor dependency. reagent only ever needs State College / Centre
County (PA) data, and ATTOM is itself an *aggregator* of the county records we can read
directly. Reading the source records is free, legal to run headless, and — critically —
preserves the disclosed-sale distinction the CMA depends on.

A Zillow scraper was considered and rejected: it violates Zillow's ToS, fights active
anti-bot defenses (an unwinnable maintenance battle for a single-user tool), and exposes no
deed `salecode`, so it cannot reproduce the `SALE PRICE (FULL)` comp filter in `cma.py`.
County records are the *same* underlying source ATTOM resells, so the comp logic survives the
swap intact.

## The contract we must preserve

The entire downstream system — CLI, skill, DB, CMA — depends on **one flat `data` dict**
produced by `research_property()`. ATTOM appears in only three files. If the migration keeps
the `data` dict shape and the comp-record shape stable, nothing else has to change.

### `data` dict produced by `research_property()` (must keep these keys)

| Key | Today's ATTOM source | Centre County replacement |
|---|---|---|
| `attom_id` | `/property/expandedprofile` identifier | **Rename/repurpose** → `parcel_id` (county PIN); keep `attom_id` as alias = "" during transition |
| `address` | `address.oneLine` | Assessor parcel address (normalized) |
| `county` | `area.countrySecSubd` | Constant `"Centre"` (scope is Centre County) |
| **`lat` / `lon`** | `location.latitude/longitude` | **Geocoder** (Census Geocoder primary, Nominatim fallback) — *CMA hard-errors without these* |
| `property_type` / `property_subtype` | `summary.propClass/propSubType` | Assessor land-use / property class code |
| `beds` / `baths` / `sqft` | `building.rooms` / `building.size` | Assessor residential detail |
| `year_built` | `summary.yearBuilt` | Assessor residential detail |
| `lot_size_acres` | `lot.lotSize1` | Assessor parcel record |
| `assessed_value` | `assessment.assessed.assdTtlValue` | Assessor assessment roll |
| `market_value` | `assessment.market.mktTtlValue` | Assessor assessment roll |
| `tax_amount` | `assessment.tax.taxAmt` | Assessor / tax roll |
| `avm_value` / `avm_low` / `avm_high` | `/attomavm/detail` | **No direct equivalent.** Set to `0` and have the CMA carry the estimate (see Risks). Do *not* substitute a Zestimate. |
| `sales_history` | `/saleshistory/detail` | Recorder of deeds, by parcel |

### Comp record shape consumed by `_parse_comps` / `run_cma` (must keep these keys)

`address`, `sale_price`, `sale_date`, `beds`, `sqft`, `price_per_sqft`, plus a way to keep
only **disclosed, full arms-length sales** (today: `salecode` starts with `SALE PRICE (FULL)`).
The county replacement must expose deed transfer type / consideration so partial-interest and
non-arms-length transfers can be excluded the same way.

## Affected files

- `reagent/tools/attom.py` → replaced by a new `reagent/tools/centre_county.py` (raw client)
  and `reagent/tools/geocode.py` (lat/lon).
- `reagent/tools/property_research.py` → swap imports + rewrite the flattening from ATTOM's
  nested JSON to the county record shape. **Keep the defensive `_d` / `isinstance` style.**
- `reagent/tools/cma.py` → rewrite `_parse_comps` for the county deed payload; the
  `_filter_similar` / `_drop_outliers` / valuation math stay as-is (they operate on the
  normalized comp dict, not on ATTOM).
- `reagent/config.py` → drop `ATTOM_API_KEY`; add any county-portal base URLs / geocoder
  settings. Update `.env.example`.
- `CLAUDE.md` → update the "capability modules" section (the ATTOM-specific bullets).
- `docs/adr/` → add a short ADR recording the source switch and why not Zillow.

**Unchanged:** `cli.py`, the skill, `db/` (schema + models), `output/render.py`, the deadline
cron and SessionStart hook. None of them reference ATTOM.

## Data sources to validate (spike before committing)

These need a hands-on spike to confirm availability, fields, rate limits, and stability:

1. **Centre County assessor / property portal** — parcel detail: beds/baths/sqft, year built,
   lot size, land-use class, assessed & market value, tax. Confirm whether there's a queryable
   endpoint (ArcGIS/REST GIS layer is common for PA counties) vs. HTML that needs parsing.
2. **PA recorder of deeds (Centre County)** — recorded sales by parcel and by area/date, with
   transfer type and stated consideration (for the arms-length filter + `sales_history`).
3. **Geocoder** — US Census Geocoder (`geocoding.geo.census.gov`, free, no key) as primary;
   Nominatim (OSM) as fallback. Both are fine for headless use within Centre County volume.
4. **Comp search by geography** — confirm we can pull *recent sales within a radius/area*, not
   just a single parcel. If the county GIS exposes a spatial query (point + buffer), that maps
   directly onto today's `get_comps(lat, lon, radius_miles, ...)`. If not, the radius filter
   moves client-side after pulling a ZIP/municipality slice.

## Phased steps

1. **Spike (read-only, no code merged).** Hit each source by hand for 2–3 known State College
   addresses. Capture sample payloads to `docs/samples/`. Confirm every `data`-dict key and the
   comp fields can be filled, and decide GIS-query vs. HTML-parse per source. **Gate:** if comps
   with disclosed consideration aren't reachable, stop and re-scope — that's the whole CMA.
2. **Geocode module.** `reagent/tools/geocode.py`: `geocode(address) -> (lat, lon)`, Census
   primary + Nominatim fallback, defensive parsing. This is independent and low-risk; land it
   first.
3. **County client.** `reagent/tools/centre_county.py`: thin `httpx` functions mirroring the
   ATTOM surface — `lookup_parcel(address)`, `get_sales_history(parcel_id)`,
   `get_comps(lat, lon, radius_miles, months_back)`. Raw I/O only; no flattening here (mirror the
   `attom.py` separation).
4. **Rewire `property_research.py`.** Swap imports, map county fields → `data` dict, set
   `avm_*` to `0`, `county="Centre"`. Keep the `_d`/`isinstance` guarding. Cache unchanged
   (`save_property` already takes `(address, id, data)`).
5. **Rewire `cma.py` `_parse_comps`.** Map county deed records → the comp dict; re-implement the
   disclosed-sale filter against the county's transfer-type/consideration fields. Leave
   `_filter_similar`, `_drop_outliers`, and `run_cma`'s math untouched.
6. **Config + docs.** Remove `ATTOM_API_KEY` from `config.py` / `.env.example`; add county +
   geocoder settings. Update `CLAUDE.md` capability bullets. Add the ADR.
7. **Manual acceptance.** For the same spike addresses, run `reagent research-property` then
   `reagent run-cma` and compare estimated values against the ATTOM baseline captured in step 1.
   Sanity-check that comp counts and $/sqft are in a believable range. (No test suite exists;
   acceptance is manual per the repo conventions.)

## Risks & mitigations

- **No county AVM.** ATTOM's `avm_*` fields lose their source. The CMA already computes its own
  estimate from comps and only *reads* `avm_*` opportunistically, so set them to `0`; the
  Buyer-facing value comes from the comp math. Flag in the skill/offer that there's no
  third-party AVM cross-check anymore. **Do not** backfill with a scraped Zestimate.
- **Comp geography.** If the county GIS lacks a point-radius query, pull a municipality/ZIP slice
  and apply the radius client-side from the subject's lat/lon. Slightly more data, same result.
- **HTML fragility.** Any source that's HTML-only (no GIS/REST) is a scraping surface and a
  maintenance liability. Prefer the county's ArcGIS REST layers where they exist; isolate any
  HTML parsing in one function with a captured-sample regression fixture.
- **Disclosed-sale filter parity.** The single most important behavior to preserve. Verify the
  county exposes transfer type / consideration *before* trusting comps; if a sale's
  arms-length-ness is unknowable, exclude it (match today's conservative default).
- **Address normalization.** ATTOM did fuzzy address matching; county portals are often
  parcel/PIN-keyed and picky. May need a small address-normalization step before lookup.
- **Rate limits / politeness.** Add timeouts, a user-agent, and modest backoff; cache aggressively
  (the `properties` table already caches by address).

## Out of scope

CLI commands, skill workflow, DB schema, offer rendering, deadline alerting. Multi-county support
(reagent is Centre County by design — see `CONTEXT.md`).

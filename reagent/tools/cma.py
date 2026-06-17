import statistics

from reagent.tools.attom import get_comps
from reagent.db.models import get_property, save_cma


def _parse_comps(sales_list: list, subject_address: str) -> list:
    """Pull usable comps (disclosed sale price + size) out of the ATTOM sale/snapshot payload."""
    comps = []
    for s in sales_list:
        if not isinstance(s, dict):
            continue
        sale = s.get("sale", {})
        building = s.get("building", {})
        addr = s.get("address", {})
        amount = sale.get("amount", {}) if isinstance(sale, dict) else {}
        price = amount.get("saleamt", 0) if isinstance(amount, dict) else 0
        salecode = str(amount.get("salecode", "")) if isinstance(amount, dict) else ""
        sqft = building.get("size", {}).get("universalsize", 0) if isinstance(building, dict) else 0
        beds = building.get("rooms", {}).get("beds", 0) if isinstance(building, dict) else 0
        sale_date = sale.get("salesearchdate", "") if isinstance(sale, dict) else ""
        comp_address = addr.get("oneLine", "Unknown") if isinstance(addr, dict) else "Unknown"

        if not price or not sqft or comp_address == subject_address:
            continue
        # /sale/snapshot emits a saleamt for EVERY recorded deed, including non-disclosed
        # transfers where that figure is an estimate (often the AVM to the dollar), not a
        # real price. Only "SALE PRICE (FULL)" rows are disclosed, full arms-length sales;
        # admitting the rest silently injects AVM estimates into the comp set. (Partial-
        # interest transfers — "SALE PRICE (PARTIAL)" — are excluded too: they understate $/sf.)
        if not salecode.startswith("SALE PRICE (FULL)"):
            continue

        comps.append({
            "address": comp_address,
            "sale_price": price,
            "sale_date": sale_date,
            "beds": beds,
            "sqft": sqft,
            "price_per_sqft": round(price / sqft, 2),
        })
    return comps


def _filter_similar(comps: list, subject_beds: int, subject_sqft: float) -> list:
    """Keep comps close to the subject in size (and roughly in beds); fall back to all if too few qualify."""
    if not subject_sqft:
        return comps
    similar = [
        c for c in comps
        if 0.6 * subject_sqft <= c["sqft"] <= 1.4 * subject_sqft
        and (not subject_beds or abs(c["beds"] - subject_beds) <= 2)
    ]
    return similar if len(similar) >= 4 else comps


def _drop_outliers(comps: list) -> list:
    """Tukey IQR fence on price-per-sqft to remove non-comparable sales; only when enough points exist."""
    if len(comps) < 4:
        return comps
    ppsf = sorted(c["price_per_sqft"] for c in comps)
    q1, _, q3 = statistics.quantiles(ppsf, n=4)
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    kept = [c for c in comps if low <= c["price_per_sqft"] <= high]
    return kept if len(kept) >= 4 else comps


def run_cma(address: str, radius_miles: float = 0.5, months_back: int = 6) -> dict:
    cached_prop = get_property(address)
    if not cached_prop:
        return {"error": f"Property not yet researched. Run research_property first for: {address}"}

    prop_data = cached_prop["data"]
    lat = prop_data.get("lat", 0)
    lon = prop_data.get("lon", 0)
    subject_sqft = prop_data.get("sqft", 0) or 0
    subject_beds = prop_data.get("beds", 0) or 0

    if not lat or not lon:
        return {"error": "Property has no lat/lon coordinates — cannot pull comps"}

    try:
        raw = get_comps(lat, lon, radius_miles=radius_miles, months_back=months_back)
    except Exception as e:
        return {"error": f"ATTOM comps request failed: {e}"}

    all_comps = _parse_comps(raw.get("property", []), address)
    if not all_comps:
        return {
            "address": address,
            "comps": [],
            "note": f"No disclosed arms-length sales (with usable price/size) within {radius_miles} mi over the last {months_back} months. Try a wider --radius-miles or larger --months-back.",
        }

    similar = _filter_similar(all_comps, subject_beds, subject_sqft)
    used = _drop_outliers(similar)
    used.sort(key=lambda c: c["sale_date"], reverse=True)

    prices = [c["sale_price"] for c in used]
    ppsf = [c["price_per_sqft"] for c in used]
    median_ppsf = round(statistics.median(ppsf), 2)
    median_price = int(statistics.median(prices))

    if subject_sqft and median_ppsf:
        estimated_value = int(median_ppsf * subject_sqft)
        basis = "median $/sqft × subject sqft"
    else:
        estimated_value = median_price
        basis = "median comp sale price"

    report = {
        "address": address,
        "subject_sqft": subject_sqft,
        "subject_beds": subject_beds,
        "radius_miles": radius_miles,
        "months_back": months_back,
        "comps_in_radius": raw.get("status", {}).get("total", len(all_comps)),
        "comps_with_data": len(all_comps),
        "comps_used": len(used),
        "estimated_value": estimated_value,
        "valuation_basis": basis,
        "median_price_per_sqft": median_ppsf,
        "mean_price_per_sqft": round(statistics.mean(ppsf), 2),
        "median_comp_price": median_price,
        "mean_comp_price": int(statistics.mean(prices)),
        "comps": used[:12],
    }

    save_cma(address, report)
    return report

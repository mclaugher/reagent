from reagent.tools.attom import lookup_property, get_sales_history, get_avm
from reagent.db.models import save_property, get_property


def _d(obj: dict, key: str) -> dict:
    """Safely fetch a nested dict — ATTOM occasionally returns non-dict or missing branches."""
    v = obj.get(key, {}) if isinstance(obj, dict) else {}
    return v if isinstance(v, dict) else {}


def research_property(address: str, force_refresh: bool = False) -> dict:
    if not force_refresh:
        cached = get_property(address)
        if cached:
            return {"source": "cache", "address": address, "data": cached["data"], "fetched_at": cached["fetched_at"]}

    raw = lookup_property(address)

    prop_list = raw.get("property", [])
    if not prop_list:
        return {"error": f"No property found for address: {address}"}

    prop = prop_list[0]
    identifier = _d(prop, "identifier")
    attom_id = str(identifier.get("attomId", ""))

    addr = _d(prop, "address")
    location = _d(prop, "location")
    area = _d(prop, "area")
    lot = _d(prop, "lot")
    building = _d(prop, "building")
    rooms = _d(building, "rooms")
    size = _d(building, "size")
    summary = _d(prop, "summary")
    assessment = _d(prop, "assessment")
    assessed = _d(assessment, "assessed")
    market = _d(assessment, "market")
    tax = _d(assessment, "tax")

    avm_amount = {}
    if attom_id:
        try:
            avm_list = get_avm(attom_id).get("property", [])
            if avm_list:
                avm_amount = _d(avm_list[0], "avm").get("amount", {}) or {}
        except Exception:
            pass

    sales_data = []
    if attom_id:
        try:
            sh_list = get_sales_history(attom_id).get("property", [])
            if sh_list:
                sh = sh_list[0].get("salehistory", [])
                sales_data = sh if isinstance(sh, list) else []
        except Exception:
            pass

    data = {
        "attom_id": attom_id,
        "address": addr.get("oneLine", address),
        "county": area.get("countrySecSubd", ""),
        "lat": location.get("latitude", 0),
        "lon": location.get("longitude", 0),
        "property_type": summary.get("propClass", ""),
        "property_subtype": summary.get("propSubType", ""),
        "beds": rooms.get("beds", 0),
        "baths": rooms.get("bathsTotal", 0),
        "sqft": size.get("universalSize", 0),
        "year_built": summary.get("yearBuilt", 0),
        "lot_size_acres": lot.get("lotSize1", 0),
        "assessed_value": assessed.get("assdTtlValue", 0),
        "market_value": market.get("mktTtlValue", 0),
        "tax_amount": tax.get("taxAmt", 0),
        "avm_value": avm_amount.get("value", 0),
        "avm_low": avm_amount.get("low", 0),
        "avm_high": avm_amount.get("high", 0),
        "sales_history": sales_data,
    }

    save_property(address, attom_id, data)
    return {"source": "attom", "address": address, "data": data}

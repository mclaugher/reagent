import httpx
from reagent.config import ATTOM_API_KEY

BASE_URL = "https://api.gateway.attomdata.com/propertyapi/v1.0.0"
HEADERS = {"apikey": ATTOM_API_KEY, "Accept": "application/json"}


def _get(path: str, params: dict) -> dict:
    url = f"{BASE_URL}{path}"
    resp = httpx.get(url, headers=HEADERS, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def lookup_property(address: str, zipcode: str = "") -> dict:
    # ATTOM expects the street line and the city/state/zip as separate params.
    street, _, rest = address.partition(",")
    params = {"address1": street.strip()}
    if rest.strip():
        params["address2"] = rest.strip()
    if zipcode:
        params["zip"] = zipcode
    return _get("/property/expandedprofile", params)


def get_sales_history(attom_id: str) -> dict:
    return _get("/saleshistory/detail", {"attomid": attom_id})


def get_comps(latitude: float, longitude: float, radius_miles: float = 0.5, months_back: int = 6, pagesize: int = 50) -> dict:
    from datetime import date, timedelta
    start = (date.today() - timedelta(days=months_back * 30)).strftime("%Y-%m-%d")
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "radius": radius_miles,
        "startsalesearchdate": start,
        "pagesize": pagesize,
    }
    return _get("/sale/snapshot", params)


def get_avm(attom_id: str) -> dict:
    return _get("/attomavm/detail", {"attomid": attom_id})

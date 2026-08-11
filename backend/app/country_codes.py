"""Country name → ISO-3 mapping and badge colours for live standings."""

from __future__ import annotations

# Hex colours without leading '#' — shared with static tennis_data snapshot.
COUNTRY_COLOURS: dict[str, str] = {
    "ITA": "009246",
    "GER": "FFCE00",
    "ESP": "AA151B",
    "CAN": "FF0000",
    "AUS": "00843D",
    "USA": "3C3B6E",
    "SRB": "C6363C",
    "RUS": "0039A6",
    "CZE": "11457E",
    "KAZ": "00AFCA",
    "NOR": "BA0C2F",
    "FRA": "0055A4",
    "GBR": "012169",
    "BLR": "4AA657",
    "POL": "DC143C",
    "UKR": "FFD700",
    "JPN": "BC002D",
    "SUI": "FF0000",
    "PHI": "0038A8",
    "NED": "FF6600",
    "ARG": "74ACDF",
    "CRO": "FF0000",
    "GRE": "0D5EAF",
    "DEN": "C8102E",
    "CHN": "DE2910",
    "BEL": "FDDA24",
    "BUL": "00966E",
    "CHI": "0039A6",
    "COL": "FCD116",
    "FIN": "002F6C",
    "HUN": "436F4D",
    "IND": "FF9933",
    "MEX": "006847",
    "POR": "006600",
    "ROU": "002B7F",
    "SVK": "0B4EA2",
    "SWE": "006AA7",
    "TPE": "FE0000",
    "TUR": "E30A17",
    "UZB": "0099B5",
    "WLD": "666666",
}

# Full country names (and common aliases) as returned by api-tennis.com → ISO-3.
COUNTRY_NAME_TO_ISO3: dict[str, str] = {
    "argentina": "ARG",
    "australia": "AUS",
    "austria": "AUT",
    "belarus": "BLR",
    "belgium": "BEL",
    "brazil": "BRA",
    "bulgaria": "BUL",
    "canada": "CAN",
    "chile": "CHI",
    "china": "CHN",
    "chinese taipei": "TPE",
    "colombia": "COL",
    "croatia": "CRO",
    "czech republic": "CZE",
    "czechia": "CZE",
    "denmark": "DEN",
    "finland": "FIN",
    "france": "FRA",
    "germany": "GER",
    "great britain": "GBR",
    "greece": "GRE",
    "hungary": "HUN",
    "india": "IND",
    "italy": "ITA",
    "japan": "JPN",
    "kazakhstan": "KAZ",
    "mexico": "MEX",
    "netherlands": "NED",
    "norway": "NOR",
    "philippines": "PHI",
    "poland": "POL",
    "portugal": "POR",
    "romania": "ROU",
    "russia": "RUS",
    "serbia": "SRB",
    "slovakia": "SVK",
    "spain": "ESP",
    "sweden": "SWE",
    "switzerland": "SUI",
    "taiwan": "TPE",
    "turkey": "TUR",
    "ukraine": "UKR",
    "united kingdom": "GBR",
    "united states": "USA",
    "united states of america": "USA",
    "usa": "USA",
    "uzbekistan": "UZB",
    "world": "WLD",
}


def to_iso3(country: str | None) -> str | None:
    if country is None:
        return None
    raw = country.strip()
    if not raw:
        return None
    upper = raw.upper()
    if len(upper) == 3 and upper.isalpha():
        return upper
    return COUNTRY_NAME_TO_ISO3.get(raw.lower())


def country_colour(iso3: str | None) -> str | None:
    if not iso3:
        return None
    return COUNTRY_COLOURS.get(iso3.upper())

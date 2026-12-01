"""
Generate /purchaseticket aliases for Star Wars Galaxies travel.

Output format (one alias per line):
    <planet_code>_<port_code>2<planet_code>_<port_code> /purchaseticket <src_planet> <src_point> <dst_planet> <dst_point> single

Planet code  = first + last letter of the Lua planet variable name.
Port code    = first 3 letters of the travel point's identifying word (see Abbreviation rules).

Examples:
    de_agr2de_min /purchaseticket dantooine Dantooine_Agro_Outpost dantooine Dantooine_Mining_Outpost single
    ca_cor2no_kaa /purchaseticket corellia Coronet_Starport naboo Kaadara_Starport single
    te_eis2ca_cor /purchaseticket tatooine Mos_Eisley_Starport corellia Coronet_Starport single

Planet codes
------------
    corellia->ca   dantooine->de  dathomir->dr   endor->er
    lok->lk        naboo->no      rori->ri        talus->ts
    tatooine->te   yavin4->y4     taanab->tb      kashyyyk->kk
    nalhutta->na   hoth->hh       mustafar->mr    dagobah->dh
    moncal->ml     kuat->kt       ordmantell->ol  bespin->bn
    coruscant->ct  mandalore->me

Data sources
------------
planet_manager.lua
    Authoritative list of travel point names, read from each planet's
    planetTravelPoints array only. All other arrays are ignored.
    A point is a valid DEPARTURE if interplanetaryTravelAllowed == 1.
    A point is a valid ARRIVAL   if interplanetaryTravelAllowed == 1
                                    AND incomingTravelAllowed == 1.

planets.csv
    Planet x planet cost matrix. Cost == 0 means the route is disabled
    and no alias is generated for it. The cost value itself is not
    written to the output -- every alias ends with the literal word
    "single". Non-zero values on the same-planet diagonal mean
    intra-planet shuttle routes are valid between that planet's points.

cities.txt  (optional)
    One player city per line:  <planet> <City Name>
    Player city aliases are written at the bottom of the output file
    and chain previously defined starport aliases rather than issuing
    raw /purchaseticket commands:
        no_lak2no_kaa /purchaseticket naboo Lake_Retreat_Village naboo Kaadara_Starport single
        no_kaa2no_lak /purchaseticket naboo Kaadara_Starport naboo Lake_Retreat_Village single
        no_lak2ca_cor /no_lak2no_kaa ; /no_kaa2ca_cor

Abbreviation rules
------------------
1. Strip the planet's own name from the front of the travel point name.
       "Dantooine Agro Outpost"  ->  "Agro Outpost"
       "Coronet Starport"        ->  "Coronet Starport"  (no planet prefix to strip)
2. If two or more points on the same planet share the same leading word
   after step 1, that word isn't distinctive -- drop it and use the
   next word instead. Repeat until the collision is resolved.
       "Mos Eisley" / "Mos Espa" / "Mos Entha"  ->  "Eisley" / "Espa" / "Entha"
3. Take the first 3 letters of the surviving word, lowercased.
       "Eisley" -> eis   "Kaadara" -> kaa   "Coronet" -> cor
   With the planet code prefix, all port codes are globally unique and
   no special handling is needed for common words like "Imperial".

Core cities
-----------
Certain planets have a designated hub starport used when routing
player city connections. Planets not listed fall back to their first
interplanetary point in Lua file order.

    corellia  ->  Coronet Starport
    naboo     ->  Kaadara Starport   (Theed is never used as a waypoint)
    tatooine  ->  Mos Eisley Starport
"""

import csv
import re
import sys
from pathlib import Path
from collections import defaultdict

# ---------------------------------------------------------------------------
# File paths -- all relative to the directory the script is run from
# ---------------------------------------------------------------------------
LUA_FILE    = "planet_manager.lua"
CSV_FILE    = "travel.csv"
CITIES_FILE = "cities.txt"        # optional
OUTPUT_FILE = "aliases.txt"

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
include_shuttleport = False

# ---------------------------------------------------------------------------
# Core (hub) starport per planet used when chaining player-city routes.
# Theed is deliberately excluded: Naboo routes use Kaadara instead.
# Planets not listed here fall back to their first interplanetary point.
# ---------------------------------------------------------------------------
CORE_STARPORTS = {
    "corellia": "Coronet Starport",
    "naboo":    "Kaadara Starport",    # Theed avoided -- never used as waypoint
    "tatooine": "Mos Eisley Starport",
}

# Planets whose display name is multi-word, needed for prefix-stripping.
PLANET_DISPLAY_WORDS = {
    "yavin4":    ["yavin", "iv"],
    "moncal":    ["mon", "calamari"],
    "ordmantell": ["ord", "mantell"],
    "nalhutta":  ["nal", "hutta"],
}


# ===========================================================================
# Lua parsing
# ===========================================================================

def extract_balanced_block(text, open_brace_idx):
    depth = 0
    for i in range(open_brace_idx, len(text)):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[open_brace_idx:i + 1]
    raise ValueError(f"Unbalanced braces starting at index {open_brace_idx}")


def parse_planet_travel_points(lua_path):
    """
    Return { planet_name: [ {name, interplanetary, incoming}, ... ] }
    Only planetTravelPoints arrays are read.
    """
    text = Path(lua_path).read_text()
    planets = {}

    for match in re.finditer(r'(?m)^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\{', text):
        planet_name = match.group(1)
        planet_block = extract_balanced_block(text, match.end() - 1)

        travel_match = re.search(r'planetTravelPoints\s*=\s*\{', planet_block)
        if not travel_match:
            continue

        travel_block = extract_balanced_block(planet_block, travel_match.end() - 1)
        points = []
        for entry in re.findall(r'\{[^{}]*\}', travel_block):
            name_m = re.search(r'name\s*=\s*"([^"]+)"', entry)
            if not name_m:
                continue
            ip_m  = re.search(r'interplanetaryTravelAllowed\s*=\s*(\d+)', entry)
            inc_m = re.search(r'incomingTravelAllowed\s*=\s*(\d+)', entry)
            points.append({
                "name":           name_m.group(1),
                "interplanetary": bool(ip_m  and ip_m.group(1)  == '1'),
                "incoming":       bool(inc_m and inc_m.group(1) == '1'),
            })
        planets[planet_name] = points

    return planets


# ===========================================================================
# CSV parsing
# ===========================================================================

def read_travel_costs(csv_path):
    """
    Return { (src_planet, dst_planet): cost } for cost > 0.
    Same-planet diagonals are included (intra-planet shuttle routes).
    """
    costs = {}
    with open(csv_path, newline='') as f:
        reader = csv.reader(f)
        header = next(reader)
        dest_planets = [h.strip().lower() for h in header[1:]]
        for row in reader:
            if not row:
                continue
            src = row[0].strip().lower()
            if src == 's':          # type-hint row in some CSV exports
                continue
            for dst, raw in zip(dest_planets, row[1:]):
                try:
                    cost = float(raw)
                except ValueError:
                    continue
                if cost > 0:
                    costs[(src, dst)] = cost
    return costs


# ===========================================================================
# Abbreviation helpers
# ===========================================================================

def clean_word(word):
    return re.sub(r'[^a-z0-9]', '', word.lower())


def planet_code(planet_name):
    """First + last character of the Lua planet variable name. e.g. corellia->ca, yavin4->y4."""
    return planet_name[0] + planet_name[-1]


def to_token(name):
    cleaned = name.replace("(", "").replace(")", "")
    return re.sub(r'\s+', '_', cleaned.strip())


def strip_planet_prefix(words, planet_name):
    prefix = PLANET_DISPLAY_WORDS.get(planet_name, [planet_name])
    i = 0
    while i < len(prefix) and i < len(words) and clean_word(words[i]) == prefix[i]:
        i += 1
    return words[i:]


def compute_abbreviations(planet_name, interplanetary_points):
    """Return { point_name: abbr } for the given planet's interplanetary points."""
    candidates = {
        pt["name"]: strip_planet_prefix(pt["name"].split(), planet_name)
        for pt in interplanetary_points
    }
    # Resolve same-planet collisions by dropping the shared leading word
    changed = True
    while changed:
        changed = False
        groups = defaultdict(list)
        for name, words in candidates.items():
            key = clean_word(words[0]) if words else ""
            groups[key].append(name)
        for members in groups.values():
            if len(members) > 1 and all(len(candidates[m]) > 1 for m in members):
                for m in members:
                    candidates[m] = candidates[m][1:]
                changed = True

    return {
        name: clean_word(words[0])[:3]
        for name, words in candidates.items()
    }


def unique_alias(base, alias_seen):
    """Return base if unused, else base2, base3, ... and record it."""
    name = base
    if name in alias_seen:
        n = 2
        while f"{base}{n}" in alias_seen:
            n += 1
        name = f"{base}{n}"
    alias_seen.add(name)
    return name


# ===========================================================================
# Core starport lookup
# ===========================================================================

def get_core_starport(planet, planet_points, abbreviations):
    """
    Return (point_dict, abbr) for the planet's designated hub starport.
    Falls back to the first interplanetary point if no entry in CORE_STARPORTS.
    Returns (None, None) if the planet has no interplanetary points at all.
    """
    preferred_name = CORE_STARPORTS.get(planet)
    ip_points = [p for p in planet_points.get(planet, []) if p["interplanetary"]]

    if preferred_name:
        for pt in ip_points:
            if pt["name"] == preferred_name:
                return pt, abbreviations[planet][pt["name"]]

    # fallback: first interplanetary point in Lua order
    if ip_points:
        pt = ip_points[0]
        return pt, abbreviations[planet][pt["name"]]

    return None, None


# ===========================================================================
# Player city reading
# ===========================================================================

def read_player_cities(cities_path):
    """
    Read cities.txt.  Format per line: <planet> <City Name>
    Returns [] silently if the file doesn't exist yet.
    """
    cities = []
    try:
        with open(cities_path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                parts = line.split(None, 1)
                if len(parts) < 2:
                    continue
                planet = parts[0].strip().lower()
                city_name = parts[1].strip()
                cities.append({"planet": planet, "name": city_name})
    except FileNotFoundError:
        pass
    return cities


def city_abbreviation(city_name, planet_name, alias_seen):
    """
    Derive a short code for a player city and ensure it doesn't clash
    with any already-registered alias code.
    """
    words = strip_planet_prefix(city_name.split(), planet_name)
    if not words:
        words = city_name.split()
    base = clean_word(words[0])[:3]
    # resolve clash with existing codes
    abbr = base
    n = 2
    while abbr in alias_seen:
        abbr = f"{base}{n}"
        n += 1
    return abbr


# ===========================================================================
# Main alias generation -- NPC starports
# ===========================================================================

def generate_starport_aliases(planet_points, travel_costs):
    """
    Return (lines, abbreviations, alias_seen, stats).
    alias_seen is the set of all alias NAMES written so far (used later for
    player-city chaining to verify a referenced alias actually exists).
    """
    abbreviations = {
        planet: compute_abbreviations(planet, [pt for pt in pts if pt["interplanetary"]])
        for planet, pts in planet_points.items()
    }

    lines      = []
    alias_seen = set()
    collisions = []
    skipped_no_points = []

    for (src_planet, dst_planet), _ in sorted(travel_costs.items()):
        src_pts = [p for p in planet_points.get(src_planet, []) if p["interplanetary"]]
        dst_pts = [p for p in planet_points.get(dst_planet, [])
                   if p["interplanetary"] and p["incoming"]]

        if not src_pts or not dst_pts:
            skipped_no_points.append((src_planet, dst_planet))
            continue

        for sp in src_pts:
            for dp in dst_pts:
                if src_planet == dst_planet and sp["name"] == dp["name"]:
                    continue  # can't buy a ticket to where you already are

                src_code = abbreviations[src_planet][sp["name"]]
                dst_code = abbreviations[dst_planet][dp["name"]]
                base     = f"{planet_code(src_planet)}_{src_code}2{planet_code(dst_planet)}_{dst_code}"

                if base in alias_seen:
                    collisions.append((base,
                                       (src_planet, sp["name"], dst_planet, dp["name"])))
                name = unique_alias(base, alias_seen)

                lines.append(
                    f'{name} /purchaseticket {src_planet} {to_token(sp["name"])} '
                    f'{dst_planet} {to_token(dp["name"])} single'
                )

    stats = {
        "alias_count":       len(lines),
        "skipped_no_points": skipped_no_points,
        "collisions":        collisions,
    }
    return lines, abbreviations, alias_seen, stats


# ===========================================================================
# Player city aliases (bottom of file, chains existing aliases)
# ===========================================================================

def generate_player_city_aliases(player_cities, planet_points, travel_costs,
                                  abbreviations, alias_seen):
    """
    For each player city build:
      1. Local direct tickets  city <-> core starport  (/purchaseticket)
      2. Cross-planet chains   /local_alias ; /interplanetary_alias

    All chained aliases reference names already present in alias_seen so
    they're guaranteed to resolve when the game loads the file.
    """
    if not player_cities:
        return []

    lines = ["", "# " + "=" * 70,
             "# Player city aliases",
             "# " + "=" * 70]

    for city in player_cities:
        planet    = city["planet"]
        city_name = city["name"]
        city_tok  = to_token(city_name)

        # derive unique abbreviation for this city
        city_abbr = city_abbreviation(city_name, planet, alias_seen)
        alias_seen.add(city_abbr)   # reserve the abbreviation itself

        core_pt, core_abbr = get_core_starport(planet, planet_points, abbreviations)
        if not core_pt:
            lines.append(f"# WARNING: no interplanetary starport found for {planet}, skipping {city_name}")
            continue

        core_tok = to_token(core_pt["name"])
        lines.append(f"")
        lines.append(f"# --- {city_name} ({planet}) --- hub: {core_pt['name']}")

        # ------------------------------------------------------------------
        # 1. Local direct tickets
        # ------------------------------------------------------------------
        pc        = planet_code(planet)
        core_pc   = planet_code(planet)   # same planet for local leg

        to_core   = f"{pc}_{city_abbr}2{core_pc}_{core_abbr}"
        from_core = f"{core_pc}_{core_abbr}2{pc}_{city_abbr}"

        alias_seen.add(to_core)
        alias_seen.add(from_core)

        lines.append(
            f"{to_core} /purchaseticket {planet} {city_tok} {planet} {core_tok} single"
        )
        lines.append(
            f"{from_core} /purchaseticket {planet} {core_tok} {planet} {city_tok} single"
        )

        # ------------------------------------------------------------------
        # 2. Cross-planet outgoing: city -> destinations reachable from planet
        # ------------------------------------------------------------------
        for (src_p, dst_p) in sorted(travel_costs):
            if src_p != planet or dst_p == planet:
                continue
            dst_pts = [p for p in planet_points.get(dst_p, [])
                       if p["interplanetary"] and p["incoming"]]
            for dp in dst_pts:
                dst_code  = abbreviations[dst_p][dp["name"]]
                leg2      = f"{planet_code(planet)}_{core_abbr}2{planet_code(dst_p)}_{dst_code}"

                if leg2 not in alias_seen:
                    continue

                chain_name = unique_alias(f"{pc}_{city_abbr}2{planet_code(dst_p)}_{dst_code}", alias_seen)
                lines.append(f"{chain_name} /{to_core} ; /{leg2}")

        # ------------------------------------------------------------------
        # 3. Cross-planet incoming: sources that can reach planet -> city
        # ------------------------------------------------------------------
        for (src_p, dst_p) in sorted(travel_costs):
            if dst_p != planet or src_p == planet:
                continue
            src_pts = [p for p in planet_points.get(src_p, []) if p["interplanetary"]]
            for sp in src_pts:
                src_code = abbreviations[src_p][sp["name"]]
                leg1     = f"{planet_code(src_p)}_{src_code}2{planet_code(planet)}_{core_abbr}"

                if leg1 not in alias_seen:
                    continue

                chain_name = unique_alias(f"{planet_code(src_p)}_{src_code}2{pc}_{city_abbr}", alias_seen)
                lines.append(f"{chain_name} /{leg1} ; /{from_core}")

    return lines


# ===========================================================================
# Entry point
# ===========================================================================

if __name__ == "__main__":
    output_path = Path(OUTPUT_FILE).resolve()

    try:
        planet_points = parse_planet_travel_points(LUA_FILE)
    except FileNotFoundError:
        sys.exit(f"ERROR: cannot find {LUA_FILE} -- run this script from the folder that contains it.")

    try:
        travel_costs = read_travel_costs(CSV_FILE)
    except FileNotFoundError:
        sys.exit(f"ERROR: cannot find {CSV_FILE} -- run this script from the folder that contains it.")

    player_cities = read_player_cities(CITIES_FILE)

    starport_lines, abbreviations, alias_seen, stats = generate_starport_aliases(
        planet_points, travel_costs
    )

    city_lines = generate_player_city_aliases(
        player_cities, planet_points, travel_costs, abbreviations, alias_seen
    )

    all_lines = starport_lines + city_lines

    with open(output_path, 'w') as f:
        f.write('\n'.join(all_lines) + '\n')

    print(f"Output written to: {output_path}")
    print(f"Planets parsed from Lua  : {len(planet_points)}")
    print(f"Planet-pair routes (CSV) : {len(travel_costs)}")
    print(f"Starport aliases written : {stats['alias_count']}")
    print(f"Player cities loaded     : {len(player_cities)}")
    print(f"Player city aliases      : {len(city_lines)}")

    if stats["skipped_no_points"]:
        print("Planet pairs with cost but no usable travel points:")
        for pair in stats["skipped_no_points"]:
            print(f"   {pair}")

    if stats["collisions"]:
        print(f"\n{len(stats['collisions'])} alias name collision(s) auto-numbered:")
        for base, route in stats["collisions"]:
            print(f"   {base}: {route}")

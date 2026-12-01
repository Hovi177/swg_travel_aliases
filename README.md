# SWG Travel Alias Generator

A Python script that generates `/purchaseticket` aliases for Star Wars Galaxies travel.

## Requirements

| File | Required | Description |
|------|----------|-------------|
| `planet_manager.lua` | Yes | Taken from the server |
| `planets.csv` | Yes | `travel.iff` exported as CSV |
| `cities.txt` | Yes | Player cities. Must exist, but can be empty |

### cities.txt format

One city per line:

```
<planet> <city_name>
```

City names cannot contain spaces. Use `_` instead (e.g. `naboo Lake_Retreat_Village`).

## Output Format

One alias per line:

```
<planet_code>_<port_code>2<planet_code>_<port_code> /purchaseticket <src_planet> <src_point> <dst_planet> <dst_point> single
```

**Examples**

```
de_agr2de_min /purchaseticket dantooine Dantooine_Agro_Outpost dantooine Dantooine_Mining_Outpost single
ca_cor2no_kaa /purchaseticket corellia Coronet_Starport naboo Kaadara_Starport single
te_eis2ca_cor /purchaseticket tatooine Mos_Eisley_Starport corellia Coronet_Starport single
```

- **Planet code:** first + last letter of the Lua planet variable name.
- **Port code:** first 3 letters of the travel point's identifying word (see [Abbreviation Rules](#abbreviation-rules)).

## Planet Codes

| Planet | Code | Planet | Code | Planet | Code |
|--------|------|--------|------|--------|------|
| corellia | `ca` | dantooine | `de` | dathomir | `dr` |
| endor | `er` | lok | `lk` | naboo | `no` |
| rori | `ri` | talus | `ts` | tatooine | `te` |
| yavin4 | `y4` | taanab | `tb` | kashyyyk | `kk` |
| nalhutta | `na` | hoth | `hh` | mustafar | `mr` |
| dagobah | `dh` | moncal | `ml` | kuat | `kt` |
| ordmantell | `ol` | bespin | `bn` | coruscant | `ct` |
| mandalore | `me` | | | | |

## Data Sources

### planet_manager.lua

The authoritative list of travel point names. Only each planet's `planetTravelPoints` array is read; all other arrays are ignored.

- **Valid departure:** `interplanetaryTravelAllowed == 1`
- **Valid arrival:** `interplanetaryTravelAllowed == 1` **and** `incomingTravelAllowed == 1`

### planets.csv

A planet-by-planet cost matrix.

- A cost of `0` means the route is disabled and no alias is generated.
- The cost value is never written to the output. Every alias ends with the literal word `single`.
- Non-zero values on the same-planet diagonal mean intra-planet

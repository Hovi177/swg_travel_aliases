# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This repository contains scripts for generating Star Wars Galaxies (SWG) travel aliases, specifically `/purchaseticket` commands. The goal is to automate the creation of command aliases for interplanetary and intra-planet travel between various starports and player cities.

The system relies on parsing Lua data (for planet/point definitions), CSV data (for travel costs), and optional text files (for player city lists) to produce a consolidated list of aliases.

## Design Rules & Logic

### Alias Formatting
- **Format**: `<planet_code>_<port_code>2<planet_code>_<port_code>`
- **Planet Code**: First + last letter of the Lua variable name (e.g., `corellia` -> `ca`, `yavin4` -> `y4`).
- **Port Code**: First 3 letters of the travel point's identifying word after stripping the planet name prefix and resolving same-planet collisions.
- **Apostrophes**: Must be preserved in port names (e.g., `Nym's_Stronghold`).
- **Output format**: Every alias must end with the literal word `"single"`. No cost values should be included in the output.

### Routing & Connectivity
- **Data Source**: Travel point names come from `planetTravelPoints` arrays in `planet_Mapper.lua` only.
- **Route Eligibility (CSV)**: `planets.csv` determines which routes exist. A cost of 0 disables the route; a cost > 0 generates an alias.
- **Intra-planet Routes**: Valid if the same-planet diagonal entry exists in the CSV.
- **Departure Rule**: Requires `interplanetaryTravelAllowed=1`.
- **Arrival Rule**: Requires `interplanetaryTravelAllowed=1` AND `incomingTravelAllowed=1`.

### Hubs & Locations
- **Naboo**: Uses Kaadara as the hub (Theed is NOT used as a waypoint).
- **Corellia**: Uses Coronet Starport as the hub.
- **Tatooine**: Uses Mos Eisley Starport as the hub.
- **Player Cities**: Located in `cities.txt` (`<planet> <City Name>` per line, optional). These should be appended to the bottom of the output and chain existing starport aliases.

## Usage

### Running the Alias Generator

The primary script is `generate_travel_aliases.py`. To generate the alias file:

```bash
python3 generate_travel_aliases.py
```

**Note:** This script must be run from a directory that contains the necessary data files (`planet_manager.lua`, `travel.csv`).

### Data Files

- `planet_manager.lua`: Contains the authoritative list of planets and their travel points (starports). 
- `travel.csv`: A cost matrix for interplanetary travel.
- `cities.txt` (Optional): Provides a list of player cities.

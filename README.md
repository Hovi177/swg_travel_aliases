This is a python script to generate travel aliases for Star Wars Galaxies.
You need the planet_manager.lua from the server and planets.iff saved as a csv.
You also need a cities.txt for adding player cities, this is needed even if it is null.

To add to cities.txt
    planetname cityname
City names can not have spaces, replace with _

Generate /purchaseticket aliases for Star Wars Galaxies travel.

The following is from the CLAUDE.MD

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

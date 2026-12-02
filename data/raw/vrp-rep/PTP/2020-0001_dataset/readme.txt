HEADER
------
NAME: <set><number of requests><verhicle type>
COMPARTMENTS: capacity of each compartment
D_MAX: maximum vehicle trip duration
TRANSPORTS: number of transports
PRISONERS: number of prisoners
LOCATIONS: number of locations
DEPOTS: number of depots

LOCATION_SECTION
----------------
a b c
a: location name
b: x-coordinate
c: y-coordinate

DEPOT_SECTION
-------------
a b c
a: location name
b: time window start
c: time window end

CONFLICT_SECTION
----------------
first column: prisoner name
remaining columns:
	symmetric matrix
		(-) no conflict 
		(c) conflict at compartment level
		(v) conflict at vehicle level

TRANSPORT_SECTION
-----------------
a b c d e f g h i j k
a: transport name (request name)
b: prisoner name
c: maximum prisoner's trip length
d: pickup location name
e: pickup time window start
f: pickup time window end
g: pickup service time
h: delivery location name
i: delivery time window start
j: delivery time window end
k: delivery service time
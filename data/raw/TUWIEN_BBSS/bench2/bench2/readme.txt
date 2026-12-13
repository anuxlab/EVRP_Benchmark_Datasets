Description
==========
Benchmark instances to be used for the static case. The benchmark instances include:
*) initial fill levels from a snapshot of real data - 2011-11-11 11:17. for the artifical stations different snapshots were taken randomly for their initial fill levels
*) target fill levels have been set to 50% of their stations capacity
*) station capacities for virtual stations have been taken randomly
*) includes one travel time matrix

File names
===========
[Type]_[|Stations|]_[|Depots|]_[Counter].bbs

Type is either B (perfect balance can be achieved) or U (perfect balance cannot be achieved)

e.g. B_020_1_03.bbs: Perfect balance can be achieved, 20 stations, 1 depot, instance 3


Instance format
==============
Line 1: [|Stations|] [|Depots|]

Lines for stations: [Capacity] [Current number of bikes] [Target number of bikes] [Additive weight when station is NOT visited*]

Matrix of traveling times:
(Note that times are expected to already include an average time needed for parking at the station and for loading/unloading bikes. The matrices are also expected to be sorted by increasing time of day. If only one matrix is given the starting time must be omitted!)
[Number of travel time matrices] [Start time of 1st matrix (in minutes from midnight)] [Start time of 2nd matrix] ...
[Station 0] [Station 1] ... [Station |stations|-1] [Depot 0] ... [Depot |depots|-1]
...
[Station 0] [Station 1] ... [Station |stations|-1] [Depot 0] ... [Depot |depots|-1]
... (possible further travel time matrices)


All times should be given in minutes.

* This weight represents a penalty that is added to the objective value if this station is not visited at least once by any vehicle. The value should be >0 for stations that should be visited with higher priority, e.g., because defective bikes need to be picked up.

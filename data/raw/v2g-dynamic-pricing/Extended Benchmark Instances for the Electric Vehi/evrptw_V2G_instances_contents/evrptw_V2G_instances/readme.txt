===========================================================================
BASE DATASET ACKNOWLEDGMENT
===========================================================================
These instances are an extension of the classical EVRP-TW dataset originally proposed by:
Schneider, M., Stenger, A., & Goeke, D. (2014). The electric vehicle-routing problem with time windows and recharging stations. Transportation Science, 48(4), 500-520.

The original instances have been modified in this dataset to include Vehicle-to-Grid (V2G) technology parameters, time-of-use energy pricing, payload considerations, and battery degradation constraints.
===========================================================================


The instances are formatted as follows:

###For each location the instance provides:
-StringId as a unique identifier
-Type indicates the function of the location, i.e,
---d: depot
---f: recharging station
---c: customer location
-x, y are coordinates (distances are assumed to be euclidean) 
-demand specifies the quantity of freight capacity required
-ReadyTime and DueDate are the beginning and the end of the time window (waiting is allowed)
-ServiceTime denotes the entire time spend at customer for loading operations

###For the electric vehicles (all identical):
-"Q Vehicle fuel tank capacity": units of energy available
-"C Vehicle load capacity":      units available for cargo
-"r fuel consumption rate":      reduction of battery capacity when traveling one unit of distance
-"g inverse refueling rate":     units of time required to recharge one unit of energy
-"v average Velocity":           assumed to be constant on all arcs, required to calculate the travel time from distance

###For the V2G and Time-of-Use energy pricing (Global Parameters):
-"sp Peak start time":           beginning of the peak pricing period
-"ep Peak end time":             end of the peak pricing period
-"cn buy_normal Normal energy buy cost":    cost of purchasing one unit of energy outside peak hours
-"cp buy_peak Peak energy buy cost":        cost of purchasing one unit of energy during peak hours
-"pn sell_normal Normal energy sell cost":  revenue for discharging/selling one unit of energy outside peak hours
-"pp sell_peak Peak energy sell cost":      revenue for discharging/selling one unit of energy during peak hours
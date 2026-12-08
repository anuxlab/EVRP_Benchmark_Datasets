Introduction
=================

Test-instances for the Time Window Assignment Vehicle Routing Problem (TWAVRP).
We use the following naming scheme: TWAVRPInstance_(instance number)_(number of clients)_(number of scenarios).xml.

Spliet & Gabor (2015) introduced instances TWAVRPInstance_01_10_03 up to TWAVRPInstance_40_25_3.
Dalmeijer & Spliet (2018) extend this set with instances TWAVRPInstance_41_30_3 up to TWAVRPInstance_90_50_3.

The xml files are compliant with the VRP-rep instance specification version 0.5.0.

Note that the same instances are also published at https://personal.eur.nl/spliet/.
To allow for integer data, we have scaled time and cost of those instances with a factor 100.
The optimal solutions are unaffected, but the objective is multiplied with a factor 100 compared to the values reported in Dalmeijer & Spliet (2018).


Additional notes:
=================

Network
- The network is symmetric, and both costs and travel times are Euclidean distances rounded up to the nearest integer (calculated with IEEE754 double precison). Hence, the triangle inequality is satisfied. 
- The "node" with attribute "type=0" refers to the depot.

Fleet
- Vehicle capacity is given as a property of the only vehicle profile.

Requests
- The uncertain demand is modeled per request. It may be assumed that all requests have the same number of scenarios, which have the same probabilities between requests.
- Each request has a custom tag "endogenous_tw_width", which indicates the width of the endogenous time window that has to be assigned within the exogenous time window (given by request->tw).

Drivers
- The time window of the depot is given by a workload_profile for the only driver type.


References:
=================

Spliet, R., & Gabor, A. F. (2015). The time window assignment vehicle routing problem. Transportation Science, 49(4), 721-731.
Dalmeijer, K., & Spliet, R. (2018). A branch-and-cut algorithm for the Time Window Assignment Vehicle Routing Problem. Computers & Operations Research, 89, 140-152.
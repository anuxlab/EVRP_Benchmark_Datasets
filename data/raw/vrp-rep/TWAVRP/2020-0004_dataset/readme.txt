Introduction
=================

Test-instances for the Time Window Assignment Vehicle Routing Problem (TWAVRP).
We use the following naming scheme: TWAVRP_(instance number).xml.

This dataset is an extension of the Dalmeijer & Spliet (2018) data set (VRP-REP-ID 2018-0002).
For every instance, 20 demand scenarios are generated.
By only considering the first three scenarios, and scaling the probabilities accordingly, we obtain the Dalmeijer & Spliet (2018) instances.
For example, instance TWAVRPInstance_25_20_3 from Dalmeijer & Spliet (2018) is identical to TWAVRP_025 if only the first three scenarios are considered.

The experiments in Dalmeijer & Desaulniers (2020) are also based on the first given number of scenarios.
For example, when performing experiments on instances with five scenarios, the first five out of 20 scenarios are used.

The xml files are compliant with the VRP-rep instance specification version 0.5.0.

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
- The uncertain demand is modeled per request. It may be assumed that all requests have the same number of scenarios, which have the same probabilities between requests. If less than 20 scenarios are used, the probabilities must be scaled accordingly.
- Each request has a custom tag "endogenous_tw_width", which indicates the width of the endogenous time window that has to be assigned within the exogenous time window (given by request->tw).

Drivers
- The time window of the depot is given by a workload_profile for the only driver type.


References:
=================

Dalmeijer, K. & Desaulniers, G. (2020). Addressing orientation-symmetry in the Time Window Assignment Vehicle Routing Problem. INFORMS Journal on Computing, forthcoming. 
Dalmeijer, K. & Spliet, R. (2018). A branch-and-cut algorithm for the Time Window Assignment Vehicle Routing Problem. Computers & Operations Research, 89, 140-152.
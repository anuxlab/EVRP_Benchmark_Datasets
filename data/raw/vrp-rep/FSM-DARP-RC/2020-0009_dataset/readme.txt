# Instances FSM-DARP-RC

This instance set is detailed and solved in the paper :

Oscar Tellez, Samuel Vercraene, Fabien Lehuédé, Olivier Péton, Thibaud Monteiro, The fleet size and mix dial-a-ride problem with reconfigurable vehicle capacity, Transportation Research Part C: Emerging Technologies,Volume 91,2018.

Each instance  is written in json format with the following information : 

-"name" : name of the instance (i.e. "M00_80") ,
-"nbDepots" : number of depots (i.e. 1)
-"nbUserTypes" : number of user types  (i.e. 2 for seat and wheelchair )
-"nbUsers" : number of users  (i.e. 80 for the instance M00_80 )
-"nodeTypes" :  0 for pickups, 1 for deliveries, 2 for departure depot  and 3 for the corresponding arrival depot.  
-"distanceMatrix" :  distances between any two nodes in matrix format ( distance [id node origin][id node destination] )
-"timeMatrix" : times between any two nodes in matrix format  ( time [id node origin][id node destination])
-"vehicleTypes":  vector containing the set of vehicle types. Each vehicle has the following information.
		"Name" : vehicle name
		"cost_fixed" : fixed ownership cost (Eur)
		"cost_time" : time related cost (Eur/second)
		"cost_distance" : distance related cost (Eur/meter)
 		"capacity" : vehicle capacity expressed as a set of configurations named c1, c2, ...cn. Each configuration  holds the maximum number of users  [seated,  wheelchar] at a time. 
"c1": [3, 5]  refers to 3 seats  and 5 wheelchairs for configuration 1. 

-"nodes":  vector of nodes (pickups, deliveries and depot). Each node contains information about :  
		"id" :  node unique identifier	
		"idCouple" :   id of the symetric node (pickup  is the symetric node of delivery)
		"type" : 0 for pickups, 1 for deliveries,  3 for depot depart and 4 depot arrival.
		"tw" : time window in seconds [ earliest time, latest  time]
		"stime" : service time in seconds
		"maxRT" : maximum ride time in seconds	
		"load" :  vector with the number of users to be pickup(+)/deliver(-) by type of service need seat or wheelchair [seat, wheelchair]


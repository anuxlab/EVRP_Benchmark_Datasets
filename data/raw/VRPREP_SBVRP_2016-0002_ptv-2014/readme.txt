******************************************************************************************************************************************************
*
*	AUTHOR: 	Diego Cattaruzza
*	CONTACT: 	diego.cattaruzza@ec-lille.fr
*	DATE:		18/02/2016
*
******************************************************************************************************************************************************

This instances are for the Swap-Body Vehicle Routing Problem introduced by PTV Group (www.ptvgroup.com) organiser of the Verolog Solver Challenge 2014.
The Instances named starting with "PTV" are those proposed by PTV Group for the qualification and final phases of the Verolog Solver Challenge 2014.
Other instances have been introduced in the paper:

Absi, Cattaruzza, Feillet, Housseman, A relax-and-repair heuristic for the Swap-Body Vehicle Routing Problem, Annals of Operations Research, online since december 2015.

Instance names follow the convention used in the previous paper.

The instances follow the VRP-REP format.
Additional information is given below.

Network - Nodes:
	type = "0" identifies a depot
	type = "1" identifies a swap-location
	type = "2" identifies a customer
Network - Nodes:
	trailer = "true" nodes can be vistied by a vehicle carrying two swap-bodies
	trailer = "false" nodes can be vistied by a vehicle carrying only one swap-body
Fleet - Vehicle profile
	type = "1" identifies the truck: it does not have proper capacity
		cost_x_distance is the cost per meter. Original costs given by PTV are per kilometer
		cost_x_time is the cost per second. Original costs given by PTV are per hour. Conversion can produce rounding errors
					(a cost of 20 per hour is here as 0.00555556 per second that is 20.000016. Keep this in mind when comparing solutions)
		custom provide informations about the actions that can be performes at the swap-location
Fleet - Trailer profile
	type = "1" identifies the swap-body: it has proper capacity and must be carried by a truck
Requests
	node provides the network node the request is associated with
		service_time provides service time in seconds 
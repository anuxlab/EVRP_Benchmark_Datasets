These are instances of the Rich Waste Collection Problem.
The Rich Waste Collection Problem (RWCP) is a 
Capacitated Vehicle Routing Problem 
with a Time Duration constraint, 
Partial Pick-ups (or Split Deliveries), 
Multiple and Capacitated Depots and 
Multiple and Capacitated Intermediate Facilities.


Block A

The first line of each instance contains the following information:
m n d f
where
	- m: the total number of vehicles over all depots
	- n: the number of pick-up locations
	- d: the number of depots
	- f: the number of processing facilities
	
The second line of each instance contains the following information:
Qcv Ts
where 
	- Qcv: the capacity of a truck
	- Ts: the shift duration
	
Block B

Each line represents a depot and contains the following information:
i Qd
where	
	- i: id of the depot
	- Qd: number of vehicles in the depot

Block C

Each line represents a processing facility and contains the following information:
i Qf Tul
where: 
	- i: id of the processing facility
	- Qf: capacity of the facility
	- Tul: unload time at the facility

Block D

Each line represents the locations of the instance and contains the following information: 
i x y s q
where:
	- i: id of the location
	- x: x-coordinate
	- y: y-coordinate
	- s: service duration
	- q: demand or quantity to be picked up.
The first n lines represent the pick-up locations. 
The following d lines are the depots. 
The last f lines are the processing facilities.

Note: The collection speed can be calculated by dividing the service time by the quantity to be picked up.
Note: Driving times are calculated by assuming a driving speed of 1.

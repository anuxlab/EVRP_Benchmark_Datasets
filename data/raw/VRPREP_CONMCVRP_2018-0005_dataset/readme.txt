Product-Oriented Time Window Assignment for a Multi-Compartment Vehicle Routing Problem

The available data for our work considers 50 customers, 4 products/segments and 7 days. 
Each customer has a 70% probability of ordering on each day, placing an order for each segment when he does it.

The main information of each instance is provided in the files "PTWA_MCVRP_X". Information regarding distances, times and time-windows are provided in separate files that can be used with all instances (see below).

-"PTWA_MCVRP_X" files contain the general data of instance "X" and is organized as follows:
Number of days
Number of products
Number of customers
Number of total orders
Vehicles capacity   
Maximum duration (min)
OrderID	  Day	Segment	 Customer    Demand	ServiceTime(min)


-"PTWA_MCVRP_TW" file contain the set of time-windows. The line indicates the number of time-windows and the remaining lines indicate for each time-window the starting and ending time.


-"PTWA_MCVRP_CustTW_Y" files contain information on the set of time-windows available for each pair customer-segment. Four sets are provided, charaterized by "Y" - Full, Fresh, Rnd4-8, Rnd4 (see details in the paper). The files are organized as follows:
Number of pairs customer-segment
Customer	Segment 	numberTWs	Tw1	Tw2	... 


- "PTWA_MCVRP_distance" and "PTWA_MCVRP_time" files contain the matrices of distance and time between the depot and the customers and between customers. The first line and column correspond to the depot and the remaining to the 50 customers.
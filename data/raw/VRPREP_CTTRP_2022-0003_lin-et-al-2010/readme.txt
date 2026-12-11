TTRP instances have the following structure:

One line: 

Q_t Q_r n

For the capacity of the truck (Q_t), the capacity of the trailer (Q_r), and the number of customers (n). 

One line: 

0 Cx Cy 0 0

For the depot coordinates (Cx,Cy)

n lines with the following structure

id Cx Cy q_i a

For the customers information: Customer id, its coordinates (Cx and Cy), its demand q_i, and a binary parameter indicating if the customer is a vehicle customer  (a=0) accessible with the truck or the entire vehicle, and where the truck can be parked, or a truck customer (a=1) accessible only using the truck after detaching the trailer

NOTES:

These instances were originally proposed by: 

According to this paper, customer locations are based on CMT Instances (Christofides et al, 1979). Truck customers and vehicle customers' selection is explained in Chao's paper

The data of these instances were reconstructed by Villegas et al (2011) based on Chao (2002), Scheurer (2004) that include detailed solutions, and  Christofides  et al (1979) coordinates

Note that the number of trucks and trailers is not given on the instance (they are given in Table 8 from Chao 2002). 

According to this table, the fleet size for each one of the  instances is the following
Problem 	Trucks (m_t)	Trailers (m_r)
TTRP1		5			3
TTRP2		5			3
TTRP3		5			3
TTRP4		9			5
TTRP5		9			5
TTRP6		9			5
TTRP7		8			4
TTRP8		8			4
TTRP9		8			4
TTRP10	12			6
TTRP11	12			6
TTRP12	12			6
TTRP13	17			9
TTRP14	17			9
TTRP15	17			9
TTRP16	7			4
TTRP17	7			4
TTRP18	7			4
TTRP19	10			5
TTRP20	10			5
TTRP21	10			5


REFERENCES

Chao, I. M. (2002). A tabu search method for the truck and trailer routing problem. Computers & Operations Research, 29(1), 33-51.

Christofides N, Mingozzi A, Toth P. The vehicle routing problem. In: Christofides N, Mingozzi A, Toth P, Sandi C, editors. Combinatorial optimization. Chichester, UK: Wiley, 1979. p. 315-338.

Scheuerer, S. (2004). Neue Tabusuche-Heuristiken für die logistische Tourenplanung bei restringierendem Anhängereinsatz, mehreren Depots und Planungsperioden (Doctoral dissertation).

Villegas, J. G., Prins, C., Prodhon, C., Medaglia, A. L., & Velasco, N. (2011). A GRASP with evolutionary path relinking for the truck and trailer routing problem. Computers & Operations Research, 38(9), 1319-1334.
File format

---

Line 1: 		name  		#trucks    truck_capacity   #trailers   trailer_capacity   #customers

Line 2:			depot_index  	abscissa   ordinate  	    demand      truck_only

Line 2-#customers:	customer_index  abscissa   ordinate  	    demand      truck_only

---

"Name": 		Instance identifier

"#trucks": 		Number of trucks available  

"truck_capacity": 	Capacity of each truck

"#trailers": 		Number of trailers available  

"trailer_capacity": 	Capacity of each trailer

"#customers": 		Number of customers to be served

"depot_index": 		Index of depot node  

"abscissa": 		First coordinate (x)

"ordinate": 		Second coordinate (y)

"demand": 		Customer demand

"truck_only": 		Equals one if the customer is a truck-customer (equals 0 for the depot)

---

File naming:

chao_n.25:		Instance #n of data set "chao25" (see Reference)

tai_n.25:		Instance #n of data set "tai25"  (see Reference)

chao_n.30T:		Instance #n of data set "chao30" of type T, T \in {a,b,c}, (see Reference)

tai_n.30T:		Instance #n of data set "tai30" of type T, T \in {a,b,c}, (see Reference)

chao_n.40T:		Instance #n of data set "chao40" of type T, T \in {a,b,c}, (see Reference)

tai_n.40T:		Instance #n of data set "tai40" of type T, T \in {a,b,c}, (see Reference)

---

Reference: 

E. Bartolini, M. Schneider. 2018. A two-commodity flow formulation for the capacitated truck-and-trailer routing problem, Discrete Applied Mathematics. https://doi.org/10.1016/j.dam.2018.07.033.

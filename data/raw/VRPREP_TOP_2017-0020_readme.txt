The files in this directory contain all the 387 Chao's instances for the Team Orienteering Problem and the solution obtained by the algorithms described in:
1.	" Metaheuristics for the Team Orienteering Problem" by C. Archetti, A. Hertz and M.G. Speranza (algorithms GEN_TABU_PENALTY, GEN_TABU_FEASIBLE, FAST VNS_FEASIBLE, SLOW VNS_FEASIBLE);
2.	"A tabu search heuristic for the team orienteering problem", by H. Tang, E. Miller-Hooks, Computers and Operations Research (2005), vol. 32, 1379-1407 (algorithm TMH);
3.	"The team orienteering problem", by I-M. Chao, B. Golden, E.A. Wasil, European Journal of Operational Research (1996), vol. 88, 464-474 (algorithm CGW).

The format of data files is as follows:

A) DATA FILES (*.txt)
For each instance, in the first three lines the following data are reported: 
	n 
	m
	tmax
where
	n = number of points (including starting and ending point)
	k = number of vehicles
	tmax = maximum duration of each route.
The remaining lines contain the data of each point. In particular, for each point i, the following information are reported:
X Y P
Where:
X and Y are the euclidean coordinates of the point.
P is the profit of the point.
The first and the last point are the starting and ending points.
	The distance ci,j between the points i and j is computed as

 .
B) SOLUTION FILES

The file "Results.xls" reports the results obtained for each algorithm, i.e., the total profit collected.

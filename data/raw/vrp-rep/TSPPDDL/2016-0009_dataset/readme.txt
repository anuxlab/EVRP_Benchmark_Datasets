These are the test problems created by Malaguti, Martello and Santini for the TSPPDD and used in the paper <insert reference later>. The instances are generated starting from 8 instances of the TSPLIB. These 8 instances (bayg29, burma14, fri26, gr17, gr21, gr48, ulysses16, and ulysses22) are the same used as a base for the instances studied in the following two papers:

J. Glomvik Rakke, M. Christiansen, K. Fagerholt, and G. Laporte. The traveling salesman problem with draft limits. Computers & Operations Research, 39(9):2161– 2167, 2012.

M. Battarra, A.A. Pessoa, A. Subramanian, and E. Uchoa. Exact algorithms for the traveling salesman problem with draft limits. European Journal of Operational Research, 235(1):115–128, 2014.

From each TSP instance we obtained TSPPDD instances having 2*n+ 2 nodes, with n = 10, 14, 18, 22, as follows. For each value of n,

1) a TSP node was randomly selected as the starting and ending depot (TSPPDD nodes “0" and “2*n+1"). Then n origin-destination pairs were randomly selected from the remaining TSP nodes, together with the corresponding costs. A TSP node was allowed to be selected more than once, but not for the same pair;

2) the n demands d_j were randomly generated in the interval [1, 100];

3) four sets of instances were obtained by setting the ship capacity to Q = 50*n*C , with C = 1/10, 3/10, 1/2, 2, as follows:

3.a) For each C = 1/10, 3/10, 1/2, four instances were produced by: (i) randomly selecting, with probability P = 0, 1/3, 1/2, 1, nodes j (1 <= j <= 2*n) that will have a binding draught; (ii) randomly generating the draught l_j of each selected node, in the interval [|d_j|, Q-1]; (iii) setting the draught of the non-selected nodes to Q. Note that, for P=0, no node has a binding draught, so the instances represent the special case of a capacitated TSP with Pickup and Delivery.

3.b) For an analogous reason, for C = 2, we only generated a single instance with all nodes having draught Q = 100*n, and therefore the resulting instances represent the special case of an uncapacitated TSP with Pickup and Delivery.

In total, we obtained 13 instances for each value of n, i.e., 52 TSPPDD instances for each TSP instance, and hence an overall benchmark of 416 instances.

The filenames are of the type <inst>_<n>_<C>_<P> where <inst> is the original TSPLIB instance, and <n>, <C> and <P> are as above.

Remarks:
 - <node>: attribute type=0 for the depot and 1 for customer nodes


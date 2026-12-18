# Facility location under uncertain demand

[Overview](README.md) · [Model code](facility.py) · [Tests](test_models.py)

## Investment and routing

At site $j$, binary $y_j$ indicates opening and $w_j$ denotes installed capacity. The investment is

$$
I(y,w)=\sum_j(f_j y_j+g_j w_j),\qquad
0\le w_j\le C_j y_j,\qquad \sum_j y_j\le p.
$$

Every customer can split its demand across all open sites. Once demand $d$ is known, let $v_{ij}$ be units shipped from site $j$ to customer $i$. The least service cost is

$$
Q(w,d)=\min_{v\ge0}\left\{\sum_{i,j} c_{ij}v_{ij}:
\sum_j v_{ij}=d_i,\quad \sum_i v_{ij}\le w_j\right\}.
$$

Total capacity $W=\sum_j w_j$ is sufficient whenever it covers total demand. Sending a fraction $w_j/W$ of every customer's demand to each site proves feasibility for positive demand. This argument depends on divisible demand and complete connectivity.

## Stochastic programming and Benders decomposition

The direct model minimizes $I+\mathbb E[Q]$ with a flow block for every scenario. [Benders decomposition](stochastic.py) keeps the investment variables in a master problem and enforces capacity for the largest observed total demand. This makes each scenario LP feasible.

For scenario $k$, let $a_{ik}$ be the unrestricted demand duals and $b_{jk}\le0$ the capacity duals. Each LP solution gives a lower bound

$$
L_k(w)=\sum_i a_{ik}d_{ik}+\sum_j b_{jk}w_j\le Q(w,d_k).
$$

Single-cut Benders averages the scenario cuts into one bound on expected service cost. Multi-cut Benders maintains a separate estimate for each scenario and adds violated cuts. Both use the master bound and the best feasible expected cost to stop at an absolute gap of at most $10^{-6}$.

If all routes have the same unit cost, scenario service cost is simply that rate times total demand. The public generator varies route costs to make the transportation subproblems informative.

## Chance constraints

For $n$ equally likely scenarios and target reliability $\alpha$, a binary variable $z_k$ lets the planner skip an entire scenario.

$$
W\ge(1-z_k)\sum_i d_{ik},\qquad \sum_k z_k\le n(1-\alpha).
$$

The objective includes investment alone. Sorting the observed demand totals gives an independent check. The required capacity is the observation at one-based rank $\lceil n\alpha\rceil$. With ten scenarios, 95% reliability requires covering all ten.

## Static robust allocation

Choose shares $x_{ij}\ge0$ with $\sum_j x_{ij}=1$ before observing demand. For each site, the worst possible assigned load must fit its capacity.

**Budgeted uncertainty.** Each customer can move upward from nominal demand $m_i$ by at most $h_i$. The deviations share a budget $\Gamma$. For integer budgets, the worst site load adds the largest $\Gamma$ terms $h_i x_{ij}$ to the nominal load. The [cutting-plane algorithm](robust.py) sorts these terms separately for each site and adds violated load constraints. The equivalent dual protection uses nonnegative $\pi_j$ and $\mu_{ij}$.

$$
\sum_i m_i x_{ij}+\Gamma\pi_j+\sum_i\mu_{ij}\le w_j,
\qquad \pi_j+\mu_{ij}\ge h_i x_{ij}.
$$

The benchmark uses the observed minima as nominal demand for the dual and cutting-plane comparison. The separate `base_budget` rows start at the generator’s base demand. Both use the observed maximum as the upper endpoint whenever it exceeds the nominal level.

**Ellipsoidal uncertainty.** With sample covariance $\Sigma$ and radius $r$ equal to the square root of the chi-square quantile with one degree of freedom per customer, the conic model imposes

$$
m^T x_j+r\sqrt{x_j^T\Sigma x_j}\le w_j.
$$

The center is the generator’s base vector. The radius is a modeling choice and carries no empirical coverage guarantee. The `conic` rows use an explicit second-order cone per site. The `ellipsoid` rows use the support function in the all-ones direction. That shortcut is exact here because investment depends only on sites and capacities, and proportional routing achieves the total-capacity bound.

## Adaptive robust allocation

[Column-and-constraint generation](robust.py) minimizes $I+\max_d Q(w,d)$. The master initially contains nominal demand and a peak-capacity constraint. Each round evaluates the current plan against all extreme demand vectors and adds a new flow block and a service-cost constraint for the worst one.

Service costs are nonnegative, so the search can use the full integer budget. There are $\binom{6}{3}=20$ candidate vectors at budget three. The tests compare the iterative result with a model containing every extreme scenario simultaneously. In [the history file](results/bounds.csv), CCG upper values describe the current plan, Benders upper values track the best plan so far, and cutting-plane rows record only the relaxed master cost.

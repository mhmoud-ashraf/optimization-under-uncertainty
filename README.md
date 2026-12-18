# Optimization Under Uncertainty

How much capacity should a facility network install before customer demand is known? This Python and Gurobi project explores three choices. A planner can minimize expected cost, meet a service target across sampled demand scenarios, or protect against all demand vectors in a specified uncertainty set. The right model depends on which of those promises the plan needs to make.

Adapted from my implementation work for **IE 3056 — Optimization Under Uncertainty**. The public examples use a seeded synthetic instance. The two homework reports, original input files, and solver exports remain private.

[Model guide](MODELS.md) · [Benchmark results](results/objectives.csv) · [Iteration histories](results/bounds.csv) · [Tests](test_models.py)

## The cost of protecting against demand spikes

![Robust investment rises from 87.5 to 175.5 as the demand budget increases. Starting with five sampled scenarios reduces the number of cutting-plane iterations at intermediate budgets.](results/protection.svg)

The example has six customers, five candidate sites and ten equally likely demand scenarios. At most four sites can open. The budget Γ controls how many customers can move from their lowest observed demand to their highest at the same time.

With Γ = 3, the direct robust model and both cutting-plane runs agree on an investment of **135.50**. Starting with five sampled demand vectors reduced the number of master solves from **14 to 6**. The larger initial model has more constraints, so fewer iterations alone do not establish a runtime advantage.

| Γ | Minimum investment | Iterations from nominal demand | Iterations with five samples |
| ---: | ---: | ---: | ---: |
| 0 | 87.50 | 1 | 1 |
| 1 | 98.00 | 10 | 4 |
| 2 | 120.50 | 15 | 7 |
| 3 | 135.50 | 14 | 6 |
| 4 | 150.50 | 17 | 8 |
| 5 | 162.50 | 12 | 3 |
| 6 | 175.50 | 4 | 1 |

## Which results can you compare?

| Planning question | Model | What the reported number includes | Result |
| --- | --- | --- | ---: |
| What is the least costly plan on average? | [Direct stochastic model and both Benders variants](stochastic.py) | Investment + expected service cost | 175.42 for all three |
| What does it cost to cover at least 9 of 10 scenarios? | [90% chance constraint](stochastic.py) | Investment only | 150.50 |
| What does it cost to protect against a covariance-based demand region? | [Ellipsoidal model](robust.py), 90% calibration | Investment only | 177.41 |
| What if routing shares must be fixed before demand is known? | [Budgeted robust model](robust.py), Γ = 3 | Investment only | 135.50 |
| What if routing can adapt to demand? | [Column-and-constraint generation](robust.py), Γ = 3 | Investment + worst-case service cost | 156.80 |

**Compare algorithms on the same model.** The direct stochastic model and both Benders variants solve the same objective, and both Benders variants took three iterations. The dual reformulation and cutting-plane variants likewise agree at each Γ in the table above.

**Don't rank the planning models by these numbers.** The adaptive robust model includes service costs, so 156.80 versus 135.50 does not measure the value of adaptive routing. And with only ten equally likely scenarios, a chance target of 90% covers at least nine, while 95% requires all ten. The ellipsoid's 90% calibration sets the size of its uncertainty region; it does not guarantee 90% coverage of observed or new demand.

## Reproduce the benchmark

Tested with Python 3.13 and Gurobi 12.0.1. Use a Gurobi license that supports the included mixed-integer and quadratic models. From the repository root on macOS or Linux, run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python benchmark.py
python plot.py
```

[facility.py](facility.py) generates all inputs locally. [benchmark.py](benchmark.py) writes 47 objective records and the bound histories. [plot.py](plot.py) regenerates the figure. The recorded results are available without installing Gurobi. Iteration counts can vary with solver versions and choices among tied solutions.

## From coursework to a reproducible example

The first set of implementations covers two-stage stochastic programming, chance constraints and robust approximations. The second compares duality, cutting planes and scenario generation. The public version shares the facility model across these methods and uses different service costs on different routes so routing choices affect the objective.

The scenario generator enumerates extreme demands for a small, verifiable adversarial problem. Its search grows combinatorially with the number of customers. The [model guide](MODELS.md) explains the assumptions and how to check each solver independently.

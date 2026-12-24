# Requirements and verification matrix

[简体中文](../README.md) · [English](../README.en.md) · [Architecture](SYSTEM_ARCHITECTURE.md) · [Computed cases](../analysis/outputs/design.json) · [Unit tests](../tests/test_design_checks.py)

The workstation design specifies how to identify a rack, select a grasp and confirm a transfer before updating inventory. The model uses illustrative dimensions, loads, support thresholds and event durations. Physical trials are pending.

| ID | Requirement | Assumption or target | Calculation or verification method | Status |
|---|---|---|---|---|
| R01 | Deliver the requested rack | Fixed arm, stationary rack | Match requested and docked IDs. Inject an incorrect ID and check that the arm stays idle. | Cell test planned |
| R02 | Find a clear approach | 950 mm reach, 10 mm clearance reserve | [20 candidates](../analysis/outputs/reach.csv). Require nonnegative radial, side, vertical and blocker margins. | 6 feasible in tool model |
| R03 | Recover the target surface | 80% depth or 70% stereo support, material override | [Five routes](../analysis/outputs/routing.csv). Test equality at each threshold and reject weak stereo evidence. | Decision logic tested |
| R04 | Select a tool | 15–85 mm jaws, 40 mm cup, 2× load factor | [Six loads](../analysis/outputs/grasp.csv). Check aperture, force, seal, shear, peel and wrist margins. | Static bounds calculated |
| R05 | Limit deformation | Supported pouch patch ≥90%, no pinch | Compare 95% flat and 50% creased cases. Measure slip, leakage and damage during lift. | Suction and hold branches tested. Physical tests planned |
| R06 | Recover within budget | Two retries and one authorised relocation | [Eight traces](../analysis/outputs/recovery.csv). Trigger tactile loss, vacuum loss, obstruction and exhaustion. | Maximum 8 s under assumed costs |
| R07 | Verify before posting | Confirmed transfer required | Check commit flag on confirmation and handoff. Replay a duplicate task and reconcile both slots on a test inventory service. | Duplicate, conflicting and unverified transfers tested in memory. Service integration pending |
| R08 | Task success | ≥99% of all attempted tasks | Divide successful tasks by all attempts at the task level. Include incorrect, incomplete, damaged and assisted outcomes as failures. | Hardware target |
| R09 | Station time | Mean ≤4 s per item | Sum elapsed station seconds over all terminal tasks and divide by their count. Include failed jobs. | Hardware target |
| R10 | Continuous orders | Same order and putaway list across versions | Record rack travel, dock time, station work, handoffs and return. Compare total elapsed time per rack. | Integrated trial planned |

## Trial protocol

1. **Freeze the task list.** Split multi-item orders into one timed task per item. Record rack, tier, target variant, quantity, destination, material, mass, adjacent items and permitted temporary slots. Repeat the same list for baseline, angled entry, surface recovery, dual tools and feedback recovery.
2. **Start the station clock** when the rack has stopped and the station accepts the item task. Include imaging, planning, motion, tool changes, verification, retries and any obstacle moves. Stop after withdrawal and confirmation or the terminal failure response. Log AGV delivery and return separately.
3. **Count each task once.** A successful task has the correct item, variant, quantity and destination with stable, undamaged placement. A retry belongs to its original task. Retain failed traces and manual interventions in the denominator.
4. **Check each boundary.** Measure rack registration error, tool dimensions and pose error against the 10 mm allowance. Compare reconstructed surfaces with reference geometry. Vary the load offset, contact area and pouch fill while logging force and pressure. Verify that lost contact invalidates the old plan.
5. **Publish denominators with outcomes.** List successes, attempts, damage, interventions, mean station time and whole-rack elapsed time per configuration. Keep unmatched cases separate and attach the task log to each result.

## Reproduction checks

The [runner](../analysis/run_design_verification.py) writes 39 rows across four CSVs and mirrors them in JSON. Use absolute differences below 0.01 mm, 0.01 N and 0.001 N·m when comparing rounded examples to raw values. These are rounding tolerances. The pass conditions operate on unrounded margins.

## Planner benchmark

Each of the 25 [scenes](../src/graspx/planner.py) specifies a tier, package span, mass, seal fraction and eccentricity. A front bin, permission to move it, depth coverage, stereo support after re-imaging and test-lift events vary independently. A fresh station and an empty temporary slot start each outbound task. Running all five versions yields [125 records](../analysis/outputs/task_traces.json).

| Version | Decision added | Newly completed SKUs | Total |
|---|---|---|---|
| I0 | Straight insertion, RGB-D and jaws | A1, A2, B1 | 3/25 |
| I1 | Search five yaw angles with the loaded radius | A3, B2 | 5/25 |
| I2 | Use stereo support for poor depth, clear walls and glare | B3, D1, D2, E1 | 9/25 |
| I3 | Evaluate the suction patch if the jaws fail | B4, C1, C2, D3, E2 | 14/25 |
| I4 | Reobserve, relocate with permission and retry | A4, A5, C3, C4, D4, E3, E4 | 21/25 |

The scorer applies the same surface, clearance and load tests to every version. I0 attempts only zero yaw. I1 onwards test zero first, then increasing absolute yaw with negative angles first in a tie. A task counts once when the target transfer appears in the journal. Moving a front bin alone earns no credit. B5 fails the moment check, C5 lacks a sufficient seal, D5 exceeds the reach limit and E5 has no relocation approval.

The [summary](../analysis/outputs/iteration_ablation.csv) reports the mean modelled duration across all terminal outcomes. Early handoffs still consume the base 3.0 s. Dividing 3,600 by that mean gives terminal tasks per hour. Multiplying by the completed fraction gives simulated transfers per hour for the same mix. Field estimates require measured task frequencies and downtime.

## Cost assumptions

For a 4 s cycle and 250 operating days of eight hours per shift, scheduled capacity reaches 3.6 million tasks with two shifts or 5.4 million with three. The [cash-flow model](../src/graspx/economics.py) treats displaced labor as an independent input. At £35,000 per shift per year and full displacement, the following bounds pair low investment with low operating costs and high investment with high operating costs.

| Shifts | Annual labor saved | Annual operating cost | Investment | Annual net savings | Simple payback |
|---|---|---|---|---|---|
| 2 | £70,000 | £10,000–20,000 | £150,000–200,000 | £50,000–60,000 | 2.50–4.00 years |
| 3 | £105,000 | £10,000–20,000 | £150,000–200,000 | £85,000–95,000 | 1.58–2.35 years |

A nonpositive saving returns a null payback period. The model excludes financing, resale value and discounting. Adjust the labor fraction for manual interventions and retained staffing.

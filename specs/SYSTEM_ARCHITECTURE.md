# GraspX workstation architecture

[简体中文](../README.md) · [Project overview](../README.en.md) · [Verification matrix](REQUIREMENTS_AND_VERIFICATION_MATRIX.md) · [Print figure](../media/fig1_workstation_architecture_and_duplex_flow_en.svg)

The automated guided vehicle (AGV) brings an entire rack to the cell. The arm works from a fixed base. A change in docking pose therefore changes the approach to every item on the rack.

![Workstation and inventory flow](../media/fig1_workstation_architecture_and_duplex_flow_en.png)

## Loaded withdrawal and placement

At shoulder height, the 25 mm tool clears the front bin by 20 mm at 30°. For E3, a 110 mm container, the loaded radius increases to 55 mm. The same route misses the required clearance by 10 mm. The controller checks permission and reserves the temporary slot before relocating the bin. A fresh view then permits straight insertion.

The suction cup loses pressure on the first test lift. After re-imaging and a second lift the controller transfers E3 to the order container. Release, withdrawal and visual confirmation precede the source decrement. The [trace](../analysis/outputs/task_traces.json) records the bin move separately from the target transfer.

For replenishment, the pick starts at the inbound buffer. The destination check covers free volume, stable support and space to withdraw the tool. Putaway increments the destination by one. A rearrangement records both slot changes while preserving the total across all locations. A temporary placement remains traceable if the original task ends in a handoff.

## Proposed interfaces

| Owner | Sends | Receiver action |
|---|---|---|
| Warehouse management system | Task ID, operation, variant, count, rack, source and destination | Station checks the rack and reserves the destination |
| AGV controller | Dock status and rack ID | Station enables acquisition while docked and releases the rack after arm withdrawal |
| Vision | Frame ID, target mask, surface support, pose in arm-base mm | Planner discards stale poses after movement and tests approach directions |
| Planner | Tool, contact pose, entry and exit paths, grip or vacuum setpoint | Arm controller executes a test lift before transport |
| Tool controller | Finger force in N, slip event or pressure difference in kPa | Supervisor stops the transfer on loss of contact |
| Supervisor | Task ID, verified slot changes or failure reason | Inventory service applies each confirmed transfer once and rejects duplicate acknowledgements |

**Energy paths.** The proposed AGV battery feeds traction and docking. The station supply feeds arm drives and the vacuum source. Regulated control power feeds cameras, tool sensors and compute. The vacuum line runs through a valve to the cup, with pressure sensed at the tool. Supply sizing, stopping behavior on power loss and dock interlocks require hardware validation.

## Four design decisions

### 1 · Find a path into the bay

In the [geometry model](../src/graspx/kinematics.py), the shoulder is the origin. Depth increases into the rack, lateral displacement is zero at the target and height is measured from the shoulder. The opening is 480 × 320 mm. Its face lies at 500 mm and the target at 800 mm. A 25 mm tool radius and 10 mm clearance reserve leave 205 mm on either side of the centreline.

- The largest entry yaw is atan(205 / 300), about 34.35°. At 30°, the lateral displacement at the face is 173.21 mm, leaving 31.79 mm. Vertical clearance is 125 mm.
- The blocking cylinder sits 200 mm in front of the target. The perpendicular gap to the path is 200 sin(|yaw|) mm. Subtracting 45 + 25 + 10 mm gives −80 mm head-on and +20 mm at 30°.
- Required reach is the larger shoulder distance at the two ends of the insertion segment. At +800 mm height the target alone requires 1,131.37 mm. A 950 mm arm would need a different rack or base height.

The batch planner uses the larger of the tool radius and half the package width along the loaded segment. This coaxial approximation omits protrusions and rotations. Hardware planning still requires joint limits, arm-link collision checks and the actual package mesh.

### 2 · Choose the surface estimate

The [router](../src/graspx/optics.py) takes the fraction of target-mask pixels supported by each sensor as input. A diffuse target with at least 80% valid depth uses an RGB-D point cloud. Clear, reflective or poorly covered targets use RGB plus stereo IR when stereo support reaches 70%. Lower support requests another view. A clear wall can yield dense depth from the background, so material class takes priority over depth coverage.

### 3 · Test the contact under load

The [contact model](../src/graspx/mechanics.py) assumes a side lift with gravity in shear, 1 m/s² normal pull and a load factor of two. For mass m in kg, factored shear is 2mg and normal demand is 2m newtons. Their resultant acts at a 100 mm wrist lever with a 2 N·m budget.

| Contact | Eligibility and limiting loads |
|---|---|
| Parallel jaws | Rigid opposing faces 15–85 mm apart. Two 18 N fingers at friction coefficient 0.5 allow 18 N tangential load. Prefer jaws when both tools pass. |
| Vacuum | A 40 mm cup at 50 kPa develops force F = pressure × effective area. A continuous rim needs at least 60% effective area. Compare F with normal demand, 0.5F with shear and F × 0.01 m with the gravity moment about the patch. |
| Pouch | Exclude opposing compression. Require a supported patch with at least 90% effective area and verify the seal again after lift. A broken rim gives zero effective area. |

At 80% coverage the cup develops 50.27 N. Moving the 0.8 kg load centre from 10 to 40 mm changes the peel margin from +0.346 to −0.125 N·m with identical vacuum. The controller holds the second item for a different contact. Bench tests must establish the coupled slip and peel boundary, packaging damage limits and actual wrist allowance after tool mass.

### 4 · Bound recovery cost

The [event model](../src/graspx/recovery.py) starts with a 3 s station cycle. Each retry adds 0.5 s for another view and plan plus 1.5 s for execution. One authorised relocation with rescan costs 1 s. The maximum modelled cycle is 8 s. A second obstruction after relocation, missing permission or a third failed attempt ends in handoff without a target inventory change.

For a batch, mean seconds per item equal **3 + 2 × mean retries + mean relocations**. Meeting a 4 s mean leaves one second per item for recovery. If one fifth of tasks each need a relocation, the remaining allowance is 0.4 retries per task on average. The reciprocal cycle rate counts terminal jobs including handoffs. Measuring successful transfers per hour requires trial outcomes.

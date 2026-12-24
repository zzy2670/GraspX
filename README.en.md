# GraspX · Rack-to-arm picking and replenishment

[简体中文](README.md) · [Workstation demo](https://zzy2670.github.io/GraspX/en.html) · [Architecture](specs/SYSTEM_ARCHITECTURE.md) · [Verification matrix](specs/REQUIREMENTS_AND_VERIFICATION_MATRIX.md)

GraspX models a warehouse station where an automated guided vehicle (AGV) delivers an entire rack to a fixed robot arm. The workstation design and Python package cover shelf access, surface reconstruction for clear and reflective items, gripper loads and the time spent recovering from a failed pick.

[![Station animation · approach, test lift and retry](media/hero_walkthrough_en.gif)](media/demo_en.mp4)

The 39 design cases isolate geometry, sensing, contact and recovery decisions. A separate simulation compares the baseline and four planner revisions on the same 25 SKUs. Physical bench trials will measure slip, seal failure and cycle time.

## Workstation layout and material flow

The warehouse management system splits each order into single-item requests. Each request identifies the order, SKU, variant, rack, source and destination. After docking, the station checks the rack ID and pose, then expresses the observed bay and item positions in the arm base frame.

![Fig. 1 · Fixed arm, mobile rack and transfer directions](media/fig1_workstation_architecture_and_duplex_flow_en.png)

The inbound buffer holds new stock and returns. The outbound area assigns a tote to each order. Temporary slots have separate addresses so that a displaced item can be located after an interruption.

| Request | Transfer | Inventory after confirmation |
| --- | --- | --- |
| `outbound_pick` | Source bay → order tote | Debit the source and record the item in the tote |
| `inbound_replenish` | Inbound buffer → assigned bay | Credit the destination by one |
| `slot_rearrange` | Source bay → new or temporary slot | Transfer one unit between slots, preserving the total |

### Outbound picking

Package markings, dimensions and barcodes distinguish adjacent variants. The planner checks access for the empty tool and clearance for loaded withdrawal. After a test lift, the station checks that the arm holds one item of the requested variant before moving it to the order tote.

### Putaway, returns and rearrangement

Putaway starts with a check of free volume and support at the destination. The arm enters with the item and withdraws empty. A package may fit while the open fingers still strike the divider, so the placement pose must leave room for release.

Once the tool clears the bay, a fresh image confirms that the item rests at the intended location. The inventory service records each order line transfer once. Before releasing the rack, the station checks temporary slots and verifies that the arm is clear.

## Five SKU classes and four planner revisions

Each class contains five SKUs with a common handling constraint. The first letter of the identifier denotes the class. Even within a material class, width, mass, eccentricity and occlusion can change the outcome.

| Class | Examples | Main constraint |
| --- | --- | --- |
| A1–A5 | Cartons and rigid bottles or cans | Jaw span and friction capacity |
| B1–B5 | Irregular vessels and mugs | Protrusions and off-centre contact |
| C1–C5 | Flexible pouches | Compression damage and creases across the seal |
| D1–D5 | Specular metal or glassware | Highlights disrupt depth and stereo correspondence |
| E1–E5 | Clear plastic or glass containers | Depth returns from behind the container |

![Fig. 6 · SKU classes and completed tasks by revision](media/fig6_sku_taxonomy_and_four_iterations_en.png)

### Planner changes

**I0 · Open loop.** The baseline uses RGB-D depth and one jaw grasp. A failed first attempt ends the task.

**I1 · Clearance.** The planner compares approach angles and excludes paths that intersect the front bin or the bay edges during entry or withdrawal.

**I2 · Active stereo IR.** Surface class and pixel support inside the target mask determine the source of the surface estimate.

**I3 · Tool selection.** The planner evaluates suction for wide rigid items and flexible pouches, checking each load margin separately.

**I4 · Recovery.** Incomplete observations trigger another view. A blocked path requires permission and a free temporary slot before relocation. The station locates the target again after a scene change.

### Cumulative ablation on 25 SKUs

Columns A–E count completions out of five per class. Coverage uses all 25 tasks as the denominator. Each additional completion contributes four percentage points.

| Revision | A | B | C | D | E | Completed | Coverage |
| --- | --- | --- | --- | --- | --- | --- | --- |
| I0 | 2 | 1 | 0 | 0 | 0 | 3/25 | 12% |
| I1 | 3 | 2 | 0 | 0 | 0 | 5/25 | 20% |
| I2 | 3 | 3 | 0 | 2 | 1 | 9/25 | 36% |
| I3 | 3 | 4 | 2 | 3 | 2 | 14/25 | 56% |
| I4 | 5 | 4 | 4 | 4 | 4 | 21/25 | 84% |

I4 adds seven completions on A4, A5, C3, C4, D4, E3 and E4. Four tasks remain unresolved. B5 exceeds the peel limit, C5 lacks a sufficient seal, D5 sits beyond reach and E5 lacks permission to relocate the blocker.

All runs use the same item locations, package parameters and scripted faults. The 84% coverage for I4 describes this synthetic set. Production success rates require physical trials.

## Shelf reach and swept clearance

The four bay centres lie at −400, 0, +400 and +800 mm relative to the shoulder. The rack face is 500 mm forward of the shoulder and the target sits 300 mm behind the face on the centreline. The opening measures 480 × 320 mm. Radial reach is limited to 950 mm.

![Fig. 2 · Radial reach and clearance past the front bin](media/fig2_shelf_reach_and_yaw_envelope_en.png)

### Straight-line approach

Yaw θ is measured from the rack normal. The front bin centre lies 200 mm ahead of the target. Its perpendicular distance to the tool axis is 200 sin|θ|. Clearance subtracts the 45 mm bin radius, 25 mm tool radius and 10 mm reserve.

$$C_{\mathrm{bin}}=200\sin|\theta|-r_{\mathrm{bin}}-r_{\mathrm{tool}}-\delta_{\mathrm{safe}}=200\sin|\theta|-80\quad(\mathrm{mm})$$

Lateral displacement at the opening is 300 tan|θ|. The side margin is 205 − 300 tan|θ| and vertical clearance is 160 − 25 − 10 = 125 mm. The walls allow up to 34.35° of yaw in either direction. Clearing the bin requires at least 23.58°.

The largest shoulder distance on a straight segment occurs at an endpoint. Subtract the larger of the two endpoint distances from 950 mm to obtain the radial margin. The target is farther away at all five sampled angles.

$$C_{\mathrm{reach}}=950-\sqrt{z^2+\max(800^2,500^2+(300\tan|\theta|)^2)}\quad(\mathrm{mm})$$

### Twenty candidates across four tiers

Lengths are in mm and angles in degrees. Each row uses a 25 mm tool radius. The planner retains a direction only if all four clearances are nonnegative.

| Height | Yaw | Reach margin | Side | Vertical | Bin gap | Feasible |
| --- | --- | --- | --- | --- | --- | --- |
| -400 | -30 | +55.57 | +31.79 | +125.00 | +20.00 | Yes |
| -400 | -15 | +55.57 | +124.62 | +125.00 | −28.24 | No |
| -400 | 0 | +55.57 | +205.00 | +125.00 | −80.00 | No |
| -400 | 15 | +55.57 | +124.62 | +125.00 | −28.24 | No |
| -400 | 30 | +55.57 | +31.79 | +125.00 | +20.00 | Yes |
| 0 | -30 | +150.00 | +31.79 | +125.00 | +20.00 | Yes |
| 0 | -15 | +150.00 | +124.62 | +125.00 | −28.24 | No |
| 0 | 0 | +150.00 | +205.00 | +125.00 | −80.00 | No |
| 0 | 15 | +150.00 | +124.62 | +125.00 | −28.24 | No |
| 0 | 30 | +150.00 | +31.79 | +125.00 | +20.00 | Yes |
| 400 | -30 | +55.57 | +31.79 | +125.00 | +20.00 | Yes |
| 400 | -15 | +55.57 | +124.62 | +125.00 | −28.24 | No |
| 400 | 0 | +55.57 | +205.00 | +125.00 | −80.00 | No |
| 400 | 15 | +55.57 | +124.62 | +125.00 | −28.24 | No |
| 400 | 30 | +55.57 | +31.79 | +125.00 | +20.00 | Yes |
| 800 | -30 | −181.37 | +31.79 | +125.00 | +20.00 | No |
| 800 | -15 | −181.37 | +124.62 | +125.00 | −28.24 | No |
| 800 | 0 | −181.37 | +205.00 | +125.00 | −80.00 | No |
| 800 | 15 | −181.37 | +124.62 | +125.00 | −28.24 | No |
| 800 | 30 | −181.37 | +31.79 | +125.00 | +20.00 | No |

The lower three tiers each admit ±30°, giving six feasible paths. The top tier requires 1,131.37 mm of reach, a deficit of 181.37 mm even with a clear approach. Raising the base changes all four relative heights and requires a new sweep.

During loaded withdrawal the item can extend beyond the tool envelope. Handles and sagging pouches need a second check against the passage. Joint limits and link collisions require a full robot trajectory check.

## Surface estimation for transparent and reflective items

Both ratios use the full target mask as their denominator. Depth coverage counts pixels with a valid RGB-D return. Stereo support counts pixels with a correspondence between the left and right active infrared images.

![Fig. 3 · Routing by depth coverage and stereo support](media/fig3_optical_routing_phase_diagram_en.png)

For a diffuse surface with at least 80% valid depth, the planner uses the RGB-D point cloud directly. Otherwise it checks stereo support. At 70% or above, RGB contours and active stereo IR provide the surface estimate. Below that threshold the station changes illumination and captures a new view.

### Five target masks

| Surface | Valid depth | Stereo support | Decision |
| --- | --- | --- | --- |
| Diffuse | 90% | 50% | RGB-D point cloud |
| Diffuse | 60% | 80% | RGB + stereo-IR reconstruction |
| Transparent | 95% | 80% | RGB + stereo-IR reconstruction |
| Specular | 90% | 75% | RGB + stereo-IR reconstruction |
| Transparent | 20% | 40% | re-image |

In the third case, 95% of the clear container mask has valid depth. Some returns may lie behind the container. Fitting the wall to those points could drive the cup past the actual contact surface. Stereo support reaches 80%, so the planner requests stereo reconstruction.

The final case needs another observation. A fresh mask and support estimate replace the previous contact geometry whenever the scene changes.

## Contact limits for parallel jaws and vacuum cups

For a side pick, gravity acts along the contact surface and withdrawal acceleration acts normal to it. The six cases use g = 9.81 m/s², a normal acceleration of 1.0 m/s², zero vertical acceleration a and a load factor of two.

![Fig. 4 · Jaw friction, cup seal and eccentric loading](media/fig4_jaw_vs_suction_contact_mechanics_en.png)

### Rigid parts between parallel jaws

The jaws need stable opposing faces 15–85 mm apart. Each finger applies 18 N normal force. A friction coefficient of 0.5 gives 18 N of combined friction. With the factored resultant load, the jaw payload ceiling is 0.913 kg.

$$m_{\mathrm{jaw}}=\frac{2\times0.5\times18}{2\sqrt{9.81^2+1.0^2}}\quad(\mathrm{kg})$$

Closing the jaws can deform a pouch and redistribute its contents. The model excludes pouches from jaw grasping. For rigid items it prefers the jaws when both tools qualify.

### Cup seal, shear and peel

The Ø40 mm cup has radius R = 0.020 m. At a pressure difference Δp of 50 kPa, a continuous rim gives suction force F = Δp πR²η, where η is the effective seal fraction. Rigid items require at least 60% and pouches at least 90%. A broken rim sets effective area to zero.

Suction must resist the normal pull, while friction of 0.5F must carry the vertical shear load. With offset e measured in metres, the peel check applies the load factor to the required moment.

$$M_{\mathrm{peel}}=m(g+a)e,\qquad \Delta M=FR/2-2M_{\mathrm{peel}}$$

At an 80% seal the cup generates 50.27 N. For a 0.8 kg container, increasing offset from 10 to 40 mm reduces the peel margin from +0.346 to −0.125 N·m. Contact closer to the mass centre reduces the moment demand.

![Peel under eccentric loading and retry timing](media/mechanics_and_recovery_loop_en.gif)

### Six contact and wrist load cases

The wrist model uses a 100 mm lever arm and a 2.0 N·m torque limit. Peel margins refer to the cup. Wrist margins apply to both tools.

| Item | kg | Width mm | Seal | Offset mm | Peel N·m | Wrist N·m | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Carton | 0.6 | 60 | 40% | 10 | +0.134 | +0.817 | jaw |
| Clear Container | 0.8 | 110 | 80% | 10 | +0.346 | +0.422 | suction |
| Flat Pouch | 0.4 | 65 | 95% | 10 | +0.518 | +1.211 | suction |
| Creased Pouch | 0.4 | 65 | 50% | 10 | +0.236 | +1.211 | hold |
| Offset Bin | 0.8 | 110 | 80% | 40 | −0.125 | +0.422 | hold |
| Heavy Bin | 1.2 | 110 | 100% | 10 | +0.393 | −0.367 | hold |

The last three cases fail on seal area, peel and wrist torque respectively. Both moment margins are positive for the creased pouch, but only half of the area seals. The heavy bin exceeds the wrist limit even at full seal.

## Recovery limits and station cycle time

Slip, lost fingertip contact or a drop in vacuum aborts transport during the test lift. The station locates the item again and replans the contact and path from the new observation. Each task allows up to two retries.

A blocking item can move once, subject to approval and an available temporary slot. The station records that location and rescans the bay. A second obstruction or exhausted retry budget transfers the task to an operator. The temporary placement stays on record and the target inventory remains unchanged.

![Fig. 5 · Test-lift feedback, recovery actions and equivalent rates](media/fig5_bounded_recovery_and_station_throughput_en.png)

### Eight event sequences

The base cycle takes 3.0 s. Each retry adds 2.0 s, comprising 0.5 s for imaging and planning and 1.5 s for execution. Approved relocation and rescanning add 1.0 s. Confirmation includes placement, withdrawal and visual verification.

| Events | Retries | Moves | Cycle s | Jobs/h | Target record |
| --- | --- | --- | --- | --- | --- |
| First attempt confirmed | 0 | 0 | 3.0 | 1,200 | Updated |
| Vacuum loss → confirmed | 1 | 0 | 5.0 | 720 | Updated |
| Contact loss → vacuum loss → confirmed | 2 | 0 | 7.0 | 514.3 | Updated |
| Blocked → relocate → confirmed | 1 | 1 | 6.0 | 600 | Updated |
| Vacuum loss → blocked → relocate → confirmed | 2 | 1 | 8.0 | 450 | Updated |
| Blocked, no permission | 0 | 0 | 3.0 | 1,200 | Handoff, unchanged |
| Blocked again after relocation | 1 | 1 | 6.0 | 600 | Handoff, unchanged |
| Vacuum loss three times | 2 | 0 | 7.0 | 514.3 | Handoff, unchanged |

For r retries and b relocations, cycle time T = 3.0 + 2.0r + 1.0b seconds. Dividing 3,600 by T gives 1,200 jobs/h on a first-attempt success and 450 jobs/h for the 8.0 s cycle with two retries and one relocation.

The equivalent rate includes handoffs. For outbound throughput, divide confirmed picks by total station hours. Timing starts when the rack is stationary and the station accepts the task. It ends at confirmation or handoff. AGV travel is timed separately.

Bench targets are at least 99% task success and a mean cycle of at most 4.0 s. If one in five tasks requires a relocation, the mean relocation cost is 0.2 s. That leaves 0.8 s for recovery, or 0.4 retries per task on average.

## Simple payback for two and three shifts

The example assumes eight hours per shift, 250 days a year and a 4.0 s mean cycle. Each shift offsets one full-time position at an annual cost of £35,000. The station costs £175,000 up front and adds £15,000 in annual operating costs.

| Shifts | Jobs/year | Labour savings/year | Net savings/year | Payback |
| --- | --- | --- | --- | --- |
| 2 | 3,600,000 | £70,000 | £55,000 | 3.18 years |
| 3 | 5,400,000 | £105,000 | £90,000 | 1.94 years |

Annual capacity equals scheduled hours times 900 jobs/h. Multiply the number of shifts by the fraction of a position displaced per shift and its annual cost, then subtract annual operating costs. Simple payback divides capital expenditure by net annual savings. The model returns `null` for nonpositive savings.

If each of two shifts offsets only half a position, net savings fall to £20,000 and payback extends to 8.75 years. Shift count and labour offset can be varied independently.

## Case files and command-line reproduction

Run the following commands from the repository root with Python 3.10 or later. The core calculations use only the standard library.

```sh
python -m pip install -e .
graspx verify
graspx plan --sku E3 --tier 2
graspx plan --sku A1 --tier 1 --task inbound_replenish
graspx plan --sku B1 --tier 2 --task slot_rearrange
graspx payback --shifts 2
graspx payback --shifts 3
graspx payback --shifts 2 --annual-labor 35000 --offset 0.5 --capex 175000 --opex 15000 --cycle 4
```

Tier numbers run from 1 at the bottom to 4 at the top. Omit `--tier` to use the benchmark location. Select a planner with `--iteration 0` through `--iteration 4`. The default is I4.

### Execution trace for clear container E3

E3 is 110 mm wide and sits on tier 2. The loaded envelope uses the larger of the tool radius and half the item width. At 30°, the empty tool clears the bin by 20 mm. With a loaded radius of 55 mm the gap falls to −10 mm, requiring relocation.

After approved relocation the arm approaches at 0°. The first test lift loses vacuum. The second retry completes the transfer in a total cycle of 8.0 s. The `attempts` array reports sensing, yaw, tool and outcome. The `transfers` array records the bin move and outbound pick separately.

### Results and data files

The `graspx verify` command checks 39 expected outcomes and runs five configurations on the same 25 SKUs. It writes to `analysis/outputs/` by default. Use `--out` to choose another directory.

| Result | Count | File |
| --- | --- | --- |
| Shelf access | 20 | [reach.csv](analysis/outputs/reach.csv) |
| Surface routing | 5 | [routing.csv](analysis/outputs/routing.csv) |
| Contact loads | 6 | [grasp.csv](analysis/outputs/grasp.csv) |
| Recovery | 8 | [recovery.csv](analysis/outputs/recovery.csv) |
| All design cases | 39 | [design.json](analysis/outputs/design.json) |
| Class counts | 5 | [iteration_ablation.csv](analysis/outputs/iteration_ablation.csv) |
| Iteration summaries | 5 | [iteration_ablation.json](analysis/outputs/iteration_ablation.json) |
| Individual task traces | 125 | [task_traces.json](analysis/outputs/task_traces.json) |

### Package and specifications

```text
GraspX/
├── pyproject.toml
├── src/graspx/
│   ├── __init__.py
│   ├── models.py
│   ├── kinematics.py
│   ├── optics.py
│   ├── mechanics.py
│   ├── recovery.py
│   ├── planner.py
│   ├── economics.py
│   ├── verification.py
│   └── cli.py
├── analysis/
│   ├── shelf_kinematics.py
│   ├── modality_routing.py
│   ├── end_effector_envelope.py
│   ├── run_design_verification.py
│   └── outputs/
├── specs/
│   ├── SYSTEM_ARCHITECTURE.md
│   └── REQUIREMENTS_AND_VERIFICATION_MATRIX.md
├── scripts/
│   ├── art/
│   ├── build_publication_figures.py
│   └── verify_repo.py
├── tools/
│   └── render_walkthrough.py
├── tests/
│   ├── test_design_checks.py
│   ├── test_physics.py
│   └── test_station.py
├── media/
└── docs/
    ├── index.html
    ├── en.html
    └── media/
```

Workstation and tool parameters live in `models.py`. Edit `BENCHMARK` in `planner.py` to vary item properties or fault sequences. The original `analysis/run_design_verification.py` entry point and the CLI share the same calculations.

### Tests, figures and animation builds

Media builds use NumPy, Matplotlib, Pillow, FFmpeg, Microsoft YaHei and Arial. Repository checks also need Git and ffprobe. Place the executables on PATH before running the following commands.

```sh
python -m pip install -e ".[media]"
python analysis/run_design_verification.py
python -m unittest discover -s tests
python scripts/build_publication_figures.py
python tools/render_walkthrough.py
python scripts/verify_repo.py
```

The figure builder exports PNG and SVG. The animation script produces GIF and MP4 files in both languages. Each builder writes to `media/` and mirrors its output in `docs/media/`.

zzy2670 · [MIT](LICENSE)

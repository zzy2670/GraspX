"""Render bilingual plates from the same functions used by the case explorer."""

import sys
import shutil
from pathlib import Path
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "src"))
from run_design_verification import cases
from end_effector_envelope import capacities, G

N, S, T, A, D, M, L, B = (
    "#1B365D",
    "#3B6E8C",
    "#0F766E",
    "#B45309",
    "#334155",
    "#64748B",
    "#F8FAFC",
    "#CBD5E1",
)
data = cases()
stems = [
    "workstation_architecture_and_duplex_flow",
    "shelf_reach_and_yaw_envelope",
    "optical_routing_phase_diagram",
    "jaw_vs_suction_contact_mechanics",
    "bounded_recovery_and_station_throughput",
    "sku_taxonomy_and_four_iterations",
]


def tr(zh, en):
    return zh if lang == "zh" else en


def label(x, y, s, c=N, size=12):
    fig.text(x, y, s, ha="center", va="center", fontsize=size, color=c, weight="bold")


def plate(a, b, split=0.45):
    global fig
    fig = plt.figure(figsize=(13, 5.7))
    for x, title in [(split / 2, "(a)  " + a), ((1 + split) / 2, "(b)  " + b)]:
        label(x, 0.935, title, N, 15)
    fig.add_artist(plt.Line2D([split] * 2, [0.06, 0.88], color=B, lw=1, ls="--"))


def art(n, x, y, w, h):
    ax = fig.add_axes([x, y, w, h])
    ax.imshow(plt.imread(ROOT / "scripts/art" / f"{n}.png"))
    ax.axis("off")


def flow(points, c=N):
    ax = fig.add_axes([0, 0, 1, 1], frameon=False)
    ax.axis("off")
    x, y = zip(*points)
    ax.plot(x, y, color=c, lw=1.5, transform=ax.transAxes)
    ax.annotate(
        "",
        points[-1],
        points[-2],
        xycoords="axes fraction",
        arrowprops=dict(
            arrowstyle="-|>", color=c, lw=1.5, mutation_scale=14, shrinkB=0
        ),
    )


def node(x, y, w, s, c=N):
    fig.add_artist(Rectangle((x - w / 2, y - 0.05), w, 0.1, fc=L, ec=c, lw=1.4))
    label(x, y, s, c, 11)


def station():
    global fig
    fig = plt.figure(figsize=(13, 6.4))
    label(
        0.5,
        0.95,
        tr("(a)  整架到站与双向转运", "(a)  Rack docking and bidirectional transfer"),
        N,
        15,
    )
    art("cell", 0.01, 0.49, 0.35, 0.4)
    for i, s in enumerate(
        tr(
            ["整架锁定", "订单出库", "补货上架", "确认放置"],
            ["Dock rack", "Pick order", "Restock shelf", "Verify placement"],
        )
    ):
        x = 0.367 + i * 0.158
        art(i, x, 0.555, 0.149, 0.32)
        label(x + 0.074, 0.51, f"{i+1}   {s}", N, 11)
    fig.add_artist(plt.Line2D([0.025, 0.975], [0.445] * 2, color=B, ls="--"))
    label(
        0.5,
        0.385,
        tr("(b)  接触校核与库存更新", "(b)  Contact checks and inventory updates"),
        N,
        15,
    )
    for i, s in enumerate(
        tr(
            [
                "货架定位锁定",
                "表面光学路由",
                "偏航与净距校核",
                "夹持或吸附",
                "试抬与有界恢复",
                "确认放置后\n更新库存",
            ],
            [
                "Lock rack",
                "Route sensing",
                "Check yaw",
                "Grip or suction",
                "Lift and recover",
                "Verify placement\nUpdate inventory",
            ],
        )
    ):
        x = 0.09 + 0.164 * i
        node(x, 0.25, 0.137, s, T if i == 5 else N)
        if i:
            flow([(x - 0.095, 0.25), (x - 0.069, 0.25)])
    flow([(0.746, 0.2), (0.746, 0.09), (0.254, 0.09), (0.254, 0.2)], T)
    label(
        0.5,
        0.135,
        tr("掉压或滑移后重新成像", "Re-image after pressure loss or slip"),
        T,
        10,
    )


def reach():
    plate(
        tr("货架入口扫掠体积", "Shelf entry and swept volume"),
        tr("最小有符号净距 (mm)", "Minimum signed clearance (mm)"),
    )
    art("bay", 0.03, 0.28, 0.39, 0.59)
    label(0.225, 0.235, "0°   −80.0 mm        /        ±30°   +20.0 mm")
    label(
        0.225,
        0.155,
        tr("安全预留 10 mm   ·   臂展 950 mm", "Reserve 10 mm   ·   Reach 950 mm"),
        S,
    )
    label(
        0.225,
        0.075,
        tr(
            "顶层 +800 mm   ·   余量 −181.37 mm", "Tier +800 mm   ·   Margin −181.37 mm"
        ),
        A,
    )
    ax = fig.add_axes([0.55, 0.17, 0.42, 0.65])
    z = np.array(
        [
            min(r[k + "_mm"] for k in ["reach", "side", "vertical", "blocker"])
            for r in data["reach"]
        ]
    ).reshape(4, 5)
    for (i, j), v in np.ndenumerate(z):
        ax.add_patch(
            Rectangle(
                (j - 0.5, i - 0.5),
                1,
                1,
                fc=T if v > 0 else "#F9E2CC" if v < -100 else "#FFF4E8",
                ec="white",
                lw=2,
            )
        )
        ax.text(
            j,
            i,
            f"{v:+.2f}" if v < -100 else f"{v:+.1f}",
            ha="center",
            va="center",
            color="white" if v > 0 else D,
            weight="bold",
        )
    for j in (0, 4):
        ax.add_patch(Rectangle((j - 0.48, -0.48), 0.96, 2.96, fill=False, ec=N, lw=2))
    ax.set(
        xlim=(-0.5, 4.5),
        ylim=(-0.5, 3.5),
        xticks=range(5),
        xticklabels=["−30°", "−15°", "0°", "+15°", "+30°"],
        yticks=range(4),
        yticklabels=["−400", "0", "+400", "+800"],
        xlabel=tr("接近偏航角", "Approach yaw"),
        ylabel=tr("层高 (mm)", "Tier height (mm)"),
    )
    ax.spines[:].set_visible(False)


def optics():
    plate(
        tr("表面与深度观测", "Surface and depth returns"),
        tr("目标掩膜内的光学路由", "Routing within the target mask"),
        0.405,
    )
    art("box", 0.015, 0.59, 0.225, 0.28)
    art("pet", 0.264, 0.59, 0.12, 0.28)
    label(0.128, 0.545, tr("漫反射纸盒", "Diffuse carton"))
    label(0.324, 0.545, tr("透明瓶", "Clear PET"))
    art("sensor", 0.04, 0.125, 0.325, 0.38)
    label(
        0.2, 0.075, tr("深度穿透与双目红外重建", "Depth penetration and stereo IR"), T
    )
    for k in range(2):
        ax = fig.add_axes([0.474 + k * 0.271, 0.22, 0.235, 0.53])
        label(
            0.591 + k * 0.271,
            0.82,
            tr(["漫反射", "透明或镜面"], ["Diffuse", "Clear or specular"])[k],
        )
        ax.axhspan(0, 70, color="#FFF1DE")
        ax.axhspan(70, 100, color="#D8F3F0")
        ax.axhline(70, c=T, ls="--")
        if not k:
            ax.axvspan(80, 100, color="#D7E6F4")
            ax.axvline(80, c=N, ls="--")
            ax.text(
                90,
                25,
                "RGB-D",
                rotation=90,
                ha="center",
                va="center",
                color=N,
                weight="bold",
            )
        ax.text(6, 87, tr("双目重建", "Stereo IR"), color=T, weight="bold")
        ax.text(7, 13, tr("补光重成像", "Re-image"), color=A, weight="bold")
        for i, r in enumerate(data["routing"]):
            if (r["surface"] != "diffuse") != k:
                continue
            x, y = r["valid_depth"] * 100, r["stereo_support"] * 100
            ax.scatter(x, y, c=N, s=44)
            ax.annotate(
                "R" + str(i + 1),
                (x, y),
                xytext=[(-8, 7), (-5, 7), (-13, 9), (-27, -7), (6, 2)][i],
                textcoords="offset points",
                color=N,
                weight="bold",
            )
        ax.set(
            xlim=(0, 100),
            ylim=(0, 100),
            xticks=[0, 20, 40, 60, 80, 100],
            yticks=[0, 20, 40, 60, 70, 100],
        )
        if not k:
            ax.set_ylabel(tr("双目红外匹配率 (%)", "Stereo IR support (%)"))
        else:
            ax.set_yticklabels([])
    label(0.729, 0.093, tr("有效深度像素占比 (%)", "Valid depth pixels (%)"))


def contact():
    plate(
        tr("夹持与偏心吸附", "Jaw and eccentric suction loads"),
        tr("载荷包络与力矩裕度", "Payload limits and moment margins"),
        0.4,
    )
    art("contact", 0.013, 0.35, 0.37, 0.52)
    label(
        0.2,
        0.31,
        tr("夹爪载荷上限", "Jaw payload limit") + f" {capacities(1)['jaw_kg']:.3f} kg  (g = {G} m/s²)",
        S,
        10,
    )
    label(
        0.2,
        0.245,
        tr(
            "夹爪开度 15–85 mm   ·   软袋禁夹",
            "Jaw span 15–85 mm   ·   No pouch clamping",
        ),
        N,
        11,
    )
    label(0.2, 0.17, r"$M_{\mathrm{peel}}=m(g+a)e \quad (a=0,\ S=2)$", T, 14)
    label(0.2, 0.08, "G2   +0.346    →    G5   −0.125 N·m", A)
    ax = fig.add_axes([0.49, 0.59, 0.48, 0.255])
    x = np.linspace(0, 1, 201)
    for e, c in zip([10, 25, 40], [T, S, A]):
        ax.plot(
            x * 100, [capacities(v, e)["cup_kg"] for v in x], label=f"{e} mm", c=c, lw=2
        )
    ax.axhline(
        capacities(1)["jaw_kg"], c=N, ls="--", label=tr("夹爪", "Jaw") + f" {capacities(1)['jaw_kg']:.3f} kg"
    )
    ax.set(
        xlim=(0, 100),
        ylim=(0, 1.15),
        ylabel=tr("载荷上限 (kg)", "Payload (kg)"),
        xlabel=tr("有效密封占比 (%)", "Effective seal (%)"),
    )
    ax.legend(
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.34),
        frameon=False,
        fontsize=10,
    )
    ax = fig.add_axes([0.49, 0.095, 0.48, 0.235])
    for j, key in enumerate(["peel", "wrist"]):
        ax.bar(
            np.arange(6) + 0.17 * (2 * j - 1),
            [r[key + "_margin_Nm"] for r in data["grasp"]],
            0.33,
            color=[T, S][j],
            label=tr(["剥离", "腕部"], ["Peel", "Wrist"])[j],
        )
    ax.axhline(0, c=N, lw=1)
    ax.set(
        xticks=range(6),
        xticklabels=["G" + str(i + 1) for i in range(6)],
        ylabel=tr("裕度 (N·m)", "Margin (N·m)"),
    )
    ax.legend(ncol=2, loc="upper right", frameon=False, fontsize=10)


def recovery():
    plate(
        tr("试抬与有界恢复", "Test lift and bounded recovery"),
        tr("周期与等效处理速率", "Cycle time and equivalent rate"),
        0.465,
    )
    art("shift", 0.012, 0.527, 0.21, 0.325)
    for x, y, s, c in [
        (0.336, 0.788, tr("试抬校核", "Test lift"), N),
        (0.336, 0.58, tr("掉压或滑移后重拍", "Re-image on loss"), S),
        (
            0.336,
            0.385,
            tr(
                "获批移障 ≤ 1 次\n记录临时槽位",
                "Approved move ≤ 1\nLog buffer slot",
            ),
            S,
        ),
        (0.116, 0.385, tr("重抓 ≤ 2 次", "Retry ≤ 2"), T),
        (0.116, 0.143, tr("人工接管\n目标库存不变", "Handoff\nTarget unchanged"), A),
    ]:
        node(x, y, 0.19, s, c)
    flow([(0.336, 0.738), (0.336, 0.63)])
    flow([(0.336, 0.53), (0.336, 0.435)])
    flow([(0.241, 0.385), (0.211, 0.385)])
    flow(
        [(0.116, 0.435), (0.116, 0.49), (0.23, 0.49), (0.23, 0.788), (0.241, 0.788)], T
    )
    flow([(0.116, 0.335), (0.116, 0.193)], A)
    label(0.174, 0.268, tr("超限", "Limit"), A, 10)
    flow(
        [(0.431, 0.788), (0.451, 0.788), (0.451, 0.265), (0.336, 0.265), (0.336, 0.24)],
        T,
    )
    label(0.336, 0.21, tr("放置复核通过", "Placement verified"), T)
    label(0.336, 0.132, tr("更新库存", "Update inventory"), T)
    ax = fig.add_axes([0.56, 0.56, 0.406, 0.24])
    ax2 = fig.add_axes([0.56, 0.22, 0.406, 0.24])
    x = np.arange(8)
    for axis, key, c, m in [(ax, "cycle_s", S, "s"), (ax2, "jobs_per_h", T, "o")]:
        values = [r[key] for r in data["recovery"]]
        axis.plot(x, values, c=c, lw=2)
        for j, v in enumerate(values):
            axis.plot(
                j,
                v,
                m,
                mec=c,
                mfc=c if data["recovery"][j]["inventory_commit"] else "white",
                mew=1.6,
                ms=7,
            )
        axis.tick_params(axis="y", colors=c)
    ax.set(
        ylim=(2, 9),
        yticks=[3, 4, 6, 8],
        xticks=x,
        xticklabels=[],
        ylabel=tr("周期 (s)", "Cycle (s)"),
    )
    ax2.set(
        xticks=x,
        xticklabels=[f"C{i+1}" for i in x],
        ylim=(290, 1350),
        yticks=[450, 720, 900, 1200],
        ylabel=tr("等效速率 (件/小时)", "Equivalent rate (items/h)"),
    )
    ax2.axhline(900, ls="--", c=A)
    ax.axhline(4, ls="--", c=A)
    for axis in (ax, ax2):
        axis.axvspan(4.5, 7.3, color=L)
    label(
        0.72,
        0.846,
        tr("目标 4.0 s   ·   900 件/小时", "Target 4.0 s   ·   900 items/h"),
        A,
        11,
    )
    label(
        0.72,
        0.118,
        tr(
            "实心点为库存已更新   ·   空心点为人工接管",
            "Filled marks show inventory updates, open marks handoffs",
        ),
        N,
        11,
    )
    label(
        0.72,
        0.057,
        tr("最长周期", "Longest cycle") + f" {max(r['cycle_s'] for r in data['recovery']):.1f} s   ·   "
        + f"{min(r['jobs_per_h'] for r in data['recovery']):g} " + tr("件/h", "items/h"),
        M,
        10,
    )


def iterations():
    from graspx.planner import ablation

    rows = ablation()
    plate(
        tr("货品难点分级与规划器演进", "Handling difficulty and planner revisions"),
        tr("25 种货品的模拟任务完成情况", "Simulated outcomes for 25 SKUs"),
        0.49,
    )
    art("box", 0.012, 0.58, 0.192, 0.28)
    art("pet", 0.378, 0.58, 0.096, 0.28)
    flow([(0.223, 0.715), (0.36, 0.715)], T)
    label(0.29, 0.79, tr("抓取难度增加", "Increasing"), T, 11)
    label(0.29, 0.65, tr("L1  →  L5", "difficulty"), T, 11)
    label(0.123, 0.51, tr("货品分级", "SKU class"), S)
    label(0.357, 0.51, tr("规划器新增功能", "Planner change"), S)
    classes = tr(
        ["规则纸盒与瓶罐", "异形与带柄器皿", "柔性软袋", "镜面反光件", "透明容器"],
        ["Cartons and cans", "Irregular vessels", "Flexible pouches", "Specular items", "Clear containers"],
    )
    changes = tr(
        ["开环基线", "进出避障", "双目主动红外重建", "夹爪与吸盘切换", "移障与重抓恢复"],
        ["Open loop", "Entry and exit checks", "Active stereo IR", "Jaw or suction", "Relocation and retry"],
    )
    for i in range(5):
        y = 0.43 - i * 0.085
        for x, key, name, color in [(0.03, f"L{i+1}", classes[i], N), (0.26, f"I{i}", changes[i], T)]:
            label(x, y, key, color, 11)
            fig.text(x+0.023, y, name, color=D, fontsize=11, va="center")
            fig.add_artist(plt.Line2D([x-0.012, x+0.206], [y+0.042]*2, color=B, lw=0.8))

    ax = fig.add_axes([0.565, 0.665, 0.404, 0.158])
    coverage = [r["coverage"] for r in rows]
    ax.bar(range(5), coverage, color=T, width=0.63)
    ax.set(xlim=(-0.5, 4.5), ylim=(0, 125), xticks=[], yticks=[0, 50, 100])
    label(0.765, 0.866, tr("任务覆盖率 (%)", "Task coverage (%)"))
    for i, v in enumerate(coverage):
        ax.text(i, v+5, f"{v:g}%", ha="center", weight="bold", color=N)
    label(0.765, 0.594, tr("完成数（每类 5 件）", "Completed tasks (5 per class)"))
    ax = fig.add_axes([0.565, 0.085, 0.404, 0.45])
    ax.set(xlim=(-0.5, 4.5), ylim=(5.5, -0.5), xticks=range(5),
           xticklabels=[f"I{r['iteration']}" for r in rows], yticks=range(6),
           yticklabels=[f"L{i+1}" for i in range(5)] + [tr("合计", "Total")])
    ax.tick_params(length=0, pad=6)
    ax.spines[:].set_visible(False)
    for j, row in enumerate(rows):
        for i, n in enumerate(row["categories"]):
            fill = ["#F1F5F9", "#D7EFED", "#A6DDD5", "#428C8B", "#266B75", N][n]
            ax.add_patch(Rectangle((j-0.5, i-0.5), 1, 1, fc=fill, ec="white", lw=2))
            ax.text(j, i, str(n), ha="center", va="center", color="white" if n>=3 else N, weight="bold")
        ax.text(j, 5, f"{row['completed']}/25", ha="center", va="center", color=N, weight="bold")


if __name__ == "__main__":
    mpl.rcParams.update(
        {
            "svg.hashsalt": "GraspX",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": B,
            "text.color": N,
            "axes.labelcolor": N,
            "xtick.color": D,
            "ytick.color": D,
            "font.size": 11,
        }
    )
    for lang in ("zh", "en"):
        mpl.rcParams["font.family"] = tr("Microsoft YaHei", "DejaVu Sans")
        for i, build in enumerate([station, reach, optics, contact, recovery, iterations], 1):
            build()
            for ext in ("png", "svg"):
                path = ROOT / "media" / f"fig{i}_{stems[i-1]}_{lang}.{ext}"
                fig.savefig(
                    path, dpi=300, metadata={"Date": None} if ext == "svg" else {}
                )
                if ext == "svg":
                    lines = path.read_text("utf8").splitlines()
                    path.write_text("\n".join(line.rstrip() for line in lines) + "\n",
                                    encoding="utf8", newline="\n")
                shutil.copyfile(path, ROOT / "docs/media" / path.name)
            plt.close(fig)

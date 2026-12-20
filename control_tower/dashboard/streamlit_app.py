"""Streamlit presentation for the existing Smart City simulation engine."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
import numpy as np
import pandas as pd
import streamlit as st

from control_tower.dispatcher.tools import dispatch, parse_command
from control_tower.integration.engine import Scenario, Tower
from control_tower.risk.context import CityRisk
from control_tower.config import load_city


ROOT = Path(__file__).resolve().parents[2]
TERRAIN_COLORS = ["#14202d", "#617b68", "#c5a873", "#8d7259", "#5a8490"]
VEHICLE_COLORS = {"V0": "#40d9c1", "V1": "#f2bf68", "V2": "#b393ed"}


@st.cache_resource
def risk_context(day, seed):
    return CityRisk(load_city(), day, seed)


def new_tower(configuration, algorithm, seed, day, execution, disruptions):
    return Tower(Scenario(
        configuration=configuration,
        algorithm=algorithm,
        seed=seed,
        day=day,
        execution=execution,
        disruptions=disruptions,
    ))


def draw_city(tower, overlay):
    grid = np.asarray(tower.city.grid)
    colors = ListedColormap(TERRAIN_COLORS)
    norm = BoundaryNorm([-1.5, -0.5, 0.5, 1.5, 2.5, 3.5], colors.N)
    fig, ax = plt.subplots(figsize=(8, 7), facecolor="#101923")
    ax.set_facecolor("#101923")
    ax.imshow(grid, cmap=colors, norm=norm, interpolation="nearest")

    if overlay:
        risk = np.full(grid.shape, np.nan)
        for item in overlay:
            row, col = item["cell"]
            risk[row, col] = item["probability"]
        image = ax.imshow(risk, cmap="magma", vmin=0, vmax=1, alpha=0.52, interpolation="nearest")
        fig.colorbar(image, ax=ax, fraction=0.035, pad=0.03, label="P(delay)")

    for vehicle in tower.vehicles.values():
        if len(vehicle.path) > 1:
            rows, cols = zip(*vehicle.path)
            ax.plot(cols, rows, color=VEHICLE_COLORS[vehicle.vehicle_id], linewidth=1.5, alpha=0.75)
        if len(vehicle.planned) > 1:
            rows, cols = zip(*vehicle.planned)
            ax.plot(cols, rows, color=VEHICLE_COLORS[vehicle.vehicle_id], linewidth=1.2,
                    linestyle="--", alpha=0.9, label=f"{vehicle.vehicle_id} planned")
        row, col = vehicle.position
        ax.scatter(col, row, s=100, marker="o", color=VEHICLE_COLORS[vehicle.vehicle_id],
                   edgecolor="#101923", linewidth=1.4, label=vehicle.vehicle_id, zorder=5)

    row, col = tower.city.start
    ax.scatter(col, row, s=155, marker="*", color="#ffffff", edgecolor="#172332",
               linewidth=1, label="Depot", zorder=6)
    rows, cols = zip(*tower.city.stops)
    ax.scatter(cols, rows, s=65, marker="D", color="#dce6ee", edgecolor="#101923",
               linewidth=0.8, label="Delivery zones", zorder=4)
    row, col = tower.rival
    ax.scatter(col, row, s=135, marker="X", color="#f06d78", edgecolor="#101923",
               linewidth=1, label="Rival", zorder=7)
    ax.set_xlim(-0.5, grid.shape[1] - 0.5)
    ax.set_ylim(grid.shape[0] - 0.5, -0.5)
    ax.set_xticks(range(grid.shape[1]))
    ax.set_yticks(range(grid.shape[0]))
    ax.tick_params(colors="#a8bac9", labelsize=7)
    ax.grid(color="#8294a6", linewidth=0.18, alpha=0.25)
    ax.set_xlabel("Column", color="#a8bac9")
    ax.set_ylabel("Row", color="#a8bac9")
    ax.legend(loc="upper left", ncol=3, fontsize=8, facecolor="#101923",
              edgecolor="#334454", labelcolor="#e0e8ef")
    for spine in ax.spines.values():
        spine.set_color("#334454")
    fig.tight_layout()
    return fig


def fleet_rows(tower):
    rows = []
    for vehicle in tower.vehicles.values():
        next_stop = vehicle.planned[1] if len(vehicle.planned) > 1 else None
        rows.append({
            "Vehicle": vehicle.vehicle_id,
            "Status": vehicle.status,
            "Position": str(vehicle.position),
            "Next route cell": str(next_stop) if next_stop else "—",
            "Budget": vehicle.budget,
            "Onboard": len(vehicle.onboard),
            "Delivered": vehicle.completed,
            "Terrain cost": round(vehicle.cost, 1),
            "Capabilities": ", ".join(vehicle.capabilities),
        })
    return rows


def render():
    st.set_page_config(page_title="Smart City Control Tower", page_icon="🚚",
                       layout="wide", initial_sidebar_state="expanded")
    st.markdown("""
    <style>
      .stApp { background: #0b121c; color: #e0e8ef; }
      [data-testid="stSidebar"] { background: #0e1722; }
      div[data-testid="stMetric"] { background: #111c29; border: 1px solid #253343;
        border-radius: 9px; padding: 12px 15px; }
      div[data-testid="stMetricLabel"] { color: #9eb0c0; }
      h1, h2, h3 { letter-spacing: .01em; }
    </style>
    """, unsafe_allow_html=True)
    st.title("SMART CITY · DELIVERY CONTROL TOWER")
    st.caption("Live view of the existing discrete-event engine · reproducible local simulation")

    if "tower" not in st.session_state:
        st.session_state.tower = new_tower("C0", "reference", 1537985, 0, "stochastic", True)
    tower = st.session_state.tower

    with st.sidebar:
        st.subheader("Scenario")
        configuration = st.selectbox("Configuration", ("C0", "C1", "C2"),
                                      index=("C0", "C1", "C2").index(tower.scenario.configuration))
        algorithm = st.selectbox("Rival policy", ("reference", "minimax", "alpha_beta"),
                                 index=("reference", "minimax", "alpha_beta").index(tower.scenario.algorithm),
                                 format_func={"reference": "Reference blocker",
                                              "minimax": "Minimax",
                                              "alpha_beta": "Alpha-Beta"}.get)
        seed = st.number_input("Seed", min_value=0, value=tower.scenario.seed, step=1)
        day = st.number_input("Day index", min_value=0, value=tower.scenario.day, step=1)
        execution = st.selectbox("Execution", ("stochastic", "nominal"),
                                 index=("stochastic", "nominal").index(tower.scenario.execution),
                                 format_func={"stochastic": "Stochastic", "nominal": "Nominal"}.get)
        disruptions = st.checkbox("Enable disruptions", value=tower.scenario.disruptions)
        if st.button("Reset scenario", type="primary", width="stretch"):
            st.session_state.tower = new_tower(configuration, algorithm, int(seed), int(day),
                                               execution, disruptions)
            st.session_state.dispatch_result = None
            st.rerun()

        st.divider()
        st.subheader("Simulation controls")
        control_1, control_2 = st.columns(2)
        if control_1.button("Step", width="stretch", disabled=not tower.queue):
            tower.step()
        if control_2.button("Run 100", width="stretch", disabled=not tower.queue):
            tower.run(100)
        if st.button("Run to completion", width="stretch", disabled=not tower.queue):
            tower.run()
        if st.button("Pause", width="stretch"):
            tower.status = "paused"

    snapshot = tower.snapshot()
    metrics = snapshot["metrics"]
    top = st.columns(5)
    top[0].metric("Delivered", f'{metrics["delivered"]} / {metrics["requested"]}')
    top[1].metric("Pending", metrics["pending"])
    top[2].metric("On-time rate", f'{metrics["on_time_rate"]:.1%}')
    top[3].metric("Terrain cost", f'{metrics["route_cost"]:.1f}')
    top[4].metric("Interceptions", metrics["interceptions"])
    st.caption(f'{snapshot["status"].replace("_", " ").title()} · '
               f'Tick {snapshot["tick"]} · Slot {snapshot["slot"]} · '
               f'{snapshot["scenario"]["configuration"]} · '
               f'Rival: {snapshot["scenario"]["algorithm"]} · {snapshot["disruption"]}')

    map_tab, fleet_tab, dispatch_tab, results_tab = st.tabs(
        ["Map & risk", "Fleet schedule", "Dispatcher", "Saved experiments"])
    with map_tab:
        map_left, map_right = st.columns([1.7, 1])
        context = risk_context(tower.scenario.day, tower.scenario.seed)
        risk_cell = st.selectbox("Bayesian risk location", tower.city.stops,
                                 format_func=lambda cell: f"Destination {tower.city.stops.index(cell) + 1} · {cell}")
        risk_values = [{"Vehicle": vehicle_id,
                        "P(delay)": round(context.probability(risk_cell, tower.tick, vehicle_id), 4)}
                       for vehicle_id in tower.vehicles]
        risk_value = next(row["P(delay)"] for row in risk_values if row["Vehicle"] == "V0")
        map_left.pyplot(draw_city(tower, context.overlay(tower.tick)), width="stretch",
                        clear_figure=True)
        map_left.caption("Terrain: green plain · tan hill · brown mud · blue ford · dark blocked. "
                         "Solid lines are traveled paths; X marks the shared rival.")
        map_right.metric("Inferred P(delay) · V0", f"{risk_value:.1%}",
                         help="Exact Bayesian posterior from the learned model and seeded synthetic observations.")
        map_right.dataframe(pd.DataFrame(risk_values), hide_index=True, width="stretch")
        map_right.info("Synthetic, uncalibrated risk evidence. C2 uses the Bayesian objective for route selection; "
                       "C0/C1 values are displayed as advisory only.")
        with map_right.expander("Risk model and assumptions"):
            st.write("Six-node Bayesian network; CPTs learned from 2,000 seeded synthetic observations. "
                     "Risk changes route objective, not physical movement time.")

    with fleet_tab:
        st.subheader("Fleet status and rolling schedule")
        st.dataframe(pd.DataFrame(fleet_rows(tower)), hide_index=True, width="stretch")
        schedule_left, schedule_right = st.columns(2)
        schedule_left.markdown("**Depot bookings**")
        schedule_left.dataframe(pd.DataFrame(tower.bookings), hide_index=True, width="stretch")
        schedule_right.markdown("**Latest CSP allocation runs**")
        schedule_right.dataframe(pd.DataFrame(tower.solver_runs[-10:]), hide_index=True,
                                 width="stretch")
        schedule_right.caption("C0 uses compatible greedy dispatch; C1/C2 use live CSP allocation. "
                              "Assignments do not certify physical completion.")
        operation_rows = [{
            "Vehicle": operation.vehicle_id,
            "Operation": operation.kind.value,
            "Start tick": operation.start_tick,
            "End tick": operation.end_tick,
            "Origin": str(operation.origin),
            "Destination": str(operation.destination),
            "Parcels": ", ".join(operation.parcel_ids),
        } for operation in tower.operations[-30:]]
        st.markdown("**Recent physical operations**")
        st.dataframe(pd.DataFrame(operation_rows), hide_index=True, width="stretch")

    with dispatch_tab:
        st.subheader("Validated deterministic command dispatcher")
        st.caption("Commands call the same route, simulation, scheduling and Bayesian services as the engine. "
                   "This is not an LLM.")
        with st.form("dispatcher"):
            command = st.text_input("Command", placeholder="query_risk weather=rain rush_hour=yes")
            submitted = st.form_submit_button("Execute command", type="primary")
        if submitted:
            try:
                st.session_state.dispatch_result = dispatch(tower, parse_command(command))
            except (ValueError, TypeError) as error:
                st.session_state.dispatch_result = {"ok": False, "error": str(error)}
        if st.session_state.get("dispatch_result") is not None:
            result = st.session_state.dispatch_result
            if result.get("ok"):
                st.success("Command completed")
            else:
                st.error(result.get("error", "Command rejected"))
            st.json(result)
        st.code("plan_route V0 5 9\nsimulate 20\nreschedule\nquery_risk weather=rain rush_hour=yes")

    with results_tab:
        st.subheader("Saved measured comparison")
        artifact = ROOT / "experiments" / "final" / "comparison.csv"
        if artifact.is_file():
            saved = pd.read_csv(artifact)
            st.dataframe(saved, hide_index=True, width="stretch")
            st.caption("Read from the checked-in paired experiment artifact; not recomputed by this view.")
        else:
            st.info("No saved comparison artifact is present in this checkout.")
        st.caption("All saved outcomes retain pending deliveries; see experiments/final/results.md.")


render()

"""Construct and independently replay a nominal executable schedule.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from time import perf_counter
from control_tower.interfaces import SchedulingResult
from control_tower.shared import ValidationReport, ValidationStatus, ParcelStatus
from .live import allocate
from .replay import replay


def solve_physical(scheduler, request, planner, risk=None):
    """CSP vehicle allocation followed by deterministic physical slot repair.

    Physical repair may change completion slots. The final assignments are taken
    from timed handovers, never copied from the coarse CSP. Incomplete rollout is
    retained for diagnostics but cannot escape as an executable shared result.
    """
    from control_tower.integration.engine import Tower, Scenario, Parcel
    started = perf_counter()
    if not hasattr(planner,'leg'):
        return SchedulingResult('unsupported',None,ValidationReport('schedule_nominal',
            ValidationStatus.UNVERIFIED,('physical_scheduler_requires_leg_extension_to_RoutePlanner',)),
            0,perf_counter()-started,0)
    if request.risk_query is not None:
        if risk is None:
            raise ValueError('Risk-aware scheduling requires a real RiskModel')
        risk.query(request.risk_query)
        if planner.context is None:
            from control_tower.risk.context import CityRisk
            planner.context = CityRisk(planner.problem.city,request.manifest.day_index,
                                      request.manifest.base_seed,model=risk)
    entries = {e.parcel_id:e for e in request.snapshot.inventory}
    labels = {ParcelStatus.DEPOT:'depot',ParcelStatus.ONBOARD:'onboard',
              ParcelStatus.STOLEN:'stolen',ParcelStatus.DELIVERED:'delivered',
              ParcelStatus.PENDING_RELEASE:'pending_release'}
    parcels = [Parcel(p.request.parcel_id,p.request.destination,p.request.parcel_class.value,
        p.request.earliest_slot,p.request.latest_slot,p.release_tick,labels[entries[p.request.parcel_id].status],
        entries[p.request.parcel_id].vehicle_id) for p in request.manifest.parcels]
    allocation = allocate(request.snapshot,parcels,method=request.method,seed=request.seed,
        outage_slots=scheduler.outage_slots,node_limit=scheduler.node_limit,max_steps=scheduler.max_steps)
    scenario = Scenario(day=request.manifest.day_index,seed=request.manifest.base_seed,
        workload=request.manifest.workload,configuration='C2' if request.risk_query else 'C1',
        execution='nominal',disruptions=False)
    tower = Tower(scenario,world=request.snapshot,ledger=parcels,
        allocation={pid:(vid,slot) for pid,vid,slot,_ in allocation.assignments},
        preload_ids={pid for pid,_,_,pre in allocation.assignments if pre},
        planner=planner,forecast=True,outage_slots=scheduler.outage_slots)
    tower.run()
    proposal = tower.proposal()
    report = replay(proposal,request,rules=scheduler.rules,outage_slots=scheduler.outage_slots)
    scheduler.last_physical_proposal = proposal
    scheduler.last_physical_diagnostics = dict(allocation_status=allocation.status,
        pending=tuple(p.parcel_id for p in tower.parcels.values() if p.status != 'delivered'),
        completed=len(proposal.assignments.assignments), nominal_frozen_rival=True)
    valid = report.status == ValidationStatus.VALID
    return SchedulingResult('candidate' if valid else 'incomplete',proposal if valid else None,
        report,allocation.attempts,perf_counter()-started,0 if valid else max(1,len(report.issues)))

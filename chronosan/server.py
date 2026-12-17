"""Starlette + Uvicorn web server for ChronoSAN 5-Unit ISM Storage Twin."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from starlette.applications import Starlette
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from chronosan.engine import DRIVE_PROFILES, RAID_META, StorageUniverse
from chronosan.models import ActionRequest, ForkRequest, UniverseConfig

STATIC_DIR = Path(__file__).parent / "static"

# Single active simulation universe in memory
_UNIVERSE: StorageUniverse = StorageUniverse()


def _full_payload() -> Dict[str, Any]:
    return {
        "current": _UNIVERSE.timeline[-1],
        "timeline": _UNIVERSE.timeline,
        "action_count": len(_UNIVERSE.action_history),
        "chaos_dna": _UNIVERSE.discover_chaos_dna(),
        "catalog": {
            "drives": DRIVE_PROFILES,
            "raids": RAID_META,
        },
    }


async def index(request):
    html_path = STATIC_DIR / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


async def get_state(request):
    return JSONResponse(_full_payload())


async def configure_universe(request):
    global _UNIVERSE
    body = await request.json()
    cfg = UniverseConfig(**body)
    _UNIVERSE = StorageUniverse(cfg, seed_initial=True)
    return JSONResponse(_full_payload())


async def run_action(request):
    body = await request.json()
    req = ActionRequest(**body)
    _UNIVERSE.apply_action(req)
    return JSONResponse(_full_payload())


async def fork_multiverse(request):
    body = await request.json()
    req = ForkRequest(**body)
    diff = _UNIVERSE.fork_and_replay(req.fork_tick, req.alt_config, req.label)
    return JSONResponse(diff)


async def get_chaos_dna(request):
    return JSONResponse(_UNIVERSE.discover_chaos_dna())


async def run_demo_scenario(request):
    """Run a dramatic 6-tick ISM cascading disaster sequence ready for Time-Travel & Multiverse Forking."""
    global _UNIVERSE
    # Start with a vulnerable realistic enterprise setup (RAID-5, Soft Zoning, No CDP, 15k HDD)
    _UNIVERSE = StorageUniverse(
        UniverseConfig(
            drive_type="HDD_15000",
            host_iops=650,
            raid_level=5,
            num_disks=5,
            hot_spares=0,
            provisioning_mode="THIN",
            physical_pool_gb=1000,
            subscribed_gb=1600,
            san_topology="THREE_SITE_SAN",
            zoning_mode="SOFT_WWN",
            backup_method="INCREMENTAL",
            cdp_enabled=False,
            replication_mode="ASYNC",
            fc_link_encryption=False,
            mgmt_rbac_mfa=False,
        ),
        seed_initial=True,
    )
    sequence = [
        ActionRequest(action="WRITE_FILE", payload="FinLedger-Q4-Transactions"),
        ActionRequest(action="SNAPSHOT"),
        ActionRequest(action="IOPS_BURST", burst_iops=1550),
        ActionRequest(action="FAIL_DISK", disk_id=2),
        ActionRequest(action="INJECT_BITROT", disk_id=1, stripe_idx=0),
        ActionRequest(action="WWN_SPOOF_ATTACK"),
        ActionRequest(action="WAN_LINK_CUT"),
    ]
    for step in sequence:
        _UNIVERSE.apply_action(step)
    return JSONResponse(_full_payload())


routes = [
    Route("/", index),
    Route("/api/state", get_state),
    Route("/api/configure", configure_universe, methods=["POST"]),
    Route("/api/action", run_action, methods=["POST"]),
    Route("/api/fork", fork_multiverse, methods=["POST"]),
    Route("/api/chaos-dna", get_chaos_dna),
    Route("/api/demo-catastrophe", run_demo_scenario, methods=["POST"]),
]

app = Starlette(debug=False, routes=routes)

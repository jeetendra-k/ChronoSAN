"""End-to-end verification tests for ChronoSAN engine, RAID-6 GF(2^8), RAID-10, Time-Travel, Multiverse Forking & Chaos DNA."""

from itertools import combinations
import copy

from starlette.testclient import TestClient

from RAIDClasses.RAID6Controller import RAID6Controller
from RAIDFile import RAIDFile
from chronosan.engine import StorageUniverse
from chronosan.models import ActionRequest, UniverseConfig
from chronosan.server import app


def test_raid6_all_dual_failures():
    payload = "ISM-Unit2-GF256-Dual-Parity!"
    for n in (4, 5, 6):
        for d1, d2 in combinations(range(n), 2):
            ctrl = RAID6Controller(n, 0)
            ctrl.write_file(RAIDFile(0, payload))
            orig = copy.deepcopy(ctrl.disks)
            ctrl.disk_fails(d1)
            ctrl.disk_fails(d2)
            ctrl.reconstruct_disk(d1)
            ctrl.validate_disks(orig)
            assert ctrl.read_all_data() == payload


def test_causal_multiverse_and_chaos_dna():
    u = StorageUniverse(UniverseConfig(raid_level=5, num_disks=5, hot_spares=0, zoning_mode="SOFT_WWN", cdp_enabled=False))
    u.apply_action(ActionRequest(action="WRITE_FILE", payload="Ledger-Alpha"))
    u.apply_action(ActionRequest(action="FAIL_DISK", disk_id=1))
    u.apply_action(ActionRequest(action="INJECT_BITROT", disk_id=0, stripe_idx=0))
    u.apply_action(ActionRequest(action="WWN_SPOOF_ATTACK"))

    assert len(u.timeline) == 5
    assert u.timeline[-1]["unit2_raid"]["data_integrity_ok"] is False
    assert u.timeline[-1]["unit3_san"]["rogue_lun_access"] is True

    chaos = u.discover_chaos_dna()
    assert chaos["minimum_catastrophe_cost"] >= 1
    alt_cfg = UniverseConfig(**chaos["recommended_config"])
    diff = u.fork_and_replay(fork_tick=2, alt_config=alt_cfg, label="Optimal")
    assert diff["delta"]["alternate_data_survived"] is True
    assert diff["delta"]["alternate_breached"] is False


def test_http_endpoints():
    client = TestClient(app)
    r = client.get("/")
    assert r.status_code == 200
    assert "StorageLab" in r.text

    r_demo = client.post("/api/demo-catastrophe")
    assert r_demo.status_code == 200
    data = r_demo.json()
    assert len(data["timeline"]) == 8
    rec = data["chaos_dna"]["recommended_config"]

    r_fork = client.post("/api/fork", json={"fork_tick": 3, "alt_config": rec, "label": "Optimal Fork"})
    assert r_fork.status_code == 200
    diff = r_fork.json()
    assert diff["delta"]["primary_data_survived"] is False
    assert diff["delta"]["alternate_data_survived"] is True


if __name__ == "__main__":
    test_raid6_all_dual_failures()
    test_causal_multiverse_and_chaos_dna()
    test_http_endpoints()
    print("ALL TESTS PASSED!")

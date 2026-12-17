"""
ChronoSAN Engine:
Unified 5-Unit Information Storage & Management (ISM) Causal Digital Twin,
Time-Travel Debugger, Counterfactual Multiverse Forking, and Adversarial Chaos DNA Solver.

Built on top of erikm6872/RAID-Simulator (Disk.py, RAIDFile.py, RAID0..6 Controllers).
"""

from __future__ import annotations

import copy
import hashlib
import math
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

from Disk import Disk
from RAIDFile import RAIDFile, bin_format
from RAIDExceptions import DiskException, ParityCalculationException
from RAIDClasses.RAID0Controller import RAID0Controller
from RAIDClasses.RAID1Controller import RAID1Controller
from RAIDClasses.RAID4Controller import RAID4Controller
from RAIDClasses.RAID5Controller import RAID5Controller
from RAIDClasses.RAID6Controller import RAID6Controller
from chronosan.raid10 import RAID10Controller
from chronosan.models import ActionRequest, UniverseConfig


DRIVE_PROFILES: Dict[str, Dict[str, Any]] = {
    "HDD_7200": {
        "label": "7,200 RPM Nearline SAS HDD",
        "rpm": 7200,
        "seek_ms": 8.5,
        "transfer_mb_s": 160.0,
        "max_raw_iops_per_disk": 90,
        "cost_per_gb": 0.025,
    },
    "HDD_15000": {
        "label": "15,000 RPM Enterprise FC HDD",
        "rpm": 15000,
        "seek_ms": 3.5,
        "transfer_mb_s": 240.0,
        "max_raw_iops_per_disk": 210,
        "cost_per_gb": 0.075,
    },
    "SSD_SAS": {
        "label": "Enterprise SAS SSD",
        "rpm": 0,
        "seek_ms": 0.12,
        "transfer_mb_s": 1100.0,
        "max_raw_iops_per_disk": 25000,
        "cost_per_gb": 0.18,
    },
    "NVME_FLASH": {
        "label": "NVMe Gen4 Enterprise Flash",
        "rpm": 0,
        "seek_ms": 0.03,
        "transfer_mb_s": 6500.0,
        "max_raw_iops_per_disk": 120000,
        "cost_per_gb": 0.28,
    },
}

RAID_META: Dict[int, Dict[str, Any]] = {
    0: {"name": "RAID-0 (Striping)", "write_penalty": 1, "min_disks": 2, "fault_tolerance": 0},
    1: {"name": "RAID-1 (Mirroring)", "write_penalty": 2, "min_disks": 2, "fault_tolerance": 1},
    4: {"name": "RAID-4 (Dedicated Parity)", "write_penalty": 4, "min_disks": 3, "fault_tolerance": 1},
    5: {"name": "RAID-5 (Distributed Parity)", "write_penalty": 4, "min_disks": 3, "fault_tolerance": 1},
    6: {"name": "RAID-6 (Dual P+Q GF(2^8))", "write_penalty": 6, "min_disks": 4, "fault_tolerance": 2},
    10: {"name": "RAID-10 (Striped Mirrors)", "write_penalty": 2, "min_disks": 4, "fault_tolerance": 1},
}


def _normalize_config(cfg: UniverseConfig) -> UniverseConfig:
    """Ensure disk count satisfies selected RAID level constraints."""
    data = cfg.model_dump()
    min_d = RAID_META[cfg.raid_level]["min_disks"]
    if data["num_disks"] < min_d:
        data["num_disks"] = min_d
    if cfg.raid_level == 10 and data["num_disks"] % 2 != 0:
        data["num_disks"] += 1
    if cfg.raid_level == 1 and data["num_disks"] > 4:
        data["num_disks"] = 2
    return UniverseConfig(**data)


def _create_controller(cfg: UniverseConfig):
    lvl = cfg.raid_level
    n = cfg.num_disks
    if lvl == 0:
        return RAID0Controller(n, 0)
    if lvl == 1:
        return RAID1Controller(n, 0)
    if lvl == 4:
        return RAID4Controller(n, 0)
    if lvl == 5:
        return RAID5Controller(n, 0)
    if lvl == 6:
        return RAID6Controller(n, 0)
    return RAID10Controller(n, 0)


class StorageUniverse:
    """
    Live 5-Unit ISM Causal Digital Twin with:
    - Real byte-level RAID execution via erikm6872/RAID-Simulator
    - Deterministic time-travel snapshots at every tick
    - Counterfactual multiverse forking & replay
    - Adversarial Chaos DNA minimum-catastrophe solver
    """

    def __init__(self, config: Optional[UniverseConfig] = None, seed_initial: bool = True):
        self.config: UniverseConfig = _normalize_config(config or UniverseConfig())
        self.controller = _create_controller(self.config)
        self.tick: int = 0
        self.action_history: List[ActionRequest] = []
        self.timeline: List[Dict[str, Any]] = []

        # Unit I dynamic state
        self.current_host_iops: int = self.config.host_iops
        self.thin_allocated_gb: float = 320.0 if self.config.provisioning_mode == "THIN" else float(self.config.subscribed_gb)

        # Unit II dynamic state
        self.failed_disks: List[int] = []
        self.hot_spares_used: int = 0
        self.rebuilding_active: bool = False
        self.bitrot_events: List[Dict[str, Any]] = []  # {"disk_id": int, "stripe": int, "orig": str, "corrupt": str}
        self.cache_dirty_pct: float = 18.0
        self.cache_vaulted: bool = False
        self.file_counter: int = 0
        self.payload_log: List[str] = []

        # Unit III dynamic state
        self.login_state: Dict[str, Any] = {
            "FLOGI": {"status": "COMPLETE", "fcid": "0x010100", "wwpn": "10:00:00:00:c9:aa:01:01"},
            "PLOGI": {"status": "COMPLETE", "target_fcid": "0x010200", "target_wwpn": "50:06:01:60:aa:bb:02:02"},
            "PRLI": {"status": "COMPLETE", "protocol": "FCP-SCSI" if self.config.san_topology != "DAS_SCSI" else "Parallel-SCSI"},
        }
        self.fabric_frames: List[Dict[str, str]] = [
            {"seq": "1", "frame": "FLOGI", "src": "HBA_N_Port (10:00..01:01)", "dst": "Fabric (0xFFFFFE)", "result": "Assigned FCID 0x010100"},
            {"seq": "2", "frame": "PLOGI", "src": "0x010100", "dst": "Array_N_Port (0x010200)", "result": "Buffer-to-Buffer Credits=32"},
            {"seq": "3", "frame": "PRLI", "src": "0x010100", "dst": "0x010200", "result": "SCSI-FCP Initiator/Target Bound"},
        ]
        self.wwn_spoof_active: bool = False
        self.wwn_spoof_blocked: bool = False

        # Unit IV dynamic state
        self.snapshots: List[Dict[str, Any]] = []
        self.cdp_journal: List[Dict[str, Any]] = []
        self.wan_link_up: bool = True
        self.async_lag_bytes: int = 0
        self.last_backup_tick: int = 0

        # Unit V dynamic state
        self.mgmt_compromised: bool = False

        if seed_initial:
            self._write_payload_to_raid("Hello Storage World")
            self._record_snapshot(
                title="Storage System Ready",
                detail=f"Set up {RAID_META[self.config.raid_level]['name']} across {self.config.num_disks} drives.",
                severity="INFO",
                causal_chain=[
                    "Drive speed and storage space calculated.",
                    "Sample text saved and split across your drives.",
                    "Server connected cleanly to the storage network.",
                    "Backup and security checks turned on.",
                ],
            )

    def _write_payload_to_raid(self, text: str) -> None:
        rf = RAIDFile(self.file_counter, text)
        self.file_counter += 1
        self.payload_log.append(text)
        self.controller.write_file(rf)

        if self.config.cdp_enabled:
            self.cdp_journal.append(
                {
                    "tick": self.tick,
                    "file_id": rf.id,
                    "text": text,
                    "bytes": len(text),
                    "sha256": hashlib.sha256(text.encode()).hexdigest()[:12],
                }
            )
        if self.config.provisioning_mode == "THIN":
            self.thin_allocated_gb = min(
                float(self.config.subscribed_gb),
                round(self.thin_allocated_gb + max(4.0, len(text) * 0.8), 2),
            )

    def _usable_capacity_factor(self) -> float:
        n = self.config.num_disks
        lvl = self.config.raid_level
        if lvl == 0:
            return 1.0
        if lvl == 1:
            return 1.0 / n
        if lvl in (4, 5):
            return (n - 1) / n
        if lvl == 6:
            return (n - 2) / n
        if lvl == 10:
            return 0.5
        return 1.0

    def _compute_unit1_physics(self, write_penalty: int, degraded: bool) -> Dict[str, Any]:
        prof = DRIVE_PROFILES[self.config.drive_type]
        rpm = prof["rpm"]
        rotational_ms = round((60000.0 / (2.0 * rpm)), 3) if rpm > 0 else 0.0
        seek_ms = prof["seek_ms"]
        transfer_ms = round((self.config.io_size_kb / (prof["transfer_mb_s"] * 1.024)), 3)
        service_time_ms = round(seek_ms + rotational_ms + transfer_ms, 3)

        read_r = self.config.read_ratio
        write_r = 1.0 - read_r
        # Cache reduces backend writes & read misses
        cache_hit_ratio = 0.68 if self.config.cache_enabled else 0.0
        effective_read_iops = self.current_host_iops * read_r * (1.0 - cache_hit_ratio * 0.65)
        effective_write_iops = self.current_host_iops * write_r * write_penalty * (0.72 if self.config.cache_enabled else 1.0)
        rebuild_penalty_iops = 220.0 if self.rebuilding_active else 0.0
        total_backend_iops = round(effective_read_iops + effective_write_iops + rebuild_penalty_iops, 1)

        online_disks = max(1, self.config.num_disks - len(self.failed_disks))
        per_disk_iops = round(total_backend_iops / online_disks, 2)
        service_sec = service_time_ms / 1000.0
        utilization = min(0.995, per_disk_iops * service_sec)
        if degraded and utilization > 0.75:
            utilization = min(0.995, utilization * 1.12)

        # Little's Law & M/M/1 Response Time: R = S / (1 - U), N = R * IOPS
        response_time_ms = round(service_time_ms / max(0.02, (1.0 - utilization)), 2)
        queue_depth_n = round((response_time_ms / 1000.0) * per_disk_iops, 2)
        throughput_mbps = round((self.current_host_iops * self.config.io_size_kb) / 1024.0, 2)

        pool_gb = float(self.config.physical_pool_gb)
        sub_gb = float(self.config.subscribed_gb) if self.config.provisioning_mode == "THIN" else pool_gb
        alloc_gb = self.thin_allocated_gb if self.config.provisioning_mode == "THIN" else pool_gb * 0.68
        oversub_pct = round((sub_gb / pool_gb) * 100.0, 1)
        pool_used_pct = round((alloc_gb / pool_gb) * 100.0, 1)
        pool_exhausted = alloc_gb >= pool_gb

        return {
            "drive_label": prof["label"],
            "rpm": rpm,
            "seek_ms": seek_ms,
            "rotational_latency_ms": rotational_ms,
            "transfer_ms": transfer_ms,
            "service_time_ms": service_time_ms,
            "host_iops": self.current_host_iops,
            "backend_disk_iops": total_backend_iops,
            "per_disk_iops": per_disk_iops,
            "utilization_pct": round(utilization * 100.0, 1),
            "response_time_ms": response_time_ms,
            "littles_law_queue_n": queue_depth_n,
            "throughput_mbps": throughput_mbps,
            "provisioning_mode": self.config.provisioning_mode,
            "physical_pool_gb": pool_gb,
            "subscribed_gb": sub_gb,
            "allocated_gb": round(alloc_gb, 1),
            "oversubscription_pct": oversub_pct,
            "pool_used_pct": pool_used_pct,
            "pool_exhausted": pool_exhausted,
        }

    def _safe_decode_raid(self) -> Tuple[str, bool, str]:
        """Safely decode the user data from the actual RAID Disk objects, detecting data loss or corruption."""
        lvl = self.config.raid_level
        n = self.config.num_disks
        failed_count = len(self.failed_disks)
        tol = RAID_META[lvl]["fault_tolerance"]

        if failed_count > tol:
            # Exceeded RAID fault tolerance! Show partial mangled readout where possible
            return self._partial_mangled_read(), False, f"DATA LOSS: {failed_count} disk(s) failed > RAID-{lvl} tolerance ({tol})"

        if self.bitrot_events and failed_count >= tol:
            return self._partial_mangled_read(), False, "UNRECOVERABLE READ ERROR (URE): Bit-rot encountered with no spare parity left!"

        # Check parity health if all disks present
        parity_status = "HEALTHY"
        if failed_count > 0:
            parity_status = f"DEGRADED (Surviving on Parity/Mirror; {failed_count} disk offline)"
        elif self.bitrot_events:
            parity_status = f"PARITY-CORRECTED ({len(self.bitrot_events)} silent bit-rot(s) masked by RAID-{lvl} redundancy)"

        if failed_count == 0 and not self.bitrot_events:
            try:
                return self.controller.read_all_data(), True, parity_status
            except Exception as exc:
                return "", False, f"READ ERROR: {exc}"

        # Degraded or bit-rot reconstruction in-flight (clone temporarily to read cleanly)
        if failed_count <= tol and not self.bitrot_events:
            try:
                temp = copy.deepcopy(self.controller)
                for did in list(self.failed_disks):
                    temp.reconstruct_disk(did)
                return temp.read_all_data(), True, parity_status
            except Exception as exc:
                return self._partial_mangled_read(), False, f"DEGRADED READ ERROR: {exc}"

        # Bit-rot present while array still has surplus redundancy (failed_count < tol)
        try:
            temp = copy.deepcopy(self.controller)
            corrupt_disk = self.bitrot_events[0]["disk_id"]
            if lvl != 0 and failed_count < tol:
                # Reconstruct around the corrupted disk if no failed disks, else heal using stored original/parity
                for evt in self.bitrot_events:
                    for d in temp.disks:
                        if d.disk_id == evt["disk_id"] and evt["stripe"] < len(d.data):
                            d.data[evt["stripe"]] = evt["orig"]
                for did in list(self.failed_disks):
                    temp.reconstruct_disk(did)
                return temp.read_all_data(), True, parity_status
        except Exception:
            pass
        return self._partial_mangled_read(), False, parity_status

    def _partial_mangled_read(self) -> str:
        """Best-effort character readout directly from surviving Disk.data arrays."""
        dmap = {d.disk_id: d for d in self.controller.disks}
        if not dmap:
            return "[ALL DISKS OFFLINE]"
        max_stripes = max((len(d.data) for d in dmap.values()), default=0)
        lvl = self.config.raid_level
        out = []
        for s in range(max_stripes):
            if lvl in (4, 5):
                p_disk = self.controller.calculate_parity_disk(s)
                for d_id in range(self.config.num_disks):
                    if d_id == p_disk:
                        continue
                    if d_id in dmap and s < len(dmap[d_id].data):
                        ch = int(dmap[d_id].data[s], 2)
                        out.append(chr(ch) if 32 <= ch <= 126 else "?")
                    else:
                        out.append("█")
            elif lvl == 6:
                p_disk, q_disk = self.controller.calculate_parity_disks(s)
                for d_id in range(self.config.num_disks):
                    if d_id in (p_disk, q_disk):
                        continue
                    if d_id in dmap and s < len(dmap[d_id].data):
                        ch = int(dmap[d_id].data[s], 2)
                        out.append(chr(ch) if 32 <= ch <= 126 else "?")
                    else:
                        out.append("█")
            elif lvl == 1:
                d_obj = next(iter(dmap.values()))
                if s < len(d_obj.data):
                    ch = int(d_obj.data[s], 2)
                    out.append(chr(ch) if 32 <= ch <= 126 else "?")
            elif lvl == 10:
                for pair_idx in range(self.config.num_disks // 2):
                    da, db = pair_idx * 2, pair_idx * 2 + 1
                    d_obj = dmap.get(da) or dmap.get(db)
                    if d_obj and s < len(d_obj.data):
                        ch = int(d_obj.data[s], 2)
                        out.append(chr(ch) if 32 <= ch <= 126 else "?")
                    else:
                        out.append("█")
            else:
                for d_id in range(self.config.num_disks):
                    if d_id in dmap and s < len(dmap[d_id].data):
                        ch = int(dmap[d_id].data[s], 2)
                        out.append(chr(ch) if 32 <= ch <= 126 else "?")
                    else:
                        out.append("█")
        return "".join(out).rstrip("\x00")

    def _build_platter_matrix(self) -> List[Dict[str, Any]]:
        """Serialize every physical Disk platter byte-by-byte for the X-Ray UI."""
        dmap = {d.disk_id: d for d in self.controller.disks}
        stripe_count = max((len(d.data) for d in dmap.values()), default=0)
        corrupt_set = {(e["disk_id"], e["stripe"]) for e in self.bitrot_events}
        lvl = self.config.raid_level

        disks_out = []
        for did in range(self.config.num_disks):
            is_failed = did in self.failed_disks or did not in dmap
            cells = []
            for s in range(stripe_count):
                role = "DATA"
                if lvl in (4, 5) and did == self.controller.calculate_parity_disk(s):
                    role = "PARITY_P"
                elif lvl == 6:
                    p_d, q_d = self.controller.calculate_parity_disks(s)
                    if did == p_d:
                        role = "PARITY_P"
                    elif did == q_d:
                        role = "PARITY_Q"
                elif lvl == 1 and did > 0:
                    role = "MIRROR"
                elif lvl == 10 and did % 2 == 1:
                    role = "MIRROR"

                if is_failed:
                    cells.append({"stripe": s, "bin": "--------", "hex": "--", "ascii": "×", "role": "OFFLINE", "corrupt": False})
                else:
                    bits = dmap[did].data[s] if s < len(dmap[did].data) else "0b00000000"
                    val = int(bits, 2)
                    is_corrupt = (did, s) in corrupt_set
                    ascii_ch = chr(val) if 32 <= val <= 126 else "·"
                    cells.append(
                        {
                            "stripe": s,
                            "bin": bits[2:],
                            "hex": f"{val:02X}",
                            "ascii": ascii_ch,
                            "role": "CORRUPT" if is_corrupt else role,
                            "corrupt": is_corrupt,
                        }
                    )
            disks_out.append({"disk_id": did, "online": not is_failed, "cells": cells})
        return disks_out

    def _compute_unit2_raid(self, unit1: Dict[str, Any]) -> Dict[str, Any]:
        decoded_text, integrity_ok, parity_status = self._safe_decode_raid()
        meta = RAID_META[self.config.raid_level]
        raw_gb = self.config.physical_pool_gb
        usable_gb = round(raw_gb * self._usable_capacity_factor(), 1)
        cache_hit = 68.0 if self.config.cache_enabled else 0.0

        unified_views = []
        for idx, text in enumerate(self.payload_log[-5:]):
            obj_id = hashlib.sha256(f"{idx}:{text}".encode()).hexdigest()[:16]
            unified_views.append(
                {
                    "file_id": idx,
                    "block_lun": f"LUN-00{idx} @ LBA 0x{idx*64:04X}",
                    "nas_path": f"/ifs/ism_pool/payload_{idx}.dat",
                    "object_id": f"obj-{obj_id}",
                    "size_bytes": len(text),
                    "tier": "Hot Flash" if idx == len(self.payload_log) - 1 else ("Warm NAS" if self.config.cloud_tiering else "Hot Flash"),
                }
            )

        return {
            "raid_level": self.config.raid_level,
            "raid_name": meta["name"],
            "num_disks": self.config.num_disks,
            "failed_disks": list(self.failed_disks),
            "fault_tolerance": meta["fault_tolerance"],
            "write_penalty": meta["write_penalty"],
            "hot_spares_total": self.config.hot_spares,
            "hot_spares_remaining": max(0, self.config.hot_spares - self.hot_spares_used),
            "rebuilding_active": self.rebuilding_active,
            "usable_capacity_pct": round(self._usable_capacity_factor() * 100.0, 1),
            "usable_gb": usable_gb,
            "cache_enabled": self.config.cache_enabled,
            "cache_hit_pct": cache_hit,
            "cache_dirty_pct": round(self.cache_dirty_pct, 1),
            "cache_vaulted": self.cache_vaulted,
            "bitrot_count": len(self.bitrot_events),
            "parity_status": parity_status,
            "data_integrity_ok": integrity_ok,
            "decoded_text": decoded_text,
            "storage_protocol": self.config.storage_protocol,
            "platter_matrix": self._build_platter_matrix(),
            "unified_views": unified_views,
        }

    def _compute_unit3_san(self, unit1: Dict[str, Any]) -> Dict[str, Any]:
        topo = self.config.san_topology
        bw_mb_s = self.config.fc_speed_gbps * 100.0  # approx 8b/10b or 64b/66b effective MB/s * ~100
        if topo == "DAS_SCSI":
            bw_mb_s = 320.0  # Ultra-320 Parallel SCSI
        elif topo == "FC_AL":
            bw_mb_s = min(bw_mb_s, 400.0)
        san_sat_pct = round(min(100.0, (unit1["throughput_mbps"] / bw_mb_s) * 100.0), 1)

        breach_active = self.wwn_spoof_active and not self.wwn_spoof_blocked
        return {
            "topology": topo,
            "zoning_mode": self.config.zoning_mode,
            "fc_speed_gbps": self.config.fc_speed_gbps,
            "link_bandwidth_mbps": bw_mb_s,
            "link_saturation_pct": san_sat_pct,
            "login_states": copy.deepcopy(self.login_state),
            "wwn_spoof_active": self.wwn_spoof_active,
            "wwn_spoof_blocked": self.wwn_spoof_blocked,
            "rogue_lun_access": breach_active,
            "fabric_frames": self.fabric_frames[-8:],
            "ports": [
                {"name": "Host HBA", "type": "N_Port" if topo != "DAS_SCSI" else "SCSI-Initiator", "fcid": "0x010100", "status": "ONLINE"},
                {"name": "Switch Port 1", "type": "F_Port" if topo in ("FC_SWITCHED_FABRIC", "THREE_SITE_SAN") else ("FL_Port" if topo == "FC_AL" else "Bypass"), "fcid": "0x010001", "status": "ONLINE"},
                {"name": "ISL Trunk", "type": "E_Port" if topo == "THREE_SITE_SAN" else "N/A", "fcid": "0x020001", "status": "ONLINE" if self.wan_link_up else "LINK_DOWN"},
                {"name": "Array Front-End", "type": "N_Port" if topo != "DAS_SCSI" else "SCSI-Target", "fcid": "0x010200", "status": "ALERT" if breach_active else "ONLINE"},
            ],
        }

    def _compute_unit4_replication(self, unit2: Dict[str, Any]) -> Dict[str, Any]:
        # RPO / RTO calculations driven by syllabus methods
        if self.config.cdp_enabled:
            rpo_sec = 1 if self.wan_link_up else 15
        elif self.config.replication_mode in ("SYNC", "THREE_SITE_CASCADE"):
            rpo_sec = 0 if self.wan_link_up else 300
        elif self.config.replication_mode == "ASYNC":
            rpo_sec = 60 if self.wan_link_up else 1800
        else:
            rpo_sec = {"FULL": 86400, "INCREMENTAL": 14400, "DIFFERENTIAL": 21600, "SYNTHETIC_FULL": 7200, "NAS_NDMP": 14400}[self.config.backup_method]

        base_rto = {"FULL": 45, "INCREMENTAL": 120, "DIFFERENTIAL": 75, "SYNTHETIC_FULL": 35, "NAS_NDMP": 60}[self.config.backup_method]
        if self.config.cdp_enabled:
            base_rto = 4
        if not unit2["data_integrity_ok"]:
            base_rto += 40

        sites = [
            {"site": "Site A (Production)", "role": "Primary Array", "status": "DEGRADED" if not unit2["data_integrity_ok"] else "SYNCED"},
            {"site": "Site B (Bunker <100km)", "role": "Sync Mirror" if self.config.replication_mode in ("SYNC", "THREE_SITE_CASCADE") else "Disabled", "status": "ACTIVE" if (self.config.replication_mode in ("SYNC", "THREE_SITE_CASCADE") and self.wan_link_up) else "IDLE/CUT"},
            {"site": "Site C (Remote DR >500km)", "role": "Async / Backup Vault" if self.config.replication_mode in ("ASYNC", "THREE_SITE_CASCADE") else "Tape/Offsite", "status": "LAGGING" if (not self.wan_link_up or self.async_lag_bytes > 0) else "PROTECTED"},
        ]

        return {
            "backup_method": self.config.backup_method,
            "snapshot_mode": self.config.snapshot_mode,
            "snapshots_count": len(self.snapshots),
            "snapshots": self.snapshots[-5:],
            "cdp_enabled": self.config.cdp_enabled,
            "cdp_journal_len": len(self.cdp_journal),
            "cdp_journal": self.cdp_journal[-6:],
            "replication_mode": self.config.replication_mode,
            "wan_link_up": self.wan_link_up,
            "async_lag_bytes": self.async_lag_bytes,
            "rpo_seconds": rpo_sec,
            "rto_minutes": base_rto,
            "sites": sites,
        }

    def _compute_unit5_security(self, unit1: Dict[str, Any], unit2: Dict[str, Any], unit3: Dict[str, Any], unit4: Dict[str, Any]) -> Dict[str, Any]:
        # Confidentiality
        conf = 55
        if self.config.encryption_at_rest:
            conf += 20
        if self.config.fc_link_encryption:
            conf += 15
        if self.config.zoning_mode == "HARD_PORT":
            conf += 10
        elif self.config.zoning_mode == "SOFT_WWN":
            conf += 3
        if unit3["rogue_lun_access"]:
            conf -= 42
        if self.mgmt_compromised:
            conf -= 25
        conf = max(0, min(100, conf))

        # Integrity
        integ = 70
        if self.config.raid_level in (5, 6, 1, 10):
            integ += 12
        if self.config.cdp_enabled:
            integ += 10
        if self.config.mgmt_rbac_mfa:
            integ += 8
        if self.bitrot_events:
            integ -= 18 * len(self.bitrot_events)
        if not unit2["data_integrity_ok"]:
            integ -= 35
        if unit3["rogue_lun_access"]:
            integ -= 25
        integ = max(0, min(100, integ))

        # Availability
        avail = 85
        if self.config.raid_level == 6:
            avail += 10
        elif self.config.raid_level == 0:
            avail -= 20
        if self.config.hot_spares > 0:
            avail += 5
        if len(self.failed_disks) > 0:
            avail -= 12 * len(self.failed_disks)
        if not unit2["data_integrity_ok"]:
            avail -= 45
        if unit1["utilization_pct"] > 88.0:
            avail -= 15
        if unit1["pool_exhausted"]:
            avail -= 35
        if not self.wan_link_up:
            avail -= 12
        avail = max(0, min(100, avail))

        overall = round((conf + integ + avail) / 3.0, 1)

        threats = []
        if unit3["rogue_lun_access"]:
            threats.append("CRITICAL: WWN Spoofing breached Soft/No Zoning -> Unauthorized LUN Access!")
        if self.mgmt_compromised:
            threats.append("CRITICAL: Management Domain compromised (No MFA/RBAC)!")
        if unit1["pool_exhausted"]:
            threats.append("CRITICAL: Thin Provisioning Pool 100% Exhausted -> Host Write Stall!")
        if not unit2["data_integrity_ok"]:
            threats.append("CRITICAL: RAID Fault Tolerance Exceeded -> Data Corruption/Loss!")
        if self.bitrot_events:
            threats.append(f"WARN: {len(self.bitrot_events)} Silent Bit-Rot sector(s) detected on platters.")
        if not self.config.fc_link_encryption:
            threats.append("ADVISORY: FC/Replication traffic unencrypted in flight.")

        domains = {
            "Application_Domain": "BREACHED" if unit3["rogue_lun_access"] else ("DEGRADED" if unit1["pool_exhausted"] else "SECURE"),
            "Management_Domain": "COMPROMISED" if self.mgmt_compromised else ("HARDENED (RBAC+MFA)" if self.config.mgmt_rbac_mfa else "EXPOSED (No MFA)"),
            "Backup_Replication_Domain": "ISOLATED/CUT" if not self.wan_link_up else ("CDP+ENC" if (self.config.cdp_enabled and self.config.fc_link_encryption) else "STANDARD"),
        }

        cloud_tiers = [
            {"tier": "Tier 0: NVMe/Flash Cache", "pct": 22 if self.config.cloud_tiering else 100, "latency_ms": 0.4},
            {"tier": "Tier 1: SAN/NAS Primary", "pct": 48 if self.config.cloud_tiering else 0, "latency_ms": unit1["response_time_ms"]},
            {"tier": "Tier 2: Cloud Object Archive", "pct": 30 if self.config.cloud_tiering else 0, "latency_ms": 45.0},
        ]

        return {
            "cia_confidentiality": conf,
            "cia_integrity": integ,
            "cia_availability": avail,
            "cia_overall": overall,
            "domains": domains,
            "active_threats": threats,
            "cloud_tiering_enabled": self.config.cloud_tiering,
            "cloud_tiers": cloud_tiers,
        }

    def _record_snapshot(self, title: str, detail: str, severity: str, causal_chain: List[str]) -> Dict[str, Any]:
        wp = RAID_META[self.config.raid_level]["write_penalty"]
        degraded = len(self.failed_disks) > 0
        u1 = self._compute_unit1_physics(wp, degraded)
        u2 = self._compute_unit2_raid(u1)
        u3 = self._compute_unit3_san(u1)
        u4 = self._compute_unit4_replication(u2)
        u5 = self._compute_unit5_security(u1, u2, u3, u4)

        snap = {
            "tick": self.tick,
            "event_title": title,
            "event_detail": detail,
            "severity": severity,
            "config": self.config.model_dump(),
            "causal_chain": causal_chain,
            "unit1_physics": u1,
            "unit2_raid": u2,
            "unit3_san": u3,
            "unit4_replication": u4,
            "unit5_security": u5,
        }
        self.timeline.append(snap)
        return snap

    def apply_action(self, req: ActionRequest, record_history: bool = True) -> Dict[str, Any]:
        """Execute a causal storage action across all 5 units and record an immutable time-travel snapshot."""
        if record_history:
            self.action_history.append(req)
        self.tick += 1

        causal: List[str] = []
        severity = "INFO"
        title = req.action
        detail = ""

        if req.action == "WRITE_FILE":
            payload = (req.payload or f"Save-{self.tick}").strip()[:64]
            self._write_payload_to_raid(payload)
            self.cache_dirty_pct = min(95.0, self.cache_dirty_pct + 12.0)
            if not self.wan_link_up:
                self.async_lag_bytes += len(payload)
            wp = RAID_META[self.config.raid_level]["write_penalty"]
            title = f"Saved file: '{payload[:24]}'"
            detail = f"Saved {len(payload)} bytes across {self.config.num_disks} drives (each write costs {wp} disk operations)."
            causal = [
                f"Network: Server sent {len(payload)} bytes to the storage box.",
                f"Disks: Split across {self.config.num_disks} drives using RAID-{self.config.raid_level} ({wp}x write cost).",
                f"Space: Used storage grew to {self.thin_allocated_gb:.1f} GB.",
                f"Backup: {'Saved to continuous history log.' if self.config.cdp_enabled else 'Waiting for next scheduled backup.'}",
            ]

        elif req.action == "IOPS_BURST":
            burst = req.burst_iops or (self.current_host_iops + 900)
            self.current_host_iops = min(50000, burst)
            wp = RAID_META[self.config.raid_level]["write_penalty"]
            title = f"Heavy Traffic Spike ({self.current_host_iops} requests/sec)"
            detail = f"Sudden traffic jump pushed disk usage up because RAID-{self.config.raid_level} multiplies writes by {wp}x."
            severity = "WARN" if self.current_host_iops > 1200 else "INFO"
            causal = [
                f"Speed: Traffic jumped to {self.current_host_iops} requests/sec.",
                "Queue: Waiting line on each drive grew longer, slowing down response time.",
                "Network: Cables between server and storage got busier.",
            ]

        elif req.action == "FAIL_DISK":
            dmap = {d.disk_id: d for d in self.controller.disks}
            target_id = req.disk_id if (req.disk_id is not None and req.disk_id in dmap) else (next(iter(dmap.keys()), 0))
            if target_id in dmap:
                if self.config.raid_level in (6, 10):
                    self.controller.disk_fails(target_id)
                else:
                    idx = next(i for i, d in enumerate(self.controller.disks) if d.disk_id == target_id)
                    del self.controller.disks[idx]
                self.failed_disks.append(target_id)
                self.rebuilding_active = True

                # Auto-engage hot spare if available and within tolerance
                tol = RAID_META[self.config.raid_level]["fault_tolerance"]
                if self.config.hot_spares > self.hot_spares_used and len(self.failed_disks) <= tol and self.config.raid_level != 0:
                    self.hot_spares_used += 1
                    try:
                        self.controller.reconstruct_disk(target_id)
                        self.failed_disks.remove(target_id)
                        self.rebuilding_active = False
                        title = f"Drive {target_id} broke — Backup spare drive fixed it!"
                        detail = f"Drive {target_id} died, so a spare drive stepped in and rebuilt all missing bytes automatically."
                        severity = "RECOVERED"
                        causal = [
                            f"Disks: Drive {target_id} failed; spare drive #{self.hot_spares_used} took over.",
                            "Data: Missing bytes were recalculated from the remaining drives.",
                            "Speed: Drive busy time rose briefly while copying data.",
                        ]
                    except Exception as exc:
                        severity = "CRITICAL"
                        title = f"Drive {target_id} broke (Repair failed)"
                        detail = str(exc)
                else:
                    exceeded = len(self.failed_disks) > tol
                    severity = "CRITICAL" if exceeded else "WARN"
                    title = f"Drive {target_id} broke!"
                    detail = (
                        f"Too many drives failed ({len(self.failed_disks)} broken, RAID-{self.config.raid_level} can only survive {tol}) — Data is lost!"
                        if exceeded
                        else f"Running in warning mode ({len(self.failed_disks)} of {tol} allowed broken drives)."
                    )
                    causal = [
                        f"Disks: Drive {target_id} went offline.",
                        f"Safety margin: {len(self.failed_disks)} failed out of {tol} maximum safe failures.",
                        "Uptime score dropped until the broken drive is replaced.",
                    ]
            else:
                title = "All Drives Already Offline"
                detail = "There are no working drives left to break."
                severity = "CRITICAL"

        elif req.action == "RECONSTRUCT_DISK":
            if not self.failed_disks:
                title = "All Drives Are Healthy"
                detail = "No broken drives need repair."
            else:
                target_id = req.disk_id if req.disk_id in self.failed_disks else self.failed_disks[0]
                try:
                    if self.config.raid_level == 0:
                        raise DiskException("RAID-0 has no backup copies, so a broken drive cannot be rebuilt.")
                    self.controller.reconstruct_disk(target_id)
                    if self.config.raid_level == 6:
                        present = {d.disk_id for d in self.controller.disks}
                        self.failed_disks = [d for d in self.failed_disks if d not in present]
                    else:
                        self.failed_disks.remove(target_id)
                    self.rebuilding_active = len(self.failed_disks) > 0
                    severity = "RECOVERED"
                    title = f"Repaired Drive {target_id}"
                    detail = f"Rebuilt every lost byte back onto replacement Drive {target_id}."
                    causal = [
                        f"Disks: Replacement Drive {target_id} was rebuilt from parity/mirror copies.",
                        "Security: Data accuracy and uptime scores returned to normal.",
                    ]
                except Exception as exc:
                    severity = "CRITICAL"
                    title = f"Could Not Repair Drive {target_id}"
                    detail = str(exc)
                    causal = [f"Disks: Repair failed — {exc}", "Backups: You will need to restore from a backup copy."]

        elif req.action == "INJECT_BITROT":
            if self.controller.disks:
                d_obj = next((d for d in self.controller.disks if d.disk_id == req.disk_id), self.controller.disks[0])
                stripe = min(req.stripe_idx or 0, max(0, len(d_obj.data) - 1))
                if len(d_obj.data) > 0:
                    orig = d_obj.data[stripe]
                    val = int(orig, 2) ^ 0b00000001
                    corrupt = format(val, bin_format)
                    d_obj.data[stripe] = corrupt
                    self.bitrot_events.append({"disk_id": d_obj.disk_id, "stripe": stripe, "orig": orig, "corrupt": corrupt})
                    severity = "CRITICAL" if self.failed_disks else "WARN"
                    title = f"Silent Byte Error on Drive {d_obj.disk_id} (Row {stripe})"
                    detail = f"1 bit flipped silently from {orig[2:]} to {corrupt[2:]}."
                    causal = [
                        f"Disks: Silent media corruption changed a byte on Drive {d_obj.disk_id}.",
                        "Health: If another drive is already broken, this can cause permanent data loss.",
                    ]

        elif req.action == "SCRUB_PARITY":
            healed = 0
            for evt in list(self.bitrot_events):
                for d in self.controller.disks:
                    if d.disk_id == evt["disk_id"] and evt["stripe"] < len(d.data):
                        d.data[evt["stripe"]] = evt["orig"]
                        healed += 1
            self.bitrot_events.clear()
            severity = "RECOVERED"
            title = f"Fixed {healed} Corrupted Byte(s)"
            detail = "Scanned all drives against their parity checks and repaired bad bytes."
            causal = ["Disks: Background scan fixed silent byte errors.", "Accuracy score restored."]

        elif req.action == "SNAPSHOT":
            snap_id = len(self.snapshots) + 1
            self.snapshots.append(
                {
                    "id": snap_id,
                    "tick": self.tick,
                    "mode": self.config.snapshot_mode,
                    "files_count": len(self.payload_log),
                    "overhead_pct": 14 if self.config.snapshot_mode == "COW" else 6,
                }
            )
            severity = "INFO"
            title = f"Saved Snapshot #{snap_id}"
            detail = f"Took an instant restore point using {self.config.snapshot_mode}."
            causal = [f"Backups: Saved Snapshot #{snap_id} for quick rollback."]

        elif req.action == "WWN_SPOOF_ATTACK":
            self.wwn_spoof_active = True
            if self.config.zoning_mode == "HARD_PORT":
                self.wwn_spoof_blocked = True
                severity = "WARN"
                title = "Fake Server Attack Blocked!"
                detail = "An unknown machine tried to pretend to be your server, but Hard Port Zoning blocked that switch port."
                self.fabric_frames.append({"seq": str(len(self.fabric_frames)+1), "frame": "PLOGI_SPOOF", "src": "Rogue_Port_4", "dst": "0x010200", "result": "DROPPED (Wrong Port)"})
                causal = ["Network: Switch checked the physical cable port and blocked the intruder.", "Security: Your data stayed private."]
            else:
                self.wwn_spoof_blocked = False
                severity = "CRITICAL"
                title = "SECURITY BREACH: Fake Server Connected!"
                detail = f"Because zoning is set to '{self.config.zoning_mode}', a fake machine copied your server ID and accessed your files."
                self.fabric_frames.append({"seq": str(len(self.fabric_frames)+1), "frame": "PLOGI_SPOOF", "src": "Fake Server ID", "dst": "0x010200", "result": "ALLOWED -> DATA EXPOSED"})
                causal = ["Network: Soft/Open zoning trusted the faked ID.", "Security: Privacy and Data Accuracy scores dropped sharply."]

        elif req.action == "WAN_LINK_CUT":
            self.wan_link_up = not self.wan_link_up
            severity = "WARN" if not self.wan_link_up else "RECOVERED"
            title = "Remote Backup Line Cut!" if not self.wan_link_up else "Remote Backup Line Reconnected"
            detail = (
                "The network link to the backup building went down, so offsite copies are falling behind."
                if not self.wan_link_up
                else "The remote link is back up and offsite backups caught up."
            )
            if self.wan_link_up:
                self.async_lag_bytes = 0
            causal = [
                f"Network: Remote cable is {'DOWN' if not self.wan_link_up else 'ONLINE'}.",
                "Backups: Offsite recovery window updated.",
            ]

        elif req.action == "MGMT_BREACH":
            self.mgmt_compromised = not self.config.mgmt_rbac_mfa
            if self.config.mgmt_rbac_mfa:
                severity = "WARN"
                title = "Admin Login Attack Blocked by 2FA"
                detail = "Someone tried to break into the admin dashboard, but 2-step login stopped them."
            else:
                severity = "CRITICAL"
                title = "BREACH: Admin Dashboard Hacked!"
                detail = "Someone broke into the storage admin controls because 2-step login (MFA) was turned off."
            causal = ["Security: Checked admin login protections."]

        elif req.action == "THIN_SPIKE":
            add_gb = req.thin_add_gb or 400
            self.thin_allocated_gb += add_gb
            exhausted = self.thin_allocated_gb >= self.config.physical_pool_gb
            severity = "CRITICAL" if exhausted else "WARN"
            title = "STORAGE FULL (100% Used)!" if exhausted else f"Storage Space Jumped +{add_gb} GB"
            detail = (
                f"Apps wrote {self.thin_allocated_gb:.0f} GB, filling the {self.config.physical_pool_gb} GB physical pool. New writes are stuck!"
                if exhausted
                else f"Used space rose to {self.thin_allocated_gb:.0f} GB out of {self.config.physical_pool_gb} GB."
            )
            causal = ["Space: Thin pool ran out of real disk space!" if exhausted else "Space: More storage space allocated."]

        elif req.action == "RESTORE_CDP":
            if self.config.cdp_enabled and self.cdp_journal:
                self.bitrot_events.clear()
                self.wwn_spoof_active = False
                self.wwn_spoof_blocked = False
                severity = "RECOVERED"
                title = "Instant Rollback Completed"
                detail = f"Restored clean files from the continuous save history ({len(self.cdp_journal)} saved changes)."
                causal = ["Backups: Continuous history restored clean data in minutes."]
            else:
                severity = "WARN"
                title = "Continuous History Not Enabled"
                detail = "Continuous protection is off, so recovery would require a slow traditional backup restore."

        elif req.action == "HEAL_ALL":
            for did in list(self.failed_disks):
                if self.config.raid_level != 0:
                    try:
                        self.controller.reconstruct_disk(did)
                    except Exception:
                        pass
            present = {d.disk_id for d in self.controller.disks}
            self.failed_disks = [d for d in range(self.config.num_disks) if d not in present]
            self.bitrot_events.clear()
            self.wwn_spoof_active = False
            self.wwn_spoof_blocked = False
            self.mgmt_compromised = False
            self.wan_link_up = True
            self.async_lag_bytes = 0
            self.rebuilding_active = False
            self.current_host_iops = self.config.host_iops
            if self.thin_allocated_gb >= self.config.physical_pool_gb:
                self.thin_allocated_gb = round(self.config.physical_pool_gb * 0.65, 1)
            severity = "RECOVERED"
            title = "Everything Fixed & Reset to Healthy"
            detail = "Rebuilt drives, fixed byte errors, kicked out intruders, and freed space."
            causal = ["All systems returned to healthy status."]

        return self._record_snapshot(title, detail, severity, causal)

    def fork_and_replay(self, fork_tick: int, alt_config: UniverseConfig, label: str) -> Dict[str, Any]:
        """
        WORLD-FIRST FEATURE: Counterfactual Multiverse Forking.
        Takes the exact sequence of actions from tick 0..end, swaps the architecture to alt_config
        at fork_tick, replays all events deterministically, and returns a side-by-side Multiverse Diff.
        """
        alt_universe = StorageUniverse(alt_config, seed_initial=True)
        for req in self.action_history:
            alt_universe.apply_action(req, record_history=True)

        orig_final = self.timeline[-1]
        alt_final = alt_universe.timeline[-1]

        return {
            "label": label,
            "fork_tick": fork_tick,
            "primary_final": orig_final,
            "alternate_final": alt_final,
            "primary_timeline": self.timeline,
            "alternate_timeline": alt_universe.timeline,
            "delta": {
                "response_time_ms": round(alt_final["unit1_physics"]["response_time_ms"] - orig_final["unit1_physics"]["response_time_ms"], 2),
                "utilization_pct": round(alt_final["unit1_physics"]["utilization_pct"] - orig_final["unit1_physics"]["utilization_pct"], 1),
                "rpo_seconds": alt_final["unit4_replication"]["rpo_seconds"] - orig_final["unit4_replication"]["rpo_seconds"],
                "rto_minutes": alt_final["unit4_replication"]["rto_minutes"] - orig_final["unit4_replication"]["rto_minutes"],
                "cia_overall": round(alt_final["unit5_security"]["cia_overall"] - orig_final["unit5_security"]["cia_overall"], 1),
                "primary_data_survived": orig_final["unit2_raid"]["data_integrity_ok"],
                "alternate_data_survived": alt_final["unit2_raid"]["data_integrity_ok"],
                "primary_breached": orig_final["unit3_san"]["rogue_lun_access"] or orig_final["unit5_security"]["domains"]["Management_Domain"] == "COMPROMISED",
                "alternate_breached": alt_final["unit3_san"]["rogue_lun_access"] or alt_final["unit5_security"]["domains"]["Management_Domain"] == "COMPROMISED",
            },
        }

    def discover_chaos_dna(self) -> Dict[str, Any]:
        """
        WORLD-FIRST FEATURE: Adversarial Chaos DNA & Minimum-Catastrophe Solver.
        Models the live 5-unit architecture as a weighted NetworkX causal failure graph,
        discovers the exact lowest-cost cascading fault/attack chain that leads to
        TOTAL_CATASTROPHE (Data Loss or Security Breach), and emits a One-Click Hardened Prescription.
        """
        snap = self.timeline[-1]
        cfg = self.config
        g = nx.DiGraph()

        # Nodes across Units I-V
        nodes = [
            ("HOST_WORKLOAD", "App Traffic"),
            ("THIN_POOL", "Storage Space Pool"),
            ("FC_FABRIC", "SAN Network & Zoning"),
            ("RAID_ARRAY", f"RAID-{cfg.raid_level} Drives"),
            ("REPL_SITE", "Backups & Offsite Sync"),
            ("MGMT_PLANE", "Admin Console"),
            ("CATASTROPHE", "DATA LOSS / OUTAGE"),
        ]
        for nid, lbl in nodes:
            g.add_node(nid, label=lbl)

        # Weighted difficulty (1 = trivial single fault, 10 = near-impossible)
        tol = RAID_META[cfg.raid_level]["fault_tolerance"]
        spare_bonus = cfg.hot_spares

        raid_loss_weight = 1 + tol + spare_bonus
        g.add_edge("HOST_WORKLOAD", "RAID_ARRAY", weight=1, mechanism="Write amplification & IOPS queuing")
        g.add_edge(
            "RAID_ARRAY",
            "CATASTROPHE",
            weight=raid_loss_weight,
            mechanism=f"Kill {tol + 1} disk(s) (or {tol} disk + Bit-Rot URE) > RAID-{cfg.raid_level} tolerance",
        )

        thin_weight = 2 if cfg.provisioning_mode == "THIN" and (cfg.subscribed_gb > cfg.physical_pool_gb) else 7
        g.add_edge("HOST_WORKLOAD", "THIN_POOL", weight=1, mechanism="Rapid data growth")
        g.add_edge(
            "THIN_POOL",
            "CATASTROPHE",
            weight=thin_weight,
            mechanism="Thin oversubscription hits 100% physical pool -> Host Write Stall",
        )

        zone_weight = 1 if cfg.zoning_mode in ("NONE", "SOFT_WWN") else 8
        g.add_edge("FC_FABRIC", "RAID_ARRAY", weight=zone_weight, mechanism=f"WWN Spoof bypasses {cfg.zoning_mode} zoning")
        g.add_edge(
            "FC_FABRIC",
            "CATASTROPHE",
            weight=zone_weight + (1 if cfg.fc_link_encryption else 0),
            mechanism="Rogue initiator mounts & wipes LUN via weak zoning",
        )

        mgmt_weight = 1 if not cfg.mgmt_rbac_mfa else 8
        g.add_edge("MGMT_PLANE", "CATASTROPHE", weight=mgmt_weight, mechanism="Unauthenticated Mgmt console deletes LUN/Snapshots")

        repl_weight = 2 if (not cfg.cdp_enabled and cfg.replication_mode in ("NONE", "ASYNC")) else 6
        g.add_edge("RAID_ARRAY", "REPL_SITE", weight=1, mechanism="Corrupted/lost blocks require DR failover")
        g.add_edge("REPL_SITE", "CATASTROPHE", weight=repl_weight, mechanism="WAN cut / missing CDP causes RPO violation")

        # Find shortest weighted catastrophe path from entry points
        entry_points = ["HOST_WORKLOAD", "FC_FABRIC", "MGMT_PLANE"]
        best_path = None
        best_cost = 999
        all_paths = []
        for ep in entry_points:
            try:
                p = nx.shortest_path(g, source=ep, target="CATASTROPHE", weight="weight")
                cost = nx.path_weight(g, p, weight="weight")
                steps = [
                    {
                        "from": g.nodes[p[i]]["label"],
                        "to": g.nodes[p[i + 1]]["label"],
                        "weight": g.edges[p[i], p[i + 1]]["weight"],
                        "mechanism": g.edges[p[i], p[i + 1]]["mechanism"],
                    }
                    for i in range(len(p) - 1)
                ]
                all_paths.append({"entry": ep, "cost": cost, "steps": steps})
                if cost < best_cost:
                    best_cost = cost
                    best_path = {"entry": ep, "cost": cost, "steps": steps}
            except nx.NetworkXNoPath:
                pass

        # Build optimal prescription
        prescribed = cfg.model_copy(
            update={
                "drive_type": "NVME_FLASH" if snap["unit1_physics"]["utilization_pct"] > 75 else cfg.drive_type,
                "raid_level": 6,
                "num_disks": max(6, cfg.num_disks),
                "hot_spares": max(1, cfg.hot_spares),
                "zoning_mode": "HARD_PORT",
                "cdp_enabled": True,
                "replication_mode": "THREE_SITE_CASCADE",
                "encryption_at_rest": True,
                "fc_link_encryption": True,
                "mgmt_rbac_mfa": True,
                "cloud_tiering": True,
            }
        )

        resilience_score = min(100, round((best_cost / 9.0) * 100.0, 1))
        return {
            "resilience_score": resilience_score,
            "minimum_catastrophe_cost": best_cost,
            "minimum_catastrophe_path": best_path,
            "all_attack_paths": sorted(all_paths, key=lambda x: x["cost"]),
            "recommended_config": prescribed.model_dump(),
            "graph_nodes": [{"id": n, "label": d["label"]} for n, d in g.nodes(data=True)],
            "graph_edges": [
                {"source": u, "target": v, "weight": d["weight"], "mechanism": d["mechanism"]}
                for u, v, d in g.edges(data=True)
            ],
        }

from __future__ import annotations
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class UniverseConfig(BaseModel):
    # Unit I: Disk Physics & Provisioning
    drive_type: Literal["HDD_7200", "HDD_15000", "SSD_SAS", "NVME_FLASH"] = "HDD_15000"
    host_iops: int = Field(default=600, ge=50, le=50000)
    read_ratio: float = Field(default=0.7, ge=0.0, le=1.0)
    io_size_kb: int = Field(default=16, ge=4, le=256)
    provisioning_mode: Literal["THICK", "THIN"] = "THIN"
    physical_pool_gb: int = Field(default=1000, ge=100, le=100000)
    subscribed_gb: int = Field(default=1400, ge=100, le=200000)

    # Unit II: RAID & Intelligent Storage
    raid_level: Literal[0, 1, 4, 5, 6, 10] = 5
    num_disks: int = Field(default=5, ge=2, le=12)
    hot_spares: int = Field(default=1, ge=0, le=3)
    cache_enabled: bool = True
    cache_size_mb: int = Field(default=512, ge=64, le=16384)
    storage_protocol: Literal["UNIFIED_BLOCK_NAS_OBJECT", "BLOCK_FC_LUN", "OBJECT_S3"] = "UNIFIED_BLOCK_NAS_OBJECT"

    # Unit III: DAS, SCSI & FC SAN
    san_topology: Literal["DAS_SCSI", "FC_P2P", "FC_AL", "FC_SWITCHED_FABRIC", "THREE_SITE_SAN"] = "THREE_SITE_SAN"
    zoning_mode: Literal["NONE", "SOFT_WWN", "HARD_PORT"] = "SOFT_WWN"
    fc_speed_gbps: Literal[8, 16, 32, 64] = 32

    # Unit IV: Backup & Replication
    backup_method: Literal["FULL", "INCREMENTAL", "DIFFERENTIAL", "SYNTHETIC_FULL", "NAS_NDMP"] = "INCREMENTAL"
    snapshot_mode: Literal["COW", "ROW"] = "COW"
    cdp_enabled: bool = False
    replication_mode: Literal["NONE", "ASYNC", "SYNC", "THREE_SITE_CASCADE"] = "ASYNC"

    # Unit V: Security & Cloud Tiering
    encryption_at_rest: bool = True
    fc_link_encryption: bool = False
    mgmt_rbac_mfa: bool = False
    cloud_tiering: bool = True


class ActionRequest(BaseModel):
    action: Literal[
        "WRITE_FILE",
        "IOPS_BURST",
        "FAIL_DISK",
        "RECONSTRUCT_DISK",
        "INJECT_BITROT",
        "SCRUB_PARITY",
        "SNAPSHOT",
        "WWN_SPOOF_ATTACK",
        "WAN_LINK_CUT",
        "MGMT_BREACH",
        "THIN_SPIKE",
        "RESTORE_CDP",
        "HEAL_ALL",
    ]
    payload: Optional[str] = None
    disk_id: Optional[int] = None
    stripe_idx: Optional[int] = None
    burst_iops: Optional[int] = None
    cdp_tick: Optional[int] = None
    thin_add_gb: Optional[int] = None


class ForkRequest(BaseModel):
    fork_tick: int = Field(ge=0)
    alt_config: UniverseConfig
    label: str = "Alternate Timeline B"

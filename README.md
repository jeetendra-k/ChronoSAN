# StorageLab (ChronoSAN) — Interactive Storage & Disaster Recovery Simulator

Built on top of **[erikm6872/RAID-Simulator](https://github.com/erikm6872/RAID-Simulator)** (Erik McLaughlin, Tyler Wright & Dave Robins), expanded to cover the full **Information Storage and Management (ISM)** curriculum in a clean, interactive web simulator.

## What's Included

- **Real Byte-Level RAID Engine (`RAIDClasses/`)**
  - Supports RAID-0, RAID-1, RAID-4, RAID-5, **RAID-10**, and a newly implemented **Dual-Parity $\text{GF}(2^8)$ Reed-Solomon RAID-6** (`RAID6Controller.py`) that reconstructs any 2 simultaneous disk failures.
- **Full ISM Simulation (`chronosan/`)**
  - **Speed & Space:** Drive geometry (seek, rotational latency, transfer), Little's Law queue depth, $M/M/1$ response curve, and Thin/Thick Provisioning.
  - **Drives & Data:** Interactive byte-by-byte drive platter viewer, hot spares, controller cache, bit-rot injection/scrubbing, and unified Block/NAS/Object views.
  - **Network & Zoning:** DAS/SCSI, Fibre Channel topologies, `FLOGI` / `PLOGI` / `PRLI` handshakes, and Soft vs. Hard Port Zoning against WWN spoofing.
  - **Backups & Sync:** `CoW`/`RoW` snapshots, Continuous Data Protection (CDP) journal, backup methods (Full, Incremental, Differential, Synthetic Full, NAS NDMP), RPO/RTO tracking, and 3-site replication.
  - **Security & Weak-Spot Finder:** Live Privacy/Accuracy/Uptime (CIA) scores and an automatic `networkx` graph analyzer that identifies the easiest failure/attack chain and fixes weak spots in one click.
- **Time-Travel & Side-by-Side Comparison**
  - Rewind/replay every event step-by-step across all subsystems, and fork a **What-If Comparison** to replay the exact same failures on a safer setup side-by-side.

## Quick Start

```bash
pip install -r requirements.txt
python run_chronosan.py
```

Then open **http://127.0.0.1:8765** in your browser.

### Run Tests

```bash
python tests_chronosan.py
```

### Original CLI Mode

```bash
python main.py -l 6 -n 5 -f 2 -d "ISM Storage Test"
```

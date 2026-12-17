"""Launch ChronoSAN 5-Unit ISM Causal Storage Twin on http://127.0.0.1:8765"""

import uvicorn


if __name__ == "__main__":
    print("Starting ChronoSAN (Base: erikm6872/RAID-Simulator + 5-Unit ISM Causal Twin)...")
    print("Open http://127.0.0.1:8765 in your browser.")
    uvicorn.run("chronosan.server:app", host="127.0.0.1", port=8765, log_level="info")

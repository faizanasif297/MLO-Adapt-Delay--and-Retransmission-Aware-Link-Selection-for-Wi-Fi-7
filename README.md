# MLO-Adapt: Delay- and Retransmission-Aware Link Selection for Wi-Fi 7

Python simulation of a two-link Wi-Fi 7 Multi-Link Device. It compares link selection policies for one delay-sensitive flow: round-robin, static split, oracle earliest-available, shortest own queue, and our MLO-Adapt (v1, v2, v3).

## 1. Requirements
- Python 3.8 or newer
- numpy and matplotlib (see `requirements.txt`)

## 2. Setup
```bash
git clone https://github.com/faizanasif297/MLO-Adapt-Delay--and-Retransmission-Aware-Link-Selection-for-Wi-Fi-7.git
cd MLO-Adapt-Delay--and-Retransmission-Aware-Link-Selection-for-Wi-Fi-7
python -m pip install -r requirements.txt
```
On Windows use `python`; on Linux/macOS use `python3` if `python` is not available.

## 3. Input
No dataset is needed. Traffic is generated randomly from a seed. Scenarios, traffic rates and scheduler settings are defined at the top of `run_experiments.py`.

## 4. Run
```bash
python run_experiments.py
```
Takes about 1 to 2 minutes. It prints one line per scenario and policy and writes `results.csv` and `results_figure.png`.

## 5. Other commands
- `python ablation.py`: switches off one part of v2 at a time (about 25 seconds)
- `python make_tables.py`: compares v3 with the shortest own queue baseline and writes `results_summary.csv`
- `python confirm_seeds.py`: checks v3 against v2 on seeds 31-50 that were not used for tuning or reporting
- `python confirm_seeds.py > seed_check.txt`: saves that check to a text file (optional)
- `python load_sweep.py`: sweeps offered traffic load (500-5000 packets/s) and writes `load_sweep.csv` and `load_sweep.png` (about 1.5 minutes)
- `python demo_ui.py`: starts a local demo dashboard at `http://127.0.0.1:8000` (opens in your browser; Ctrl+C to stop)

## 6. Expected output
`run_experiments.py` prints 35 lines (5 scenarios x 7 policies) with mean, p95 and p99 delay in ms, jitter, retries per packet, delivery ratio, throughput in Mbps and link switches per second. It writes `results.csv` and `results_figure.png`.

## 7. Reproducing the results
Seeds 1-10 were used for tuning and seeds 11-30 are reported. Running `python run_experiments.py` with the committed code gives the same `results.csv`. Running `python make_tables.py` gives the same `results_summary.csv`. `seed_check.txt` records the confirmation run on unseen seeds 31-50.

## 8. Demo dashboard
```bash
python demo_ui.py
```
This starts a local web server and opens `http://127.0.0.1:8000` in the browser. It uses only the Python standard library and the project modules, and reads the existing CSV files from the folder.

- **Overview**: headline result, how to run, and honest notes for the viva.
- **Results**: v3 vs shortest own queue summary, full 35-row table with scenario/policy filters, and `results_figure.png`.
- **Live Demo**: runs a fresh simulation for one scenario on 1, 3, 5 or 10 seeds and shows all 7 policies. One seed takes about 1 second.
- **Load Sweep**: key points, `load_sweep.png`, and the `load_sweep.csv` data with filters. The figure and table are the saved 10-seed run, so they stay fixed; the **Live point check** form recomputes one scenario/rate point on the spot (about 1 second for 1 seed) and shows v3 against shortest own queue and the oracle.

To use a different port, set `MLO_DEMO_PORT` (for example `set MLO_DEMO_PORT=8080` on Windows). To stop the server, press Ctrl+C in the terminal.

## Files
- `mlo_simulator.py`: links, retransmission model, baseline schedulers, MLO-Adapt v1, simulation loop
- `new_schedulers.py`: shortest own queue, MLO-Adapt v2 and v3
- `run_experiments.py`: scenarios, metrics, table and figure
- `ablation.py`, `make_tables.py`, `confirm_seeds.py`, `load_sweep.py`: extra checks and load sweep
- `demo_ui.py`, `demo_ui.html`: local browser dashboard for the demo/viva (standard library only)
- `results.csv`, `results_figure.png`, `results_summary.csv`, `seed_check.txt`, `load_sweep.csv`, `load_sweep.png`: outputs from the current code

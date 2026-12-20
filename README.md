# MLO-Adapt: Delay- and Retransmission-Aware Link Selection for Wi-Fi 7

Python simulation of a two-link Wi-Fi 7 Multi-Link Device. It compares link selection policies for one delay-sensitive flow: round-robin, static split, oracle earliest-available, shortest own queue, and our MLO-Adapt (v1, v2, v3).

## 1. Requirements
- Python 3.8 or newer
- numpy and matplotlib (see requirements.txt)

## 2. Setup
    git clone https://github.com/faizanasif297/MLO-Adapt-Delay--and-Retransmission-Aware-Link-Selection-for-Wi-Fi-7.git
    cd MLO-Adapt-Delay--and-Retransmission-Aware-Link-Selection-for-Wi-Fi-7
    pip install -r requirements.txt

## 3. Input
No dataset is needed. Traffic is generated randomly from a seed. Scenarios and rates are defined at the top of run_experiments.py.

## 4. Run
    python run_experiments.py

Takes about 1 to 2 minutes.

## 5. Other commands
- python ablation.py: switches off one part of v2 at a time (about 25 seconds)
- python make_tables.py: compares v3 with the shortest own queue baseline and writes results_summary.csv
- python confirm_seeds.py: checks v3 against v2 on seeds 31-50 that were not used for tuning or reporting

## 6. Expected output
run_experiments.py prints 35 lines (5 scenarios x 7 policies) with mean, p95 and p99 delay in ms, jitter, retries per packet, delivery ratio, throughput in Mbps and link switches per second. It writes results.csv and results_figure.png.

## 7. Reproducing the results
Seeds 1-10 were used for tuning and seeds 11-30 are reported. Running python run_experiments.py with the committed code gives the same results.csv.

## Files
- mlo_simulator.py: links, retransmission model, baseline schedulers, MLO-Adapt v1, simulation loop
- new_schedulers.py: shortest own queue, MLO-Adapt v2 and v3
- run_experiments.py: scenarios, metrics, table and figure
- ablation.py, make_tables.py, confirm_seeds.py: extra checks
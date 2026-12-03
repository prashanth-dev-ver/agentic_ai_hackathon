# 5G NR Cell PRB Congestion and Interference Triage Report

## Valid Cells
- **GNB-BLR-01**: PRB 62.4% (Busy), SINR 18.2 dB (Good), BLER 1.8% (Healthy) - Status: OK
- **GNB-BLR-02**: PRB 94.1% (Congested), SINR 1.4 dB (Poor), BLER 14.6% (Degraded) - Status: Congestion & Interference
- **GNB-BLR-03**: PRB 58.0% (Busy), SINR 16.5 dB (Good), BLER 2.4% (Healthy) - Status: OK

## Quarantined Corrupt Rows
- None (0 quarantined rows).

## Actionable Diagnosis
Cell GNB-BLR-02 exhibits severe PRB congestion (94.1% > 85% SLA limit) coupled with high interference (SINR 1.4 dB < 3 dB) and elevated block error rate (BLER 14.6%). Immediate action is required to offload traffic or adjust tilt/power parameters to mitigate interference on GNB-BLR-02.
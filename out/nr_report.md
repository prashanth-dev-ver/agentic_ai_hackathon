# 5G NR Cell Triage Report

## Valid Cells
- **GNB-BLR-01**: PRB 62.4% (Busy), SINR 18.2 dB (Good), BLER 1.8% (Healthy) - Status: OK
- **GNB-BLR-02**: PRB 94.1% (Congested), SINR 1.4 dB (Poor), BLER 14.6% (Degraded) - Status: Congestion & Interference
- **GNB-BLR-03**: PRB 58.0% (Busy), SINR 16.5 dB (Good), BLER 2.4% (Healthy) - Status: OK

## Quarantined Corrupt Rows
- None

## Actionable Diagnosis
GNB-BLR-02 suffers from severe PRB congestion (94.1%) combined with high interference (SINR 1.4 dB) and degraded block error rate (14.6%). Immediate actions include offloading traffic to neighboring cells (GNB-BLR-01/03), investigating external RF interference sources, and checking power settings or antenna tilt.
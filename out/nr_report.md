# 5G NR Cell Triage Report

## Valid Cells Analysis
- **GNB-BLR-01**: PRB utilization is 62.4% (Busy), SINR is 18.2 dB (Good), BLER is 1.8% (Healthy). Status: OK.
- **GNB-BLR-02**: PRB utilization is 94.1% (Congested), SINR is 1.4 dB (Poor), BLER is 14.6% (Degraded). Status: Congestion and Interference.
- **GNB-BLR-03**: PRB utilization is 58.0% (Busy), SINR is 16.5 dB (Good), BLER is 2.4% (Healthy). Status: OK.

## Quarantined Corrupt Rows
- None.

## Actionable Diagnosis
GNB-BLR-02 exhibits severe PRB congestion (>85% SLA threshold) coupled with poor SINR and degraded BLER. Immediate offloading, power control adjustments, and interference mitigation are recommended.
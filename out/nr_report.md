# 5G NR Cell PRB Congestion and Interference Triage Report

## Valid Cells
- **GNB-BLR-01**: PRB: 62.4% (Busy), SINR: 18.2 dB (Good), BLER: 1.8% (Healthy), Status: ok
- **GNB-BLR-02**: PRB: 94.1% (Congested), SINR: 1.4 dB (Poor), BLER: 14.6% (Degraded), Status: congestion_interference
- **GNB-BLR-03**: PRB: 58.0% (Busy), SINR: 16.5 dB (Good), BLER: 2.4% (Healthy), Status: ok

## Quarantined Corrupt Rows
- None

## Actionable Diagnosis
GNB-BLR-02 exhibits severe PRB congestion (94.1%) combined with poor SINR (1.4 dB) and degraded BLER (14.6%), pointing to high interference and heavy traffic load. Immediate offloading, antenna tilt optimization, and power control adjustments are recommended.
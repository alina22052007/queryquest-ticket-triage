# 10-Run Prompt Reliability Results

- **Measured At (UTC):** 2026-12-10T19:18:02.284425+00:00
- **Ticket Tested:** `T001`
- **Scope:** `p1`
- **Provider / Model:** `secondary:qwen/qwen3.8-27b`
- **Total Runs:** `10`

## Per-Run Table

| Run # | json_valid | category | urgency | variation | retried | latency_ms |
| :---: | :---: | :--- | :--- | :--- | :---: | ---: |
| 1 | True | refund_request | medium | none | False | 831.6 |
| 2 | True | refund_request | medium | none | False | 866.8 |
| 3 | True | refund_request | medium | none | False | 954.5 |
| 4 | True | refund_request | medium | none | False | 949.7 |
| 5 | True | refund_request | medium | none | False | 732.1 |
| 6 | True | refund_request | medium | none | False | 778.7 |
| 7 | True | refund_request | medium | none | False | 982.6 |
| 8 | True | refund_request | medium | none | False | 588.4 |
| 9 | True | refund_request | medium | none | False | 897.7 |
| 10 | True | refund_request | medium | none | False | 526.2 |

## Computed Consistency Summary (From Measured Runs)

- **Valid JSON Rate:** `10/10` (`100.0%`)
- **Category Agreement:** `refund_request` appeared in `10/10` valid runs (`100.0%`)
- **Urgency Agreement:** `medium` appeared in `10/10` valid runs (`100.0%`)
- **Joint `(category, urgency)` Agreement:** `refund_request / medium` in `10/10` total runs (`100.0%`)
- **Zero-Variation Runs (Exact Payload Match to Baseline):** `10/10`
- **Latency (ms) — Min / Mean / Median / Max:** `526.2` / `810.8` / `849.2` / `982.6`

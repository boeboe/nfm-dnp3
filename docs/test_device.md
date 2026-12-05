# Test Device — DNP3 Connection

Live outstation used for connection checks via `test_connection.py`.

## Connection

| Setting | Value |
|---|---|
| Host | 10.248.111.2 |
| Port | 4001 |
| Master address | **9901** |
| Outstation address | 10004 |
| Protocol | DNP3 over TCP/IP |
| Response timeout | 5.0 s |
| Connection timeout | 10.0 s (default) |

Configured in `test_connection.py`:

```bash
python3 test_connection.py
```

> The outstation addresses responses to master **9901**. Using master address `1`
> previously appeared to work only because the driver accepted frames for any
> destination; that bug is fixed — wrong master addresses now time out.

## Poll summary

Captured 2026-11-29 via Class 0 read (`read_class(0)`), after receive fixes.

| Category | Count |
|---|---|
| Binary Inputs (Group 1) | 12 (indexes 0–11) |
| Analog Inputs (Group 30) | 40 (indexes 0–39) |
| Counters (Group 20) | 16 (indexes 0–15) |
| Binary Outputs | 0 |
| Analog Outputs | 0 |
| IIN | Clean (no error or event flags) |

> No named/tag map (point names, scales, or engineering units) is available in this repo.
> Values below are last observed readings; they change over time.

## Point map — Binary Inputs (Group 1)

| Index | Last value | Status |
|---|---|---|
| 0 | False | online |
| 1 | False | online |
| 2 | False | online |
| 3 | False | online |
| 4 | True | online |
| 5 | True | online |
| 6 | True | online |
| 7 | True | online |
| 8 | False | online |
| 9 | False | online |
| 10 | False | online |
| 11 | False | online |

## Point map — Analog Inputs (Group 30)

| Index | Last value | Status |
|---|---|---|
| 0 | 9601 | online |
| 1 | 1325 | online |
| 2 | 9693 | online |
| 3 | 9873 | online |
| 4 | 10063 | online |
| 5 | 10042 | online |
| 6 | 25390 | online |
| 7 | 25445 | online |
| 8 | 25390 | online |
| 9 | -8 | online |
| 10 | 9596 | online |
| 11 | 1328 | online |
| 12 | 9688 | online |
| 13 | 9868 | online |
| 14 | 10057 | online |
| 15 | 10037 | online |
| 16 | 25392 | online |
| 17 | 25448 | online |
| 18 | 25391 | online |
| 19 | -32 | online |
| 20 | 8330 | online |
| 21 | 1193 | online |
| 22 | 8416 | online |
| 23 | 8730 | online |
| 24 | 8725 | online |
| 25 | 8567 | online |
| 26 | 25392 | online |
| 27 | 25457 | online |
| 28 | 25393 | online |
| 29 | -8 | online |
| 30 | 8330 | online |
| 31 | 1194 | online |
| 32 | 8415 | online |
| 33 | 8730 | online |
| 34 | 8724 | online |
| 35 | 8568 | online |
| 36 | 25394 | online |
| 37 | 25458 | online |
| 38 | 25393 | online |
| 39 | -7 | online |

## Point map — Counters (Group 20)

| Index | Last value | Status |
|---|---|---|
| 0 | 38528 | online |
| 1 | 1 | online |
| 2 | 38528 | online |
| 3 | 61906 | online |
| 4 | 38528 | online |
| 5 | 1 | online |
| 6 | 38528 | online |
| 7 | 61879 | online |
| 8 | 38528 | online |
| 9 | 12 | online |
| 10 | 38528 | online |
| 11 | 31603 | online |
| 12 | 38528 | online |
| 13 | 12 | online |
| 14 | 38528 | online |
| 15 | 31633 | online |

## Notes

- Full static data is returned by a Class 0 poll (`read_class(0)` or integrity poll when Class 0 is included and returned). Responses often span **two transport segments**; the driver must reassemble both before parsing.
- An integrity poll may also return Class 1/2/3 event objects (e.g. Group 32 analog events) with a sparse subset of indexes — that is not a truncated Class 0 map.
- Binary/analog outputs were not present in Class 0 responses from this device.

# Final SOC correction and recharge waiting

> **Port notation:** **UART0 = RS485-1/RS485-2 (shared pack bus)**; **UART1 = RS485 pair in the CAN socket**; **UART2 = local display/Bluetooth port**. UART1 carries RS485 traffic; the actual CAN interface uses separate pins in the same socket.

## Why can a pack stay at 99%?

[Issue #1](https://github.com/privatecoder/seplos-emu1101-docs/issues/1) asks whether a pack already at 99% can miss the full indication, whether firmware can address it and what that means for balancing and protection.

**Yes.** In OEM 16.06.13 the timed voltage path writes full remaining charge Q and sets the native full flag together only below 99.0%. At 99.0% through 100.0% it skips both. With the flag initially clear and no separate trigger, waiting never starts through this path. An integer readout of 99% can represent either side of the comparison. A displayed 100% can coexist with continued charging.

**Light 1.5.7** adds observation only. **Full 1.6.8** adds a per-pack choice. The default is OEM. Monitor observes qualification while the OEM still controls the pack. Active can request waiting at 99.0% or above while retaining both Q and the original full flag. This deliberately allows 99.9% to remain visible. No mode promises physical fullness, equal cells, a particular charging current or an exact elapsed time.

## Five quantities to distinguish

1. **Q** stores remaining charge in 0.01 As. The calculated SOC in tenths of a percent follows a Q correction on a subsequent evaluation. A separate rounded percentage controls P80.
2. **Native full** is bit 1 at `0x200000F5`. Charging overvoltage protection (OVP) also uses this flag to decide whether to correct Q once.
3. **Learning** uses separate flags in the same byte. Its full mark is bit 3. Bit 2 tracks an active learning cycle.
4. **Recharge waiting** is Event6.bit1. Full Active can supply an extra volatile source after the native event evaluation. Both sources use the existing downstream charge policy.
5. **Current** depends on the local charge path and the electrical circuit. The master's charge current limit (CCL) is a bank request. [Warnings, CCL and local current limiting](../../../analysis/firmware/states-and-triggers.md) describes the distinction.

## Decision and evidence

The source is the [pinned application](../../firmware/releases/ext-full.json). In the slow pass, learning at `0x619C` precedes OVP/UVP correction at `0x61A0`, voltage correction at `0x61A4`, `0x9250` and event processing at `0x61AC`. Charge-output evaluation follows at `0x61B0`. Current status updates later at `0x61CC`. Addresses refer to this OEM image. See [native rules and persistence](../../../analysis/firmware/soc-capacity-and-persistence.md) and [the actual Thumb tests](../../firmware/patcher/seplos/soc_tests.py).

**Why a separate timer?** The native 98% and 100% rules share a threshold and a counter. The firmware limits P0 to 3,450–3,500 mV and truncates to 10 mV steps before multiplying by N. P0 at 3.500 or 3.550 V gives 56.00 V for 16S. Raising only the ceiling has no effect at P0 = 3.500 V. Changing P0 also affects warnings, charge counting and learning. In a 280 Ah example at 98.2%, 3.510 V per cell and +1 A for one second, P0 = 3.500 V added 100 units to Q. P0 = 3.550 V added zero and changed the learning mark.

With P0 = 3.500 V, selected threshold 3.550 V, low current already qualified, waiting enabled, P80 = 96, valid inputs and no OVP, these are **Q-equivalent percentages**. The two middle rows were discarded simulations.

| Approach | 94% at 56.00 V after 31 qualifying passes | 98.9% at 56.00 V after 1,801 | 99% at 56.80 V after 1,801 |
|---|---|---|---|
| OEM | 98% | 100%, waiting | 99%, no wait |
| Raise shared threshold and add wait | 94% | 98.9% | 99%, waiting |
| Raise only the extra wait threshold | 98% | 100%, waiting | 99%, waiting |
| Separate hold for final correction and extra wait | 98% | 98.9% | 99%, waiting |

Reusing the native full flag solely to force waiting suppressed a subsequent one-shot OVP correction in the model. The output still responded to protection. A separate wait preserved the correction. Resetting the shared counter on release could delay the 98% rule. Full therefore restarts only its own qualification.

The Full hooks wrap `0x61A4` and `0x61AC` and replace the two instructions at `0x8D86`. Only the comparison operand is capped at 1,800 when the final branch is withheld. The native counter continues to run. The 23%, 70%, 90% and 98% rules, OVP/UVP paths, capacity learning, passive balancing, CCL factor and local protection thresholds retain their own code. **An earlier correction can still change Q.**

| Starting SOC | OEM timed rule | Active after all gates pass, Group5.bit1 on, P80 = 96, highest > P3 |
|---|---|---|
| 94.0%, both timers mature | Can set full at `0x8D96`, then write 98% at `0x8DC2` using the original SOC | Allow 98% first, re-evaluate the final correction on a later pass |
| 95.0–98.9% | Correct Q and set native full | Same once qualified and outside a wait |
| 99.0%, 99.5%, 99.9%, 100.0% | Skip both writes | Preserve Q and native flag, supply extra wait if permitted |

At 94.0% with P80 = 98 or 99 the OEM can produce 98% then 100% in Q and still have no wait. The event routine saw the earlier rounded SOC. With Active and P80 = 99 the three tested passes produced 98% without waiting, 100% without waiting, then 100% with waiting. From 98.9% the same sequence needs two passes. Qualification must still hold on the follow-up pass.

## Twelve operating questions

### 1. What if discharge starts or charge current rises?

A previous idle status plus a new −1 A or +4 A sample allowed the unmodified final rule to fire. Active uses the latest signed sample and the previous status without writing that status. Any negative current or previous discharge status clears both independent counters. At +3.00 A the low-current counter resets. In the 2.80–2.99 A band a previously set bit 7 keeps it reset. Below 2.80 A it can count again. A previously high native status can still cost one pass at 0 A.

High voltage can accumulate under strong charging. A new decision requires **both** more than 1,800 qualifying voltage passes and more than 30 low-current passes, plus the OEM gates. The timers can overlap. At 1,800 passes of 56.80 V a single 56.79 V sample restarts the independent voltage timer. Another 1,800 are insufficient. Pass 1,801 can qualify. Nominally a slow pass takes about a second. Interrupts, scheduling and missing samples preclude a wall-clock guarantee.

### 2. Can learned capacity change over shallow cycles?

A wait alone does not write learned capacity. The original full mark, discharge start, low-cell mark, cessation of discharge and at least one accumulated discharge hour still matter. In seeded cases learning aborted on consecutive charging call 31 or accumulated non-discharge tick 1,801. Shallow cycles without completion did not write capacity. At completion, 260 Ah removed plus 0 or 2.80 Ah residual produced 260.00 or 262.80 Ah before storage. Q and output timing can therefore influence a later result indirectly. Long-term drift needs cycle data.

### 3. Can SOC jump back to 100% repeatedly?

At exactly 99% of 280 Ah, −1 A for one second removes only 0.000278 Ah. Truncation can already yield 98.9%. With mature voltage counters the native path can replace the debit twice in two shallow excursions. Active withholds this timed anchor during discharge and existing waits. A fresh dwell after release can allow another correction. Charging OVP can independently set Q. Disabling intermittent recharge suppresses extra waiting while keeping the qualified correction below 99%.

### 4. Should cell spread matter?

Sixteen cells at 3.550 V and a string of one at 3.350 V, fourteen at 3.563 V and one at 3.568 V both total 56.80 V. The second has 218 mV spread. Both satisfy the average and minimum checks. An optional 30 mV admission limit accepts 30 and rejects 31 mV. Zero disables this extra check. The existing cell-difference fault still matters. The check never substitutes for cell OVP or changes P8/P62/P63.

| Threshold per cell | 16S total | Headroom below example P14 = 57.60 V | Setting |
|---|---:|---:|---|
| 3.500 V | 56.00 V | 1.60 V | Native ceiling |
| 3.510 V | 56.16 V | 1.44 V | EXT |
| 3.520 V | 56.32 V | 1.28 V | EXT |
| 3.550 V | 56.80 V | 0.80 V | EXT |
| 3.570 V | 57.12 V | 0.48 V | EXT |
| 3.580 V | 57.28 V | 0.32 V | EXT |
| 3.590 V | 57.44 V | 0.16 V | EXT |
| 3.600 V | 57.60 V | 0 | Rejected |
| 3.650 V | 58.40 V | −0.80 V | Rejected, also equals example P4 |

The test range does not establish a safe operating target. The [EVE LF280K-72174 B standard charge](https://www.scribd.com/document/651324914/LF280K-280Ah-Product-Specification-Version-B) uses 0.5C then 3.65 V CV to 0.05C at 25 ± 2 °C. For 280 Ah these currents are 140 and 14 A. The BMS heuristic cannot certify that procedure.

### 5. What happens when measurements fail?

The native plausibility gate can freeze an old hold count. Active restarts its own counters on an observed calibration inhibit, missing native validity dwell, invalid voltage ordering, minimum below 3.350 V or at/below P2, maximum above 4.300 V or at/above P4, or pack voltage at/above P14. The pack total must fit N times the measured extrema with 10 mV tolerance. A voltage warning alone can coexist with qualification.

The additional blocking masks are Event1 `F7`, Event2 `AA`, the low nibble of reported and raw charge-temperature state (`0x200000BB`), any Event4 or Event5, and Event6 `F1`. Waiting itself is handled separately. These checks cover known sensor, temperature, heater, severe fault and current indications. A disabled upstream check may hide a fault. In a direct test of the final image, repeating the same plausible values for 1,801 eligible calls qualified again after a voltage dip. Plausible frozen readings and interruptions wholly between evaluations are undetectable. No ADC sequence number is available here. A new blocker prevents admission. A wait already in progress follows its release criteria.

### 6. What survives restart, a torn write or a downgrade?

The settings live in both parameter mirrors. The native payload and checksum through offset 172 and the CCL trailer at 173–175 stay in place. Bytes 176–179 hold `D8 mode code spread`, followed by their bitwise inverse. Full programs and compares 46 words (184 bytes) per mirror. At boot it requires matching valid native classifications, identical first 184 bytes and a valid extension. An absent, torn, incompatible-format or mismatched record gives OEM mode. No boot repair occurs. This check is independent of the existing lock and CCL rules.

| Interruption during a changed setting | After reboot in the emulator |
|---|---|
| After first erase, first program or second erase | OEM |
| After second complete program, even before acknowledgement | New setting |
| Failed write with RTN08 | Old RAM setting restored. Re-read after reboot because the mirrors can disagree. |

Partial tails, altered bytes, A1, CCL and lock writes are covered. This models flash operations and injected byte damage. Real brownout behavior and wear remain unmeasured. Dwell, pending decisions and extra wait are volatile. A downgrade ignores the extension and can erase it on a later parameter write. A downgrade without a write can leave a policy that returns after re-upgrade. Read it explicitly.

A changed mode or policy restarts qualification. Observed changes in P0–P4, P14, N, P80 or Group5 discard accumulated eligibility. Unrelated CCL and lock saves need no new dwell. With valid stored Active settings but incompatible live limits the effective state is **suspended**. No extra wait is maintained and the final timed 100% correction stays inhibited. A valid configuration restarts qualification. Invalid Monitor settings give effective OEM behavior.

### 7. Can the last chargeable pack qualify at a bank limit of 10 A?

If it actually takes +10 A, it cannot complete the low-current gate. If twelve packs shared 10 A equally each would take about 0.83 A. The individual measured current matters. In a synthetic twelve-pack bank at 110 A per eligible pack the settled requests were 1,320 A normally, 1,210 A for one warning, 10 A with all remaining contributors warning, and zero when all waited with heating off. A warning removes a normal contribution. It does not impose a local 10 A clamp.

### 8. What if Hard Stop acts at different times?

In a three-pack example with 110 A contributions and downward factor 10, one wait produced 330 → 300 → 270 → 240 → 220 A. Two waits gave a 110 A target. Three waits gave zero at the next calculation with heating off. If one path opens while the actual total is still 300 A, two equal remaining paths would each carry 150 A. That is a hypothetical redistribution. Recovery can override the ordinary inhibit, including the tested −11 A discharge after ten calls. A hard wait is no general pack-off command.

### 9. Can Soft Stop still reach OVP?

Yes. The ordinary charge request stayed on while the pack no longer contributed to CCL. Injecting charging cell or pack OVP withdrew the request and retained the native correction to 100%. The actual current, OVP timing and terminal voltage were outside the emulator. With the heater condition deliberately forced, the three-pack fixture requested 30 A even with three waits. Heater and voltage overrides must be checked separately.

### 10. Is there time for balancing?

Waiting alone did not stop passive balancing. With P8 = 3.450 V, P62 = 30 mV and P63 = 20 mV the tested start required 31 mV, continuation accepted 20 and stopped at 19 mV. Standby needs permission. The example 10-hour limit and ambient block stopped balancing. Discharge and falling voltage can reduce available time. An independent 4 A active balancer has its own sensing and thresholds. Only measured spread and current traces can establish the time needed.

### 11. What happens in a mixed bank?

Masters running OEM .13, Light 1.5.6, Light 1.5.7, Full 1.6.7 or Full 1.6.8 produced the same settled targets from injected records. With one waiting, charge on, charge off or limiter-only charge capability gave the same 220 A. Two waiting and the last warned gave 10 A. Removing one healthy record gave 220 A. Restoring it raised the next request to 223 A. OEM and Light descended 3 A per three-pack update. Full .7/.8 at factor 10 descended 30 A. Only Full .8 Active adds the extra waiting source on its own pack. The master's policy does not propagate. The tests inject records and do not simulate a physical mixed bus.

### 12. Can high P80 cause cycling?

Wait requires Group5.bit1, rounded SOC **above** P80 and highest cell **above** P3. Equality releases. P80 = 99 leaves the narrowest interval. Release restarts the independent dwell. Protection and recovery can still switch outputs earlier.

| P80 | Waiting retained at | Released at |
|---:|---:|---:|
| 95 | 95.5% | 95.4% |
| 96 | 96.5% | 96.4% |
| 98 | 98.5% | 98.4% |
| 99 | 99.5% | 99.4% |

At P80 = 99 a candidate at 99.0–99.4% cannot start waiting. A candidate is a decision point before the recharge gates. Monitor runs alongside OEM corrections, so it cannot forecast a complete alternate cycle.

## Wire format and commissioning

Use a fresh addressed `64/03` EXT05 response. Read live data with `64/09`. Full also supports `64/0A` for configuration readback and `64/0B` for an explicit write. Light 1.5.7 has mask `002F`. Full 1.6.8 has `007F`. These commands use the ASCII service on UART0 or UART1 at the target's own address. The CAN pins do not carry the commands. A master does not forward these reads or writes over the pack bus. Observe [bus ownership](../../../analysis/hardware/ports-and-topologies.md).

| Selector | Capability | Request INFO in hex | Success INFO |
|---|---|---|---|
| Snapshot | 0020 | `09` | 32 bytes below |
| Read policy | 0040 | `0A` | `01 mode code spread effective` |
| Set policy | 0040 | `0B mode code spread` | Same as read |

Policy is separate from the 87 OEM values, Function bits, XML and the master-only CCL setting. Set and verify each intended pack separately. UART1 writing requires Group0.bit0. Read operations need no write permission. UART0 ownership still applies. Use uppercase hex and exact length and checksum. Handled errors include RTN04 (denied), 05 (invalid), 08 (storage verification failed). Malformed or foreign frames may receive no reply.

- Mode 0 restores OEM with both other bytes zero. Mode 1 monitors. Mode 2 activates. Effective 3 indicates suspended Active. The snapshot reports the last evaluated mode, which can lag a settings acknowledgement.
- For modes 1 and 2, code = (threshold in mV − 3000) / 10. Decimal 51–59 encode 3,510–3,590 mV. Spread is 0 or 1–100 mV. `0B 01 37 1E` selects Monitor, 3,550 mV, 30 mV. `0B 00 00 00` restores OEM.
- N must be 7–16 and P80 must be 70–99. The threshold must exceed P2 and P3 and stay below P4. Its pack equivalent must be strictly below P14 and below the local rounded CVL, calculated as `floor(((P14_cV + 5) & 65535) / 10)` decivolts. These checks do not validate the rest of the pack configuration. Verify the master's actual CVL separately.

All two-byte fields are big-endian. The snapshot reads live memory without freezing updates. It carries no timestamp, historical cause or guaranteed atomic sample.

| Offset | Meaning |
|---|---|
| 0 | Format 1 |
| 1–5 | Status, native flags at F5, raw Event6, Event1, Event2, one byte each |
| 6–7 | SOC in tenths of a percent |
| 8–9 | Signed current in 0.01 A |
| 10–11 | Pack voltage in 0.01 V |
| 12–15 | Highest and lowest cell, mV each |
| 16–17 | Native full threshold in 0.01 V |
| 18, 19 | Rounded SOC and native validity counter |
| 20–23 | Native low-current and voltage counters |
| 24–27 | Independent voltage and low-current counters |
| 28 | Extra wait active |
| 29 | Last candidate, 0 none, 1 final Q correction, 2 extra wait before recharge gates |
| 30 | Last blocker, 0 none or inactive, 1 inputs or limits, 2 spread, 3 discharge, 4 waiting, 5 high-voltage dwell, 6 low-current dwell, 7 native gates or SOC |
| 31 | Last evaluated mode |

Light returns zeros at 24–31. A candidate does not prove a Q change or a persisting wait. Check byte 3 bit 1, Q/SOC on the next pass and the charge path separately.

**Check byte 3 bit 7 in Monitor before considering Active.** GPIO14 low can set Event6.bit7 at `0x6BD4–0x6C0C` even with no limiter request. OEM `44` hides it. If continuously set, the additional input check keeps the new timer at zero. Retain OEM control while investigating the board feedback. No claim is made about the fitted circuit.

The [device client](../../tools/device/maintenance_client.py) prints frames offline when no transport is specified.

```sh
python3 -IB mod/tools/device/maintenance_client.py soc-snapshot --uart UART1 --address 1
python3 -IB mod/tools/device/maintenance_client.py soc-policy --uart UART1 --address 1
python3 -IB mod/tools/device/maintenance_client.py set-soc-policy --uart UART1 --address 1 --mode monitor --threshold-mv 3550 --spread-mv 30
```

Compare synchronized per-pack traces at 3.520 and 3.550 V before choosing an operating threshold. Include status, current, voltage extrema, events, waiting, charge and limiter outputs, balancing activity, master CCL/CVL, inverter commands and measured branch current. Record pauses and restarts, especially with just one contributing pack. Monitor still runs OEM logic. It cannot establish how long the pack would have stayed above a threshold after a different control decision. Hardware measurements are outstanding for flash write timing, ADC freshness, Deye response, actual parallel currents and NEEY interaction.

## Review and validation

The pre-build studies used the released Full 1.6.7 and synthetic host-side alternatives. Two independent reviews identified the ordering of the 98% and 100% stores and stale rounded SOC. Plan review added the subsequent P2 correction, mirrored writes and post-anchor pass to the test scope. Implementation review added masked temperature feedback, exact P14 arithmetic, incompatible Active suspension and malformed frames with recomputed checksums. A second artifact check covered the builds after those changes.

[Light metadata](../../firmware/releases/ext-light.json) and [Full metadata](../../firmware/releases/ext-full.json) identify the actual builds. The patcher executes both the original and emitted Thumb with modeled peripherals. Light adds no SOC decision hook or retained RAM. Full has 28 guarded hooks and 36 extra SRAM bytes including the existing lock/CCL cache. The original stack pointer stays fixed. The tests cover selected instruction sequences and synthetic state transitions. Field validation is outstanding.

# Device tools

> **Port notation:** **UART0 = RS485-1/RS485-2 (shared pack bus)**; **UART1 = RS485 pair in the CAN socket**; **UART2 = local display/Bluetooth port**. UART1 carries RS485 traffic; the actual CAN interface uses separate pins in the same socket.

EMU1101-EXT (EMU1101 Extended Firmware) is custom firmware for Seplos BMS 2.0
(EMU1101, hardware V16). The current versions are Light 1.5.7 and Full 1.6.8;
Light 1.5.4/1.5.5 and Full 1.6.4/1.6.5/1.6.6 remain explicit reference builders. The Light branch
uses 1.5.x; Full uses 1.6.x. Every versioned release uses 1=enabled and 0=denied
permission semantics.

Addressed parameter/serial access, UART1 power/RTC access control, UART0
maintenance marker access and storage diagnostics are available in Light 1.5.3+
and Full 1.6.3+. Persistent individual lock, verified SOC checkpoint before
planned reset and configurable hard stop are available in Full 1.6.3+.
Addressed UART1 history and UART0/UART1 calibration and checkpoint/live-energy
reads are available in Light 1.5.4+ and Full 1.6.4+. Atomic scheduler cleanup is
available in Light 1.5.5+ and Full 1.6.5+.

Choose adapters explicitly;
there is no installation-specific serial-port default. Run `--help` offline
before selecting the operation and transport.

```sh
PROJECT='/path/to/Seplos V2 10E BMS'
SEPLOS_PY="$HOME/.local/share/seplos-firmware-tools/venv/bin/python"
DEVICE="$PROJECT/mod/tools/device"
cd /private/tmp
"$SEPLOS_PY" -I -B "$DEVICE/maintenance_client.py" info --uart UART0 --address 7
"$SEPLOS_PY" -I -B "$DEVICE/parameter_client.py" read --address 7
"$SEPLOS_PY" -I -B "$DEVICE/identity_client.py" --address 7
"$SEPLOS_PY" -I -B "$DEVICE/restart_pack.py" 07 --dry-run
```

These examples produce request frames without transport access. Actual client
I/O requires `--serial DEVICE` or `--tcp HOST:PORT`; device operations using
`--port` require an explicitly selected adapter. UART0 uses RS485-1/2 at 19200;
UART1 uses the RS485 pair in the CAN socket at 9600. Coordinate bus ownership
and pause UART0 master polling before host access to master or slaves.

| Command | Behavior |
|---|---|
| `maintenance_client.py` | Marker status/start/stop, EXT05 identity, addressed history, calibration and checkpoint/live-energy snapshots; POSIX serial/TCP, standard library. It never sends reset or bootloader commands. |
| `parameter_client.py` | Addressed 47/A1 over serial/TCP, E3 rejection and full readback. Serial requires pyserial 3.5. |
| `identity_client.py` | Addressed A2/A4 using the parameter client's transports. |
| `restart-pack` / `restart_pack.py ADDRESS --port DEVICE` | One addressed UART0 reset; confirm an outage and identical version/BMS serial on return. No ACK for reset, no automatic reset retry. Optional `--dry-run` needs no port or pyserial. |
| `display-format` / `display_format.py ADDRESS MODE --port DEVICE` | `kurz` means short format, `erweitert` extended format, `status` read-only. Changes only Group7.Bit4; preserves display enable and other parameters. |
| `seplos_query.py PORT BAUD ADR_HEX CID2_HEX [INFO_HEX]` | One allowlisted read-only ASCII command. |
| `control.py PORT ADR_HEX TYPE_HEX PARAM_HEX` | One raw UART0 45 control frame for an isolated bench; can change power/state, clear history or restart depending on arguments. |
| `monitor.py SECONDS --port DEVICE`, `wait_and_read.sh PORT` | Read-only query monitoring using the script-relative query helper. |
| `flash_packs.py COUNT --mode master/external --profile light/full` | Offline plan by default. With `--execute --port DEVICE`, backs up all targets and updates them one by one with exact EMU1101-EXT/parameter/SN checks; stops on the first error. Optional distinct UART1 `--maintenance-port` can pause master 0. See [sequential flashing](../../docs/tools/batch-flashing.md). |
| `flash_gap.py PORT IMAGE GAP_MS NEW_LOG --address N` | Addressed application reset/verification (decimal N, 0–21; default 0), strict image validation before opening the port, exclusive new log and original 256-byte bootloader blocks with configurable ACK gap. One reset, bounded bootloader entry, abort on invalid ACK, no write replay. |
| `flash_recovery.py PORT IMAGE EXPECTED_SHA256 NEW_LOG` | Recover a bootloader already answering RFL, without an application reset. Verify image hash, all outgoing frames and all replies. Requires one isolated pack because the bootloader has no pack addressing. |
| `boot_entry.py` | Importable module: `enter(port, address=N, timeout=3)` sends one reset and repeats only read-only RFL probes. No standalone CLI or erase/program operation. |

Batch count 12 means addresses 0–11 with `--mode master` and 1–12 with `--mode external`. An active maintenance marker leaves master address 0 unchanged. The batch uses one exclusive UART0 descriptor; `flash_gap.prepare_bytes` pins the reviewed input and `flash_gap.flash_session` reuses the one-reset/ACK procedure. Recovery remains manual for an isolated target.

`restart_pack.py` accepts decimal addresses 0–15. It compares command 51 and raw A4 data and requires an observed outage before declaring return. It does not query the EMU1101-EXT build ID, verify the SOC checkpoint or explicitly decode a reset RTN08; use a checkpoint-aware host for that workflow. A failed return check leaves the action outcome unconfirmed.

Display changes save a fresh pre-write snapshot and guard against the OEM A1
capacity side effect: a difference of at least 10 Ah between learned capacity
and P58 aborts. A second parameter read detects intervening changes. ACK plus
full readback confirms active state; the tool performs no extra reset to claim
persistence and never retries an uncertain write. Use `--backup-dir` to select a private backup directory. Without it, the tool
uses its project-relative private data area.

The shell wrappers use `SEPLOS_TOOLS_PY`, or the existing
`~/.local/share/seplos-firmware-tools/venv/bin/python` by default. That device
environment must contain pyserial 3.5 and Unicorn 2.1.4. The separate patcher venv
contains Unicorn but no pyserial. Use `SEPLOS_TOOLS_PY` to select another
prepared interpreter. Dependencies are listed in
[requirements-serial.txt](requirements-serial.txt); no packages are installed
automatically. POSIX serial clients and flash codecs use the standard library.

[Flash and tool documentation](../../docs/tools/README.md),
[capabilities](../../docs/firmware/uart-write-capabilities.md), and
[storage/reset contract](../../docs/firmware/storage-and-reset.md) describe the
version and persistence boundaries.

## Read-only remote diagnostics

Addressed UART1 history, calibration pages, persisted SOC contents and full-width
live energy reads are available in Light 1.5.4+ and Full 1.6.4+. All supported
profiles advertise these reads through the EXT05 capability mask.
Read fresh `info` for each addressed board.
The identity decoder requires the 21-byte EXT05 format and rejects old formats
and prefixes. The version bytes, eight-byte build ID, image flags and capability
bits retain their field positions; Light uses capability mask `0x002F`; Full 1.6.8 uses `0x007F`,
including the configurable CCL decrease.
Marker status remains the five-byte raw response to command `64/02`. The
[wire contract](../../docs/firmware/remote-diagnostics.md)
defines exact layouts, units, errors and limits.

```sh
"$SEPLOS_PY" -I -B "$DEVICE/maintenance_client.py" info --uart UART1 --address 7
"$SEPLOS_PY" -I -B "$DEVICE/maintenance_client.py" history-oldest --uart UART1 --address 7
"$SEPLOS_PY" -I -B "$DEVICE/maintenance_client.py" history-next --uart UART1 --address 7
"$SEPLOS_PY" -I -B "$DEVICE/maintenance_client.py" calibration-active --uart UART1 --address 7
"$SEPLOS_PY" -I -B "$DEVICE/maintenance_client.py" calibration-primary --uart UART1 --address 7
"$SEPLOS_PY" -I -B "$DEVICE/maintenance_client.py" calibration-backup --uart UART1 --address 7
"$SEPLOS_PY" -I -B "$DEVICE/maintenance_client.py" checkpoint-energy --uart UART1 --address 7
```

These commands print one request offline. Add `--serial DEVICE` or
`--tcp HOST:PORT` explicitly to send one request; `--uart UART0` selects the
UART0 transport and baud. No read starts a download loop, calibration action,
mirror repair, checkpoint save or reset. Each successful read prints JSON.
`parse_history`, `parse_calibration` and `parse_checkpoint_energy` are also
importable offline decoders. Erased/invalid stored records preserve raw hex;
expected decoded fields are `null`. Native CRC acceptance is independent of
strict record shape and does not establish physical calibration accuracy.

History uses the shared UART0/UART1 cursor. Coordinate readers; concurrent
record creation means a download is not an atomic ring snapshot. The firmware
restores the cursor after a reported EEPROM read failure, but an unanswered
request can already have advanced it. Do not blindly retry `history-next` on
transport ambiguity. Calibration and checkpoint/live energy are snapshots;
a later automatic save can change the next-boot checkpoint.

## Offline regression checks

```sh
"$SEPLOS_PY" -I -B -m unittest discover -s "$DEVICE/tests" -v
```

The current suite uses mocks and synthetic complete flash logs. It opens no serial port or TCP connection. It does not depend on the historical laboratory profile manifests or chained builders.

## Historical builders and laboratory work

The historical source tree, its five chained builders, fixed emulator, laboratory exercises and tests are not distributed. A separately retained complete archive is required. Their source inventory is checked before execution. They are not current release builders; their exact image/data prerequisites and limitations still apply. The [historical runner](../run_historical_tests.py) lists requirements without running a suite:

```sh
"$SEPLOS_PY" -I -B "$PROJECT/mod/tools/run_historical_tests.py" --list
"$SEPLOS_PY" -I -B "$PROJECT/mod/tools/run_historical_tests.py" \
  --suite all --out /private/tmp/seplos-historical-new
```

`--suite legacy`, `device` or `patcher` selects one group. Each historical builder suite runs in its own process to avoid module-name collisions. The runner uses a neutral working directory, produces fresh logs and reports, verifies positive test counts, and opens no devices. It never grants native execution permissions itself. [Current firmware builds](../../firmware/patcher/README.md) use the maintained patcher.

### SOC qualification

Use `soc-snapshot` on Light 1.5.7 and Full 1.6.8. Full accepts `soc-policy` and `set-soc-policy` per addressed pack. Read the [modes, safety limits, commissioning checks and examples](../../docs/firmware/full-detection.md) first. Omitting both transports prints only the frame. After `set-soc-policy`, run `soc-policy` on the same address and connection settings. Compare the stored mode, threshold and spread with the request and check the effective mode separately. The write command checks its reply but does not issue the separate `64/0A` readback.

### Full 1.6.7 CCL decrease setting

`maintenance_client.py ccl-ramp --uart UART1 --address 0` reads the separate numerical setting. `maintenance_client.py set-ccl-ramp --step 10 --uart UART1 --address 0` composes a write. Both remain offline without `--serial` or `--tcp`; real writes first require EXT capability0010. The BMS validates integer1–20 itself and UART1 requires Group0.bit0. See the [wire and persistence contract](../../docs/firmware/configurable-ccl-ramp.md).

"""Flash a validated BMS image over isolated UART0.

Same stream/blocks/frames as FirmwareUpdate.exe (analysis/protocols/bootloader-update-protocol.md);
only the fixed 350 ms pause is replaced by <gap-ms>. Aborts on anything but the expected ACK.

Usage: python3 -I flash_gap.py PORT IMAGE GAP_MS NEW_LOG [--address N]

Address is decimal 0..21; default 0 preserves the original CLI. Query, reset
and application verification target that address. Bootloader traffic itself
is unaddressed: connect exactly one pack. NEW_LOG must not already exist.
"""

# Resolve shared tool paths independently of the working directory and Python -I.
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(next(p for p in _Path(__file__).resolve().parents if (p / '_paths.py').is_file())))
from _paths import PATCHER_ROOT
import os
import select
import sys
import termios
import time
import importlib.util

_sys.path.insert(0, str(PATCHER_ROOT))
from seplos.image import Image

_spec = importlib.util.spec_from_file_location("flash_boot_entry", _Path(__file__).with_name("boot_entry.py"))
entry = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(entry)


def ascii_frame(ver, adr, cid2, info=""):
    n = len(info)
    lchk = (~(((n >> 8) & 0xF) + ((n >> 4) & 0xF) + (n & 0xF)) + 1) & 0xF
    body = "%02X%02X46%02X%X%03X%s" % (ver, adr, cid2, lchk, n, info)
    return ("~%s%04X\r" % (body, (-sum(body.encode())) & 0xFFFF)).encode()


def boot_frame(cmd, adr=0, data=b""):
    body = cmd + len(data).to_bytes(2, "big") + adr.to_bytes(2, "big") + data
    return b"::::" + body + ((-sum(body)) & 0xFFFF).to_bytes(2, "big") + b"\r" * 4


def stream_of(path):
    """Validate the full EHEX before reproducing the OEM record-data stream."""
    return _stream(Image.read(path))


def _stream(image):
    header = b"".join(bytes.fromhex(line[9:-2]) for line in image.header)
    tail = b"".join(bytes.fromhex(line[9:-2]) for line in image.tail)
    return header + image.app + tail


class Port:
    def __init__(self, path, log):
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            a = termios.tcgetattr(self.fd)
            a[0] = a[1] = a[3] = 0
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
            a[4] = a[5] = termios.B19200
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
        except BaseException:
            os.close(self.fd)
            raise
        self.log = log

    def close(self):
        os.close(self.fd)

    def stamp(self, tag, data):
        self.log.write("%d %s %s\n" % (time.time() * 1000, tag, data.hex().upper()))

    def send(self, data, discard_pending=True):
        if discard_pending:
            termios.tcflush(self.fd, termios.TCIFLUSH)
        self.stamp("TX", data)
        os.write(self.fd, data)
        termios.tcdrain(self.fd)

    def read_until(self, done, timeout):
        buf, end = b"", time.monotonic() + timeout
        while time.monotonic() < end:
            r, _, _ = select.select([self.fd], [], [], 0.005)
            if r:
                buf += os.read(self.fd, 1024)
                if done(buf):
                    break
        if buf:
            self.stamp("RX", buf)
        return buf


def application_info(port, address, timeout):
    """Read a complete, checksummed 0x51 reply from the selected pack."""
    port.send(ascii_frame(0x20, address, 0x51))
    raw = port.read_until(lambda data: data.endswith(b"\r"), timeout)
    return decode_application_info(raw, address)


def decode_application_info(raw, address):
    result, info = entry.ascii.parse_response(raw, address)
    if result or len(info) < 12:
        raise ValueError("Invalid 0x51 response or incomplete version information")
    return info


def wait_for_application(port, address, timeout=20):
    request = ascii_frame(0x20, address, 0x51)
    deadline = time.monotonic() + timeout
    first_probe = True
    while time.monotonic() < deadline:
        # After the first probe, queued bytes may answer the same read-only
        # request. Never flush them or relax the checks on bootloader writes.
        port.send(request, discard_pending=first_probe)
        first_probe = False
        raw = port.read_until(lambda data: b"\r" in data, min(1.0, deadline - time.monotonic()))
        if not raw:
            continue
        if b"\r" not in raw:
            raw += port.read_until(lambda data: b"\r" in data, deadline - time.monotonic())
        if raw.count(b"\r") != 1 or not raw.endswith(b"\r") or not raw.startswith(request[:7]):
            raise ValueError("Incomplete, foreign or ambiguous post-flash application reply")
        try:
            return decode_application_info(raw, address)
        except ValueError:
            continue
    raise RuntimeError("Application did not return")


def prepare_image(path):
    """Validate and pin the exact bytes before opening an update port."""
    return prepare_bytes(_Path(path).read_bytes())


def prepare_bytes(raw):
    """Prepare only the pinned, already-read container; no path is reopened."""
    stream = _stream(Image.parse(raw.decode('ascii')))
    blocks = tuple(stream[i:i + 256].ljust(256, b"\0") for i in range(0, len(stream), 256))
    plan = ((b"WFE", 0, b""),) + tuple((b"WFD", 16*i, block) for i, block in enumerate(blocks)) + ((b"WFG", 0, b""),)
    frames = tuple(boot_frame(command, offset, data) for command, offset, data in plan)
    return stream, plan, frames


def flash_session(port, prepared, *, gap_ms=350, address=0):
    """Use one already-open port; one reset, no write retries or recovery.

    `prepared` must be the immutable result of prepare_image. The caller owns
    the port and log. The 0x51 return check is preliminary; a batch caller must
    additionally compare parameters, serials and exact EMU1101-EXT identity.
    """
    entry.ascii.valid_address(address)
    if type(gap_ms) is not int or gap_ms < 0:
        raise ValueError('gap_ms must be a nonnegative integer')
    stream, plan, frames = prepared
    gap = gap_ms / 1000
    application_info(port, address, .6)
    started = time.monotonic()
    entry.enter(port, address)
    time.sleep(gap)
    port.log.write("STATE gap=%d ms, sending W F E\n" % gap_ms)
    for number, (frame, (command, _, _)) in enumerate(zip(frames, plan)):
        port.send(frame)
        reply = port.read_until(lambda raw: raw.endswith(b"\r" * 4), 10)
        try:
            entry.validate_write_ack(reply)
        except ValueError:
            port.log.write("STATE ABORT at %s %d: %r\n" % (command, number, reply))
            raise
        port.log.flush()
        if command != b"WFG":
            time.sleep(gap)
    elapsed = time.monotonic() - started
    info = wait_for_application(port, address)
    port.log.write("STATE done; app back\n")
    return dict(blocks=(len(stream)+255)//256, elapsed_seconds=elapsed,
                application_return_seconds=time.monotonic()-started,
                version_hex=info[10:12].hex(), application_info_hex=info.hex())


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('port')
    parser.add_argument('image')
    parser.add_argument('gap_ms', type=int)
    parser.add_argument('log')
    parser.add_argument('--address', type=int, default=0, metavar='N',
                        help='Decimal pack address 0..21 (default: 0 for compatibility)')
    args = parser.parse_args()
    try:
        entry.ascii.valid_address(args.address)
        if args.gap_ms < 0:
            raise ValueError('gap_ms must be nonnegative')
    except ValueError as error:
        parser.error(str(error))
    prepared = prepare_image(args.image)
    with open(args.log, 'x') as log:
        port = Port(args.port, log)
        try:
            result = flash_session(port, prepared, gap_ms=args.gap_ms, address=args.address)
            print("OK: %d blocks, elapsed %.1f s (reset to W F G), version %s, application after %.1f s" % (
                result['blocks'], result['elapsed_seconds'], result['version_hex'], result['application_return_seconds']))
        finally:
            port.close()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Current offline BMS capability catalogue.

Release identities come from mod/firmware/releases. Verification checks current
input bytes and EXT05 metadata, and does not claim a new native test run.
"""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from _paths import PROJECT_ROOT, PATCHER_ROOT

ROOT = PROJECT_ROOT
_DATA = json.loads((HERE / 'write_access_data.json').read_text())
_IDENTITY = ('build_id', 'image_flags', 'info_format', 'app_sha256', 'ehex_sha256',
             'extended_diagnostics', 'checkpoint_before_reset',
             'configurable_hard_stop', 'hard_stop_default', 'remote_capabilities')


def catalogue():
    data = copy.deepcopy(_DATA)
    for version, profile in data['profiles'].items():
        manifest = json.loads((ROOT / profile['manifest']).read_text())
        if manifest['patch_version'] != version:
            raise ValueError(f'release version mismatch: {profile["manifest"]}')
        profile.update({key: manifest[key] for key in _IDENTITY if key in manifest})
    return data


def table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |',
                      '|' + '|'.join('---' for _ in headers) + '|'] +
                     ['| ' + ' | '.join(str(x).replace('|', '\\|') for x in row) + ' |' for row in rows])


def display_ports(value):
    """Canonical port names in presentation only; extracted JSON stays literal."""
    names = {'R': 'UART0', 'C': 'UART1', 'D': 'UART2'}
    return re.sub(r'\b[RCD]\b', lambda match: names[match[0]], str(value))


def port_rows(rows):
    return [[display_ports(cell) for cell in row] for row in rows]


def available_ports(cell):
    """Exclude explicit unavailable routes such as 'UART1/UART2: —'."""
    ports = set()
    for part in re.split(r'[;,]', cell):
        if not re.search(r':\s*—(?:\s|$)', part):
            ports.update(re.findall(r'\bUART[012]\b', part))
    return ports


def comparison_rows(rows, oem_column=2, ext_columns=(3, 4)):
    rendered = port_rows(rows)
    for row in rendered:
        original = available_ports(row[oem_column])
        for column in ext_columns:
            added = available_ports(row[column]) - original
            # Existing strong text already emphasizes its contained UART names.
            parts = re.split(r'(\*\*[^*]*\*\*)', row[column])
            for index in range(0, len(parts), 2):
                parts[index] = re.sub(r'\bUART[012]\b',
                    lambda match: '**'+match[0]+'**' if match[0] in added else match[0], parts[index])
            row[column] = ''.join(parts)
    return rendered


def render():
    data = catalogue()
    profiles = data['profiles']
    doc = (HERE / 'write_access.template.md').read_text()
    chunks = {
        '@PROFILES@': table(('Firmware', 'Build ID', 'EXT05 image flags', '.ehex file SHA-256'),
            [('Original 16.06.13', '—', '—', f'`{data["base_image"]["ehex_sha256"]}`')] +
            [(('Light ' if v.startswith('1.5.') else 'Full ')+v, f'`{p["build_id"]}`', f'`0x{p["image_flags"]:02X}`', f'`{p["ehex_sha256"]}`') for v, p in profiles.items()]),
        '@MATRIX@': table(('Value / action', 'Command', 'Original .13', 'EMU1101-EXT Light 1.5.7', 'EMU1101-EXT Full 1.6.8'), comparison_rows(data['matrix'])),
        '@READS@': table(('Read operation', 'Command', 'Original .13', 'EMU1101-EXT Light 1.5.7', 'EMU1101-EXT Full 1.6.8'), comparison_rows(data['selected_read_commands'])),
        '@GROUP0@': table(('Field', 'Original .13', 'EMU1101-EXT Light 1.5.7', 'EMU1101-EXT Full 1.6.8', 'Write route / exception'), comparison_rows(data['group0'], oem_column=1, ext_columns=(2, 3))),
        '@PARAMETERS@': table(('Index', 'Value', 'Raw unit', 'OEM .13 RAM'),
            [(f'P{p["index"]}', p['name'], p['unit'], f'`{p["ram"]:#010x}`') for p in data['parameters']]),
        '@BITS@': table(('Group', 'Bit', 'Meaning'),
            [(f'Group{b["group"]}', b['bit'], display_ports(b['name'])) for b in data['function_bits']]),
    }
    for token, chunk in chunks.items():
        if doc.count(token) != 1:
            raise ValueError('invalid template token ' + token)
        doc = doc.replace(token, chunk)
    return doc


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(images=None):
    sys.path.insert(0, str(PATCHER_ROOT))
    if images is None:
        from corpus import RELEASES
        images = RELEASES
    from seplos.image import Image
    data = catalogue()
    base = data['base_image']
    path = ROOT / base['path']
    image = Image.read(path)
    require(hashlib.sha256(path.read_bytes()).hexdigest() == base['ehex_sha256'], 'OEM EHEX hash mismatch')
    require(image.sha == base['app_sha256'], 'OEM application hash mismatch')
    verified = {}
    for version, profile in data['profiles'].items():
        manifest = json.loads((ROOT / profile['manifest']).read_text())
        path = images / manifest['name']
        image = Image.read(path)
        require(hashlib.sha256(path.read_bytes()).hexdigest() == manifest['ehex_sha256'], f'{version}: EHEX hash mismatch')
        require(image.sha == manifest['app_sha256'], f'{version}: application hash mismatch')
        require(len(image.app) == manifest['app_bytes'], f'{version}: application extent mismatch')
        require(manifest.get('info_format') == 5 and manifest.get('info_bytes') == 21,
                f'{version}: EXT05 format/length mismatch')
        capabilities = manifest.get('remote_capabilities')
        require(type(capabilities) is int and capabilities == (0x007f if version=='1.6.8' else 0x002f),
                f'{version}: EXT05 remote capabilities missing or unsupported')
        try:
            info = bytes.fromhex(manifest['info_hex'])
        except ValueError as exc:
            raise ValueError(f'{version}: EXT05 malformed info hex') from exc
        expected = (b'EXT' + bytes([manifest['info_format']]) + bytes.fromhex('10060D') +
                    bytes(map(int, version.split('.'))) + bytes.fromhex(manifest['build_id']) +
                    bytes([manifest['image_flags']]) + capabilities.to_bytes(2, 'big'))
        require(info == expected and len(info) == manifest['info_bytes'] == 21,
                f'{version}: EXT05 release metadata mismatch')
        # The handlers replace template bytes 4/5 with the OEM version RAM.
        # payload.s info_copy and marker_uart0.s .Lm0_info_copy define this ABI.
        template = info[:4] + b'\0\0' + info[6:]
        require(image.app.count(template) == 1, f'{version}: EXT05 template missing or ambiguous in application')
        offset = image.app.index(template) + 10
        neutral = bytearray(image.app)
        neutral[offset:offset + 8] = b'UPID0000'
        require(hashlib.sha256(neutral).digest()[:8].hex() == manifest['build_id'],
                f'{version}: EXT05 build ID does not match application')
        verified[version] = {'manifest': profile['manifest'], 'ehex_sha256': manifest['ehex_sha256'],
                             'app_sha256': image.sha, 'build_id': manifest['build_id'],
                             'info_hex': info.hex().upper(), 'remote_capabilities': capabilities}
    require((len(data['parameters']), len(data['function_bits']), len(data['matrix'])) == (87, 64, 25),
            'capability dimensions changed')
    return {'passed': True, 'verification': 'current release hashes and EXT05 metadata; no native emulation',
            'profiles': verified, 'parameter_count': 87, 'switch_positions': 64,
            'action_rows': 25, 'hardware_access': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--markdown', action='store_true')
    mode.add_argument('--verify', action='store_true')
    parser.add_argument('--images', type=Path, help='Directory of release EHEX inputs for --verify')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.images is not None and not args.verify:
        parser.error('--images requires --verify')
    try:
        value = render() if args.markdown else json.dumps(verify(args.images) if args.verify else catalogue(), ensure_ascii=False, indent=2) + '\n'
        if args.out:
            with args.out.open('x') as stream:
                stream.write(value)
        else:
            print(value, end='')
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f'write_access: {exc}\n')


if __name__ == '__main__':
    main()

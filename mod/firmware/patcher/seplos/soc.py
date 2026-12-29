"""Pinned SOC observation and optional qualification of the native final anchor."""
from pathlib import Path
from .thumb import encode_bl
from .profiles import ram_size

BASE = '5c36a7e08fb881b3c2ca6a22888ecb63585c3eb6811fb67b67cc9d0d0ecdde95'
SITES = {
    'hook_soc_voltage': (0x61A4, encode_bl(0x61A4,0x8E0C)),
    'hook_soc_top': (0x8D86, bytes.fromhex('388de121')),
    'hook_soc_event': (0x61AC, encode_bl(0x61AC,0x9190)),
}

def discover_soc(image, facts, full):
    if image.sha != BASE or facts['original_app_sha256'] != BASE:
        raise ValueError('SOC profiles require the pinned PN01 250607 application')
    hooks, evidence = {}, []
    if full:
        if (image.sp != 0x20001a98 or facts['cutoff']['ram'] != image.sp
                or image.sp + ram_size('1.6.8') > 0x20002000):
            raise ValueError('SOC cache layout mismatch')
        for name, (site, op) in SITES.items():
            if image.app[site:site+4] != op:
                raise ValueError('SOC instruction mismatch at '+name)
            hooks[name] = site
            evidence.append(dict(hook=name,site=site,opcode=op.hex()))
    result = dict(hooks=hooks,evidence=evidence,ram=image.sp+4 if full else 0,
                  record_bytes=184 if full else 0,policy=full,snapshot_bytes=32)
    facts['soc'] = result
    return result

def source_soc(source, full):
    def replace(old, new, count=1):
        nonlocal source
        if source.count(old) != count:
            raise ValueError('SOC source contract: '+old)
        source = source.replace(old,new)
    replace('.byte 0, 31' if full else '.byte 0, 15',
            '.byte 0, 127' if full else '.byte 0, 47')
    for target, fallback in (('raw_check','raw_good'), ('C_own','C_original')):
        tail = f'    beq .Lrem_{target}\n    cmp r0, #0x36\n    bne .Lrem_{fallback}'
        checks = ''.join(f'    beq .Lrem_{target}\n    cmp r0, #{code}\n'
                         for code in ((57,65,66) if full else (57,)))
        replace(tail, checks+tail)
    replace('.Lrem_service:\n', '''.Lrem_service:
    push {r4, lr}
    push {r0, r1, r2, r3}
    bl .Lsoc_service
    cmp r0, #0
    blt .Lsoc_delegate
    add sp, #16
    pop {r4, pc}
.Lsoc_delegate:
    pop {r0, r1, r2, r3}
    bl .Lsoc_previous
    pop {r4, pc}
.Lsoc_previous:
''')
    if full:
        replace('    cmp r6, #24\n    beq .Lm0_size', '''    cmp r6, #24
    beq .Lm0_size
    cmp r6, #26
    bne .Lm0_drop_size
    ldrb r0, [r4, #13]
    cmp r0, #48
    bne .Lm0_drop_size
    ldrb r0, [r4, #14]
    cmp r0, #66
    beq .Lm0_size
.Lm0_drop_size:''')
        replace('    bl .Lccl_load\n','    bl .Lccl_load\n    bl .Lsoc_load\n')
        replace('    bl .Lccl_store\n','    bl .Lccl_store\n    bl .Lsoc_store\n')
        for dest in ('IAP_PROGRAM','CUT_FLASH_READ'):
            old = '    movs r2, #44\n    ldr r3, ='+dest+'+1'
            replace(old,old.replace('#44','#46'))
        replace('    cmp r1, #176\n    blo .Lnv_compare','    cmp r1, #184\n    blo .Lnv_compare')
    return source+'\n'+Path(__file__).with_suffix('.s').read_text()

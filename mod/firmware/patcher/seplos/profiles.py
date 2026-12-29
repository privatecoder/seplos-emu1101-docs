"""Production profile boundary; every profile uses 1=enabled permissions."""
REFERENCE_VERSIONS = ('1.5.4', '1.6.4', '1.5.5', '1.6.5', '1.6.6', '1.5.6', '1.6.7')
SOC_VERSIONS = ('1.5.7', '1.6.8')
CURRENT_VERSIONS = SOC_VERSIONS

def capabilities(version):
    return {'1.6.7':31,'1.5.7':47,'1.6.8':127}.get(version,15)

def ram_size(version):
    return 36 if version=='1.6.8' else 4 if version.startswith('1.6.') else 0

SUPPORTED_VERSIONS = REFERENCE_VERSIONS + CURRENT_VERSIONS
SUPPORTED_MODES = ('analyze', 'patch')

def require_profile(version):
    if version not in SUPPORTED_VERSIONS:
        raise ValueError('unsupported EMU1101-EXT version: choose '+', '.join(SUPPORTED_VERSIONS))

def require_mode(mode):
    if mode not in SUPPORTED_MODES:
        raise ValueError('unsupported mode: choose analyze or patch')

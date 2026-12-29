"""Bounded child pipeline and no-overwrite publication after mandatory tests."""
from pathlib import Path
from .profiles import SOC_VERSIONS,capabilities,ram_size
import argparse,hashlib,json,os,signal,subprocess,sys,tempfile,time,traceback
from .image import Image
from .profiles import SUPPORTED_VERSIONS,require_profile,require_mode

HERE=Path(__file__).resolve().parents[1]
SCHEMA='seplos-patcher-report-1'


def worker_job(source,out,mode,revision,hard_stop,ext_version):
 require_profile(ext_version);require_mode(mode)
 positive_flags=True
 import resource
 resource.setrlimit(resource.RLIMIT_CPU,(75,80))
 resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024*1024,64*1024*1024))
 from .analysis import discover
 from .guards import guard
 report={'schema':SCHEMA,'tool_version':'2.1.0','mode':mode,'ext_version':ext_version,'positive_flags':positive_flags,'input':str(source),'status':'refused','stage':'container','tests':[]}
 started=time.monotonic()
 try:
  if not __debug__:raise RuntimeError('Python -O is unsupported: assertions must be enabled')
  if source.stat().st_size>2*1024*1024:raise ValueError('input exceeds 2 MiB container limit')
  raw=source.read_bytes();report['input_file_sha256']=hashlib.sha256(raw).hexdigest()
  im=Image.parse(raw.decode('ascii'));report['input_app_sha256']=im.sha
  report['stage']='discovery';facts=discover(im);report['facts']=facts
  report['stage']='complete-code-contracts';guard(im,facts)
  from .hardstop import locate,apply,validate_hardstop
  facts['hard_stop']=locate(im,facts)
  report['hard_stop']={**facts['hard_stop'],'requested':hard_stop}
  report['stage']='OEM-execution-probes'
  from .machine import probe
  probe(im,facts)
  if mode=='analyze':
   if ext_version.startswith('1.6'):
    from .cutoff import discover_cutoff
    report['stage']='cutoff-code-contracts';discover_cutoff(im,facts)
   if ext_version.count('.')==2:
    from .marker_uart0 import discover_marker_uart0
    report['stage']='UART0-marker-contract';discover_marker_uart0(im,facts)
   if ext_version.startswith('1.6.'):
    from .service import discover_service
    report['stage']='service-contract';discover_service(im,facts)
   if ext_version.startswith('1.5.'):
    from .storage_diagnostics import discover_diagnostics
    report['stage']='storage_diagnostics-contract';discover_diagnostics(im,facts)
   if ext_version.startswith('1.6.'):
    from .configurable_hardstop import discover_configurable
    report['stage']='configurable_hardstop-contract';discover_configurable(im,facts)
   if ext_version in ('1.5.5','1.6.5','1.5.6','1.6.6','1.6.7',*SOC_VERSIONS):
    from .scheduler_atomic import discover_scheduler_atomic
    report['stage']='scheduler-atomic-contract';discover_scheduler_atomic(im,facts)
   if ext_version in ('1.5.6','1.6.6','1.6.7',*SOC_VERSIONS):
    from .polling import discover_polling
    report['stage']='UART0-polling-contract';discover_polling(im,facts)
   if ext_version in ('1.6.7','1.6.8'):
    from .ccl_ramp import discover_ccl_ramp
    report['stage']='CCL-ramp-contract';discover_ccl_ramp(im,facts)
   from .remote_diagnostics import discover_remote
   report['stage']='remote-diagnostics-contract';discover_remote(im,facts)
   if ext_version in SOC_VERSIONS:
    from .soc import discover_soc
    report['stage']='SOC-contract';discover_soc(im,facts,ext_version=='1.6.8')
   report.update(status='compatible',stage='complete')
  else:
   from .build import build
   from .selftest import validate
   report['stage']='build';candidate,built=build(im,facts,revision,hard_stop=='enable',ext_version=ext_version)
   assembly=built.pop('resolved_assembly');disassembly=built.pop('disassembly');report['build']=built
   report['stage']='mandatory-emulator-tests'
   report['tests']=validate(im,candidate,facts,built)
   if hard_stop=='enable':
    hs_image,hs_detail=apply(im,facts)
    report['tests'].extend(validate_hardstop(im,hs_image,facts,hs_detail))
   output=candidate.render().encode('ascii')
   report['output_file_sha256']=hashlib.sha256(output).hexdigest()
   # Staging is private. The parent publishes only after exit and report validation.
   (out/'firmware.ehex').write_bytes(output)
   (out/'payload.resolved.s').write_text(assembly)
   (out/'payload.dis').write_text(disassembly)
   report.update(status='passed',stage='complete',suite='ext'+ext_version.replace('.','')+'-real-thumb-v1',suite_complete=True)
 except Exception as exc:
  report['error']=f'{type(exc).__name__}: {exc}'
  report['traceback']=traceback.format_exc()
  if report['stage'] in ('mandatory-emulator-tests','hard-stop-tests'):report['status']='test_failed'
 report['elapsed_seconds']=round(time.monotonic()-started,3)
 (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 return 0 if report['status'] in ('passed','compatible') else 1


def run_worker(source,mode,revision=255,timeout=120,worker=None,hard_stop='preserve',*,ext_version):
 require_profile(ext_version);require_mode(mode)
 positive_flags=True
 source=Path(source).resolve();worker=Path(worker or HERE/'seplos_patch.py')
 fallback={'schema':SCHEMA,'input':str(source),'status':'worker_failed','mode':mode}
 with tempfile.TemporaryDirectory(prefix='seplos-worker-') as tmp:
  tmp=Path(tmp)
  args=[sys.executable,'-I',str(worker),'_worker',str(source),'--out',str(tmp),'--mode',mode,'--base-revision',str(revision),'--hard-stop',hard_stop,'--ext-version',ext_version]
  proc=subprocess.Popen(args,cwd=tmp,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   stdout,stderr=proc.communicate(timeout=timeout)
  except subprocess.TimeoutExpired:
   os.killpg(proc.pid,signal.SIGKILL);stdout,stderr=proc.communicate()
   fallback['error']='worker exceeded wall-clock limit';return fallback,{}
  if proc.returncode not in (0,1) or not (tmp/'report.json').is_file():
   fallback.update(error=f'worker exit/signal {proc.returncode}; no complete result',stderr=stderr.decode(errors='replace')[-4000:]);return fallback,{}
  try:
   report=json.loads((tmp/'report.json').read_text())
   if report.get('schema')!=SCHEMA or report.get('mode')!=mode:raise ValueError('incomplete report schema')
   if report.get('ext_version')!=ext_version:raise ValueError('worker profile differs from request')
   if report.get('positive_flags',False)!=positive_flags:raise ValueError('worker polarity differs from request')
   if report.get('status') not in ('passed','compatible'):return report,{}
   if proc.returncode!=0 or report.get('stage')!='complete':raise ValueError('inconsistent worker completion')
   if hashlib.sha256(source.read_bytes()).hexdigest()!=report['input_file_sha256']:raise ValueError('input changed while processing')
   if mode=='analyze':return report,{}
   tests=report.get('tests',[])
   expected_suite='ext'+ext_version.replace('.','')+'-real-thumb-v1'
   if report.get('suite')!=expected_suite or report.get('suite_complete') is not True or len(tests)<60 or not all(t.get('passed') is True for t in tests):raise ValueError('mandatory suite incomplete')
   if mode=='patch' and ext_version.startswith('1.6') and (report['build'].get('patch_version')!=ext_version or len([t for t in tests if t.get('name','').startswith('cutoff-')])<30):raise ValueError('mandatory1.6 suite incomplete')
   if mode=='patch':
    built=report['build'];atomic=ext_version in ('1.5.5','1.6.5','1.5.6','1.6.6','1.6.7',*SOC_VERSIONS);polling=ext_version in ('1.5.6','1.6.6','1.6.7',*SOC_VERSIONS)
    if built.get('patch_version')!=ext_version:raise ValueError('worker version differs from request')
    if built.get('info_format')!=5 or built.get('info_bytes')!=21 or built.get('remote_capabilities')!=(capabilities(ext_version)) or not built.get('remote_diagnostics'):
     raise ValueError('remote info contract missing')
    if ext_version.count('.')==2:
     from .marker_uart0_tests import REQUIRED
     if built.get('info_format')!=5 or built.get('info_bytes')!=21 or not built.get('uart0_marker') or not built.get('image_flags',0)&16:raise ValueError('revision UART0 marker contract missing')
     if not set(REQUIRED)<={t['name'] for t in tests}:raise ValueError('mandatory UART0 marker suite incomplete')
    if ext_version.startswith('1.6.'):
     from .service_tests import REQUIRED
     if not built.get('service') or not built.get('extended_diagnostics') or not built.get('checkpoint_before_reset') or built.get('image_flags',0)&0x60!=0x60:raise ValueError('service capabilities missing')
     if not set(REQUIRED)<={t['name'] for t in tests}:raise ValueError('mandatory service suite incomplete')
    if ext_version.startswith('1.5.'):
     from .storage_diagnostics_tests import REQUIRED
     if not built.get('storage_diagnostics') or not built.get('extended_diagnostics') or built.get('image_flags',0)&0xfe!=0x3a or built.get('cutoff') or built.get('checkpoint_before_reset') or built.get('ram_bytes')!=0:raise ValueError('storage_diagnostics capability contract missing')
     expected={**report.get('facts',{}).get('hooks',{}),**report.get('facts',{}).get('marker_uart0',{}).get('hooks',{})}
     if atomic:expected.update(report.get('facts',{}).get('scheduler_atomic',{}).get('hooks',{}))
     if polling:expected.update(report.get('facts',{}).get('polling',{}).get('hooks',{}))
     if len(expected)!=5+int(atomic)+2*int(polling) or built.get('hooks')!=expected:raise ValueError('storage_diagnostics '+('eight' if polling else 'six' if atomic else 'five')+'-hook contract missing')
     if not set(REQUIRED)<={t['name'] for t in tests}:raise ValueError('mandatory storage_diagnostics suite incomplete')
    if ext_version.startswith('1.6.'):
     from .configurable_hardstop_tests import REQUIRED
     if not built.get('configurable_hard_stop') or built.get('image_flags',0)&0xfe!=0xfe or type(built.get('hard_stop_default')) is not bool or bool(built.get('image_flags',0)&1)!=built['hard_stop_default']:raise ValueError('configurable_hardstop capability/default contract missing')
     h=report.get('facts',{}).get('configurable_hardstop',{})
     if len(built.get('hooks',{}))!=21+int(atomic)+2*int(polling)+int(ext_version in ('1.6.7','1.6.8'))+3*int(ext_version=='1.6.8') or built['hooks'].get('hook_configurable_hard_stop')!=h.get('site') or built.get('ram_bytes')!=ram_size(ext_version):raise ValueError('configurable_hardstop hook/RAM contract missing')
     if not set(REQUIRED)<={t['name'] for t in tests}:raise ValueError('mandatory configurable_hardstop suite incomplete')
    from .remote_diagnostics_tests import REQUIRED
    if not set(REQUIRED)<={t['name'] for t in tests}:raise ValueError('mandatory remote diagnostics suite incomplete')
    if built.get('positive_flags',False)!=positive_flags or bool(built.get('image_flags',0)&8)!=positive_flags:raise ValueError('build polarity differs from request')
    if positive_flags and ext_version.startswith('1.6'):
     from .permissions_tests import REQUIRED
     if not set(REQUIRED)<={t['name'] for t in tests}:raise ValueError('mandatory positive-flag suite incomplete')
    from .hardware_tests import REQUIRED as HARDWARE
    from .uart_timing_tests import REQUIRED as TIMING
    from .interrupt_tests import REQUIRED as INTERRUPTS,FULL_REQUIRED
    groups=[('hardware',HARDWARE),('UART timing',TIMING),
            ('interrupt',INTERRUPTS+(FULL_REQUIRED if built.get('checkpoint_before_reset') else ()))]
    if ext_version.startswith('1.6.'):
     from .cutoff_tests import FAST_REQUIRED
     groups.append(('fast current',FAST_REQUIRED))
    if atomic:
     from .scheduler_atomic_tests import REQUIRED as ATOMIC
     groups.append(('scheduler atomic',ATOMIC))
    if ext_version in SOC_VERSIONS:
     from .soc_tests import required
     groups.append(('SOC',required(ext_version)))
    if polling:
     from .polling_tests import REQUIRED as POLLING
     groups.append(('UART0 polling',POLLING))
    if ext_version in ('1.6.7','1.6.8'):
     from .ccl_ramp_tests import REQUIRED as CCL
     groups.append(('CCL ramp',CCL))
     if not built.get('ccl_ramp',{}).get('enabled'):raise ValueError('CCL ramp capability missing')
    names={t['name'] for t in tests}
    for label,required in groups:
     if not set(required)<=names:raise ValueError('mandatory '+label+' suite incomplete')
    if atomic:
     from .scheduler_atomic import discover_scheduler_atomic
     contract=discover_scheduler_atomic(Image.read(source),report['facts'])
     if built.get('scheduler_atomic')!={**contract,'enabled':True} or built.get('hooks',{}).get('hook_scheduler_atomic')!=contract['site']:
      raise ValueError('scheduler atomic source contract missing')
    if polling:
     from .polling import discover_polling
     poll_contract=discover_polling(Image.read(source),report['facts'])
     if built.get('polling')!={**poll_contract,'enabled':True} or any(built.get('hooks',{}).get(k)!=v for k,v in poll_contract['hooks'].items()):
      raise ValueError('UART0 polling source contract missing')
   output=(tmp/'firmware.ehex').read_bytes()
   if hashlib.sha256(output).hexdigest()!=report['output_file_sha256']:raise ValueError('output digest mismatch')
   candidate=Image.parse(output.decode('ascii'))
   if candidate.sha!=report['build']['app_sha256']:raise ValueError('app digest mismatch')
   if mode=='patch' and ext_version in ('1.6.7',*SOC_VERSIONS):
    from .analysis import discover
    from .build import build as rebuild
    original=Image.read(source)
    from .guards import guard
    from .machine import probe
    independent_facts=discover(original);guard(original,independent_facts);probe(original,independent_facts)
    expected,expected_report=rebuild(original,independent_facts,revision,hard_stop=='enable',ext_version=ext_version)
    if candidate.app!=expected.app or built.get('ccl_ramp')!=expected_report.get('ccl_ramp') or built.get('soc')!=expected_report.get('soc'):
     raise ValueError('independent CCL/SOC image/source mismatch')
   if mode=='patch' and atomic:
    from .thumb import encode_bl
    if candidate.app[contract['site']:contract['site']+4]!=encode_bl(contract['site'],built['entries']['hook_scheduler_atomic']) or candidate.app[contract['branch_site']:contract['branch_site']+2].hex()!=contract['branch_replacement']:
     raise ValueError('scheduler atomic veneer mismatch')
   if mode=='patch' and polling:
    from .thumb import encode_bl
    if any(candidate.app[site:site+4]!=encode_bl(site,built['entries'][name]) for name,site in poll_contract['hooks'].items()):
     raise ValueError('UART0 polling veneer mismatch')
    from .polling import verify_polling_payload
    report['publication_polling']=verify_polling_payload(Image.read(source),candidate,built['entries'])
   identity_offset=report['build']['build_id_offset']-10
   identity=candidate.app[identity_offset:identity_offset+21]
   if len(identity)!=21 or identity[:4]!=b'EXT\x05' or identity[7:10]!=bytes(map(int,ext_version.split('.'))) or identity[18]!=report['build']['image_flags'] or identity[19:21]!=(capabilities(ext_version)).to_bytes(2,'big'):raise ValueError('embedded remote info contract mismatch')
   names=('firmware.ehex','payload.resolved.s','payload.dis')
   return report,{name:(tmp/name).read_bytes() for name in names}
  except Exception as exc:
   fallback['error']=str(exc);return fallback,{}


def publish(out,report,artifacts):
 out=Path(out)
 out.mkdir(parents=False,exist_ok=False)  # Exclusive claim; never replace a directory.
 for name in ('payload.resolved.s','payload.dis'):
  if name in artifacts:
   with (out/name).open('xb') as stream:stream.write(artifacts[name])
 with (out/'report.json').open('x',encoding='utf-8') as stream:
  json.dump(report,stream,ensure_ascii=False,indent=2);stream.write('\n')
 if 'firmware.ehex' in artifacts:
  # Atomic no-replace hard link within one filesystem; firmware appears last.
  with tempfile.NamedTemporaryFile(dir=out,prefix='.candidate-',delete=False) as stream:
   stream.write(artifacts['firmware.ehex']);stream.flush();os.fsync(stream.fileno());staged=Path(stream.name)
  try:os.link(staged,out/'firmware.ehex')
  finally:staged.unlink()


def main(argv=None):
 p=argparse.ArgumentParser(description='Offline OEM analysis and mandatory tested EMU1101-EXT Light 1.5.7 / Full 1.6.8 patching. Reference builders: Light 1.5.4/1.5.5/1.5.6 / Full 1.6.4/1.6.5/1.6.6/1.6.7. Never flashes hardware.')
 sub=p.add_subparsers(dest='command',required=True)
 for name in ('analyze','patch','_worker'):
  q=sub.add_parser(name,help='private bounded worker' if name=='_worker' else name)
  q.add_argument('input',type=Path);q.add_argument('--out',required=True,type=Path,help='new output directory; parent must exist')
  q.add_argument('--base-revision',type=int,default=255,help='explicit OEM third component 0..254; default 255=unknown (not inferred from filename)')
  q.add_argument('--hard-stop',choices=('preserve','enable'),default='preserve',help='patch: preserve existing charge-inhibit behavior (default), or enable SP80 hard stop (Full 1.6.4/1.6.5/1.6.6/1.6.7/1.6.8: default for configuration without an explicit mode)')
  q.add_argument('--ext-version',choices=SUPPORTED_VERSIONS,required=True,help='Light 1.5.x; Full 1.6.x; required EMU1101-EXT version; every version uses 1=enabled and 0=denied permissions')
  if name=='_worker':q.add_argument('--mode',required=True,choices=('analyze','patch'))
 args=p.parse_args(argv)
 if not 0<=args.base_revision<=255:p.error('base revision must be 0..255')
 if args.command=='_worker':return worker_job(args.input,args.out,args.mode,args.base_revision,args.hard_stop,args.ext_version)
 if args.out.exists() or args.out.is_symlink():p.error('output path already exists; overwrite refused')
 if not args.out.parent.is_dir():p.error('output parent directory must exist')
 report,artifacts=run_worker(args.input,args.command,args.base_revision,hard_stop=args.hard_stop,ext_version=args.ext_version)
 try:publish(args.out,report,artifacts)
 except OSError as exc:p.error(str(exc))
 print(json.dumps({'status':report['status'],'report':str(args.out/'report.json'),'tests_passed':len(report.get('tests',[])),'firmware':str(args.out/'firmware.ehex') if artifacts else None,'error':report.get('error')},ensure_ascii=False))
 return 0 if report['status'] in ('passed','compatible') else 1

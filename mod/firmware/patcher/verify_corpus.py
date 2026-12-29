#!/usr/bin/env python3
"""Reproducible local matrix; snapshots inputs before generating any outputs."""
from pathlib import Path
import argparse,hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seplos.cli import run_worker,publish
from seplos.profiles import SUPPORTED_VERSIONS
from corpus import PROJECT_ROOT, corpus_groups


def expected_outcome(group,name,version):
 """Explicit expectations for the pinned corpus; never enroll source contracts."""
 if version in ('1.5.7','1.6.8'):
  pinned=group=='Original Firmware' and name=='CAN1101[V16.06.13_PN01_250607].ehex'
  return ('passed' if pinned else 'refused'),None
 already=group not in ('Original Firmware','Hard-Stop')
 small='16.04.06' in name
 old_gate=version.startswith('1.6') and any(v in name for v in ('16.06.03','16.06.04','16.06.05'))
 polling_gate=version in ('1.5.6','1.6.6','1.6.7') and any(v in name for v in ('16.06.03','16.06.04','16.06.05','16.06.11','16.06.12'))
 expected='refused' if already or small or old_gate or polling_gate else 'passed'
 reason='UART1 buffers too small' if small else 'unsupported EMU1101-EXT 1.6 gate ABI' if old_gate and not already else 'polling start role' if polling_gate and not already else None
 return expected,reason


def main():
 p=argparse.ArgumentParser();p.add_argument('--firmware-root',type=Path,default=PROJECT_ROOT);p.add_argument('--out',type=Path,required=True);p.add_argument('--ext-version',choices=SUPPORTED_VERSIONS,required=True)
 a=p.parse_args();root=a.firmware_root.resolve();out=a.out.resolve()
 if out.exists():p.error('matrix output already exists')
 try:groups=corpus_groups(root)
 except FileNotFoundError as exc:p.error(str(exc))
 files=[(name,path) for name,paths in groups for path in paths]
 out.mkdir();matrix=[]
 for index,(group,path) in enumerate(files):
  for mode,hard in (('patch','preserve'),('patch','enable')):
   profile='ext'+a.ext_version.replace('.','')+('-preserve' if hard=='preserve' else '-hard-stop')
   dest=out/f'{index:02d}-{profile}'
   report,artifacts=run_worker(path,mode,hard_stop=hard,ext_version=a.ext_version)
   publish(dest,report,artifacts)
   expected,reason=expected_outcome(group,path.name,a.ext_version)
   actual=report['status']
   valid=actual==expected and (reason is None or reason in report.get('error',''))
   row={'input':str(path.relative_to(root)),'input_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'profile':profile,'expected':expected,'status':actual,'expected_result':valid,'tests':len(report.get('tests',[])),'report':str(dest.relative_to(out)/'report.json'),'output_sha256':report.get('output_file_sha256'),'reason':report.get('error')}
   matrix.append(row);print(json.dumps({k:row[k] for k in ('input','profile','status','tests','expected_result','reason')},ensure_ascii=False),flush=True)
 (out/'matrix.json').write_text(json.dumps({'inputs':len(files),'runs':len(matrix),'all_expected':all(r['expected_result'] for r in matrix),'results':matrix},ensure_ascii=False,indent=2)+'\n')
 lines=['# Firmware test matrix','',f'{len(files)} inputs, {len(matrix)} profile checks. No hardware flash.','', '| Input | Profile | Result | Tests | Report |','|---|---|---|---:|---|']
 for r in matrix:lines.append(f"| {r['input']} | {r['profile']} | {r['status']} | {r['tests']} | [JSON]({r['report']}) |")
 (out/'README.md').write_text('\n'.join(lines)+'\n')
 return 0 if all(r['expected_result'] for r in matrix) else 1
if __name__=='__main__':raise SystemExit(main())

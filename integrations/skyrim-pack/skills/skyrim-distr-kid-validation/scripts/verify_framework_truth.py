#!/usr/bin/env python3
"""Verify pinned framework truth and production-path regression fixtures."""
from __future__ import annotations
from pathlib import Path
import json,subprocess,sys,re,tempfile
ROOT=Path(__file__).resolve().parents[2]
findings=[]
def _corpus(prefix:str)->str:
    """The pinned parser notes for one framework, whitespace-normalized.

    The truth tokens live in this skill's own `references/<PREFIX>-*-AUTHORITY.md`
    notes. They used to sit inside the `spid-authoring`/`kid-authoring` folders,
    which are houseCARL's skills and are no longer copied into the pack.
    Normalizing whitespace makes a token survive a line wrap: the truth is the
    sentence, not its column width.
    """
    parts=[p.read_text(encoding='utf-8',errors='ignore') for p in sorted((ROOT/'skyrim-distr-kid-validation'/'references').glob(prefix+'-*.md'))]
    return re.sub(r'\s+',' ','\n'.join(parts))
def _tok(t:str)->str: return re.sub(r'\s+',' ',t)
spid=_corpus('SPID')
kid=_corpus('KID')
if not spid: findings.append('SPID parser notes references/SPID-*.md not found')
if not kid: findings.append('KID parser notes references/KID-*.md not found')
linter=ROOT/'skyrim-distr-kid-validation'/'scripts'/'lint_framework_configs.py'
bos_auditor=ROOT/'skyrim-base-object-swapper'/'scripts'/'audit_bos_configs.py'
lock=json.loads((ROOT/'skyrim-frameworks-index'/'references'/'FRAMEWORK-SOURCE-LOCK.json').read_text(encoding='utf-8'))
# Tokens mirror FRAMEWORK-SOURCE-LOCK.json locked_claims. Change one only when
# the pinned upstream commit changes, never to make a reworded skill pass.
if spid:
    for token in ['ExclusiveGroup','[Final]Death<Type>','[Global]Linked[Final][Death]<Type>','`Weapon` is not a distributable type key','TraitFilters split on `/`','deterministic Chance may end with one `!`','actor-level ranges need both slash endpoints']:
        if _tok(token) not in spid: findings.append(f'SPID skill missing truth token: {token}')
if kid:
    for token in ['ExclusiveGroup','GroupName|KeywordFormFilters','invalid ordinary type','`GetType` performs an exact lookup against the human-readable type array']:
        if _tok(token) not in kid: findings.append(f'KID skill missing truth token: {token}')
for pattern in [r'slash traits? (?:are )?forbidden',r'TraitFilters? (?:combine|separate|split) with comma',r'(?:use|write|generate)\s+`?Weapon\s*=']:
    rx=re.compile(pattern,re.I)
    for p in ROOT.rglob('*.md'):
        text=p.read_text(encoding='utf-8',errors='ignore'); m=rx.search(text)
        if m and 'historical' not in text[max(0,m.start()-120):m.start()].lower(): findings.append(f'stale SPID wording: {p}')
for name,expected in [('spid','5baaaf464e3aad818db311d003a8199164c6c3f1'),('kid','16c4da40918d9353522b154e754ba205929d95ab'),('bos','eb604b93a769b16b2508feb1b887a00ea0db5c93')]:
    if lock.get(name,{}).get('source_commit')!=expected: findings.append(f'{name.upper()} source lock mismatch')
for script in [linter,bos_auditor,ROOT/'skyrim-runtime-log-forensics'/'scripts'/'analyze_runtime_logs.py',ROOT/'skyrim-container-distribution'/'scripts'/'lint_cdf_json.py']:
    if not script.is_file():
        findings.append(f'{script.name} not found at {script}'); continue
    proc=subprocess.run([sys.executable,str(script),'--self-test'],text=True,capture_output=True)
    if proc.returncode: findings.append(f'{script.name} self-test failed:\n{proc.stdout}{proc.stderr}')
# Production-path fixtures, not helper-only assertions.
if linter.is_file() and bos_auditor.is_file():
  with tempfile.TemporaryDirectory() as td:
    r=Path(td)
    good={
      'Special_DISTR.ini':'ExclusiveGroup = RMB|0x800~A.esp,0x801~A.esp ; published-style comment\nDeathItem = 0x900~A.esp|ActorTypeNPC||||1|100 ; published-style comment\n',
      'Types_KID.ini':'Keyword = MyKeyword|Weapon|*Sword||100 ; comment\nExclusiveGroup = Weapons|MyKeyword,OtherKeyword\n',
    }
    bad={
      'SwapField_SWAP.ini':'[References]\nRefA|rotR(147.9,355.9,82.7)\n',
      'Signature_KID.ini':'Keyword = MyKeyword|WEAP|*Sword||100\n',
    }
    for name,text in good.items():
        p=r/name;p.write_text(text);proc=subprocess.run([sys.executable,str(linter),str(p)],text=True,capture_output=True)
        if proc.returncode: findings.append(f'production good fixture rejected: {name}\n{proc.stdout}{proc.stderr}')
    p=r/'SwapField_SWAP.ini';p.write_text(bad[p.name]);proc=subprocess.run([sys.executable,str(bos_auditor),str(r)],text=True,capture_output=True)
    if proc.returncode==0 or 'MALFORMED BOS TRANSFORM' not in proc.stdout: findings.append('production BOS swap-field fixture was not detected by audit_bos_configs.py')
    p=r/'Signature_KID.ini';p.write_text(bad[p.name]);proc=subprocess.run([sys.executable,str(linter),str(p)],text=True,capture_output=True)
    if proc.returncode==0: findings.append('production KID signature fixture was not rejected')
if findings:
    print('FRAMEWORK TRUTH LOCK: FAIL')
    for f in findings: print('FAIL:',f)
    raise SystemExit(1)
print('FRAMEWORK TRUTH LOCK: PASS')

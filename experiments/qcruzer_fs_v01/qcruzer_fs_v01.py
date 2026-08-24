import math, json, hashlib, struct
from pathlib import Path

ROOT=Path('/dev/shm/ciel_noema/qcruzer_fs_v01')
STORE=ROOT/'store.bin'
INDEX=ROOT/'index.jsonl'
RECEIPT=ROOT/'receipt.json'

N=3
DT=0.002
STEPS=8000
K=3.4
OMEGA=[2*math.pi*f for f in (7.83,7.91,7.76)]
PHASE0=[0.0,0.8,-0.55]

ROOT.mkdir(parents=True, exist_ok=True)

th=PHASE0[:]
path=[]
for s in range(STEPS):
    deriv=[]
    for i in range(N):
        coupling=sum(math.sin(th[j]-th[i]) for j in range(N))/N
        deriv.append(OMEGA[i]+K*coupling)
    th=[th[i]+DT*deriv[i] for i in range(N)]
    z=sum(complex(math.cos(x),math.sin(x)) for x in th)/N
    r=abs(z); psi=math.atan2(z.imag,z.real)
    if s%20==0:
        path.append((r,psi))

pts=[(r*math.cos(p),r*math.sin(p)) for r,p in path]
area=0.0
for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1]):
    area += x1*y2-x2*y1
geometric_phase=(0.5*area)%(2*math.pi)
r_final=path[-1][0]

if r_final <= 0.92:
    raise SystemExit('FAIL_CLOSED: coherence gate not met')

phase_bit=0 if geometric_phase < math.pi else 1
payload=b'QCRUZER-FS v0.1 :: phase-native object :: hello from NOEMA surface'
meta={
    'schema':'QCRUZER-FS/0.1',
    'object_type':'PHASENAV_NATIVE_OBJECT',
    'phase_bit':phase_bit,
    'kuramoto_r':round(r_final,12),
    'geometric_loop_rad':round(geometric_phase,12),
    'oscillators_hz':[7.83,7.91,7.76],
    'coupling_K':K,
}
meta_bytes=json.dumps(meta,sort_keys=True,separators=(',',':')).encode()
payload_hash=hashlib.blake2b(payload,digest_size=32).digest()
lineage_hash=hashlib.blake2b(meta_bytes+payload_hash,digest_size=32).digest()
addr=bytes([phase_bit])+lineage_hash[:15]
header=b'QCRZ'+bytes([1])+addr+struct.pack('>II',len(meta_bytes),len(payload))+payload_hash+lineage_hash
record=header+meta_bytes+payload
STORE.write_bytes(record)
INDEX.write_text(json.dumps({'address':addr.hex(),'offset':0,'length':len(record),'lineage':lineage_hash.hex()})+'\n')

raw=STORE.read_bytes()
assert raw[:4]==b'QCRZ' and raw[4]==1
ra=raw[5:21]
ml,pl=struct.unpack('>II',raw[21:29])
ph=raw[29:61]; lh=raw[61:93]
m=raw[93:93+ml]; p=raw[93+ml:93+ml+pl]
verify_payload=hashlib.blake2b(p,digest_size=32).digest()
verify_lineage=hashlib.blake2b(m+verify_payload,digest_size=32).digest()
verified=(ph==verify_payload and lh==verify_lineage and ra==(bytes([json.loads(m)['phase_bit']])+verify_lineage[:15]))

tampered=bytearray(raw); tampered[-1]^=1
tp=bytes(tampered[93+ml:93+ml+pl])
tamper_rejected=hashlib.blake2b(tp,digest_size=32).digest()!=ph

receipt={
    'status':'PASS' if verified and tamper_rejected else 'FAIL',
    'runtime_surface':str(ROOT),
    'logical_fs':'QCRUZER-FS v0.1',
    'evidence_class':'DETERMINISTIC_DYNAMICS',
    'oscillator_count':N,
    'kuramoto_r_final':r_final,
    'geometric_loop_rad':geometric_phase,
    'phase_bit':phase_bit,
    'relational_address':addr.hex(),
    'payload_bytes':len(payload),
    'record_bytes':len(record),
    'payload_hash_blake2b256':payload_hash.hex(),
    'lineage_hash_blake2b256':lineage_hash.hex(),
    'readback_verified':verified,
    'tamper_rejected':tamper_rejected,
}
RECEIPT.write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt,indent=2))

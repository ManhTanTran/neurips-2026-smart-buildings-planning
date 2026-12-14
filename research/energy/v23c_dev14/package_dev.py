"""Đóng gói dev_14 theo biên nhận gốc. Chỉ đưa dữ liệu mô phỏng cần thiết lên Kaggle."""
from pathlib import Path
import sys,base64,zipfile,io,hashlib,json,re,os,tempfile,subprocess
import yaml,nbformat as nb
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'v23c_margin'))
import build as d
repo=here.parents[2]
out=repo/'experiments/v23c/dev14'

src=Path(os.getenv('V23C_PREFLIGHT', repo/'experiments/research-iteration-2/scenario-preflight-v1'))
sha=lambda b:hashlib.sha256(b).hexdigest()
z=zipfile.ZipFile(io.BytesIO(d.payload()))
files={k:z.read(k) for k in z.namelist() if k!='benchmark.py' and not k.startswith('test_')}
files['test_v23c_margin.py']=z.read('test_v23c_margin.py')
os.environ['MARGIN_STARTER']='.'
scope={}
exec(files['project.py'],scope)
split=(repo/'configs/research_iteration_2/splits-v2.yaml').read_bytes()
digest=json.loads(files['manifest.json'])['split_sha256']
assert digest in (sha(split),sha(split.replace(b'\r\n',b'\n')))
cases={}
for g in ('D2','D3','D4'):
 receipt=json.loads((src/f'scenario_receipt_{g.lower()}_pairs.json').read_text('utf8'))
 assert receipt['split_sha256']==digest and receipt['group']==g
 for case in yaml.safe_load(split)['splits'][g]['pairs']:
    if g!='D2' and case not in scope['DEV_EXTRA']: continue
    hashes=receipt['scenarios'][case]
    for name,h in hashes.items():
        blob=(src/'scenarios'/case/name).read_bytes()
        assert sha(blob)==h,(case,name)
        if name=='config.gin':
            gin=blob.decode().replace('\r\n','\n')
            for key,filename in [('floor_plan_filepath','floor_plan.npy'),('zone_map_filepath','zone_map.npy'),('metrics_path','metrics')]:
                gin,n=re.subn(f'(?m)^{key} *=.*$',f'{key} = "__CASE__/{filename}"',gin)
                assert n==1
            assert 'D:/' not in gin
            blob=gin.encode()
        files['data/'+case+'/'+name]=blob
    files['data/'+case+'/config.yaml']=(src/'scenarios'/case/'config.yaml').read_bytes()
    cases[case]=dict(group=g,hashes=hashes)
assert len(cases)==14 and set(scope['DEV_EXTRA'])<=cases.keys()
print(list(cases))
files['cases.json']=json.dumps(cases,sort_keys=True).encode()
files['policy.py']=files['policy.py'].replace(b'.025 if elapsed < 4 else -.015',b'.025 if elapsed < 4 else self.late_offset').replace(b'class Margin(V23c):',b'class Margin(V23c):\n    late_offset = -.015')
for name in ['lead','risk']:
    data=(here/(name+'.py')).read_bytes()
    if name=='risk':data=data.replace(b'self.events',b'self.risk_events').replace(b'self.minutes',b'self.risk_minutes')
    files[name+'.py']=data
files['benchmark.py']=(here/'benchmark.py').read_bytes()
files['test_combo.py']=(here/'combo_checks.py').read_bytes()
out.mkdir(parents=True,exist_ok=True)
(out/'cases.json').write_bytes(files['cases.json'])
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w') as s:
 for name,b in sorted(files.items()):
    if name.endswith('.py'):compile(b,name,'exec')
    s.writestr(zipfile.ZipInfo(name),b,compress_type=zipfile.ZIP_DEFLATED)
payload=buf.getvalue()
print('Gói mã và dữ liệu',len(payload),sha(payload))
with tempfile.TemporaryDirectory() as tmp:
 zipfile.ZipFile(io.BytesIO(payload)).extractall(tmp)
 subprocess.run([sys.executable,'-m','unittest','test_combo','test_v23c_margin'],cwd=tmp,check=True)
execute="""
from concurrent.futures import ThreadPoolExecutor
import time
arms=['v23c','D1','AM','A','AD','ADB']
assert set(CASES)<=set(json.loads((code/'cases.json').read_text()))
out.mkdir(parents=True,exist_ok=True)
def measure(job):
    case,arm=job
    receipt=out/(case.replace('/','__')+'_'+arm+'.json')
    if not receipt.exists():
        run(python,code/'benchmark.py',case,arm,out)
    row=json.loads(receipt.read_text())
    assert (row['case'],row['arm'],row['steps'],row['seed'],row['version'])==(case,arm,8640,71004,version)
    return row
jobs=[(c,a) for a in arms for c in CASES]
archive=out.with_suffix('.zip')
try:
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(measure,jobs))
    for case in CASES:
        rows=[r for r in results if r['case']==case]
        assert len({(r['initial_sha'],r['occupancy_sha'],r['zone_sha']) for r in rows})==1
        print(case,{r['arm']:r['score'] for r in rows})
finally:
    shutil.make_archive(str(out),'zip',out)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None and len(z.namelist())==2*len(jobs)
    print('Đã kiểm tra kết quả',archive)
"""
init=d.INIT.split('run(sys.executable, "-c"')[0].replace('code = work / "v23c_margin_src"','code = Path("/kaggle/temp/dev14_src")').replace('out = work / "v23c_margin"','out = work / NAME')
cfg="""import os
os.environ.update(MPLBACKEND='Agg',PYTHONUNBUFFERED='1',NUMBA_NUM_THREADS='1')
WORK='/kaggle/working'
DEV=''
"""
schedule=list(cases)
import lzma
full=io.BytesIO()
with zipfile.ZipFile(full,'w',compression=zipfile.ZIP_STORED) as archive:
    for key,item in sorted(files.items()):archive.writestr(zipfile.ZipInfo(key),item)
payload=full.getvalue()
packed=lzma.compress(payload,preset=3)
print("Kích thước nén",len(packed))
for i in range(7):
    name='v23c_dev14_'+str(i+1)
    folder=out/name
    folder.mkdir(exist_ok=True)
    group=[schedule[i],schedule[i+7]]
    source=f"EXPECTED = '{sha(payload)}'\nbundle = __import__('lzma').decompress(__import__('base64').b64decode('{base64.b64encode(packed).decode()}'))\n"
    cells=[nb.v4.new_markdown_cell('# Đánh giá v23c trên dev_14 · Lô '+str(i+1)+'\nMỗi ca chạy sáu phương án trong tiến trình độc lập. Dùng seed 71004 và 8.640 bước. Điểm thấp hơn tốt hơn.')]
    for text in [cfg+f"NAME={name!r}\nCASES={group!r}\n",source+init,d.SETUP+'\nrun(python,"-m","unittest","test_combo","test_v23c_margin")',execute]:
        compile(text,name,'exec')
        cells.append(nb.v4.new_code_cell(text))
    for j,c in enumerate(cells): c.id=f'dev-{i}-{j}'
    book=nb.v4.new_notebook(cells=cells,metadata={'kernelspec':dict(name='python3',display_name='Python 3',language='python')})
    nb.validate(book)
    nb.write(book,folder/(name+'.ipynb'))
print('Đã đóng gói 7 lô dev_14')

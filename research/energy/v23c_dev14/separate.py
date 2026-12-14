"""Tạo bản thử Kaggle tự chứa từ đúng mã dev_14. Kiểm tra chuỗi lệnh giả, không chạy simulator."""
from typing import Any
from pathlib import Path
import re,base64,zipfile,lzma,io,sys,os,tempfile,ast,types,contextlib,json,hashlib
from importlib.util import resolve_name
from sys import stdlib_module_names
import numpy as np
import nbformat as nb
folder=Path(__file__).resolve().parents[3]/'experiments/v23c/dev14'
out=folder/'candidates'
out.mkdir(exist_ok=True)
repo=Path(__file__).resolve().parents[3]
book=nb.read(folder/'v23c_dev14_1/v23c_dev14_1.ipynb',4)
packed=re.search("b64decode\\('([A-Za-z0-9+/=]+)'",book.cells[2].source)[1]
payload=lzma.decompress(base64.b64decode(packed))
assert hashlib.sha256(payload).hexdigest() in book.cells[2].source
temp=tempfile.TemporaryDirectory()
ROOT=Path(temp.name)
zipfile.ZipFile(io.BytesIO(payload)).extractall(ROOT)
sys.path.insert(0,str(ROOT))
os.environ['MARGIN_STARTER']=str(ROOT)
from benchmark import make,ARMS
from test_v23c_margin import meta
def functions(path,names):
    source=path.read_text(encoding='utf8')
    for node in ast.parse(source).body:
        if isinstance(node,ast.FunctionDef) and node.name in names:
            exec(ast.get_source_segment(source,node),globals())
functions(repo/'tools/build_notebook.py',['source_cells','validate_imports'])
functions(repo/'research/submission/validate_notebook.py',['install_inference_server_stub'])
install_inference_server_stub()
parts=list(source_cells('hvac.policies.v20_t6_base.policy').values())
model=nb.read(repo/'kaggle_submission/v1_modular.ipynb',4)
def clean(name):
    t=(ROOT/name).read_text(encoding='utf8')
    t=re.sub(r'(?m)^from hvac[^\n]+\n','',t)
    t=re.sub(r'(?m)^        print\(.*$','',t)
    return t
from pathlib import Path
import json,base64,zlib,zipfile,io,re
base=repo/'notebooks/v23c_t6'
def embedded(tag):
    folder=base if tag in ('rls','risk') else base/'distributed'
    f=next(base.glob('*_'+tag+'.ipynb'))
    t=''.join(''.join(c['source']) for c in json.loads(f.read_text('utf8'))['cells'] if c['cell_type']=='code')
    raw=base64.b64decode(max(re.findall('[A-Za-z0-9+/=]{500,}',t),key=len))
    if tag=='risk':return json.loads(zlib.decompress(raw))
    z=zipfile.ZipFile(io.BytesIO(raw))
    return {k:z.read(k).decode('utf8') for k in z.namelist() if k.endswith('.py')}

import shutil
solo=folder/'A-H'
solo.mkdir(exist_ok=True)
for letter,tag,cls,opt,title in [
 ('B','risk','Risk','','Ưu tiên phòng có nguy cơ quá nóng'),
 ('C','rls','Experiment','','Nhận dạng nhiệt trực tuyến RLS, phiên bản đã chấm T6'),
 ('E','frost','Frost',', "floor5"','Mục tiêu nhiệt độ 5°C khi trống, không bảo đảm cận cứng'),
 ('G','heating','Heating',', "G1"','Điều chỉnh khởi động sưởi G1'),
 ('H','oat','Oat',', "H"','Dự báo nhiệt độ ngoài trời cho thông gió sớm')]:
    content=embedded(tag)
    raw=next(v for k,v in content.items() if k.endswith('policy.py') and 'hvac/' not in k and 'class '+cls+'(' in v)
    ref={}
    exec(raw,ref)
    t=re.sub(r'(?m)^from hvac[^\n]+\n','',raw)
    t=re.sub(r'(?m)^        print\(.*$','',t)
    extra='\n        self.enabled = True' if letter in 'BC' else ''
    if letter=='C':extra+='\n        self.diagnostics = False'
    code=parts+[t,f"""from kaggle_evaluation import smart_buildings_inference_server

class SubmissionPolicy({cls}, smart_buildings_inference_server.Policy):
    def __init__(self, building_meta_data, action_spec=None):
        super().__init__(building_meta_data, action_spec{opt}){extra}
"""]
    intro=nb.v4.new_markdown_cell('# Smart Buildings 2026 · v23c '+letter+'\n\n'+title+'.\n\n'+model.cells[0].source.split('\n\n')[-1])
    cells=[intro,model.cells[1],*[nb.v4.new_code_cell(t) for t in code],*model.cells[-2:]]
    ns={}
    for j,cell in enumerate(cells):
        cell.id='policy-'+str(j)
        if cell.cell_type=='code':
            validate_imports(cell.source,stdlib_module_names|{'numpy','kaggle_evaluation'})
            c=compile(cell.source,str(j),'exec')
            if 1<j<len(cells)-2:exec(c,ns)
    doc=nb.v4.new_notebook(cells=cells,metadata=model.metadata)
    nb.validate(doc)
    with contextlib.redirect_stdout(io.StringIO()):
        a=ref[cls](meta(),None,*([opt.split('"')[1]] if opt else []))
        if letter in 'BC':a.enabled=True
        if letter=='C':a.diagnostics=False
        b=ns['SubmissionPolicy'](meta(),None)
    for i in range(576):
        h=(9+i/12)%24
        x=np.array([298.7+np.cos(i*.13),298.5+np.sin(i*.18),float(9<=h<18),float(9<=h<18)*3,300.+4*np.cos(i*.04)])
        if letter in 'EG' and i>300:x[[0,1,4]]=[277.,281.,264.]
        y=a.get_action(x);z=b.get_action(x)
        assert all(v.tobytes()==z[k].tobytes() for k,v in y.items())
        assert not a.stats.get('guarded_steps') and not b.stats.get('guarded_steps')
    path=solo/('v23c_'+letter+'.ipynb')
    nb.write(doc,path)
    print(letter,'khớp 576 bước',path.stat().st_size)
for arm in ['A','D1']:shutil.copyfile(out/f'v23c_{arm}.ipynb',solo/f'v23c_{arm}.ipynb')
shutil.copyfile(repo/'kaggle_submission/v23c/F_baseline.ipynb',solo/'v23c_F_baseline.ipynb')
shutil.copyfile(base/'F_seeds.ipynb',solo/'F_benchmark_4_seeds.ipynb')
summary="""# Bộ notebook riêng v23c A–H

Các tệp v23c_*.ipynb là ứng viên chạy với dữ liệu cuộc thi neurips-2026-smart-buildings, CPU, tắt Internet. Dùng từng tệp riêng. Chọn bản theo kết quả kiểm chứng trước khi nộp. Không có API key trong gói.

- A dùng early, bản làm mát sớm.
- B dùng Risk, ưu tiên phòng có nguy cơ quá nóng.
- C dùng RLS đúng phiên bản đã chạy T6, chưa thêm bộ lọc mới.
- D1 thay đổi biên làm mát theo giờ.
- E dùng floor5. Đây là mục tiêu, không bảo đảm mọi phòng trên 5°C.
- F_baseline là notebook v23c gốc đã tải từ Kaggle. F không thay đổi lệnh.
- G dùng G1, điều chỉnh thời điểm sưởi.
- H dùng dự báo nhiệt độ ngoài trời từ các quan sát trước.

F_benchmark_4_seeds.ipynb chỉ dùng để đánh giá độ nhạy với seed, chạy CPU có Internet để cài starter kit. Không dùng tệp này nộp leaderboard.

A, B, C, D1, E, G, H được kiểm thử 576 bước giả so với mã Python tương ứng. Kiểm thử này không thay thế việc chạy trên Kaggle. Các bản ghép và AM nằm trong gói v23c_submission_candidates.zip riêng.
"""
(solo/'README.md').write_text(summary,encoding='utf8')
with zipfile.ZipFile(folder/'v23c_A-H_notebooks.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(solo.glob('*.ipynb')):
        b=json.loads(f.read_text('utf8'))
        for c in b['cells']:
            if c['cell_type']=='code':compile(''.join(c['source']),f.name,'exec')
        assert 'KGAT_' not in f.read_text('utf8')
        z.write(f,f.name)
    z.write(solo/'README.md','README.md')
with zipfile.ZipFile(folder/'v23c_A-H_notebooks.zip') as z:
    assert z.testzip() is None and len(z.namelist())==10
    print('Đã kiểm tra ZIP',z.namelist())

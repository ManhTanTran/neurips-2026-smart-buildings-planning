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
def candidate(arm):
    title={'D1':'Biên làm mát theo giờ','A':'Khởi động làm mát sớm','AD':'Khởi động sớm và biên theo giờ','AM':'Chỉ tăng biên buổi sáng','ADB':'Khởi động sớm, biên và phòng có rủi ro','v23c':'Đối chứng v23c'}[arm]
    code=parts+[clean('policy.py')]
    if arm in ('A','AD','ADB'):code.append(clean('lead.py'))
    if arm=='ADB': code.append(clean('risk.py'))
    classes=(ROOT/'benchmark.py').read_text(encoding='utf8')
    for node in ast.parse(classes).body:
        if isinstance(node,ast.ClassDef) and (node.name==arm or node.name=='AD' and arm=='ADB' or node.name=='Morning' and arm=='AM'):
            code.append(ast.get_source_segment(classes,node))
    cls={'AM':'Morning','A':'LeadPolicy','D1':'Margin','v23c':'V23c'}.get(arm,arm)
    opt='' if arm=='v23c' else ', "early"' if arm=='A' else ', "D1"'
    code.append(f"""from kaggle_evaluation import smart_buildings_inference_server

class SubmissionPolicy({cls}, smart_buildings_inference_server.Policy):
    def __init__(self, building_meta_data, action_spec=None):
        super().__init__(building_meta_data, action_spec{opt})
""")
    intro=nb.v4.new_markdown_cell('# Smart Buildings 2026 · v23c '+arm+'\n\n'+title+'.\n\n'+model.cells[0].source.split('\n\n')[-1])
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
        a,b=make(arm,meta()),ns['SubmissionPolicy'](meta(),None)
    changed=0
    for i in range(576):
        h=(9+i/12)%24
        x=np.array([298.7+np.cos(i*.13),298.5+np.sin(i*.18),float(9<=h<18),float(9<=h<18)*3,300.+4*np.cos(i*.04)])
        y=a.get_action(x);z=b.get_action(x)
        assert all(v.tobytes()==z[k].tobytes() for k,v in y.items())
        assert not a.stats.get('guarded_steps') and not b.stats.get('guarded_steps')
    path=out/('v23c_'+arm+'.ipynb')
    nb.write(doc,path)
    print(arm,'khớp đủ 576 bước giả',path.stat().st_size)
for arm in ARMS:candidate(arm)

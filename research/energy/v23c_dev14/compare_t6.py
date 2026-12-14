import csv,json,zipfile,io,glob,numpy as np
from pathlib import Path
from collections import defaultdict
import sys
root=Path(sys.argv[1])
def load(i):
    file=next((root/i).glob("*.zip"))
    with zipfile.ZipFile(file) as z:
        assert z.testzip() is None
        def get(n):return json.loads(z.read(n))
        if i in "AB":
            rows=[get(n) for n in z.namelist() if n.endswith("receipt.json")]
        else:
            n=next(n for n in z.namelist() if n.endswith("cases.csv"))
            rows=list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))))
        if i=="A": pick=get("lock.json")["mode"]
        elif i in "DG":pick=get("summary.json")["locked"]
        else:pick=dict(B="risk",C="rls",E="floor5",F="v23c",H="H")[i]
    data=defaultdict(dict)
    for r in rows:
        if r.get("suite")=="atlanta_csv" or int(r["seed"]) not in (73001,73002):continue
        k=r['case'],int(r['seed'])
        arm=r.get("mode") if i=="A" else r['arm']
        assert int(r['steps'])==2016 and k not in data[arm]
        data[arm][k]=r
    return data['v23c'],data[pick],pick
anchor=load("F")[0]
assert len(anchor)==20
def check(x,y):
    assert all(x[k]==y[k] for k in ('initial_sha','occupancy_sha'))
def value(x):
    v=np.array([float(x[k]) for k in ('score','energy','carbon','comfort')])
    assert abs(v[0]-sum(v[1:]))<1e-7
    return v
rows=[];ranking=[]
for i in 'ABCDEGH':
    if not list((root/i).glob('*.zip')):continue
    base,arm,name=load(i)
    assert base.keys()==arm.keys()==anchor.keys(),(i,len(base),len(arm))
    keys=sorted(base)
    for k in keys:
        x,y=base[k],arm[k]
        check(x,y);check(x,anchor[k])
        assert x['action_sha']==anchor[k]['action_sha'] and np.allclose(value(x),value(anchor[k]),atol=1e-10,rtol=0)
        rows.append([i,name,*k,value(x)[0],value(y)[0],*(value(y)-value(x)),x['action_sha']!=y['action_sha']])
    a=np.array([value(base[k]) for k in keys])
    b=np.array([value(arm[k]) for k in keys])
    diff=b-a
    def pct(mask):
        return 100*diff[mask,0].sum()/a[mask,0].sum()
    def outside(ids):return [int(k[0][9:13]) not in ids for k in keys]
    rng=np.random.default_rng(73001)
    idx=rng.integers(0,10,(20000,10))
    boot=100*diff[:,0].reshape(10,2).sum(axis=1)[idx].sum(axis=1)/a[:,0].reshape(10,2).sum(axis=1)[idx].sum(axis=1)
    wins=(diff[:,0]<-1e-12).sum()
    losses=(diff[:,0]>1e-12).sum()
    stats=[i,name,a[:,0].mean(),b[:,0].mean(),pct(slice(None)),wins,losses,20-wins-losses,*diff.mean(axis=0),*np.quantile(boot,[.025,.975]),pct(outside([1015])),pct(outside([1010,1011,1012,1014,1015])),pct(slice(1,None,2)),sum(r[-1] for r in rows if r[0]==i)]
    ranking.append(stats)
    print(i,name,'Δ %',round(stats[4],5),'thắng/thua',wins,losses,'CI và độ nhạy',np.round(stats[12:],5))
for n,head,items in [('diem_tung_ca',['Task','Biến thể','Ca','Seed','v23c','Ứng viên','Δ điểm','Δ năng lượng','Δ carbon','Δ tiện nghi','Đổi lệnh'],rows),('xep_hang',['Task','Biến thể','v23c','Ứng viên','Δ %','Thắng','Thua','Hòa','Δ điểm','Δ năng lượng','Δ carbon','Δ tiện nghi','Bootstrap 2,5%','Bootstrap 97,5%','Δ % bỏ Minneapolis','Δ % ngoài tòa sàng','Δ % seed 73002','Lượt đổi lệnh'],sorted(ranking,key=lambda r:r[4]))]:
    with (root/(n+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(head);w.writerows(items)

from collections import Counter
r={id: np.array([x[6] for x in rows if x[0]==id]) for id in 'DAB'}
if all(len(x)==20 for x in r.values()):
    gap=r['D']-r['A']
    v=np.array([float(anchor[k]['score']) for k in keys])
    trial=100*gap.reshape(10,2).sum(axis=1)[idx].sum(axis=1)/v.reshape(10,2).sum(axis=1)[idx].sum(axis=1)
    print('D trừ A, đơn vị % nền',100*gap.sum()/v.sum(),np.quantile(trial,[.025,.975]),'thắng trực tiếp',(gap<0).sum())
    for j,k in r.items():
        per=k.reshape(10,2).sum(axis=1)
        print(j,'tòa thắng',sum(per<0),'tốt nhất',keys[2*per.argmin()],'xấu nhất',keys[2*per.argmax()],'bỏ từng tòa',np.round([(k.sum()-d)/(v.sum()-v[2*l:2*l+2].sum())*100 for l,d in enumerate(per)],5))
        print('theo seed',100*k[::2].sum()/v[::2].sum(),100*k[1::2].sum()/v[1::2].sum())

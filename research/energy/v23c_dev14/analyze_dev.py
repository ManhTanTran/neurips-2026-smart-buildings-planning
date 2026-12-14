"""Tổng hợp theo từng cặp đối chứng và bootstrap theo tòa, chỉ đọc kết quả Kaggle."""
from pathlib import Path
import csv,sys,io,json,zipfile
import numpy as np
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[3]/'experiments/v23c/dev14'
expected=set(json.loads((root/'cases.json').read_text()))
arms=['v23c','D1','AM','A','AD','ADB']
data={}
times={}
for file in sorted((root/'results').glob('*/*.zip')):
    with zipfile.ZipFile(file) as z:
        assert z.testzip() is None
        for name in z.namelist():
            if not name.endswith('.json'): continue
            r=json.loads(z.read(name))
            case,arm=r['case'],r['arm']
            assert case in expected and arm in arms and r['steps']==8640 and r['seed']==71004
            with np.load(io.BytesIO(z.read(name[:-5]+'.npz'))) as log:
                assert len(log['score'])==8640
                for key in ['score','energy','carbon','comfort']:
                    assert abs(r[key]-log[key].mean())<1e-10
                assert abs(r['comfort']+r['energy']+r['carbon']-r['score'])<1e-7
                t=log['hour']
                times[case,arm]=[np.sum(log['score'][(t>=a)&(t<b)])/8640 for a,b in [(0,6),(6,10),(10,18),(18,24)]]
            assert arm not in data.setdefault(case,{})
            data[case][arm]=r
cases=sorted(data)
assert cases and len({r['version'] for c in cases for r in data[c].values()})==1
for c in cases:
    assert set(data[c])==set(arms)
    for k in ('initial_sha','occupancy_sha','zone_sha'):
        assert len({data[c][a][k] for a in arms})==1
print('Đủ sáu phương án trên',len(cases),'ca')
buildings=np.array([c.split('/')[0] for c in cases])
unique=np.unique(buildings)
idx=np.random.default_rng(71004).integers(len(unique),size=(20000,len(unique)))
def groups(v):return np.array([v[buildings==u].sum() for u in unique])
def matrix(a):return np.array([[data[c][a][k] for k in ('score','energy','carbon','comfort')] for c in cases])
rows=[];summary=[]
def save(name,head,rs):
    with (root/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(head);w.writerows(rs)
for ref,a in [('v23c',a) for a in arms[1:]]+[('D1','AM'),('D1','AD'),('A','AD'),('AD','ADB')]:
    base=matrix(ref)[:,0]
    d=matrix(a)-matrix(ref)
    pct=100*d[:,0].sum()/base.sum()
    per=groups(d[:,0]); den=groups(base)
    boot=100*per[idx].sum(axis=1)/den[idx].sum(axis=1)
    drop=100*(per.sum()-per)/(den.sum()-den) if len(den)>1 else [np.nan]
    changes=0;violations=0
    h=[]
    for c,delta in zip(cases,d):
        x,y=data[c][ref],data[c][a]
        changed=int(x['action_sha']!=y['action_sha'])
        changes+=changed
        violation=int(delta[3]>.25*max(0.,-delta[1]-delta[2])+1e-12)
        violations+=violation
        h.append(np.subtract(times[c,a],times[c,ref]))
        assert abs(sum(h[-1])-delta[0])<1e-10
        rows.append([ref,a,c,x['score'],y['score'],100*delta[0]/x['score'],*delta,violation,changed,*h[-1],x['tmin'],y['tmin']])
    wins=int(sum(d[:,0]<-1e-12));loss=int(sum(d[:,0]>1e-12))
    summary.append([ref,a,base.mean(),matrix(a)[:,0].mean(),pct,wins,len(cases)-wins-loss,loss,violations,changes,*np.quantile(boot,[.025,.975]),min(drop),max(drop),*d.mean(axis=0),*np.mean(h,axis=0)])
    print(ref,a,'Δ %',round(pct,5),'thắng',wins,'thua',loss,'vi phạm',violations,'đổi lệnh',changes,'CI',np.round(summary[-1][10:12],5))
parts=['Δ điểm','Δ năng lượng','Δ carbon','Δ tiện nghi']
hours=['Δ 00–06','Δ 06–10','Δ 10–18','Δ 18–24']
save('ket_qua.csv',['Nền','Phương án','Điểm nền','Điểm mới','Δ %','Thắng','Hòa','Thua','Vi phạm tiện nghi T6','Lượt đổi lệnh','CI thấp %','CI cao %','Bỏ từng tòa min %','Bỏ từng tòa max %',*parts,*hours],summary)
save('tung_ca.csv',['Nền','Phương án','Ca','Điểm nền','Điểm mới','Δ %',*parts,'Vi phạm T6','Đổi lệnh',*hours,'Nhiệt độ thấp nhất nền °C','Nhiệt độ thấp nhất mới °C'],rows)
save('kiem_tra.csv',['Ca','Phương án','Ban đầu','Lịch người','Lịch theo phòng','Lệnh','Phiên bản'],[[c,a,*[data[c][a][k] for k in ('initial_sha','occupancy_sha','zone_sha','action_sha','version')]] for c in cases for a in arms])

from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
import sys, json, time
from multiprocessing import Pool
from search import evaluate, SC, HOLD
OUT=ROOT / "experiments/sim_search/batch_log.jsonl"
if __name__=='__main__':
    cfgs=json.load(open(sys.argv[1])); scens=HOLD if len(sys.argv)>2 and sys.argv[2]=='hold' else SC
    jobs=[(s,c) for c in cfgs for s in scens]
    def wrap(x): pass
    with Pool(4) as p:
        for (scen,val),(s,c) in zip(p.imap(evaluate,jobs),jobs):
            OUT.parent.mkdir(parents=True, exist_ok=True)
            with open(OUT,'a') as f: f.write(json.dumps({'params':c,'scen':scen,'v':val})+'\n')
    print('done')

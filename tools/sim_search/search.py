from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
"""Dò tọa độ tham số v22 theo điểm thật trên 8 ca, song song 4 tiến trình."""
import sys, json, time, os, random
from multiprocessing import Pool


SC = ['building_train_1/fairbanks_1','building_train_2/denver_8','building_train_1/phoenix_5','building_train_1/atlanta_2',
      'building_train_5/denver_3','building_train_7/fairbanks_7','building_train_4/phoenix_8','building_train_1/singapore_8']
HOLD = ['building_train_2/atlanta_3','building_train_2/fairbanks_2','building_train_2/phoenix_6',
        'building_train_4/denver_2','building_train_5/fairbanks_5','building_train_7/singapore_6']
OUT = ROOT / "experiments/sim_search/search_log.jsonl"

def evaluate(args):
    scen, params = args
    import numpy as np
    from runner import KIT, load_policy, ev
    os.chdir(KIT)
    from pathlib import Path
    Base = load_policy(str(ROOT / "kaggle_submission/v22_submission.ipynb"))
    P = type('P', (Base,), dict(params))
    random.seed(72001); np.random.seed(72001)
    cfg = Path('smart_buildings/training_scenarios') / scen
    env = ev.load_hybrid_environment(cfg / 'config.gin'); env._occupancy_normalization_constant = 125.0
    meta = ev.create_building_meta_data(env, cfg); spec = env.action_spec()
    pol = P(meta, spec)
    ts = env.reset(); obs = ts[0] if isinstance(ts, tuple) else ts
    rs = []
    for _ in range(1440):
        a = ev.validate_action(pol.get_action(obs), spec)
        obs, r, term, trunc, _ = env.step(a); rs.append(-float(r))
        if term or trunc: break
    return scen, float(np.mean(rs))

def score(pool, params, scens):
    res = dict(pool.map(evaluate, [(s, params) for s in scens]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, 'a') as f:
        f.write(json.dumps({'params': params, 'res': res, 't': time.time()}) + '\n')
    return res

if __name__ == '__main__':
    base = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    mode = sys.argv[2] if len(sys.argv) > 2 else 'one'
    scens = HOLD if mode == 'hold' else SC
    with Pool(4) as pool:
        r = score(pool, base, scens)
    print(json.dumps(r))

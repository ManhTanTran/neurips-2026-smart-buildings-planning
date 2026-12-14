"""Chạy song song các biến thể policy trên simulator công khai, cùng seed, so điểm và lệnh."""
import json, random, sys, time, types
from pathlib import Path

import numpy as np

KIT = Path(__file__).resolve().parents[2] / "starter-kit"
sys.path.insert(0, str(KIT))
# stub server module (không cần grpc khi chạy local)
stub = types.ModuleType('kaggle_evaluation.smart_buildings_inference_server')
class _P:
    def __init__(self, building_meta_data, action_spec=None):
        self.building_meta_data = building_meta_data; self.action_spec = action_spec
stub.Policy = _P
pkg = types.ModuleType('kaggle_evaluation'); pkg.smart_buildings_inference_server = stub
sys.modules['kaggle_evaluation'] = pkg
sys.modules['kaggle_evaluation.smart_buildings_inference_server'] = stub

from smart_buildings import evaluate as ev  # noqa


def load_policy(nb_path, skip_last=True):
    nb = json.load(open(nb_path))
    ns = {'__name__': 'nbpolicy'}
    for cell in nb['cells']:
        if cell['cell_type'] != 'code':
            continue
        src = ''.join(cell['source'])
        if 'DATA_ROOT' in src or 'SmartBuildingsInferenceServer' in src:
            continue
        exec(compile(src, nb_path, 'exec'), ns)
    return ns['SubmissionPolicy']


def run(config_dir, policies, steps, seed):
    out = {}
    for name, cls in policies.items():
        random.seed(seed); np.random.seed(seed)
        env = ev.load_hybrid_environment(Path(config_dir) / 'config.gin')
        env._occupancy_normalization_constant = 125.0
        meta = ev.create_building_meta_data(env, Path(config_dir))
        spec = env.action_spec()
        pol = cls(meta, spec)
        ts = env.reset(); obs = ts[0] if isinstance(ts, tuple) else ts
        rewards, actions, comps = [], [], []
        t0 = time.time()
        for _ in range(steps):
            a = pol.get_action(obs)
            a = ev.validate_action(a, spec)
            actions.append(np.concatenate([a['continuous_action'], a['discrete_action'].astype(np.float32)]))
            obs, r, term, trunc, info = env.step(a)
            rewards.append(float(r))
            if term or trunc:
                break
        out[name] = dict(score=-float(np.mean(rewards)), actions=np.array(actions),
                         sec=time.time() - t0, guarded=pol.__dict__.get('stats', {}).get('guarded_steps', 0))
        print(f'{config_dir} {name}: score {out[name]["score"]:.8f} steps {len(rewards)} {out[name]["sec"]:.0f}s guarded {out[name]["guarded"]}', flush=True)
    return out

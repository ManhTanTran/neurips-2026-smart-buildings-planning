import json,collections
V22={'building_train_1/fairbanks_1':0.04033194,'building_train_2/denver_8':0.00624234,'building_train_1/phoenix_5':0.01337045,'building_train_1/atlanta_2':0.00082410,'building_train_5/denver_3':0.00331556,'building_train_7/fairbanks_7':0.00519823,'building_train_4/phoenix_8':0.00109545,'building_train_1/singapore_8':0.00730759,
'building_train_2/atlanta_3':0.0020951164637052796,'building_train_2/fairbanks_2':0.01760939690076258,'building_train_2/phoenix_6':0.008543807438400108,'building_train_4/denver_2':0.0038073425904561493,'building_train_5/fairbanks_5':0.0012262800077678549,'building_train_7/singapore_6':0.0052251269339144025}
d=collections.defaultdict(dict)
for l in open('batch_log.jsonl'):
    r=json.loads(l); d[json.dumps(r['params'],sort_keys=True)][r['scen']]=r['v']
for k,res in d.items():
    rel={s[15]+s.split('/')[1][:3]+s[-1]:100*(v/V22[s]-1) for s,v in res.items()}
    mean=100*(sum(res.values())/sum(V22[s] for s in res)-1)
    print(k, len(res), 'mean%+.3f'%mean, 'max%+.2f'%max(rel.values()), ' '.join('%s%+.2f'%x for x in rel.items()))

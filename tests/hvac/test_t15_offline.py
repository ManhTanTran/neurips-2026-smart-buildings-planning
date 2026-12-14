"""Kiểm tra các can thiệp với v6 làm nền thử giao diện, không suy điểm T15."""
import numpy as np
import pytest

from hvac.policies.v0_baseline.policy import HeatBalanceDispatchPolicy
from hvac.policies.v6_preflush.policy import V6Policy as B0
from hvac.policies.v6_t11.policy import V6T11Policy
from research.t15.policy import controller as make_controller


def controller(branch, enabled=True):
    return make_controller(branch, base=B0, t11=V6T11Policy,
                           dispatch=HeatBalanceDispatchPolicy, enabled=enabled)


def fake(n):
    zones = {f"VAV_{i}":dict(supply_air_damper_percentage_command=3*n+i,
                              reheat_valve_percentage_command=5*n+i) for i in range(2*n)}
    fields = [z+"_zone_air_temperature_sensor" for z in zones]+[
        "comfort_mode_now","num_occupants","hod_sin_000","hod_cos_000","dow_sin_000","dow_cos_000"]
    return dict(n_continuous_action=7*n,n_discrete_action=n+1,observation_field_names=fields,
                zone_action_indices=zones,ahu_zone_assignments={str(i):list(zones)[2*i:2*i+2] for i in range(n)},
                temp_indices=list(range(n)),pressure_indices=list(range(n,2*n)),recirculation_indices=list(range(2*n,3*n)),
                water_indices=[],comfort_temp_window=[294.,298.])


def row(temp,h,d,count):
    a,b = h*np.pi/12,d*2*np.pi/7
    return np.array([*temp,int(6<=h<19 and d<5),count,np.sin(a),np.cos(a),np.sin(b),np.cos(b)])


@pytest.mark.parametrize("n", [1, 2])
def test_trial_interfaces(n):
    meta = fake(n)
    for branch in ("T","O","M1","M3"):
        p = controller(branch)(meta)
        off = controller(branch,False)(meta)
        ref = B0(meta)
        p.oracle = np.ones((10,2*n),bool)
        for x in [row([300.,301.]*n,3,5,0),row([np.nan,296.]*n,4,1,0),
                  row([291.,303.]*n,9,2,10),row([295.,300.]*n,14,3,5),row([296.,299.]*n,17,2,0)]:
            a = p._decide(x)
            assert np.isfinite(a["continuous_action"]).all()
            b,c = ref._decide(x),off._decide(x)
            assert all(np.array_equal(b[k],c[k]) for k in b)
        assert not getattr(p,"eligible",False)
    p = controller("M1")(meta)
    p._decide(row([303.,302.]*n,4,1,0))
    assert p.eligible
    p = controller("M3")(meta)
    p._decide(row([291.,303.]*n,9,2,10))
    assert p.eligible and len(p.gaps)==n
    print("Đã kiểm tra",n,"AHU, thiếu cảm biến, cuối tuần, vắng người và tải trái chiều.")

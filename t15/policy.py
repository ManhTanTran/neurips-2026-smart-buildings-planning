"""Thử từng can thiệp trên HBD, giữ đường mã hóa lệnh và quan sát của v23a."""
from collections import Counter
from itertools import product
import numpy as np
from base import B0, T11, HeatBalanceDispatchPolicy


class Trial(B0):
    branch = None
    enabled = True

    def reset(self):
        super().reset()
        self.oracle = None
        self.forecasts = []
        self.reasons = Counter()

    def _targets(self, obs, estimate, hour, day):
        low, high, now, engaged = super()._targets(obs, estimate, hour, day)
        self.changed = self.eligible = False
        self.gaps = []
        self.wait = 0
        if not self.enabled:
            return low, high, now, engaged
        count = obs[self.count_col] if self.count_col is not None else np.nan
        tick = round(hour * 12) % 288
        if self.branch == "O" and now and engaged and 156 <= tick < self.day_end * 12:
            margin = np.clip(self.BASE_MARGIN+self.MARGIN_SIGMA*self.noise,self.BASE_MARGIN,self.MAX_MARGIN)
            low, high = self.comfort[0]+margin, self.comfort[1]-margin
            mask = self.oracle[self.k]
            low[mask] = self.comfort[0] - self.OCC_RELEASE_COLD
            high[mask] = self.comfort[1] + self.OCC_RELEASE_WARM
            self.changed = bool((mask != self.released).any())
        if self.branch == "M1" and day is not None and not (now or engaged) and count == 0:
            n = round(self._hours_to_start(hour, day) * 12)
            if 0 < n <= 60 and not self.flush_diagnostic["quyết_định"]:
                self.wait = n
                self.eligible = True
        if self.branch == "M3":
            self.eligible = bool(now and engaged and count > 0 and
                                 self.day_start * 12 <= tick < self.day_end * 12 - 12)
        return low, high, now, engaged

    def _decide(self, obs):
        result = super()._decide(obs)
        if self.branch == "M3" and self.enabled and self.changed:
            self.last_flow = np.maximum(self.applied[-1][0] / self.AIR_WK, 1e-3)
        return result

    def _dispatch(self, g, t, lo, hi, load, mass, outside, water, flow, engaged):
        args = load, mass, outside, water, flow
        if self.wait:
            choice = self.early(g, t, mass, outside, flow)
            if choice is not None:
                target, fallback = choice
                plan = super()._dispatch(g, t, lo, target, *args, True)
                if fallback:
                    # Chỉ dùng toàn tải khi không có phương án kịp giờ.
                    plan.update(run=1, setpoint=285., pressure=2000., recirc=self.RECIRCULATION_CAP,
                                damper=np.ones_like(t), conductance=self.AIR_WK * flow,
                                supply=np.full_like(t, min(285., self.mixed(g,t,outside))),
                                coil=np.zeros_like(t))
                total = plan["conductance"].sum() / self.AIR_WK
                if total > 20:
                    plan["conductance"] *= 20 / total
                self.changed |= bool(plan['run'])
                return plan
        base = super()._dispatch(g, t, lo, hi, *args, engaged)
        if self.branch == "M3" and self.eligible:
            return self.search(base,g,t,lo,hi,*args)
        return base

    def mixed(self, g, t, outside):
        r = self.RECIRCULATION_CAP
        return r * np.average(t,weights=self.last_flow[g]) + (1-r) * outside

    def early(self, g, t, mass, outside, flow):
        n = self.wait
        gain, tie, load = self.gain[g], self.coupling[g], self.load[g]
        margin = np.clip(self.BASE_MARGIN + self.MARGIN_SIGMA*self.noise[g], self.BASE_MARGIN, self.MAX_MARGIN)
        low, high = self.comfort[0]+margin, self.comfort[1]-margin
        # Đáp ứng tuyến tính của nhiệt độ khi lấy đi 1 W đều đặn.
        a = 1/(1+gain*tie)
        b = gain*a
        free, sensitivity = [t], [np.zeros_like(t)]
        m, dm = mass, np.zeros_like(t)
        for _ in range(n):
            free.append(a*free[-1]+b*(tie*m+load))
            sensitivity.append(a*sensitivity[-1]+b*(tie*dm+1))
            m = m+self.MASS_RATE*(free[-1]-m)
            dm = dm+self.MASS_RATE*(sensitivity[-1]-dm)
        after = a*free[-1]+b*(tie*m+load+self.mode_step[g])
        if (np.minimum(free[-1],after)<low).any():
            self.reasons["cần sưởi"] += 1
            return
        if (np.maximum(free[-1],after)<=high).all():
            self.reasons["đủ mát"] += 1
            return
        # Mỗi hàng ứng với một thời điểm bắt đầu. Bước đầu mở cửa
        # được kiểm tra kể cả khi không tiếp tục làm lạnh.
        starts = np.arange(n)
        s = np.array(sensitivity)
        d = s[n-starts]
        dm = np.zeros_like(d)
        for j in range(n):
            dm += self.MASS_RATE*(s[np.maximum(0,j+1-starts)]-dm)
        watts = np.maximum(0,np.maximum((free[-1]-high)/d,(after-high)/(a*d+b*tie*dm)))
        cap = .90 * flow * min(1.,20/flow.sum())
        cost = np.zeros(n)
        prev = np.broadcast_to(t,watts.shape)
        weights = np.broadcast_to(self.last_flow[g], watts.shape)
        r = self.RECIRCULATION_CAP
        for j in range(n):
            temp = free[j+1]-watts*s[np.maximum(0,j+1-starts)]
            active = starts<=j
            v = watts/(self.AIR_WK*np.maximum(temp-285.,1e-6))
            fraction = (v/flow).max(axis=1)
            v = np.maximum(v,self.DAMPER_FLOOR*fraction[:,None]*flow)
            cost[active & ((v>cap+1e-9).any(axis=1) | (temp<low).any(axis=1))] = np.inf
            back = (prev*weights).sum(axis=1)/weights.sum(axis=1)
            mixed = r*back+(1-r)*outside
            fan = np.maximum(self.PRESSURE_FLOOR,self.DESIGN_PRESSURE*fraction**2)*(2-r)/self.FAN_EFFICIENCY
            # Lạnh bù nhiệt rò qua khối đã nằm trong công suất cần lấy đi.
            chill = self.AIR_WK*np.maximum(0,mixed-285.)/self.COOLING_COP
            cost += active*v.sum(axis=1)*(fan+chill)*self.STEP_SECONDS
            weights = np.where(active[:,None],np.maximum(v,1e-9),weights)
            prev = temp
        fail = not np.isfinite(cost).any()
        if not fail and cost.argmin()!=0 and np.isfinite(cost[2:]).any():
            self.reasons["chờ được"] += 1
            return
        pred = prev[0]
        if fail:
            # Dự báo lại với giới hạn công suất, không dùng quỹ đạo bất khả thi.
            pred, m = t, mass
            for _ in range(n):
                c = self.AIR_WK*cap
                pred = (pred+gain*(load+tie*m+c*285))/(1+gain*(tie+c))
                m = m+self.MASS_RATE*(pred-m)
        self.forecasts.append((self.k+n,g,pred,fail))
        self.reasons["hết công suất" if fail else "bật sớm"] += 1
        return free[1]-watts[0]*s[1], fail

    def search(self, base,g,t,lo,hi,load,mass,outside,water,flow):
        # Chỉ lệnh nền được cập nhật bộ đếm áp suất của HBD.
        def solve(l,h,on):
            return HeatBalanceDispatchPolicy._dispatch(self,g,t,l,h,load,mass,outside,water,flow,on)
        options = [base,solve(lo,hi,False),solve(np.full_like(t,self.comfort[0]),
                                                 np.full_like(t,self.comfort[1]),True)]
        if base["run"]:
            grid = self.grid_p
            try:
                self.grid_p = np.minimum(grid,base["pressure"]/2)
                options.append(solve(lo,hi,True))
            finally:
                self.grid_p = grid
        seq = np.array(list(product(range(len(options)),repeat=3)))
        choices = np.repeat(seq,[1,2,3],axis=1)
        def stack(key):
            return np.array([p[key] for p in options])
        air,coil = stack("conductance"), stack("coil")
        r,sp,pressure = stack("recirc"),stack("setpoint"),stack("pressure")
        fan = air.sum(axis=1)/self.AIR_WK*np.maximum(pressure,self.PRESSURE_FLOOR)*(2-r)/self.FAN_EFFICIENCY
        x = np.broadcast_to(t,(len(seq),len(g)))
        m = mass
        weights = self.last_flow[g][None,:]
        gain,tie = self.gain[g],self.coupling[g]
        cost = np.zeros(len(seq))
        for i in choices.T:
            c = air[i]
            back = (x*weights).sum(axis=1)/weights.sum(axis=1)
            mixed = r[i]*back+(1-r[i])*outside
            supply = np.minimum(sp[i],mixed)
            cooling = c.sum(axis=1)*(mixed-supply)/self.COOLING_COP
            q = np.minimum(coil[i],c*np.maximum(self.DISCHARGE_LIMIT-supply[:,None],0))
            x = (x+gain*(q+c*supply[:,None]+tie*m+load))/(1+gain*(c+tie))
            m = m+self.MASS_RATE*(x-m)
            miss = (np.maximum(lo-x,0)+np.maximum(x-hi,0)).sum(axis=1)
            cost += self.ELECTRIC_WEIGHT*(fan[i]+cooling)+q.sum(axis=1)+self.COMFORT_W_PER_K*miss
            weights = np.where(c.sum(axis=1,keepdims=True)>0,np.maximum(c,1e-6),weights)
        # Chi phí mỗi W lạnh hữu ích ở điểm làm việc HBD, tính cả quạt.
        lift = np.maximum(t-base["supply"],0)
        useful = np.dot(air[0],lift)
        back = np.average(t,weights=self.last_flow[g])
        chill = air[0].sum()*max(0,r[0]*back+(1-r[0])*outside-sp[0])/self.COOLING_COP
        price = self.ELECTRIC_WEIGHT*((fan[0]+chill)/useful if useful>0 else 1/self.COOLING_COP)
        delta = (x-x[0])*(1/gain+tie+air[0])
        cost += (np.maximum(delta,0)*price+np.maximum(-delta,0)).sum(axis=1)
        best = cost.argmin()
        gap = cost[0]-cost[best]
        self.gaps.append((float(gap),float(gap/max(cost[0],1e-12))))
        p = options[seq[best,0]]
        if gap<=0 or gap<.02*cost[0]:
            self.reasons["chưa giảm 2%"] += 1
            return base
        if all(np.array_equal(p[k],base[k]) for k in ("run","pressure","recirc","setpoint","damper","coil")):
            self.reasons["trùng lệnh đầu"] += 1
            return base
        self.changed = True
        self.reasons["đổi lệnh"] += 1
        return p


class Partial(T11):
    # Các thuộc tính của bản mô-đun mà lớp T11 đọc trước lần điều áp đầu.
    OCC_MIN_GROUP = 4

    def reset(self):
        super().reset()
        self.cooling_pressure_saturation = np.zeros(self.nz,dtype=np.int32)
        self.energy_cooling_guard_steps = 0


def controller(branch, enabled=True):
    if branch == "T":
        return type("NhanhT",(Partial,),dict(ENABLED=enabled))
    assert branch in ("O","M1","M3")
    return type("Nhanh"+branch,(Trial,),dict(branch=branch,enabled=enabled))

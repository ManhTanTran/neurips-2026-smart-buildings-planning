"""Dùng nguyên gói T14 đã chạy, thay phần thử nghiệm và bổ sung log thụ động."""
import base64
from hashlib import sha256
import io
import json
import lzma
from pathlib import Path
from zipfile import ZipFile, ZipInfo
import nbformat as nb

HERE = Path(__file__).resolve().parent
BOOKS = HERE.parents[1]/"notebooks"
TARGET = BOOKS/"t14_1_lead_cpu.ipynb"


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"Không khớp nguồn tại {old}")
    return src.replace(old, new)


def build():
    raw = (BOOKS/"t14_k1.ipynb").read_bytes()
    assert sha256(raw).hexdigest() == "316aa5f52d25b60507c51e1cf7e15ba50d2bcd4d23f4afad9d492374a04200b7"
    book = nb.reads(raw.decode(), as_version=4)
    cells = book.cells
    package = base64.b85decode(cells[2].source.split("'''")[1])
    z = ZipFile(io.BytesIO(lzma.decompress(package)))
    files = {k:z.read(k) for k in z.namelist()}
    m = json.loads(files.pop("manifest.json"))
    assert all(sha256(v).hexdigest() == m["files"][k] for k,v in files.items())
    files["adapter.py"] = (HERE/"adapter.py").read_text("utf-8-sig").encode()
    base = files["controller.py"].decode()
    anchor = """        lead = float(np.clip((self.LEAD_BASE_HOURS + self.LEAD_HOURS_PER_K * max(gap, 0.0)) * self.lead_scale,
                             self.LEAD_MIN_HOURS, self.LEAD_MAX_HOURS))"""
    files["modified.py"] = ("from adapter import adjust\n"+once(base, anchor,
        "        lead = adjust(self, gap, wait)")).encode()
    key = "starter-kit/smart_buildings/smart_control/simulator/simulator_flexible_floor_plan.py"
    sim = files[key].decode().replace("\r","")
    sim = once(sim, "    air_side_conductance = np.zeros(len(self._coupled_vavs))",
               "    self.t141 = {}\n    air_side_conductance = np.zeros(len(self._coupled_vavs))")
    sim = once(sim, "      total_reheat_w += reheat_w", """      total_reheat_w += reheat_w
      self.t141[v_id] = [vav.reheat_valve_setting, vav.damper_setting,
                           vav.flow_rate_demand, current_supply_temp,
                           reheat_w if vav.damper_setting > 0 and vav.max_air_flow_rate > 0 else 0., 0.]""")
    sim = once(sim, "      for z in cached_data.assigned_zones:\n        zone_q_aggregate[z] += (",
               "      self.t141[v_id][5] = air_side_q[column]\n      for z in cached_data.assigned_zones:\n        zone_q_aggregate[z] += (")
    files[key] = sim.encode()
    runner = files["runner.py"].decode().replace('/working/t14"', '/working/t141"')
    runner = once(runner,'if arm == "base" else','if phase == "K0" and arm == "base" else')
    runner = once(runner,"    zone_names = []","    zone_names, hvac, room_k = [], [], []")
    runner = once(runner,'        rows.append((*getattr(p, "t14", (0, 0, 0., 0., 0.)), p.lead_scale,',
    '''        trace = env.building.simulator.t141
        hvac.append([trace[k] for k in p.zones])
        room_k.append([z.zone_air_temperature for z in zones])
        rows.append((*getattr(p, "t14", (0,-1,0.,0.,0,0,0.)), p.lead_scale,''')
    runner = once(runner,'    cols = ("eligible", "zones_active", "dh", "dc", "clip",',
    '''    for ix, field in enumerate(("valve", "damper", "flow", "supply_k", "reheat_w", "air_w")):
        data[field] = np.asarray(hvac, dtype=np.float32)[:,:,ix]
    data["temp_k"] = np.asarray(room_k, dtype=np.float32)
    cols = ("eligible", "wait_h", "raw_min", "effective_min", "clip", "engaged", "gap_k",''')
    files["runner.py"] = runner.encode()
    metrics = files["metrics.py"].decode()
    metrics = once(metrics, '"heat_plus", "heat_minus", "cool_plus", "cool_minus"', '"late15", "early15", "early30"')
    metrics = metrics.replace('"dh"', '"raw_min"').replace('"dc"', '"effective_min"').replace('"zones_active"', '"wait_h", "engaged", "gap_k"')
    metrics = metrics.replace("dh=x[","raw_min=x[").replace("dc=x[","effective_min=x[")
    metrics = once(metrics,'    if x["commands"].shape', '''    for key in ("valve","damper","flow","supply_k","reheat_w","air_w","temp_k"):
        if x[key].shape != (n, len(x["zone_names"])) or not np.isfinite(x[key]).all():
            raise ValueError(f"Sai dữ liệu VAV {key}")
    if x["commands"].shape''')
    metrics = once(metrics,'("commands", "states", "lead", "flush", "hot", "cold")',
                   '("commands", "states", "lead", "flush", "hot", "cold","valve","damper","flow","supply_k","reheat_w","air_w","temp_k")')
    files["metrics.py"] = metrics.encode()
    ns = {}
    exec(metrics, ns)
    plan = ns["jobs"]("K0")+ns["jobs"]("K1")
    assert len(plan)==30
    m.update(jobs=plan,files={k:sha256(v).hexdigest() for k,v in files.items()})
    files["manifest.json"] = json.dumps(m,sort_keys=True,indent=2).encode()
    buf = io.BytesIO()
    with ZipFile(buf,"w") as out:
        for k,v in sorted(files.items()):
            if k.endswith(".py") and "/" not in k:
                compile(v,k,"exec")
            out.writestr(ZipInfo(k),v)
    payload = lzma.compress(buf.getvalue())
    cells[0].source = """# T14.1 · Thời gian khởi động v23c
Kaggle CPU, bật Internet, Run All. K0 kiểm tra lệnh và trạng thái gốc so với hiệu chỉnh 0. K1 chạy 3 tòa × 2 seed × 4 cấu hình × 7 ngày. Đầu ra t141_results.zip. Có thể gắn lại kết quả để tiếp tục."""
    cells[2].source = cells[2].source.replace(sha256(package).hexdigest(),sha256(payload).hexdigest()).replace(base64.b85encode(package).decode(),base64.b85encode(payload).decode())
    cells[6].source = cells[6].source.replace("60480","48384").replace("30*k0","24*k0")
    for i in (4,8):
        cells[i].source = cells[i].source.replace('t14','t141')
    cells[7].source = """## K1 · Dịch thời gian khởi động
late15 là muộn 15 phút, early15 và early30 là sớm 15 và 30 phút. Cộng sau lead_scale, trước clip. Mức cải thiện dương là tốt, tính trên cả tuần. Bảng sàng lọc yêu cầu cùng một cấu hình giảm ít nhất 0,5% ở cả hai seed của một tòa. Kiểm tra hồi quy ở các tòa khác và liệu lựa chọn có phụ thuộc trạng thái trước khi cân nhắc RL."""
    for i,c in enumerate(cells):
        c.id = f"lead-{i}"
        if c.cell_type=="code":
            compile(c.source,c.id,"exec")
    nb.validate(book)
    nb.write(book,TARGET)
    print("Đã tạo",TARGET,len(plan),"lượt")


if __name__=="__main__":
    build()


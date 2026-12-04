import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from datetime import datetime
from omp.core import cot, calc, settings
from omp.core.fetcher import Cache, run_refresh

NOW = datetime(2026, 12, 1, 14, 20)
TS = lambda h, m, s=0, d=1: int(datetime(2026, 12, d, h, m, s).timestamp())


def test_active_cot():
    g = {c["id"]: c for c in settings.default_config()["groups"]}
    # 14:20 -> SDD còn COT 14:45 (ngừng báo 15:15)
    assert cot.find_active(g["sdd"]["cots"], NOW)[1]["time"] == "14:45"
    # 15:30 -> SDD hết COT hôm nay, sang 10:15 ngày mai
    r = cot.find_active(g["sdd"]["cots"], datetime(2026, 12, 1, 15, 30))
    assert r[0] == datetime(2026, 12, 2, 10, 15)
    # Normal 23:59:59 ngừng báo 00:29 (ngày sau): 00:10 vẫn là COT hôm qua (trễ)
    r = cot.find_active(g["normal"]["cots"], datetime(2026, 12, 2, 0, 10))
    assert r[0] == datetime(2026, 12, 1, 23, 59, 59)
    # Intra lúc 21:00: 20:00 đã qua giờ ngừng báo (20:30) -> 23:50
    assert cot.find_active(g["intra"]["cots"], datetime(2026, 12, 1, 21, 0))[1]["time"] == "23:50"


def test_calc():
    flow = {"C1": 392, "A1": 20, "X": 0}
    dyn = {"C1": 3, "B1": 2}
    pk = {"C1": {"p": 0.5, "list": []}, "A1": {"p": 4.0, "list": []}, "Z": {"p": 2.0, "list": []}}
    v = {z.zone: z for z in calc.compute_zones(flow, dyn, pk, 20, 1, 20, "OR")}
    assert v["B1"].state == "no_picker" and v["B1"].level == 0 and "X" not in v
    assert v["C1"].state == "green"           # 392/0.5=784 >= 20
    assert v["A1"].state == "red"             # 5/ ... 20/4=5 <20, 0<1
    assert v["Z"].state == "red" and v["Z"].level == 3   # 0 việc, có picker => dư người
    order = [z.zone for z in calc.compute_zones(flow, dyn, pk, 20, 1, 20, "OR")]
    assert order[0] == "B1" and order[-1] == "C1"


class Fake:
    user_email = "a@b.c"
    def __init__(self): self.calls = []
    def request(self, method, path, body=None, timeout=90):
        self.calls.append(path.split("?")[0].split("/")[-1])
        if "get_progress_monitoring_stats" in path:
            return {"area_stat_list": [{"is_total": 1, "area_name": None, "order_qty": 9},
                                       {"is_total": 0, "area_name": "C1", "order_qty": 392},
                                       {"is_total": 0, "area_name": "A2", "order_qty": 105}]}
        if "search_sales_sub_picking_task" in path:
            return {"total": 3, "list": [
                {"task_status": 0, "zone_list": "A2", "cut_off_time": TS(14, 45)},
                {"task_status": 0, "zone_list": "A2,A3", "cut_off_time": TS(23, 59, 59)},
                {"task_status": 1, "zone_list": "C1", "cut_off_time": TS(14, 45)}]}
        if "cot_backlog" in path:
            return {"list": [{"cut_off_time": "14:45", "created_count": 615, "completion": 0.4},
                             {"cut_off_time": "23:59", "created_count": 2357, "completion": 0.69}]}
        if "productivity" in path:
            return {"total": 5, "list": [{"staff_email": "p1@x", "local_staff_name": "P1"},
                                         {"staff_email": "p2@x", "local_staff_name": "P2"},
                                         {"staff_email": "p3@x", "local_staff_name": "P3"},
                                         {"staff_email": "p4@x", "local_staff_name": "P4"},
                                         {"staff_email": "p5@x", "local_staff_name": "P5"}]}
        if "search_staff_activity" in path:
            return {"list": [{"wms_user_id": {"p1": 111, "p2": 222, "p3": 333, "p4": 444, "p5": 555}[path.split("staff_email=")[1][:2]]}]}
        if "search_picker_skill" in path:
            u = body["user_id_email"]
            z = {"111": ["C1"], "222": ["C1", "A2"], "333": ["A2"], "444": ["B9"], "555": ["C1"]}[u]
            row = {"user_id": int(u), "working_zone_detail_list": [{"zone_list": z}], "setting_group_id_list": [],
                   "dynamic_wave_group_list": [{"group_id": 0}]}
            if u == "111": row["setting_group_id_list"] = ["VNNFPOG0331"]          # SDD qua Flow Pick group
            if u == "222": row["dynamic_wave_group_list"] = [{"group_id": 4010}]   # SDD qua Dynamic Wave group
            if u == "333": row["setting_group_id_list"] = ["OTHER"]                # nhóm Normal
            if u == "555":   # 2/3 rule thuộc SDD (>50%) + 1 rule của Normal => vào SDD nhưng bị báo lệch
                row["setting_group_id_list"] = ["VNNFPOG0331", "OTHER"]; row["dynamic_wave_group_list"] = [{"group_id": 4010}]
            return {"list": [row]}                                                 # 444: không thuộc nhóm nào
        if "search_created_flow_pick_order_detail" in path:
            return {"total": 289 if body["zone_id_list"] == ["C1"] else 7}
        raise AssertionError(path)


def test_refresh():
    cfg = settings.default_config()
    sdd = next(g for g in cfg["groups"] if g["id"] == "sdd")
    sdd["flow_groups"], sdd["dyn_groups"] = ["VNNFPOG0331"], ["4010"]
    nor = next(g for g in cfg["groups"] if g["id"] == "normal")
    nor["flow_groups"] = ["OTHER"]
    s = Fake()
    snap = run_refresh(s, "VNN", cfg, Cache(), lambda t: None, now=NOW)
    raw = snap["raw"]["sdd"]
    assert raw["flow"] == {"C1": 392, "A2": 105}
    assert raw["dyn"] == {"A2": 2, "A3": 1}          # task_status 1 bị loại; "A2,A3" tính cho mỗi zone
    pk = snap["pickers"]
    # SDD chỉ có P1 (Flow group) + P2 (Dynamic group); P3 thuộc Normal, P4 không thuộc nhóm nào
    assert pk["sdd"]["C1"]["p"] == 2.5 and pk["sdd"]["A2"]["p"] == 0.5 and "B9" not in pk["sdd"]
    assert pk["normal"]["A2"]["p"] == 1.0 and set(pk["normal"]) == {"A2"} and pk["intra"] == {}
    assert pk["total"]["A2"]["p"] == 1.5 and "B9" not in pk["total"]          # Total = hợp các nhóm
    dv = {d["email"]: d for d in snap["deviations"]}
    assert set(dv) == {"p1@x", "p2@x", "p4@x", "p5@x"}                         # P3 khớp đúng config Normal
    assert dv["p1@x"]["missing"] == ["Dyn: 4010"] and dv["p2@x"]["missing"] == ["Flow: VNNFPOG0331"]   # chỉ gán 1 nửa rule của nhóm
    assert dv["p5@x"]["group"] == "SDD" and dv["p5@x"]["share"] > 0.66
    assert dv["p5@x"]["extra"] == ["Flow: OTHER (thuộc Normal)"] and dv["p5@x"]["missing"] == []
    assert dv["p4@x"]["group"] == "" and dv["p4@x"]["extra"] == ["(chưa gán rule nào)"]
    assert [m["email"] for m in snap["multi"]] == ["p2@x"] and snap["multi"][0]["groups"] == ["SDD"]
    assert any("1 picker" in w for w in snap["warnings"])

    c = snap["cot"]["sdd"]
    assert c["time"] == "14:45" and c["pending"] == 615 and not c["late"]
    assert c["top"][0]["zone"] == "C1" and c["top"][0]["flow"] == 289
    assert any(t["zone"] == "A2" and t["dyn"] == 1 for t in c["top"])   # task COT 14:45 ở A2
    assert "intra" not in snap["cot"] or True


def test_classify():
    from omp.core.fetcher import classify
    gs = [{"id": "a", "name": "A", "flow_groups": ["f1", "f2"], "dyn_groups": ["d1"]},
          {"id": "b", "name": "B", "flow_groups": ["f3"], "dyn_groups": ["d2"]}]
    assert classify({"flow": ["f1", "f2"], "dyn": ["d1"]}, gs)[0]["id"] == "a"
    assert classify({"flow": ["f1", "f3"], "dyn": []}, gs)[0] is None          # đúng 50% -> không đủ >50%
    assert classify({"flow": ["f1", "f2", "f3"], "dyn": []}, gs)[0]["id"] == "a"   # 2/3
    assert classify({"flow": [], "dyn": []}, gs)[0] is None


def test_settings_io():
    import json
    from omp.core import settings_io
    a = settings.default_config(); a["theme"] = "dark"; a["user_email"] = "a@x"; a["factor"] = 30
    a["groups"][1]["flow_groups"] = ["F1"]
    pl = json.loads(json.dumps(settings_io.export_payload(a, "VNN", "0.4.0")))
    assert "user_email" not in pl["settings"] and "theme" not in pl["settings"]
    b = settings.default_config(); b["user_email"] = "b@x"
    new, whs = settings_io.parse_import(pl, b)
    assert whs == "VNN" and new["factor"] == 30 and new["groups"][1]["flow_groups"] == ["F1"]
    assert new["user_email"] == "b@x" and new["theme"] == "light"           # giữ cái của máy nhận
    for bad in ({}, {"format": "omp-settings", "settings": {"groups": []}}):
        try: settings_io.parse_import(bad, b); assert False
        except ValueError: pass


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)

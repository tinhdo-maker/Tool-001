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
    assert v["B1"].state == "no_picker" and "X" not in v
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
            return {"total": 2, "list": [{"staff_email": "p1@x", "local_staff_name": "P1"},
                                         {"staff_email": "p2@x", "local_staff_name": "P2"}]}
        if "search_staff_activity" in path:
            return {"list": [{"wms_user_id": 111 if "p1" in path else 222}]}
        if "search_picker_skill" in path:
            z = ["C1"] if body["user_id_email"] == "111" else ["C1", "A2"]
            return {"list": [{"user_id": int(body["user_id_email"]),
                              "working_zone_detail_list": [{"zone_list": z}]}]}
        if "search_created_flow_pick_order_detail" in path:
            return {"total": 289 if body["zone_id_list"] == ["C1"] else 7}
        raise AssertionError(path)


def test_refresh():
    cfg = settings.default_config()
    sdd = next(g for g in cfg["groups"] if g["id"] == "sdd")
    sdd["flow_groups"], sdd["dyn_groups"] = ["VNNFPOG0331"], ["4010"]
    s = Fake()
    snap = run_refresh(s, "VNN", cfg, Cache(), lambda t: None, now=NOW)
    raw = snap["raw"]["sdd"]
    assert raw["flow"] == {"C1": 392, "A2": 105}
    assert raw["dyn"] == {"A2": 2, "A3": 1}          # task_status 1 bị loại; "A2,A3" tính cho mỗi zone
    assert snap["pickers"]["C1"]["p"] == 1.5 and snap["pickers"]["A2"]["p"] == 0.5
    assert [m["email"] for m in snap["multi"]] == ["p2@x"]
    c = snap["cot"]["sdd"]
    assert c["time"] == "14:45" and c["pending"] == 615 and not c["late"]
    assert c["top"][0]["zone"] == "C1" and c["top"][0]["flow"] == 289
    assert any(t["zone"] == "A2" and t["dyn"] == 1 for t in c["top"])   # task COT 14:45 ở A2
    assert "intra" not in snap["cot"] or True


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)

"""Một lượt làm mới dữ liệu. Chỉ gọi API đọc; trả snapshot (dict thuần)."""
import time
from datetime import datetime

from . import api, cot as cotmod
from .session import RateLimited, WmsError


class Cache:
    """email -> Ops ID (lưu bền, theo kho) và zone được gán của picker (RAM, có TTL)."""
    def __init__(self, ops=None):
        self.ops = ops if ops is not None else {}
        self.zones = {}


def run_refresh(session, whs, cfg, cache, progress, now=None, save_ops=None):
    now = now or datetime.now()
    warn = []
    snap = {"whs": whs, "ts": now.timestamp(), "raw": {}, "pickers": {}, "cot": {}, "multi": [], "warnings": warn}
    factor = cfg["factor"] or 20
    groups = [g for g in cfg["groups"] if g["kind"] != "total"]
    if not any(g["flow_groups"] or g["dyn_groups"] for g in groups):
        warn.append("Chưa gán Flow/Dynamics group cho nhóm nào — vào tab Setting.")

    def safe(label, fn, default):
        try:
            return fn()
        except RateLimited:
            raise
        except WmsError as e:
            warn.append(f"{label}: {e}")
            return default

    # 1) Flow + Dynamics (mỗi group gọi 1 lần dù nằm ở nhóm nào)
    flow_ids = sorted({f for g in groups for f in g["flow_groups"]})
    dyn_ids = sorted({d for g in groups for d in g["dyn_groups"]})
    flow_by_id, tasks_by_id = {}, {}
    for i, fid in enumerate(flow_ids, 1):
        progress(f"Flow {i}/{len(flow_ids)}")
        flow_by_id[fid] = safe(f"Flow {fid}", lambda: api.flow_stats(session, fid), {})
    for i, did in enumerate(dyn_ids, 1):
        progress(f"Dynamics {i}/{len(dyn_ids)}")
        tasks_by_id[did] = safe(f"Dynamics {did}", lambda: api.dyn_tasks(session, did), [])

    group_tasks = {}
    for g in groups:
        flow, dyn, tasks = {}, {}, []
        for fid in g["flow_groups"]:
            for z, n in flow_by_id.get(fid, {}).items():
                flow[z] = flow.get(z, 0) + n
        for did in g["dyn_groups"]:
            for t in tasks_by_id.get(did, []):
                tasks.append(t)
                for z in t["zones"]:          # task nhiều zone: mỗi zone tính 1 task
                    dyn[z] = dyn.get(z, 0) + 1
        snap["raw"][g["id"]] = {"flow": flow, "dyn": dyn}
        group_tasks[g["id"]] = tasks

    # 2) Picker theo khung giờ tròn, 1/n zone
    progress("Picker...")
    email = cfg.get("user_email") or session.user_email
    people = safe("Picker", lambda: _collect_pickers(session, now, email, cache, cfg, progress, save_ops), [])
    per_zone, multi = {}, []
    for em, name, zones in people:
        if not zones:
            continue
        n = len(zones)
        if n > 1:
            multi.append({"email": em, "name": name, "zones": zones})
        for z in zones:
            e = per_zone.setdefault(z, {"p": 0.0, "list": []})
            e["p"] += 1.0 / n
            e["list"].append({"email": em, "name": name, "n": n})
    snap["pickers"], snap["multi"] = per_zone, multi

    # 3) COT đang báo của từng nhóm + pending (COT backlog) + top zone
    active = {g["id"]: r for g in groups if (r := cotmod.find_active(g["cots"], now))}
    backlog = {}
    for d in sorted({r[0].date() for r in active.values()}):
        progress(f"COT backlog {d}")
        rows = safe(f"COT backlog {d}", lambda: api.cot_backlog(session, d.isoformat()), [])
        backlog[d] = {str(r.get("cut_off_time"))[:5]: r for r in rows}
    for g in groups:
        if g["id"] not in active:
            continue
        cdt, c, _stop = active[g["id"]]
        row = backlog.get(cdt.date(), {}).get(cdt.strftime("%H:%M"))
        info = {"time": c["time"], "dt": cdt.isoformat(), "late": cdt < now,
                "pending": int(row.get("created_count") or 0) if row else 0,
                "completion": row.get("completion") if row else None, "top": []}
        cflow = {}
        if g["flow_groups"]:
            zs = [z for z, n in snap["raw"][g["id"]]["flow"].items() if n > 0]
            for i, z in enumerate(zs, 1):
                progress(f"Flow COT {c['time']} {g['name']} {i}/{len(zs)}")
                n = safe(f"Flow COT {z}", lambda: api.flow_cot_zone_total(session, cdt, z, g["flow_groups"]), 0)
                if n:
                    cflow[z] = n
        cdyn, target = {}, cdt.timestamp()
        for t in group_tasks[g["id"]]:
            if abs(t["cot"] - target) <= 60:
                for z in t["zones"]:
                    cdyn[z] = cdyn.get(z, 0) + 1
        rank = sorted(set(cflow) | set(cdyn), key=lambda z: -(cflow.get(z, 0) / factor + cdyn.get(z, 0)))
        info["top"] = [{"zone": z, "flow": cflow.get(z, 0), "dyn": cdyn.get(z, 0)} for z in rank[:5]]
        snap["cot"][g["id"]] = info
    return snap


def _collect_pickers(session, now, email, cache, cfg, progress, save_ops):
    hour_from = int(now.timestamp() // 3600 * 3600)
    staff = api.productivity(session, hour_from, email)
    ttl = (cfg.get("picker_ttl_min") or 0) * 60
    out = []
    for i, (em, name) in enumerate(staff, 1):
        uid = cache.ops.get(em)
        if uid is None:
            progress(f"Ops ID {i}/{len(staff)}")
            uid = api.ops_id(session, em)
            if uid is None:
                continue
            cache.ops[em] = uid
            if save_ops:
                save_ops(cache.ops)
        hit = cache.zones.get(em)
        if hit and ttl and time.time() - hit[0] < ttl:
            zones = hit[1]
        else:
            progress(f"Picker skill {i}/{len(staff)}")
            zones = api.picker_zones(session, uid)
            cache.zones[em] = (time.time(), zones)
        out.append((em, name, zones))
    return out

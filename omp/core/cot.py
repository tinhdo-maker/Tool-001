from datetime import datetime, timedelta, time


def parse_hms(s):
    p = [int(x) for x in str(s).strip().split(":")]
    return time(p[0], p[1], p[2] if len(p) > 2 else 0)


CARRY_HOURS = 6   # COT của ngày hôm trước chỉ còn được báo tới tối đa 00:00 + CARRY_HOURS của hôm nay


def find_active(cots, now, carry_hours=CARRY_HOURS):
    """COT đang báo của 1 nhóm: COT sớm nhất có giờ ngừng báo (tuyệt đối) chưa tới.
    Giờ ngừng báo nhỏ hơn giờ COT => hiểu là sang ngày hôm sau.
    COT của ngày hôm trước (vắt qua nửa đêm) chỉ được giữ trong `carry_hours` giờ đầu ngày hôm nay;
    quá mức đó coi là đã xong, nếu không nó sẽ chặn COT hôm nay (đọc backlog sai ngày).
    Trả (cot_dt, cot_dict, stop_dt) hoặc None."""
    today0 = datetime.combine(now.date(), time(0, 0))
    carry_until = today0 + timedelta(hours=carry_hours)
    cands = []
    for c in cots:
        t, st = parse_hms(c["time"]), parse_hms(c["stop"])
        for d in (-1, 0, 1):
            day = (now + timedelta(days=d)).date()
            cot_dt = datetime.combine(day, t)
            stop_dt = datetime.combine(day, st)
            if stop_dt < cot_dt:
                stop_dt += timedelta(days=1)
            if cot_dt < today0 and (stop_dt > carry_until or now >= carry_until):
                continue
            if stop_dt > now:
                cands.append((cot_dt, c, stop_dt))
    if not cands:
        return None
    cands.sort(key=lambda x: x[0])
    return cands[0]


def is_late(cot_dt, stop_dt, now, lead_min=5):
    """Nhãn "trễ" của COT đang báo: chỉ hiện trong `lead_min` phút cuối trước giờ ngừng báo (sau giờ COT).
    Hết giờ ngừng báo thì find_active đã chuyển sang COT kế tiếp nên không còn nhãn."""
    return now >= max(cot_dt, stop_dt - timedelta(minutes=lead_min)) and now < stop_dt

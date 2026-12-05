from datetime import datetime, timedelta, time


def parse_hms(s):
    p = [int(x) for x in str(s).strip().split(":")]
    return time(p[0], p[1], p[2] if len(p) > 2 else 0)


def find_active(cots, now):
    """COT đang báo của 1 nhóm = COT SẮP TỚI gần nhất mà giờ ngừng báo của nó chưa tới.
    Giờ ngừng báo tính cùng NGÀY với COT (thường sớm hơn giờ COT, vd COT 20:00 ngừng 17:35 cùng ngày).
    Qua giờ ngừng báo thì COT đó coi như xong, chuyển sang COT kế tiếp (có thể là ngày D+1).
    Trả (cot_dt, cot_dict, stop_dt) hoặc None."""
    cands = []
    for c in cots:
        t, st = parse_hms(c["time"]), parse_hms(c["stop"])
        for d in (0, 1):                     # COT của D hoặc D+1; COT của D-1 chắc chắn đã qua giờ ngừng báo
            day = (now + timedelta(days=d)).date()
            cot_dt, stop_dt = datetime.combine(day, t), datetime.combine(day, st)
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

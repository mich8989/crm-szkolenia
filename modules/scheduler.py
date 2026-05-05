"""
modules/scheduler.py – Algorytm harmonogramowania (Etap I: deterministyczny).

Limity pracy (nowe):
    MAX_HOURS_PER_DAY  = 10h  – jedna zmiana nie może przekroczyć 10h
    MAX_HOURS_PER_WEEK = 40h  – tygodniowy limit pracy pracownika

Algorytm sprawdza oba limity przy przypisywaniu slotu.
Jeśli któryś byłby przekroczony – przesuwa zadanie na następny dzień
(lub następny tydzień jeśli limit tygodniowy osiągnięty).

Pozostała logika bez zmian:
    Sortowanie topologiczne (Kahn BFS) + zachłanne przypisanie czasu.
"""

from datetime import datetime, timedelta
from collections import defaultdict, deque
from database import get_conn
from modules.tasks import get_all_tasks, get_all_dependencies

WORK_DAY_START_HOUR = 7    # 07:00 – otwarcie firmy
WORK_DAY_END_HOUR   = 17   # 17:00
MAX_HOURS_PER_DAY   = 10.0 # limit dzienny (7–17 = 10h)
MAX_HOURS_PER_WEEK  = 40.0 # limit tygodniowy


def _week_key(dt: datetime) -> tuple[int, int]:
    """
    Zwraca klucz tygodnia jako krotkę (rok, numer_tygodnia).
    Używane do śledzenia sumy godzin w danym tygodniu.
    isocalendar() – ISO 8601: tydzień zaczyna się w poniedziałek.
    """
    iso = dt.isocalendar()
    return (iso[0], iso[1])


def _day_key(dt: datetime) -> tuple[int, int, int]:
    """Klucz dnia jako krotka (rok, miesiąc, dzień)."""
    return (dt.year, dt.month, dt.day)


def _next_work_slot(from_dt: datetime, duration_h: float) -> tuple[datetime, datetime]:
    """
    Znajduje najbliższy slot roboczy (8:00–17:00) zaczynający się od from_dt.
    Przesuwa na następny dzień jeśli zadanie wychodziłoby poza 17:00.
    Uwaga: duration_h jest ograniczane do MAX_HOURS_PER_DAY przed wywołaniem.
    """
    start = from_dt

    if start.hour < WORK_DAY_START_HOUR:
        start = start.replace(hour=WORK_DAY_START_HOUR, minute=0, second=0)

    if start.hour >= WORK_DAY_END_HOUR:
        start = (start + timedelta(days=1)).replace(
            hour=WORK_DAY_START_HOUR, minute=0, second=0
        )

    end = start + timedelta(hours=duration_h)

    if end.hour > WORK_DAY_END_HOUR or (end.hour == WORK_DAY_END_HOUR and end.minute > 0):
        start = (start + timedelta(days=1)).replace(
            hour=WORK_DAY_START_HOUR, minute=0, second=0
        )
        end = start + timedelta(hours=duration_h)

    return start, end


def _next_week_start(dt: datetime) -> datetime:
    """Zwraca poniedziałek 8:00 następnego tygodnia."""
    days_ahead = 7 - dt.weekday()  # weekday(): 0=poniedziałek, 6=niedziela
    return (dt + timedelta(days=days_ahead)).replace(
        hour=WORK_DAY_START_HOUR, minute=0, second=0
    )


def _next_day_start(dt: datetime) -> datetime:
    """Zwraca następny dzień roboczy o 8:00."""
    return (dt + timedelta(days=1)).replace(
        hour=WORK_DAY_START_HOUR, minute=0, second=0
    )


def _intervals_overlap(s1, e1, s2, e2) -> bool:
    return s1 < e2 and s2 < e1


def _check_limits(uid: int, start: datetime, end: datetime,
                  day_hours: dict, week_hours: dict,
                  duration_h: float) -> tuple[bool, str]:
    """
    Sprawdza czy przypisanie zadania (start–end) do pracownika uid
    nie przekroczyłoby limitów dziennych lub tygodniowych.

    day_hours  – słownik {(uid, day_key): suma_godzin_w_tym_dniu}
    week_hours – słownik {(uid, week_key): suma_godzin_w_tym_tygodniu}

    Zwraca (ok: bool, powód: str).
    """
    dk = (uid, _day_key(start))
    wk = (uid, _week_key(start))

    current_day  = day_hours.get(dk, 0.0)
    current_week = week_hours.get(wk, 0.0)

    if current_day + duration_h > MAX_HOURS_PER_DAY:
        return False, f"limit dzienny ({MAX_HOURS_PER_DAY}h)"

    if current_week + duration_h > MAX_HOURS_PER_WEEK:
        return False, f"limit tygodniowy ({MAX_HOURS_PER_WEEK}h)"

    return True, ""


def run_scheduler(base_date: datetime | None = None) -> dict:
    """
    Główna funkcja harmonogramowania.

    Zwraca słownik:
    - "schedule"  – lista zadań z przypisanymi czasami
    - "conflicts" – lista opisów rozwiązanych konfliktów
    - "order"     – kolejność topologiczna przetwarzania
    """
    if base_date is None:
        base_date = datetime.now().replace(
            hour=WORK_DAY_START_HOUR, minute=0, second=0
        )

    tasks = get_all_tasks()
    deps  = get_all_dependencies()

    if not tasks:
        return {"schedule": [], "conflicts": [], "order": []}

    task_map = {t["id"]: t for t in tasks}

    # ── SORTOWANIE TOPOLOGICZNE (Kahn BFS) ────────────────────────────────
    in_degree  = defaultdict(int)
    dependents = defaultdict(list)

    for task in tasks:
        if task["id"] not in in_degree:
            in_degree[task["id"]] = 0

    for dep in deps:
        in_degree[dep["task_id"]] += 1
        dependents[dep["depends_on_id"]].append(dep["task_id"])

    queue = deque(
        sorted(
            [tid for tid, deg in in_degree.items() if deg == 0],
            key=lambda tid: task_map[tid]["priority"],
            reverse=True,
        )
    )

    sorted_ids = []
    while queue:
        tid = queue.popleft()
        sorted_ids.append(tid)
        for child_id in dependents[tid]:
            in_degree[child_id] -= 1
            if in_degree[child_id] == 0:
                queue.append(child_id)

    for task in tasks:
        if task["id"] not in sorted_ids:
            sorted_ids.append(task["id"])

    # ── ZACHŁANNE PRZYPISANIE CZASU ───────────────────────────────────────
    scheduled    = {}          # {task_id: (start, end)}
    conflicts    = []
    user_busy    = defaultdict(list)   # {uid: [(start, end)]}
    resource_busy= defaultdict(list)   # {rid: [(start, end)]}

    # Liczniki godzin per pracownik (do limitu dziennego i tygodniowego)
    day_hours    = defaultdict(float)  # {(uid, day_key): godziny}
    week_hours   = defaultdict(float)  # {(uid, week_key): godziny}

    for tid in sorted_ids:
        if tid not in task_map:
            continue

        task      = task_map[tid]
        duration  = float(task["duration_h"] or 1.0)
        uid       = task.get("assigned_to")
        rid       = task.get("resource_id")

        # Ogranicz pojedyncze zadanie do MAX_HOURS_PER_DAY
        # (zadanie dłuższe niż 10h jest przycinane – w realnym projekcie
        #  powinno być podzielone na podzadania)
        effective_duration = min(duration, MAX_HOURS_PER_DAY)
        if effective_duration < duration:
            conflicts.append(
                f"'{task['title']}': czas trwania {duration}h > limit dzienny "
                f"{MAX_HOURS_PER_DAY}h – przycięto do {effective_duration}h."
            )

        # Najwcześniejszy start = max(koniec poprzedników, base_date)
        earliest = base_date
        for dep in deps:
            if dep["task_id"] == tid and dep["depends_on_id"] in scheduled:
                pred_end = scheduled[dep["depends_on_id"]][1]
                if pred_end > earliest:
                    earliest = pred_end

        start, end = _next_work_slot(earliest, effective_duration)

        # Szukamy wolnego slotu – max 28 prób (4 tygodnie robocze)
        attempts = 0
        while attempts < 28:
            conflict_found = False

            # Sprawdź limit dzienny i tygodniowy
            if uid:
                ok, reason = _check_limits(
                    uid, start, end, day_hours, week_hours, effective_duration
                )
                if not ok:
                    # Limit dzienny → następny dzień; tygodniowy → następny tydzień
                    if "tygodniowy" in reason:
                        start = _next_week_start(start)
                    else:
                        start = _next_day_start(start)
                    start, end = _next_work_slot(start, effective_duration)
                    conflicts.append(
                        f"'{task['title']}' ({task.get('user_name','?')}): "
                        f"przekroczono {reason} – przesunięto."
                    )
                    conflict_found = True
                    attempts += 1
                    continue

            # Sprawdź zajętość pracownika
            if uid and not conflict_found:
                for (bs, be) in user_busy[uid]:
                    if _intervals_overlap(start, end, bs, be):
                        start, end = _next_work_slot(end, effective_duration)
                        conflicts.append(
                            f"Konflikt pracownika '{task.get('user_name','')}' "
                            f"przy zadaniu '{task['title']}' – przesunięto."
                        )
                        conflict_found = True
                        break

            # Sprawdź zajętość zasobu
            if rid and not conflict_found:
                for (bs, be) in resource_busy[rid]:
                    if _intervals_overlap(start, end, bs, be):
                        start, end = _next_work_slot(end, effective_duration)
                        conflicts.append(
                            f"Konflikt zasobu przy '{task['title']}' – przesunięto."
                        )
                        conflict_found = True
                        break

            if not conflict_found:
                break
            attempts += 1

        # Zapisz wynik
        scheduled[tid] = (start, end)

        if uid:
            user_busy[uid].append((start, end))
            day_hours[(uid, _day_key(start))]   += effective_duration
            week_hours[(uid, _week_key(start))] += effective_duration

        if rid:
            resource_busy[rid].append((start, end))

    # ── ZAPIS DO BAZY ─────────────────────────────────────────────────────
    conn = get_conn()
    schedule_result = []

    for tid, (start, end) in scheduled.items():
        start_str = start.strftime("%Y-%m-%d %H:%M")
        end_str   = end.strftime("%Y-%m-%d %H:%M")

        conn.execute(
            "UPDATE tasks SET scheduled_start=?, scheduled_end=? WHERE id=?",
            (start_str, end_str, tid)
        )

        task = task_map.get(tid, {})
        schedule_result.append({
            "id":         tid,
            "title":      task.get("title", ""),
            "user_name":  task.get("user_name", "—"),
            "priority":   task.get("priority", 0),
            "start":      start_str,
            "end":        end_str,
            "duration_h": task.get("duration_h", 1),
            "status":     task.get("status", ""),
            "training":   task.get("training_name", ""),
            "resource":   task.get("resource_name", ""),
        })

    conn.commit()
    conn.close()

    return {
        "schedule": sorted(schedule_result, key=lambda x: x["start"]),
        "conflicts": conflicts,
        "order":    sorted_ids,
    }

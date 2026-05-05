"""
modules/tasks.py – CRUD na tabelach tasks, task_resources i task_dependencies.

Kluczowe zmiany względem v1:
- Zadanie może mieć WIELE zasobów (tabela task_resources).
  add_task() przyjmuje listę resource_ids zamiast pojedynczego resource_id.
- Walidacja statusu: nie można ustawić 'Zakończone' jeśli scheduled_start
  jest w przyszłości – funkcja validate_status_change() zwraca ostrzeżenie.
- resource_id w tabeli tasks zachowany dla kompatybilności z harmonogramem
  (scheduler używa go do wykrywania konfliktów zasobu).
"""

import sqlite3
from datetime import datetime
from database import get_conn

STATUSES  = ["Do zrobienia", "W trakcie", "Zakończone", "Wstrzymane"]
PRIORITIES = list(range(1, 11))


# ── WALIDACJA STATUSU ────────────────────────────────────────────────────────

def validate_status_change(task: dict, new_status: str) -> tuple[bool, str]:
    """
    Sprawdza czy zmiana statusu ma sens logiczny względem harmonogramu.

    Zasady:
    - 'Zakończone' nie może być ustawione jeśli scheduled_start jest w przyszłości.
    - 'W trakcie' nie może być ustawione jeśli scheduled_end jest w przeszłości
      (sugeruje że zadanie powinno być Zakończone).

    Zwraca (valid: bool, komunikat: str).
    Komunikat jest pusty gdy zmiana jest poprawna.
    """
    now = datetime.now()
    sched_start = task.get("scheduled_start")
    sched_end   = task.get("scheduled_end")

    if new_status == "Zakończone" and sched_start:
        try:
            start_dt = datetime.strptime(sched_start, "%Y-%m-%d %H:%M")
            if start_dt > now:
                return False, (
                    f"⚠️ Zadanie ma zaplanowany start {sched_start}, który jest w przyszłości. "
                    f"Nie można oznaczyć jako Zakończone przed rozpoczęciem."
                )
        except ValueError:
            pass

    if new_status == "W trakcie" and sched_end:
        try:
            end_dt = datetime.strptime(sched_end, "%Y-%m-%d %H:%M")
            if end_dt < now:
                return True, (
                    f"ℹ️ Uwaga: zaplanowany koniec ({sched_end}) już minął. "
                    f"Rozważ zmianę na 'Zakończone'."
                )
        except ValueError:
            pass

    return True, ""


# ── CREATE ────────────────────────────────────────────────────────────────────

def add_task(title: str, description: str, assigned_to: int | None,
             training_id: int | None, resource_ids: list[int],
             priority: int, duration_h: float, deadline: str) -> tuple[bool, str]:
    """
    Dodaje zadanie i przypisuje do niego listę zasobów (może być pusta).

    resource_ids – lista ID zasobów (z tabeli resources).
    Pierwszy zasób z listy trafia też do kolumny resource_id (dla harmonogramu).
    """
    conn = get_conn()
    try:
        primary_resource = resource_ids[0] if resource_ids else None
        cursor = conn.execute("""
            INSERT INTO tasks
                (title, description, assigned_to, training_id, resource_id,
                 priority, duration_h, deadline)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (title.strip(), description.strip(), assigned_to, training_id,
              primary_resource, priority, duration_h, deadline or None))

        task_id = cursor.lastrowid

        # Zapisz wszystkie zasoby do tabeli task_resources
        for rid in resource_ids:
            conn.execute(
                "INSERT OR IGNORE INTO task_resources (task_id, resource_id) VALUES (?, ?)",
                (task_id, rid)
            )

        conn.commit()
        return True, f"Zadanie '{title}' dodane (ID: {task_id})."
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


# ── READ ──────────────────────────────────────────────────────────────────────

def get_all_tasks() -> list[dict]:
    """
    Zwraca wszystkie zadania z nazwami przypisanego użytkownika,
    szkolenia i zasobu (pierwotnego). Lista wszystkich zasobów
    pobierana jest osobno przez get_task_resources().
    """
    conn = get_conn()
    rows = conn.execute("""
        SELECT t.*,
               u.name  AS user_name,
               tr.name AS training_name,
               r.name  AS resource_name
        FROM tasks t
        LEFT JOIN users     u  ON t.assigned_to = u.id
        LEFT JOIN trainings tr ON t.training_id = tr.id
        LEFT JOIN resources r  ON t.resource_id = r.id
        ORDER BY t.priority DESC, t.deadline
    """).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_tasks_by_user(user_id: int) -> list[dict]:
    conn = get_conn()
    rows = conn.execute("""
        SELECT t.*, u.name AS user_name, tr.name AS training_name, r.name AS resource_name
        FROM tasks t
        LEFT JOIN users     u  ON t.assigned_to = u.id
        LEFT JOIN trainings tr ON t.training_id = tr.id
        LEFT JOIN resources r  ON t.resource_id = r.id
        WHERE t.assigned_to = ?
        ORDER BY t.priority DESC
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_task_by_id(task_id: int) -> dict | None:
    conn = get_conn()
    row = conn.execute("""
        SELECT t.*, u.name AS user_name, tr.name AS training_name, r.name AS resource_name
        FROM tasks t
        LEFT JOIN users     u  ON t.assigned_to = u.id
        LEFT JOIN trainings tr ON t.training_id = tr.id
        LEFT JOIN resources r  ON t.resource_id = r.id
        WHERE t.id = ?
    """, (task_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_task_resources(task_id: int) -> list[dict]:
    """Zwraca listę wszystkich zasobów przypisanych do zadania."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT r.id, r.name, r.type
        FROM task_resources tr
        JOIN resources r ON tr.resource_id = r.id
        WHERE tr.task_id = ?
        ORDER BY r.name
    """, (task_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ── UPDATE ────────────────────────────────────────────────────────────────────

def update_task_status(task_id: int, status: str) -> tuple[bool, str]:
    """
    Aktualizuje status zadania.
    Zwraca (sukces, komunikat) – komunikat może zawierać ostrzeżenie
    nawet gdy sukces=True (np. przy ustawianiu W trakcie po terminie).
    """
    task = get_task_by_id(task_id)
    if not task:
        return False, "Nie znaleziono zadania."

    valid, msg = validate_status_change(task, status)
    if not valid:
        return False, msg

    conn = get_conn()
    conn.execute("UPDATE tasks SET status=? WHERE id=?", (status, task_id))
    conn.commit()
    conn.close()
    return True, msg  # msg może być pustym stringiem lub ostrzeżeniem


def update_task(task_id: int, **kwargs) -> tuple[bool, str]:
    allowed = {"title", "description", "assigned_to", "training_id", "resource_id",
               "status", "priority", "duration_h", "deadline",
               "scheduled_start", "scheduled_end"}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return False, "Brak pól do aktualizacji."
    set_clause = ", ".join(f"{k}=?" for k in fields)
    values = list(fields.values()) + [task_id]
    conn = get_conn()
    conn.execute(f"UPDATE tasks SET {set_clause} WHERE id=?", values)
    conn.commit()
    conn.close()
    return True, "Zadanie zaktualizowane."


def update_task_resources(task_id: int, resource_ids: list[int]) -> None:
    """
    Zastępuje całą listę zasobów zadania nową listą.
    Używane przy edycji zadania.
    """
    conn = get_conn()
    # Usuń stare przypisania
    conn.execute("DELETE FROM task_resources WHERE task_id=?", (task_id,))
    # Dodaj nowe
    for rid in resource_ids:
        conn.execute(
            "INSERT OR IGNORE INTO task_resources (task_id, resource_id) VALUES (?, ?)",
            (task_id, rid)
        )
    # Zaktualizuj też primary resource_id
    primary = resource_ids[0] if resource_ids else None
    conn.execute("UPDATE tasks SET resource_id=? WHERE id=?", (primary, task_id))
    conn.commit()
    conn.close()


# ── DELETE ────────────────────────────────────────────────────────────────────

def delete_task(task_id: int) -> tuple[bool, str]:
    conn = get_conn()
    conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    conn.commit()
    conn.close()
    return True, "Zadanie usunięte."


# ── ZALEŻNOŚCI ────────────────────────────────────────────────────────────────

def add_dependency(task_id: int, depends_on_id: int) -> tuple[bool, str]:
    if task_id == depends_on_id:
        return False, "Zadanie nie może zależeć od samego siebie."
    if _would_create_cycle(task_id, depends_on_id):
        return False, "Ta zależność tworzyłaby cykl w grafie zadań."
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO task_dependencies (task_id, depends_on_id) VALUES (?, ?)",
            (task_id, depends_on_id)
        )
        conn.commit()
        return True, "Zależność dodana."
    except sqlite3.IntegrityError:
        return False, "Ta zależność już istnieje."
    finally:
        conn.close()


def _would_create_cycle(task_id: int, depends_on_id: int) -> bool:
    """BFS – sprawdza czy dodanie krawędzi task_id→depends_on_id tworzy cykl."""
    conn = get_conn()
    visited = set()
    queue = [depends_on_id]
    while queue:
        current = queue.pop(0)
        if current == task_id:
            conn.close()
            return True
        if current in visited:
            continue
        visited.add(current)
        children = conn.execute(
            "SELECT depends_on_id FROM task_dependencies WHERE task_id=?", (current,)
        ).fetchall()
        queue.extend(r["depends_on_id"] for r in children)
    conn.close()
    return False


def get_dependencies(task_id: int) -> list[dict]:
    conn = get_conn()
    rows = conn.execute("""
        SELECT td.id AS dep_id, t.id, t.title, t.status, t.priority
        FROM task_dependencies td
        JOIN tasks t ON td.depends_on_id = t.id
        WHERE td.task_id = ?
    """, (task_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def remove_dependency(dep_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM task_dependencies WHERE id=?", (dep_id,))
    conn.commit()
    conn.close()


def get_all_dependencies() -> list[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM task_dependencies").fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ── HELPERS ───────────────────────────────────────────────────────────────────

def get_task_options() -> dict[str, int]:
    tasks = get_all_tasks()
    return {f"[{t['id']}] {t['title']}": t['id'] for t in tasks}


# ── AUTOMATYCZNA AKTUALIZACJA STATUSÓW ───────────────────────────────────────

def auto_update_statuses() -> dict[str, int]:
    """
    Automatycznie aktualizuje statusy zadań na podstawie harmonogramu.

    Reguły:
    - "Do zrobienia" → "W trakcie":
        scheduled_start istnieje I scheduled_start <= teraz
        I scheduled_end > teraz
        Interpretacja: czas na to zadanie właśnie nadszedł lub trwa.

    - "W trakcie" → alert "Przeterminowane":
        scheduled_end < teraz I status != "Zakończone"
        NIE zmieniamy automatycznie na Zakończone – człowiek musi zatwierdzić.

    Zwraca słownik z liczbą zmienionych rekordów per typ zmiany.
    """
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn = get_conn()

    # "Do zrobienia" → "W trakcie" gdy scheduled_start już minął
    conn.execute("""
        UPDATE tasks
        SET status = 'W trakcie'
        WHERE status = 'Do zrobienia'
          AND scheduled_start IS NOT NULL
          AND scheduled_start <= ?
          AND scheduled_end   >  ?
    """, (now, now))
    started = conn.execute("SELECT changes()").fetchone()[0]

    conn.commit()
    conn.close()

    return {"started": started}


def get_overdue_tasks() -> list[dict]:
    """
    Zwraca zadania które powinny być już zakończone wg harmonogramu,
    ale jeszcze nie są (status != Zakończone AND scheduled_end < teraz).
    Używane do wyświetlania alertów.
    """
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn = get_conn()
    rows = conn.execute("""
        SELECT t.*, u.name AS user_name, tr.name AS training_name
        FROM tasks t
        LEFT JOIN users     u  ON t.assigned_to = u.id
        LEFT JOIN trainings tr ON t.training_id = tr.id
        WHERE t.status != 'Zakończone'
          AND t.scheduled_end IS NOT NULL
          AND t.scheduled_end < ?
        ORDER BY t.scheduled_end
    """, (now,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

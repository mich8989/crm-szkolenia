"""
modules/trainings.py – Operacje CRUD na tabelach trainings i training_participants.
"""

import sqlite3
from database import get_conn


STATUSES = ["Planowane", "W trakcie", "Zakończone", "Anulowane"]
PARTICIPANT_STATUSES = ["Zapisany", "Potwierdzony", "Obecny", "Nieobecny"]


# ── SZKOLENIA – CREATE / READ / UPDATE / DELETE ───────────────────────────────

def add_training(name: str, description: str, trainer_id: int | None,
                 date_start: str, date_end: str, duration_h: float,
                 location: str, max_participants: int) -> tuple[bool, str]:
    conn = get_conn()
    try:
        conn.execute("""
            INSERT INTO trainings
                (name, description, trainer_id, date_start, date_end,
                 duration_h, location, max_participants)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (name.strip(), description.strip(), trainer_id,
              date_start, date_end, duration_h, location.strip(), max_participants))
        conn.commit()
        return True, f"Dodano szkolenie: {name}"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def get_all_trainings() -> list[dict]:
    """Zwraca wszystkie szkolenia wraz z imieniem trenera (JOIN)."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT t.*,
               u.name AS trainer_name
        FROM trainings t
        LEFT JOIN users u ON t.trainer_id = u.id
        ORDER BY t.date_start DESC
    """).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_training_by_id(training_id: int) -> dict | None:
    conn = get_conn()
    row = conn.execute("""
        SELECT t.*, u.name AS trainer_name
        FROM trainings t
        LEFT JOIN users u ON t.trainer_id = u.id
        WHERE t.id = ?
    """, (training_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_training_status(training_id: int, status: str) -> None:
    conn = get_conn()
    conn.execute("UPDATE trainings SET status=? WHERE id=?", (status, training_id))
    conn.commit()
    conn.close()


def update_training(training_id: int, **kwargs) -> tuple[bool, str]:
    """
    Aktualizuje podane pola szkolenia.
    **kwargs to mechanizm przekazania dowolnej liczby nazwanych argumentów
    jako słownika – np. update_training(1, name="Nowa nazwa", status="Zakończone").
    """
    allowed = {"name", "description", "trainer_id", "date_start", "date_end",
               "duration_h", "location", "status", "max_participants"}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return False, "Brak pól do aktualizacji."
    set_clause = ", ".join(f"{k}=?" for k in fields)
    values = list(fields.values()) + [training_id]
    conn = get_conn()
    conn.execute(f"UPDATE trainings SET {set_clause} WHERE id=?", values)
    conn.commit()
    conn.close()
    return True, "Szkolenie zaktualizowane."


def delete_training(training_id: int) -> tuple[bool, str]:
    conn = get_conn()
    conn.execute("DELETE FROM trainings WHERE id=?", (training_id,))
    conn.commit()
    conn.close()
    return True, "Szkolenie usunięte."


# ── UCZESTNICY ────────────────────────────────────────────────────────────────

def add_participant(training_id: int, user_id: int) -> tuple[bool, str]:
    """Zapisuje uczestnika na szkolenie. Sprawdza limit miejsc."""
    conn = get_conn()
    try:
        # Sprawdzenie limitu miejsc
        training = conn.execute(
            "SELECT max_participants FROM trainings WHERE id=?", (training_id,)
        ).fetchone()
        current_count = conn.execute(
            "SELECT COUNT(*) FROM training_participants WHERE training_id=?",
            (training_id,)
        ).fetchone()[0]

        if training and current_count >= training["max_participants"]:
            return False, "Osiągnięto maksymalną liczbę uczestników."

        conn.execute(
            "INSERT INTO training_participants (training_id, user_id) VALUES (?, ?)",
            (training_id, user_id)
        )
        conn.commit()
        return True, "Uczestnik zapisany."
    except sqlite3.IntegrityError:
        return False, "Ten uczestnik jest już zapisany na to szkolenie."
    finally:
        conn.close()


def get_participants(training_id: int) -> list[dict]:
    """Zwraca uczestników danego szkolenia z ich danymi."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT tp.id, tp.status, tp.confirmed_at,
               u.id AS user_id, u.name, u.email, u.role, u.department
        FROM training_participants tp
        JOIN users u ON tp.user_id = u.id
        WHERE tp.training_id = ?
        ORDER BY u.name
    """, (training_id,)).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def update_participant_status(participant_id: int, status: str) -> None:
    conn = get_conn()
    confirmed = "datetime('now','localtime')" if status in ("Potwierdzony", "Obecny") else "NULL"
    conn.execute(
        f"UPDATE training_participants SET status=?, confirmed_at={confirmed} WHERE id=?",
        (status, participant_id)
    )
    conn.commit()
    conn.close()


def remove_participant(participant_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM training_participants WHERE id=?", (participant_id,))
    conn.commit()
    conn.close()


def get_participant_count(training_id: int) -> int:
    conn = get_conn()
    count = conn.execute(
        "SELECT COUNT(*) FROM training_participants WHERE training_id=?",
        (training_id,)
    ).fetchone()[0]
    conn.close()
    return count


# ── HELPERS ───────────────────────────────────────────────────────────────────

def get_training_options() -> dict[str, int]:
    """Słownik {nazwa szkolenia: id} dla list rozwijanych."""
    trainings = get_all_trainings()
    return {f"{t['name']} ({t['date_start'] or 'brak daty'})": t['id'] for t in trainings}

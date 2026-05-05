"""
modules/reports.py – Generowanie raportów i statystyk.

Zmiana: "przeterminowane" porównuje deadline z scheduled_end (datą z harmonogramu),
NIE z datą systemową (today). Dzięki temu zadanie jest przeterminowane tylko gdy
jego zaplanowany koniec przekracza podany termin (deadline) – ma to sens biznesowy:
deadline to obietnica kiedy zadanie ma być gotowe, scheduled_end to kiedy algorytm
faktycznie je zaplanował. Jeśli scheduled_end > deadline → alarm.
"""

import pandas as pd
from database import get_conn
from modules.tasks import get_all_tasks
from modules.trainings import get_all_trainings, get_participants


def get_attendance_report(training_id: int) -> pd.DataFrame:
    """Lista obecności – bez kolumny 'Dział' (uczestnicy nie mają działu)."""
    participants = get_participants(training_id)
    if not participants:
        return pd.DataFrame()
    df = pd.DataFrame(participants)
    # Zwróć dostępne kolumny – department może być puste dla uczestników
    cols_available = [c for c in ["name", "role", "status", "confirmed_at"] if c in df.columns]
    df = df[cols_available]
    df.columns = ["Imię i nazwisko", "Rola", "Status uczestnictwa", "Potwierdzone"][:len(cols_available)]
    return df


def get_task_summary() -> dict:
    """
    Statystyki zadań.

    'Przeterminowane' = zadania gdzie scheduled_end > deadline (i status != Zakończone).
    To znaczy: algorytm zaplanował zakończenie PO wymaganym terminie.
    Jeśli scheduled_end nie jest ustawione – zadanie nie jest jeszcze zaplanowane,
    więc nie traktujemy go jako przeterminowane.
    """
    tasks = get_all_tasks()
    if not tasks:
        return {}
    df = pd.DataFrame(tasks)

    # Przeterminowane = data z scheduled_end przekracza deadline.
    #
    # WAŻNE: scheduled_end ma format "YYYY-MM-DD HH:MM" (z godziną),
    # a deadline ma format "YYYY-MM-DD" (tylko data).
    # Porównanie tekstowe "2026-05-06 15:00" > "2026-05-06" jest zawsze True
    # bo string z godziną jest leksykograficznie większy od samej daty.
    # Rozwiązanie: ucinamy scheduled_end do samej daty (pierwsze 10 znaków)
    # i porównujemy dwie daty w tym samym formacie YYYY-MM-DD.
    overdue = 0
    if "scheduled_end" in df.columns and "deadline" in df.columns:
        # Wytnij tylko część datową (YYYY-MM-DD) z scheduled_end
        sched_date = df["scheduled_end"].str[:10]
        mask = (
            df["scheduled_end"].notna() &
            df["deadline"].notna() &
            (sched_date > df["deadline"]) &   # porównanie dat w tym samym formacie
            (df["status"] != "Zakończone")
        )
        overdue = int(mask.sum())

    return {
        "total":       len(df),
        "by_status":   df.groupby("status").size().to_dict(),
        "by_priority": df.groupby("priority").size().to_dict(),
        "overdue":     overdue,
    }


def get_training_summary() -> pd.DataFrame:
    """Zestawienie szkoleń z liczbą uczestników."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT t.id, t.name, t.status, t.date_start, t.date_end,
               t.max_participants, u.name AS trainer,
               COUNT(tp.id) AS zapisani
        FROM trainings t
        LEFT JOIN users u ON t.trainer_id = u.id
        LEFT JOIN training_participants tp ON t.id = tp.training_id
        GROUP BY t.id
        ORDER BY t.date_start DESC
    """).fetchall()
    conn.close()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame([dict(r) for r in rows])
    df.columns = ["ID", "Szkolenie", "Status", "Data start", "Data koniec",
                  "Maks. uczestników", "Trener", "Zapisani"]
    return df


def get_user_workload() -> pd.DataFrame:
    """Obciążenie pracowników – tylko osoby z rolą != Uczestnik."""
    conn = get_conn()
    rows = conn.execute("""
        SELECT u.name, u.role, t.status,
               COUNT(t.id) AS liczba_zadan,
               ROUND(SUM(t.duration_h), 1) AS suma_godzin
        FROM tasks t
        JOIN users u ON t.assigned_to = u.id
        WHERE u.role != 'Uczestnik'
        GROUP BY u.id, t.status
        ORDER BY suma_godzin DESC
    """).fetchall()
    conn.close()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame([dict(r) for r in rows])
    df.columns = ["Pracownik", "Rola", "Status zadań", "Liczba zadań", "Suma godzin"]
    return df

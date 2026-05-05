"""
database.py – Moduł połączenia z bazą danych SQLite.

Odpowiedzialność:
- Nawiązanie i zamknięcie połączenia z bazą danych.
- Jednorazowe utworzenie wszystkich tabel przy pierwszym uruchomieniu.
- Udostępnienie funkcji get_conn() używanej przez wszystkie moduły CRUD.

SQLite – lekka baza danych przechowywana w jednym pliku (.db).
Nie wymaga instalacji serwera; idealna do projektów tej skali.
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "crm.db")


def get_conn() -> sqlite3.Connection:
    """
    Zwraca połączenie z bazą danych.
    check_same_thread=False wymagane przy Streamlit (wielowątkowość).
    row_factory = sqlite3.Row – dostęp do kolumn po nazwie zamiast indeksu.
    """
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """
    Tworzy wszystkie tabele jeśli jeszcze nie istnieją.
    IF NOT EXISTS – bezpieczne przy ponownym uruchomieniu, nie nadpisuje danych.
    """
    conn = get_conn()
    c = conn.cursor()

    # ── UŻYTKOWNICY ──────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL,
            email      TEXT    UNIQUE NOT NULL,
            role       TEXT    NOT NULL
                               CHECK(role IN ('Kierownik','Trener','IT','Uczestnik','Administrator')),
            department TEXT,
            created_at TEXT    DEFAULT (datetime('now','localtime'))
        )
    """)

    # ── SZKOLENIA ────────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS trainings (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            name             TEXT    NOT NULL,
            description      TEXT,
            trainer_id       INTEGER REFERENCES users(id) ON DELETE SET NULL,
            date_start       TEXT,
            date_end         TEXT,
            duration_h       REAL    DEFAULT 0,
            location         TEXT,
            status           TEXT    NOT NULL DEFAULT 'Planowane'
                                     CHECK(status IN ('Planowane','W trakcie','Zakończone','Anulowane')),
            max_participants INTEGER DEFAULT 20,
            created_at       TEXT    DEFAULT (datetime('now','localtime'))
        )
    """)

    # ── UCZESTNICY SZKOLEŃ (relacja wiele-do-wielu users ↔ trainings) ────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS training_participants (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            training_id INTEGER NOT NULL REFERENCES trainings(id) ON DELETE CASCADE,
            user_id     INTEGER NOT NULL REFERENCES users(id)     ON DELETE CASCADE,
            status      TEXT    NOT NULL DEFAULT 'Zapisany'
                                CHECK(status IN ('Zapisany','Potwierdzony','Obecny','Nieobecny')),
            confirmed_at TEXT,
            UNIQUE(training_id, user_id)
        )
    """)

    # ── ZASOBY (sale, sprzęt, materiały) ─────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS resources (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL,
            type        TEXT    NOT NULL
                                CHECK(type IN ('Sala','Sprzęt','Materiał','Inne')),
            capacity    INTEGER,
            description TEXT,
            available   INTEGER DEFAULT 1
        )
    """)

    # ── ZADANIA ───────────────────────────────────────────────────────────────
    # resource_id pozostaje dla kompatybilności wstecznej (primary resource).
    # Wiele zasobów obsługuje tabela task_resources poniżej.
    c.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            title           TEXT    NOT NULL,
            description     TEXT,
            assigned_to     INTEGER REFERENCES users(id)     ON DELETE SET NULL,
            training_id     INTEGER REFERENCES trainings(id) ON DELETE SET NULL,
            resource_id     INTEGER REFERENCES resources(id) ON DELETE SET NULL,
            status          TEXT    NOT NULL DEFAULT 'Do zrobienia'
                                    CHECK(status IN ('Do zrobienia','W trakcie','Zakończone','Wstrzymane')),
            priority        INTEGER NOT NULL DEFAULT 5
                                    CHECK(priority BETWEEN 1 AND 10),
            duration_h      REAL    DEFAULT 1.0,
            deadline        TEXT,
            scheduled_start TEXT,
            scheduled_end   TEXT,
            created_at      TEXT    DEFAULT (datetime('now','localtime'))
        )
    """)

    # ── WIELE ZASOBÓW NA ZADANIE (relacja wiele-do-wielu tasks ↔ resources) ──
    # Jedno zadanie może wymagać wielu zasobów jednocześnie
    # (np. sala + projektor + laptop).
    c.execute("""
        CREATE TABLE IF NOT EXISTS task_resources (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id     INTEGER NOT NULL REFERENCES tasks(id)     ON DELETE CASCADE,
            resource_id INTEGER NOT NULL REFERENCES resources(id) ON DELETE CASCADE,
            UNIQUE(task_id, resource_id)
        )
    """)

    # ── ZALEŻNOŚCI MIĘDZY ZADANIAMI ───────────────────────────────────────────
    # Relacja: task_id nie może się zacząć przed zakończeniem depends_on_id.
    c.execute("""
        CREATE TABLE IF NOT EXISTS task_dependencies (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id       INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            depends_on_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            UNIQUE(task_id, depends_on_id)
        )
    """)

    conn.commit()
    conn.close()

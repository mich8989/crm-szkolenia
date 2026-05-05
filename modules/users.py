"""
modules/users.py – Operacje CRUD na tabeli users.

CRUD = Create, Read, Update, Delete – cztery podstawowe operacje na danych.
Każda funkcja realizuje dokładnie jedną operację i zwraca dane
lub None/True/False jako sygnał powodzenia.

Warstwa ta jest jedynym miejscem w projekcie, które bezpośrednio
wykonuje zapytania SQL dotyczące użytkowników. Reszta aplikacji
korzysta z tych funkcji zamiast pisać SQL samodzielnie.
"""

import sqlite3
from database import get_conn


# ── STAŁE ────────────────────────────────────────────────────────────────────
ROLES = ["Kierownik", "Trener", "IT", "Uczestnik", "Administrator"]


# ── CREATE ────────────────────────────────────────────────────────────────────

def add_user(name: str, email: str, role: str, department: str = "") -> tuple[bool, str]:
    """
    Dodaje nowego użytkownika do bazy.

    Zwraca krotkę (sukces: bool, komunikat: str).
    Krotka to niezmienna para wartości – wygodna do zwracania
    wyniku operacji razem z komunikatem błędu lub sukcesu.
    """
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO users (name, email, role, department) VALUES (?, ?, ?, ?)",
            (name.strip(), email.strip().lower(), role, department.strip())
        )
        conn.commit()
        return True, f"Dodano użytkownika: {name}"
    except sqlite3.IntegrityError:
        # IntegrityError pojawia się gdy naruszamy ograniczenie UNIQUE na emailu
        return False, f"Użytkownik z adresem {email} już istnieje."
    finally:
        # finally wykonuje się zawsze – zarówno po sukcesie jak i po błędzie
        conn.close()


# ── READ ──────────────────────────────────────────────────────────────────────

def get_all_users() -> list[dict]:
    """Zwraca listę wszystkich użytkowników jako listę słowników."""
    conn = get_conn()
    rows = conn.execute("SELECT * FROM users ORDER BY name").fetchall()
    conn.close()
    # dict(row) konwertuje obiekt sqlite3.Row na zwykły słownik Pythona
    return [dict(row) for row in rows]


def get_users_by_role(role: str) -> list[dict]:
    """Zwraca użytkowników z konkretną rolą – np. tylko Trenerów."""
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM users WHERE role = ? ORDER BY name", (role,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_user_by_id(user_id: int) -> dict | None:
    """Zwraca jednego użytkownika lub None jeśli nie istnieje."""
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


# ── UPDATE ────────────────────────────────────────────────────────────────────

def update_user(user_id: int, name: str, email: str, role: str, department: str) -> tuple[bool, str]:
    """Aktualizuje dane istniejącego użytkownika."""
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE users SET name=?, email=?, role=?, department=? WHERE id=?",
            (name.strip(), email.strip().lower(), role, department.strip(), user_id)
        )
        conn.commit()
        return True, "Dane zaktualizowane."
    except sqlite3.IntegrityError:
        return False, f"Adres email {email} jest już zajęty przez innego użytkownika."
    finally:
        conn.close()


# ── DELETE ────────────────────────────────────────────────────────────────────

def delete_user(user_id: int) -> tuple[bool, str]:
    """Usuwa użytkownika. Powiązane zadania i uczestnictwa obsługuje baza (ON DELETE)."""
    conn = get_conn()
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()
    return True, "Użytkownik usunięty."


# ── HELPERS ───────────────────────────────────────────────────────────────────

def get_user_options() -> dict[str, int]:
    """
    Zwraca słownik {wyświetlana_nazwa: id} dla list rozwijanych w UI.
    Streamlit selectbox przyjmuje listę etykiet; potrzebujemy też ID
    żeby zapisać relację w bazie. Ten słownik rozwiązuje oba problemy.
    """
    users = get_all_users()
    return {f"{u['name']} ({u['role']})": u['id'] for u in users}

"""
modules/resources.py – Operacje CRUD na tabeli resources.
Zasoby: sale, sprzęt, materiały dydaktyczne.
"""

from database import get_conn

TYPES = ["Sala", "Sprzęt", "Materiał", "Inne"]


def add_resource(name: str, rtype: str, capacity: int | None, description: str) -> tuple[bool, str]:
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO resources (name, type, capacity, description) VALUES (?, ?, ?, ?)",
            (name.strip(), rtype, capacity, description.strip())
        )
        conn.commit()
        return True, f"Dodano zasób: {name}"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def get_all_resources() -> list[dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM resources ORDER BY type, name").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def update_resource_availability(resource_id: int, available: bool) -> None:
    conn = get_conn()
    conn.execute("UPDATE resources SET available=? WHERE id=?", (int(available), resource_id))
    conn.commit()
    conn.close()


def delete_resource(resource_id: int) -> tuple[bool, str]:
    conn = get_conn()
    conn.execute("DELETE FROM resources WHERE id=?", (resource_id,))
    conn.commit()
    conn.close()
    return True, "Zasób usunięty."


def get_resource_options() -> dict[str, int]:
    resources = get_all_resources()
    return {f"{r['name']} ({r['type']})": r['id'] for r in resources}

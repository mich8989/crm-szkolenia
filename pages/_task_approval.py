"""
pages/_task_approval.py – Wspólna sekcja zatwierdzania zakończenia zadań.

Eksportuje jedną funkcję: render_approval_section(tasks)
Używana w pg_tasks.py i pg_scheduler.py – identyczny wygląd i logika w obu miejscach.

Podkreślnik w nazwie pliku (_task_approval) oznacza moduł pomocniczy –
konwencja Pythona mówiąca "ten plik nie jest stroną, tylko narzędziem".
Streamlit nie traktuje plików z _ jako stron multipage.
"""

import streamlit as st
from datetime import datetime
from modules.tasks import update_task_status


def render_approval_section(tasks: list[dict]) -> None:
    """
    Wyświetla sekcję zatwierdzania zakończenia zadań.

    Pokazuje:
    - Alert z zadaniami przeterminowanymi (scheduled_end minął)
    - Listę zadań "W trakcie" z przyciskiem ✅ Zakończone przy każdym

    Parametry:
        tasks – lista wszystkich zadań (get_all_tasks()) lub przefiltrowana

    Zwraca None – wszelkie zmiany statusu zapisywane są do bazy bezpośrednio,
    a po kliknięciu przycisku strona przeładowuje się przez st.rerun().
    """
    now_str      = datetime.now().strftime("%Y-%m-%d %H:%M")
    in_progress  = [t for t in tasks if t.get("status") == "W trakcie"]
    overdue      = [t for t in tasks
                    if t.get("status") != "Zakończone"
                    and t.get("scheduled_end")
                    and t["scheduled_end"] < now_str]

    if not in_progress and not overdue:
        return  # nic do wyświetlenia – sekcja nie pojawia się wcale

    st.divider()

    # ── ALERT: PRZETERMINOWANE ────────────────────────────────────────────────
    if overdue:
        with st.expander(
            f"⚠️ {len(overdue)} zadań przekroczyło zaplanowany termin – rozwiń",
            expanded=True
        ):
            st.caption(
                "Zaplanowany czas zakończenia minął. "
                "Oznacz jako ✅ Zakończone jeśli praca jest gotowa, "
                "lub ⏸️ Wstrzymane jeśli wystąpił problem."
            )
            for t in overdue:
                _render_task_row(t, now_str, key_prefix="ov")

    # ── ZADANIA W TRAKCIE ─────────────────────────────────────────────────────
    # Nie duplikuj zadań które już są w sekcji przeterminowanych powyżej
    overdue_ids  = {t["id"] for t in overdue}
    active_only  = [t for t in in_progress if t["id"] not in overdue_ids]

    if active_only:
        st.subheader("🔵 W trakcie – zatwierdź zakończenie")
        st.caption(
            "Status 'W trakcie' ustawiany jest automatycznie gdy nadejdzie "
            "zaplanowany czas startu. Kliknij ✅ gdy zadanie jest faktycznie gotowe."
        )
        for t in active_only:
            _render_task_row(t, now_str, key_prefix="act")


def _render_task_row(t: dict, now_str: str, key_prefix: str) -> None:
    """
    Renderuje jeden wiersz zadania z przyciskiem ✅ Zakończone.
    Wydzielona do osobnej funkcji żeby nie duplikować kodu między
    sekcją przeterminowanych a sekcją aktywnych.
    """
    col_title, col_info, col_btn = st.columns([4, 3, 1])

    with col_title:
        st.markdown(f"**{t['title']}**")
        st.caption(
            f"👤 {t.get('user_name') or '—'}  ·  "
            f"🎓 {t.get('training_name') or 'Ogólne'}"
        )

    with col_info:
        sched_end = t.get("scheduled_end") or "—"
        is_late   = sched_end != "—" and sched_end < now_str
        if is_late:
            st.markdown(f"⏰ Koniec: `{sched_end}` 🔴 **po terminie**")
        else:
            st.markdown(f"⏰ Koniec: `{sched_end}`")

    with col_btn:
        if st.button(
            "✅ Zakończone",
            key=f"{key_prefix}_done_{t['id']}",
            use_container_width=True,
            type="primary"
        ):
            ok, msg = update_task_status(t["id"], "Zakończone")
            if ok:
                st.success(f"Zakończono: {t['title'][:40]}")
            else:
                st.error(msg)
            st.rerun()

"""
pages/pg_tasks.py – Zarządzanie zadaniami i zależnościami.

Automatyzacja statusów:
- auto_update_statuses() wywoływana przy każdym wejściu na stronę.
  Zmienia "Do zrobienia" → "W trakcie" gdy scheduled_start minął.
- "Zakończone" zatwierdza człowiek – sekcja render_approval_section()
  pojawia się POD tabelą zadań.
- W tabeli zadania przeterminowane oznaczone są dopiskiem "⚠️ po terminie"
  w kolumnie Koniec (plan).
"""

import streamlit as st
import pandas as pd
from datetime import datetime
from pages._task_approval import render_approval_section
from modules.tasks import (
    add_task, get_all_tasks, get_task_resources, update_task_status,
    update_task_resources, delete_task, add_dependency, get_dependencies,
    remove_dependency, auto_update_statuses, get_overdue_tasks, STATUSES
)
from modules.users import get_user_options
from modules.trainings import get_training_options
from modules.resources import get_all_resources


def render():
    st.header("✅ Zarządzanie zadaniami")

    # ── AUTOMATYCZNA AKTUALIZACJA STATUSÓW ───────────────────────────────────
    # Wywołana raz przy każdym renderowaniu.
    # Zmienia "Do zrobienia" → "W trakcie" gdy scheduled_start już minął.
    changed = auto_update_statuses()
    if changed["started"] > 0:
        st.toast(
            f"🔵 {changed['started']} zadań zmieniło status na: W trakcie",
            icon="🔔"
        )

    tab_list, tab_add, tab_deps = st.tabs(
        ["📋 Lista zadań", "➕ Dodaj zadanie", "🔗 Zależności"]
    )

    # ── LISTA ZADAŃ ───────────────────────────────────────────────────────────
    with tab_list:
        tasks = get_all_tasks()
        if not tasks:
            st.info("Brak zadań. Dodaj pierwsze w zakładce ➕ Dodaj zadanie.")
        else:
            df = pd.DataFrame(tasks)
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

            # Filtry
            fc1, fc2, fc3 = st.columns(3)
            with fc1:
                status_f = st.selectbox("Status", ["Wszystkie"] + STATUSES)
            with fc2:
                user_names = ["Wszyscy"] + sorted(
                    df["user_name"].dropna().unique().tolist()
                )
                user_f = st.selectbox("Przypisany do", user_names)
            with fc3:
                tr_names = ["Wszystkie"] + sorted(
                    df["training_name"].dropna().unique().tolist()
                )
                train_f = st.selectbox("Szkolenie", tr_names)

            filtered = df.copy()
            if status_f != "Wszystkie":
                filtered = filtered[filtered["status"] == status_f]
            if user_f != "Wszyscy":
                filtered = filtered[filtered["user_name"] == user_f]
            if train_f != "Wszystkie":
                filtered = filtered[filtered["training_name"] == train_f]

            filtered = filtered.sort_values("priority", ascending=False)

            # ── DOPISEK "po terminie" w kolumnie Koniec (plan) ────────────────
            # Tworzymy nową kolumnę łączącą datę z ostrzeżeniem.
            # Zadanie jest po terminie gdy: scheduled_end minął I status != Zakończone.
            def format_end(row):
                end = row.get("scheduled_end")
                if not end:
                    return "—"
                if row.get("status") != "Zakończone" and end < now_str:
                    return f"{end} ⚠️"
                return end

            filtered = filtered.copy()
            filtered["koniec_plan"] = filtered.apply(format_end, axis=1)

            show_cols = {
                "id":            "ID",
                "title":         "Zadanie",
                "status":        "Status",
                "priority":      "Priorytet",
                "user_name":     "Przypisany",
                "duration_h":    "Czas (h)",
                "deadline":      "Termin",
                "training_name": "Szkolenie",
                "scheduled_start": "Start (plan)",
                "koniec_plan":   "Koniec (plan)",
            }
            df_show = filtered[
                [c for c in show_cols if c in filtered.columns]
            ].rename(columns=show_cols)

            st.dataframe(
                df_show, use_container_width=True, hide_index=True,
                column_config={
                    "Priorytet": st.column_config.ProgressColumn(
                        "Priorytet", min_value=1, max_value=10, format="%d"
                    )
                }
            )
            st.caption(
                f"Wyświetlane: {len(filtered)} z {len(df)} zadań  ·  "
                f"⚠️ = przekroczony zaplanowany termin zakończenia"
            )

            # ── SEKCJA ZATWIERDZANIA – pod tabelą ─────────────────────────────
            # render_approval_section obsługuje zarówno alert przeterminowanych
            # jak i przyciski ✅ Zakończone dla zadań W trakcie.
            render_approval_section(tasks)

            # ── ZMIANA STATUSU (zaawansowane) ─────────────────────────────────
            st.divider()
            with st.expander("⚙️ Ręczna zmiana statusu (zaawansowane)"):
                st.markdown(
                    "Użyj gdy chcesz ustawić status inny niż Zakończone "
                    "(np. Wstrzymane gdy wystąpił problem)."
                )
                task_opts = {f"[{t['id']}] {t['title']}": t for t in tasks}
                sel_label = st.selectbox(
                    "Zadanie", list(task_opts.keys()), key="manual_status_sel"
                )
                sel_task  = task_opts[sel_label]
                cur_idx   = STATUSES.index(sel_task["status"]) \
                            if sel_task["status"] in STATUSES else 0
                new_s = st.selectbox(
                    "Nowy status", STATUSES,
                    index=cur_idx, key="manual_status_val"
                )
                if st.button("💾 Zmień status", key="manual_status_btn"):
                    ok, msg = update_task_status(sel_task["id"], new_s)
                    if ok:
                        st.success(f"Status zmieniony na: {new_s}")
                        if msg:
                            st.info(msg)
                    else:
                        st.error(msg)
                    st.rerun()

    # ── DODAWANIE ZADANIA ─────────────────────────────────────────────────────
    with tab_add:
        st.subheader("Nowe zadanie")
        st.markdown(
            "Możesz przypisać **wiele zasobów** jednocześnie. "
            "Status zadania będzie zarządzany automatycznie na podstawie harmonogramu."
        )

        user_opts     = {"— nieprzypisane —": None, **get_user_options()}
        training_opts = {"— brak —": None, **get_training_options()}
        all_resources = get_all_resources()
        resource_map  = {
            f"{r['name']} ({r['type']})": r["id"] for r in all_resources
        }

        with st.form("form_add_task", clear_on_submit=True):
            title       = st.text_input(
                "Nazwa zadania *", placeholder="np. Przygotowanie materiałów"
            )
            description = st.text_area("Opis", height=70)

            col1, col2 = st.columns(2)
            with col1:
                assigned   = st.selectbox("Przypisz do pracownika", list(user_opts.keys()))
                training   = st.selectbox("Powiąż ze szkoleniem",   list(training_opts.keys()))
                res_labels = st.multiselect(
                    "Zasoby (możesz wybrać kilka)",
                    list(resource_map.keys()),
                    placeholder="Wybierz zasoby...",
                )
            with col2:
                priority   = st.slider("Priorytet (1–10)", 1, 10, 5)
                duration_h = st.number_input(
                    "Czas trwania (h)", 0.5, 100.0, 2.0, 0.5
                )
                deadline   = st.date_input("Termin (opcjonalnie)", value=None)

            submitted = st.form_submit_button(
                "➕ Dodaj zadanie", use_container_width=True
            )

        if submitted:
            if not title.strip():
                st.error("Podaj nazwę zadania.")
            else:
                resource_ids = [resource_map[l] for l in res_labels]
                ok, msg = add_task(
                    title, description,
                    user_opts[assigned],
                    training_opts[training],
                    resource_ids,
                    priority, duration_h,
                    str(deadline) if deadline else ""
                )
                st.success(msg) if ok else st.error(msg)
                if ok:
                    st.rerun()

    # ── ZALEŻNOŚCI ────────────────────────────────────────────────────────────
    with tab_deps:
        st.subheader("Zależności między zadaniami")
        st.markdown(
            "**Zależność A → B** oznacza: zadanie B nie może się rozpocząć "
            "zanim A nie zostanie zakończone. "
            "Algorytm harmonogramowania automatycznie respektuje te relacje."
        )

        tasks = get_all_tasks()
        if len(tasks) < 2:
            st.info("Potrzebujesz co najmniej 2 zadań aby definiować zależności.")
            return

        task_opts = {f"[{t['id']}] {t['title']}": t["id"] for t in tasks}

        col_add, col_view = st.columns(2)

        with col_add:
            st.markdown("**➕ Dodaj zależność**")
            task_b = st.selectbox(
                "Zadanie (następnik – czeka)", list(task_opts.keys()), key="dep_b"
            )
            task_a = st.selectbox(
                "...musi poczekać na (poprzednik):",
                list(task_opts.keys()), key="dep_a"
            )
            if st.button("Dodaj zależność", use_container_width=True):
                ok, msg = add_dependency(task_opts[task_b], task_opts[task_a])
                st.success(msg) if ok else st.error(msg)
                if ok:
                    st.rerun()

        with col_view:
            st.markdown("**🔍 Zależności wybranego zadania**")
            task_check = st.selectbox(
                "Sprawdź zadanie", list(task_opts.keys()), key="dep_check"
            )
            deps = get_dependencies(task_opts[task_check])
            if deps:
                for d in deps:
                    c1, c2 = st.columns([5, 1])
                    with c1:
                        st.markdown(
                            f"← czeka na: **[{d['id']}] {d['title']}** "
                            f"_(status: {d['status']})_"
                        )
                    with c2:
                        if st.button("✕", key=f"remdep_{d['dep_id']}"):
                            remove_dependency(d["dep_id"])
                            st.rerun()
            else:
                st.info("To zadanie nie ma zdefiniowanych poprzedników.")

        st.divider()
        st.markdown("**Wszystkie zależności w systemie**")
        from database import get_conn
        conn = get_conn()
        all_deps = conn.execute("""
            SELECT tb.title AS nastepnik, ta.title AS poprzednik
            FROM task_dependencies td
            JOIN tasks tb ON td.task_id       = tb.id
            JOIN tasks ta ON td.depends_on_id = ta.id
            ORDER BY ta.title
        """).fetchall()
        conn.close()
        if all_deps:
            df_deps = pd.DataFrame([dict(r) for r in all_deps])
            df_deps.columns = ["Zadanie (czeka)", "Musi poczekać na"]
            st.dataframe(df_deps, use_container_width=True, hide_index=True)
        else:
            st.info("Brak zdefiniowanych zależności.")

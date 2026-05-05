"""
pages/pg_reports.py – Raporty i statystyki systemowe.

Lista obecności jest zarządzana w zakładce Szkolenia (pg_trainings.py)
przez prowadzącego/administratora – tam zaznacza się status każdego uczestnika
(Zapisany → Potwierdzony → Obecny / Nieobecny).
Tutaj raport tylko to odczytuje i prezentuje.
"""

import streamlit as st
import pandas as pd
from modules.reports import (
    get_attendance_report, get_task_summary,
    get_training_summary, get_user_workload
)
from modules.trainings import get_all_trainings, get_participants
from modules.users import get_all_users


def render():
    st.header("📊 Raporty")
    st.caption(
        "Raporty odczytują dane z bazy. "
        "Lista obecności jest uzupełniana w zakładce 📚 Szkolenia → Uczestnicy i szczegóły."
    )

    tab1, tab2, tab3, tab4 = st.tabs([
        "🏠 Przegląd systemu",
        "✅ Lista obecności",
        "📚 Szkolenia",
        "👤 Obciążenie pracowników",
    ])

    # ── PRZEGLĄD SYSTEMU ──────────────────────────────────────────────────────
    with tab1:
        st.subheader("Podsumowanie systemu")

        # Liczniki z bazy
        from database import get_conn
        conn = get_conn()
        n_users     = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        n_trainings = conn.execute("SELECT COUNT(*) FROM trainings").fetchone()[0]
        n_tasks     = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        n_resources = conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        conn.close()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("👤 Użytkownicy",  n_users)
        c2.metric("📚 Szkolenia",    n_trainings)
        c3.metric("✅ Zadania",      n_tasks)
        c4.metric("🏛️ Zasoby",      n_resources)

        st.divider()

        summary = get_task_summary()
        if summary and summary.get("total", 0) > 0:
            st.subheader("Zadania wg statusu")

            col_chart, col_stats = st.columns([2, 1])
            with col_chart:
                by_status = summary.get("by_status", {})
                df_status = pd.DataFrame(
                    list(by_status.items()), columns=["Status", "Liczba"]
                )
                st.bar_chart(df_status.set_index("Status"), color="#4e8cff")

            with col_stats:
                st.markdown("**Szczegóły:**")
                total = summary.get("total", 0)
                for status, count in summary.get("by_status", {}).items():
                    pct = round(count / total * 100) if total else 0
                    st.markdown(f"- **{status}:** {count} ({pct}%)")
                overdue = summary.get("overdue", 0)
                if overdue:
                    st.error(f"⚠️ Przeterminowane: **{overdue}** zadań")
                else:
                    st.success("✅ Brak zadań po terminie")
        else:
            st.info("Brak zadań w systemie.")

        # Rozkład ról użytkowników
        st.divider()
        st.subheader("Rozkład ról użytkowników")
        users = get_all_users()
        if users:
            df_users = pd.DataFrame(users)
            role_counts = df_users.groupby("role").size().reset_index(name="Liczba")
            col_a, col_b = st.columns([1, 2])
            with col_a:
                st.dataframe(role_counts.rename(columns={"role": "Rola"}),
                             hide_index=True, use_container_width=True)
            with col_b:
                st.bar_chart(role_counts.set_index("role"), color="#22c55e")

    # ── LISTA OBECNOŚCI ───────────────────────────────────────────────────────
    with tab2:
        st.subheader("Lista obecności")
        st.markdown(
            "> **Jak działa lista obecności?**  \n"
            "> Status uczestnika zaznacza prowadzący lub administrator "
            "w zakładce **📚 Szkolenia → Uczestnicy i szczegóły** – "
            "wybierając dla każdej osoby: *Zapisany / Potwierdzony / Obecny / Nieobecny*. "
            "Poniżej widoczny jest odczyt tych danych."
        )
        st.divider()

        trainings = get_all_trainings()
        if not trainings:
            st.info("Brak szkoleń w systemie.")
        else:
            opts = {f"[{t['id']}] {t['name']} ({t['status']})": t for t in trainings}
            chosen_label = st.selectbox("Wybierz szkolenie", list(opts.keys()))
            chosen = opts[chosen_label]

            # Karta szkolenia
            st.markdown(
                f"**Trener:** {chosen.get('trainer_name') or '—'} &nbsp;|&nbsp; "
                f"**Termin:** {chosen.get('date_start') or '—'} → {chosen.get('date_end') or '—'} &nbsp;|&nbsp; "
                f"**Miejsce:** {chosen.get('location') or '—'}"
            )

            df_att = get_attendance_report(chosen["id"])
            if not df_att.empty:
                # Metryki obecności
                counts = df_att["Status uczestnictwa"].value_counts()
                total  = len(df_att)
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Zapisani łącznie", total)
                m2.metric("✅ Obecni",     counts.get("Obecny", 0))
                m3.metric("❌ Nieobecni",  counts.get("Nieobecny", 0))
                m4.metric("🕐 Oczekujący",
                          counts.get("Zapisany", 0) + counts.get("Potwierdzony", 0))

                # Frekwencja
                obecni = counts.get("Obecny", 0)
                frekwencja = round(obecni / total * 100) if total else 0
                st.progress(frekwencja / 100, text=f"Frekwencja: {frekwencja}%")

                st.dataframe(
                    df_att,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "Status uczestnictwa": st.column_config.SelectboxColumn(
                            "Status", options=["Zapisany","Potwierdzony","Obecny","Nieobecny"]
                        )
                    }
                )

                csv = df_att.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "⬇️ Pobierz listę obecności (CSV)",
                    data=csv,
                    file_name=f"lista_obecnosci_{chosen['id']}.csv",
                    mime="text/csv"
                )
            else:
                st.info("To szkolenie nie ma jeszcze zapisanych uczestników.")

    # ── SZKOLENIA ─────────────────────────────────────────────────────────────
    with tab3:
        st.subheader("Zestawienie wszystkich szkoleń")
        df_tr = get_training_summary()
        if not df_tr.empty:
            # Karta z podsumowaniem
            total_szkolen  = len(df_tr)
            zakonczone     = len(df_tr[df_tr["Status"] == "Zakończone"])
            planowane      = len(df_tr[df_tr["Status"] == "Planowane"])
            w_trakcie      = len(df_tr[df_tr["Status"] == "W trakcie"])

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Łącznie szkoleń", total_szkolen)
            c2.metric("Planowane",       planowane)
            c3.metric("W trakcie",       w_trakcie)
            c4.metric("Zakończone",      zakonczone)

            st.dataframe(df_tr, use_container_width=True, hide_index=True)

            # Wykres wypełnienia miejsc
            st.subheader("Wypełnienie miejsc na szkoleniach")
            df_chart = df_tr.copy()
            df_chart["Wolne miejsca"] = (
                df_chart["Maks. uczestników"] - df_chart["Zapisani"]
            ).clip(lower=0)
            st.bar_chart(
                df_chart.set_index("Szkolenie")[["Zapisani", "Wolne miejsca"]]
            )
        else:
            st.info("Brak szkoleń w systemie.")

    # ── OBCIĄŻENIE PRACOWNIKÓW ────────────────────────────────────────────────
    # ── OBCIĄŻENIE PRACOWNIKÓW ────────────────────────────────────────────────
    with tab4:
        st.subheader("Obciążenie pracowników zadaniami")

        MAX_DAY  = 10.0
        MAX_WEEK = 40.0

        zakres = st.radio(
            "Zakres czasowy",
            ["Bieżący tydzień", "Bieżący dzień", "Wszystkie zadania"],
            horizontal=True,
            help=(
                "Bieżący tydzień / dzień – filtruje po polu scheduled_start. "
                "Wszystkie zadania – suma bez filtra czasowego."
            )
        )

        from database import get_conn as _get_conn
        from datetime import date as _date
        import datetime as _dt

        today      = _date.today()
        week_start = today - _dt.timedelta(days=today.weekday())
        week_end   = week_start + _dt.timedelta(days=6)

        conn = _get_conn()

        if zakres == "Bieżący dzień":
            label_okres = f"w dniu {today.strftime('%d.%m.%Y')}"
            limit_h     = MAX_DAY
            label_limit = f"Limit: {MAX_DAY}h/dzień"
            rows = conn.execute("""
                SELECT u.name AS Pracownik, u.role AS Rola,
                       t.status AS Status,
                       COUNT(t.id) AS Zadania,
                       ROUND(SUM(t.duration_h), 1) AS Godziny
                FROM tasks t
                JOIN users u ON t.assigned_to = u.id
                WHERE DATE(t.scheduled_start) = ?
                GROUP BY u.id, t.status
                ORDER BY Godziny DESC
            """, (str(today),)).fetchall()

        elif zakres == "Bieżący tydzień":
            label_okres = f"w tygodniu {week_start.strftime('%d.%m')}–{week_end.strftime('%d.%m.%Y')}"
            limit_h     = MAX_WEEK
            label_limit = f"Limit: {MAX_WEEK}h/tydzień"
            rows = conn.execute("""
                SELECT u.name AS Pracownik, u.role AS Rola,
                       t.status AS Status,
                       COUNT(t.id) AS Zadania,
                       ROUND(SUM(t.duration_h), 1) AS Godziny
                FROM tasks t
                JOIN users u ON t.assigned_to = u.id
                WHERE DATE(t.scheduled_start) BETWEEN ? AND ?
                GROUP BY u.id, t.status
                ORDER BY Godziny DESC
            """, (str(week_start), str(week_end))).fetchall()

        else:
            label_okres = "łącznie (wszystkie zadania)"
            limit_h     = None
            label_limit = "Brak limitu (widok ogólny)"
            rows = conn.execute("""
                SELECT u.name AS Pracownik, u.role AS Rola,
                       t.status AS Status,
                       COUNT(t.id) AS Zadania,
                       ROUND(SUM(t.duration_h), 1) AS Godziny
                FROM tasks t
                JOIN users u ON t.assigned_to = u.id
                GROUP BY u.id, t.status
                ORDER BY Godziny DESC
            """).fetchall()

        conn.close()
        st.caption(f"Pokazuję godziny zaplanowane **{label_okres}** · {label_limit}")

        if not rows:
            st.info(
                "Brak zaplanowanych zadań w wybranym okresie. "
                "Wygeneruj harmonogram w zakładce 📅 Harmonogram."
            )
        else:
            df_wl = pd.DataFrame([dict(r) for r in rows])

            df_sum = (
                df_wl.groupby(["Pracownik", "Rola"])["Godziny"]
                .sum().reset_index()
                .sort_values("Godziny", ascending=False)
            )

            total_h = df_sum["Godziny"].sum()
            avg_h   = df_sum["Godziny"].mean()
            over    = df_sum[df_sum["Godziny"] > limit_h] if limit_h else pd.DataFrame()

            c1, c2, c3 = st.columns(3)
            c1.metric(f"Łączne godziny ({zakres.lower()})", f"{total_h:.0f} h")
            c2.metric("Średnio na pracownika", f"{avg_h:.1f} h")
            if limit_h:
                c3.metric(
                    "⚠️ Ponad limit", f"{len(over)} pracowników",
                    delta=f"limit: {limit_h}h", delta_color="inverse"
                )

            st.subheader(f"Godziny per pracownik – {zakres.lower()}")

            if limit_h:
                df_sum["% limitu"] = (df_sum["Godziny"] / limit_h * 100).round(1)
                df_sum["Status limitu"] = df_sum["Godziny"].apply(
                    lambda h: "🔴 PRZEKROCZONY" if h > limit_h
                    else ("🟡 Bliski limitu" if h > limit_h * 0.8 else "🟢 OK")
                )

            st.dataframe(
                df_sum, use_container_width=True, hide_index=True,
                column_config={
                    "Godziny": st.column_config.ProgressColumn(
                        f"Godziny (limit: {limit_h}h)" if limit_h else "Godziny",
                        min_value=0,
                        max_value=float(limit_h) if limit_h else float(df_sum["Godziny"].max() or 1),
                        format="%.1f h",
                    )
                }
            )

            if limit_h and not over.empty:
                st.error(
                    f"**Przekroczenie limitu {limit_h}h:** "
                    + ", ".join(
                        f"{row['Pracownik']} ({row['Godziny']}h)"
                        for _, row in over.iterrows()
                    )
                )

            st.subheader("Wykres obciążenia")
            try:
                pivot = df_wl.pivot_table(
                    index="Pracownik", columns="Status",
                    values="Godziny", aggfunc="sum", fill_value=0
                )
                st.bar_chart(pivot)
            except Exception:
                st.bar_chart(df_sum.set_index("Pracownik")[["Godziny"]])

            if limit_h:
                st.caption(
                    f"Limit = {limit_h}h "
                    f"({'dziennego' if zakres == 'Bieżący dzień' else 'tygodniowego'})"
                )

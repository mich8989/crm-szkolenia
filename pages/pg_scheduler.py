"""
pages/pg_scheduler.py – Harmonogramowanie i wykres Gantta.

Filtry widoku:
- Przyciski toggle per rola (włącz/wyłącz całą grupę)
- Selectbox pojedynczej osoby (przywrócony)
Oba filtry działają razem: najpierw role zawężają listę,
potem opcjonalnie można wybrać jedną osobę z aktywnych.

Limity pracy (scheduler):
- Max 40h tygodniowo per pracownik
- Max 10h dziennie per pracownik
Algorytm respektuje te limity przy przypisywaniu slotów.
"""

import streamlit as st
import pandas as pd
from datetime import datetime, date
from pages._task_approval import render_approval_section
from modules.scheduler import run_scheduler
from modules.tasks import get_all_tasks
from modules.users import get_all_users


def _build_gantt_data(schedule: list[dict]) -> pd.DataFrame | None:
    """
    Buduje DataFrame do wykresu Gantta.

    Zadania zakończone trafiają do osobnej grupy koloru (szare/przezroczyste)
    dzięki kolumnie "Grupa" która zawiera informację o statusie.
    Dzięki temu zakończone są widoczne na wykresie ale wizualnie wyciszone.
    """
    rows = []
    for item in schedule:
        try:
            start    = datetime.strptime(item["start"], "%Y-%m-%d %H:%M")
            end      = datetime.strptime(item["end"],   "%Y-%m-%d %H:%M")
            training = item.get("training") or ""
            status   = item.get("status", "")

            # Zakończone dostają osobną grupę – kolor szary
            if status == "Zakończone":
                grupa = "✅ Zakończone"
            elif training:
                grupa = f"🎓 {training}"
            else:
                grupa = "📋 Ogólne"

            rows.append({
                "Pracownik":  item.get("user_name") or "— nieprzypisane —",
                "Rola":       item.get("user_role") or "—",
                "Zadanie":    item["title"],
                "Kategoria":  grupa,
                "Start":      start,
                "Koniec":     end,
                "Priorytet":  item.get("priority", 5),
                "Status":     status,
                "Czas (h)":   float(item.get("duration_h", 1)),
                "Zasób":      item.get("resource") or "—",
                "Zakonczone": status == "Zakończone",
            })
        except Exception:
            continue
    return pd.DataFrame(rows) if rows else None


def _filters_panel(schedule: list[dict], all_users: list[dict]) -> list[dict]:
    """
    Wyświetla dwa poziomy filtrów i zwraca przefiltrowaną listę zadań.

    Poziom 1 – Przyciski toggle per rola:
        Każda rola ma własny przełącznik st.toggle.
        session_state zapamiętuje stan między kliknięciami.
        Odznaczenie roli usuwa wszystkich pracowników tej roli z widoku.

    Poziom 2 – Selectbox pojedynczej osoby:
        Działa na zawężonej już liście z poziomu 1.
        "Wszyscy aktywni" = pokaż wszystkich z włączonych ról.
    """
    user_role_map = {u["name"]: u["role"] for u in all_users}

    # Uzupełnij role w harmonogramie
    for item in schedule:
        item["user_role"] = user_role_map.get(item.get("user_name", ""), "—")

    # Zbierz unikalne role obecne w harmonogramie
    role_to_workers: dict[str, list[str]] = {}
    seen_names: set[str] = set()
    for item in schedule:
        name = item.get("user_name") or ""
        role = item.get("user_role") or "—"
        if name and name not in seen_names:
            seen_names.add(name)
            role_to_workers.setdefault(role, []).append(name)

    # ── POZIOM 1: TOGGLE PER ROLA ─────────────────────────────────────────
    st.markdown("**Filtruj po roli** – kliknij przełącznik aby ukryć/pokazać grupę:")
    cols = st.columns(max(len(role_to_workers), 1))

    active_workers: list[str] = []
    for i, (role, names) in enumerate(sorted(role_to_workers.items())):
        with cols[i % len(cols)]:
            key = f"role_toggle_{role}"
            if key not in st.session_state:
                st.session_state[key] = True
            is_on = st.toggle(f"{role} ({len(names)})", value=st.session_state[key], key=key)
            if is_on:
                active_workers.extend(names)

    # ── POZIOM 2: SELECTBOX POJEDYNCZEJ OSOBY ────────────────────────────
    # Lista aktywnych pracowników posortowana alfabetycznie
    sorted_active = sorted(active_workers)
    person_options = ["— Wszyscy aktywni —"] + sorted_active

    selected_person = st.selectbox(
        "Zawęź do konkretnej osoby",
        person_options,
        help="Najpierw włącz/wyłącz role powyżej, potem wybierz konkretną osobę.",
        key="scheduler_person_filter"
    )

    # Zastosuj filtry
    if selected_person != "— Wszyscy aktywni —":
        # Jedna konkretna osoba
        filtered = [s for s in schedule if s.get("user_name") == selected_person]
    else:
        # Wszyscy z aktywnych ról + nieprzypisane
        filtered = [
            s for s in schedule
            if s.get("user_name") in active_workers or not s.get("user_name")
        ]

    return filtered


def _display_results(schedule: list[dict], all_users: list[dict]):
    """Wyświetla metryki, filtry, wykres Gantta i tabelę."""

    # ── METRYKI ───────────────────────────────────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    total_h = sum(float(s.get("duration_h", 0)) for s in schedule)
    workers = sorted(set(s["user_name"] for s in schedule if s.get("user_name")))
    dates   = [s["start"][:10] for s in schedule if s.get("start")]
    col1.metric("Zadań",       len(schedule))
    col2.metric("Łączny czas", f"{total_h:.0f} h")
    col3.metric("Pracownicy",  len(workers))
    col4.metric("Zakres dat",  f"{min(dates)} → {max(dates)}" if dates else "—")

    st.divider()

    # ── FILTRY ────────────────────────────────────────────────────────────
    filtered = _filters_panel(schedule, all_users)

    # ── WYKRES GANTTA ─────────────────────────────────────────────────────
    st.subheader("📊 Wykres Gantta")
    gantt_df = _build_gantt_data(filtered)

    if gantt_df is not None and not gantt_df.empty:
        try:
            import plotly.express as px
            import plotly.graph_objects as go
            from datetime import timedelta

            now        = datetime.now()
            worker_order = sorted(gantt_df["Pracownik"].unique().tolist())
            n_workers    = len(worker_order)

            # ── Okno czasowe: wczoraj 7:00 – pojutrze 17:00 ──────────────────
            # Wykres domyślnie skupiony na 3 dniach: wczoraj, dziś, jutro.
            # Użytkownik może przesuwać myszką (dragmode="pan") i zoomować.
            win_start = (now - timedelta(days=1)).replace(
                hour=7, minute=0, second=0, microsecond=0
            )
            win_end = (now + timedelta(days=2)).replace(
                hour=17, minute=0, second=0, microsecond=0
            )

            # ── Mapa kolorów ──────────────────────────────────────────────────
            # Zakończone = szary (#b0b0b0), aktywne = paleta Safe
            unique_cats = gantt_df["Kategoria"].unique().tolist()
            safe_colors = px.colors.qualitative.Safe
            color_map   = {}
            color_idx   = 0
            for cat in sorted(unique_cats):
                if cat == "✅ Zakończone":
                    color_map[cat] = "#b0b0b0"   # szary dla zakończonych
                else:
                    color_map[cat] = safe_colors[color_idx % len(safe_colors)]
                    color_idx += 1

            fig = px.timeline(
                gantt_df,
                x_start="Start", x_end="Koniec",
                y="Pracownik",
                color="Kategoria",
                color_discrete_map=color_map,
                hover_name="Zadanie",
                hover_data={
                    "Pracownik": False, "Kategoria": False, "Rola": True,
                    "Priorytet": True, "Status": True,
                    "Czas (h)": True, "Zasób": True,
                    "Start": False, "Koniec": False,
                },
                title="Harmonogram pracy – obciążenie pracowników",
                category_orders={"Pracownik": worker_order},
            )

            # Zakończone: przezroczystość + linia obramowania
            # update_traces działa na wszystkich śladach – wybieramy po nazwie
            for trace in fig.data:
                if trace.name == "✅ Zakończone":
                    trace.update(
                        opacity=0.45,
                        marker_line_color="#888",
                        marker_line_width=1.5,
                    )
                else:
                    trace.update(opacity=0.9)

            # Etykiety na słupkach
            fig.update_traces(
                text=gantt_df["Zadanie"].apply(
                    lambda x: x[:26] + "…" if len(x) > 26 else x
                ),
                textposition="inside",
                insidetextanchor="middle",
                textfont=dict(size=9, color="white"),
            )

            # ── Pionowa linia "teraz" ─────────────────────────────────────────
            # add_vline rysuje przerywaną czerwoną linię w miejscu aktualnego czasu.
            fig.add_vline(
                x=now.timestamp() * 1000,   # Plotly używa milisekund epoch
                line_width=2,
                line_dash="dash",
                line_color="red",
                annotation_text=f"  teraz {now.strftime('%H:%M')}",
                annotation_position="top right",
                annotation_font_color="red",
                annotation_font_size=11,
            )

            fig.update_layout(
                xaxis_title="Data i godzina",
                yaxis_title="",
                height=max(500, n_workers * 65 + 180),
                yaxis={"autorange": "reversed", "tickfont": {"size": 12}},
                legend_title="Kategoria zadania",
                plot_bgcolor="#f8f9fa",
                paper_bgcolor="white",
                bargap=0.25,
                margin=dict(l=220, r=20, t=60, b=100),
                # dragmode="pan" – przesuwanie wykresu myszką (łapanie i przeciąganie)
                # scrollZoom=True w plotly_chart pozwala kółkiem myszy zoomować
                dragmode="pan",
                xaxis_range=[win_start, win_end],
            )
            fig.update_xaxes(
                tickformat="%d.%m\n%H:%M",
                dtick=4 * 3600 * 1000,
                gridcolor="#ddd",
                showgrid=True,
                # rangeslider_visible – minipasek pod wykresem do nawigacji
                rangeslider_visible=True,
                rangeslider_thickness=0.06,
            )
            fig.update_yaxes(gridcolor="#ddd", showgrid=True)

            # scrollZoom=True – kółko myszy powiększa/pomniejsza
            st.plotly_chart(
                fig,
                use_container_width=True,
                config={
                    "scrollZoom": True,        # kółko myszy = zoom
                    "displayModeBar": True,    # pasek narzędzi widoczny
                    "modeBarButtonsToAdd": ["pan2d"],
                }
            )
            st.caption(
                "💡 Przeciągnij wykres myszką aby przesuwać w czasie · "
                "Kółko myszy = zoom · Minipasek pod wykresem = szybka nawigacja · "
                "Szare słupki = zadania zakończone"
            )

        except ImportError:
            st.warning("Zainstaluj plotly: `pip install plotly`")
    else:
        st.info("Brak zadań dla wybranych filtrów.")

    st.divider()

    # ── TABELA ────────────────────────────────────────────────────────────
    st.subheader("📋 Tabela harmonogramu")
    df_s = pd.DataFrame(filtered)
    show_cols = {
        "id": "ID", "title": "Zadanie", "user_name": "Pracownik",
        "user_role": "Rola", "priority": "Priorytet",
        "start": "Start (plan)", "end": "Koniec (plan)",
        "duration_h": "Czas (h)", "status": "Status",
        "training": "Szkolenie", "resource": "Zasób",
    }
    present = [c for c in show_cols if c in df_s.columns]
    df_show = df_s[present].rename(columns=show_cols).sort_values("Start (plan)")
    st.dataframe(
        df_show, use_container_width=True, hide_index=True,
        column_config={
            "Priorytet": st.column_config.ProgressColumn(
                "Priorytet", min_value=1, max_value=10, format="%d"
            )
        }
    )
    csv = df_show.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Eksportuj CSV", csv, "harmonogram.csv", "text/csv")

    # Sekcja zatwierdzania – identyczna jak w zakładce Zarządzanie zadaniami
    from modules.tasks import get_all_tasks as _get_all_tasks
    render_approval_section(_get_all_tasks())



def render():
    st.header("📅 Harmonogram pracy")
    st.markdown(
        "Algorytm układa zadania w czasie respektując **zależności**, "
        "**dostępność pracowników** i **limity godzinowe** (max 10h/dzień, 40h/tydzień)."
    )

    with st.expander("ℹ️ Jak działa algorytm?", expanded=False):
        st.markdown("""
**Etap I – algorytm deterministyczny:**

1. **Graf zależności** – zadania to węzły, zależności to krawędzie skierowane.
2. **Sortowanie topologiczne (Kahn BFS)** – wyznacza kolejność: poprzednik zawsze przed następnikiem. Równorzędne zadania sortowane po priorytecie malejąco.
3. **Zachłanne przypisanie czasu** – dla każdego zadania:
   - najwcześniejszy start = max(koniec poprzedników, data startowa)
   - szuka wolnego slotu w godzinach **8:00–17:00**
   - sprawdza czy **pracownik** i **zasób** są wolni
   - respektuje limit **10h dziennie** i **40h tygodniowo** per pracownik
4. **Konflikty** → zadanie automatycznie przesuwa się do następnego wolnego slotu.
5. Wynik zapisywany do `scheduled_start` / `scheduled_end` w bazie.
        """)

    tasks     = get_all_tasks()
    all_users = get_all_users()

    if not tasks:
        st.warning("Brak zadań. Dodaj zadania w zakładce ✅ Zadania.")
        return

    with st.expander("⚙️ Konfiguracja", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            base_date = st.date_input(
                "Data startowa harmonogramu",
                value=date.today(),
                help="Od tej daty algorytm zaczyna planować zadania."
            )
        with col2:
            st.markdown(f"**Zadań do zaplanowania:** {len(tasks)}")
            st.markdown(f"**Pracownicy w systemie:** {len(all_users)}")
            st.markdown("**Limity:** max 10h/dzień · max 40h/tydzień")

    if st.button("▶️ Generuj harmonogram", type="primary", use_container_width=True):
        with st.spinner("Obliczanie harmonogramu..."):
            base_dt = datetime.combine(base_date, datetime.min.time()).replace(hour=8)
            result  = run_scheduler(base_dt)

        schedule  = result["schedule"]
        conflicts = result["conflicts"]

        if not schedule:
            st.warning("Nie udało się wygenerować harmonogramu.")
            return

        st.success(f"✅ Zaplanowano {len(schedule)} zadań.")
        if conflicts:
            with st.expander(
                f"⚠️ {len(conflicts)} konfliktów – rozwiązane automatycznie"
            ):
                for c in conflicts:
                    st.markdown(f"- {c}")

        _display_results(schedule, all_users)

    else:
        tasks_with_sched = [t for t in tasks if t.get("scheduled_start")]
        if tasks_with_sched:
            st.info("Widoczny jest ostatnio wygenerowany harmonogram.")
            prev = [{
                "id":         t["id"],
                "title":      t["title"],
                "user_name":  t.get("user_name") or "— nieprzypisane —",
                "priority":   t.get("priority", 5),
                "start":      t.get("scheduled_start"),
                "end":        t.get("scheduled_end"),
                "duration_h": t.get("duration_h", 1),
                "status":     t.get("status", ""),
                "training":   t.get("training_name") or "",
                "resource":   t.get("resource_name") or "",
            } for t in tasks_with_sched]
            _display_results(prev, all_users)
        else:
            st.info("Kliknij ▶️ Generuj harmonogram aby wygenerować plan.")

"""
pages/pg_trainings.py – Zarządzanie szkoleniami i uczestnikami.

Zmiana: pole "Miejsce / sala" zastąpione selectboxem z zasobów typu 'Sala'.
Dzięki temu unika się literówek i widać rzeczywistą dostępność sal.
Jeśli potrzebna sala nie istnieje – najpierw dodaj ją w zakładce 🏛️ Zasoby.
"""

import streamlit as st
import pandas as pd
from datetime import date
from modules.trainings import (
    add_training, get_all_trainings, update_training, update_training_status,
    delete_training, add_participant, get_participants, update_participant_status,
    remove_participant, get_participant_count, STATUSES, PARTICIPANT_STATUSES
)
from modules.users import get_all_users, get_users_by_role
from modules.resources import get_all_resources


def _get_room_options() -> dict[str, str]:
    """
    Zwraca słownik {etykieta: nazwa_sali} dla sal z bazy zasobów.
    Etykieta zawiera typ i pojemność jeśli dostępna.

    Używamy nazwy (string) a nie ID – tabela trainings przechowuje
    lokalizację jako tekst (kolumna location).
    """
    resources = get_all_resources()
    options = {"— brak / zdalnie —": ""}
    for r in resources:
        if r["type"] == "Sala":
            cap = f" (maks. {int(r['capacity'])} os.)" if r.get("capacity") else ""
            avail = "✅" if r["available"] else "❌"
            label = f"{avail} {r['name']}{cap}"
            options[label] = r["name"]
    return options


def render():
    st.header("📚 Szkolenia")
    st.caption(
        "Zarządzaj szkoleniami: twórz nowe, śledź statusy, zapisuj uczestników "
        "i oznaczaj obecność. Lista obecności jest eksportowana do CSV."
    )

    tab_list, tab_add, tab_detail = st.tabs(
        ["📋 Lista szkoleń", "➕ Dodaj szkolenie", "👥 Uczestnicy i szczegóły"]
    )

    # ── LISTA SZKOLEŃ ─────────────────────────────────────────────────────────
    with tab_list:
        trainings = get_all_trainings()
        if trainings:
            df = pd.DataFrame(trainings)
            status_filter = st.selectbox("Filtruj po statusie", ["Wszystkie"] + STATUSES)
            if status_filter != "Wszystkie":
                df = df[df["status"] == status_filter]

            df["uczestnicy"] = df["id"].apply(get_participant_count)
            show_cols = {
                "id": "ID", "name": "Szkolenie", "status": "Status",
                "date_start": "Data start", "date_end": "Data koniec",
                "trainer_name": "Trener", "location": "Miejsce",
                "uczestnicy": "Zapisani", "max_participants": "Maks."
            }
            df_show = df[list(show_cols.keys())].rename(columns=show_cols)
            st.dataframe(df_show, use_container_width=True, hide_index=True)
            st.caption(f"Wyświetlane: {len(df)} szkoleń")
        else:
            st.info("Brak szkoleń. Dodaj pierwsze w zakładce ➕ Dodaj szkolenie.")

    # ── DODAWANIE SZKOLENIA ───────────────────────────────────────────────────
    with tab_add:
        st.subheader("Nowe szkolenie")
        st.markdown(
            "Sala/miejsce wybierana jest z listy zasobów typu **Sala** "
            "dodanych w zakładce 🏛️ Zasoby. "
            "Trener wybierany jest spośród użytkowników z rolą **Trener**."
        )

        trainers = get_users_by_role("Trener")
        trainer_options = {"— brak —": None}
        trainer_options.update({t["name"]: t["id"] for t in trainers})

        room_options = _get_room_options()

        with st.form("form_add_training", clear_on_submit=True):
            name        = st.text_input("Nazwa szkolenia *", placeholder="np. Obsługa klienta B2B")
            description = st.text_area("Opis", height=80)

            col1, col2 = st.columns(2)
            with col1:
                trainer_label = st.selectbox("Prowadzący", list(trainer_options.keys()))
                date_start    = st.date_input("Data rozpoczęcia", value=date.today())
                duration_h    = st.number_input("Czas trwania (h)", 0.5, 40.0, 8.0, 0.5)
            with col2:
                # Sala z listy zasobów zamiast wolnego pola tekstowego
                room_label = st.selectbox(
                    "Sala / miejsce",
                    list(room_options.keys()),
                    help="Sala wybierana z zasobów. ✅ = dostępna, ❌ = niedostępna."
                )
                date_end = st.date_input("Data zakończenia", value=date.today())
                max_p    = st.number_input("Maks. uczestników", 1, 500, 20)

            submitted = st.form_submit_button("➕ Dodaj szkolenie", use_container_width=True)

        if submitted:
            if not name.strip():
                st.error("Podaj nazwę szkolenia.")
            elif date_end < date_start:
                st.error("Data zakończenia nie może być wcześniejsza niż data rozpoczęcia.")
            else:
                location = room_options[room_label]  # nazwa sali lub ""
                ok, msg = add_training(
                    name, description, trainer_options[trainer_label],
                    str(date_start), str(date_end),
                    duration_h, location, max_p
                )
                st.success(msg) if ok else st.error(msg)
                if ok:
                    st.rerun()

    # ── SZCZEGÓŁY I UCZESTNICY ────────────────────────────────────────────────
    with tab_detail:
        trainings = get_all_trainings()
        if not trainings:
            st.info("Najpierw dodaj szkolenie.")
            return

        st.markdown(
            "Tutaj zaznaczasz obecność uczestników. "
            "Status uczestnika zmień na **Obecny** lub **Nieobecny** po zakończeniu szkolenia. "
            "Te dane trafiają do listy obecności w zakładce 📊 Raporty."
        )

        options  = {f"[{t['id']}] {t['name']} ({t['status']})": t for t in trainings}
        selected = st.selectbox("Wybierz szkolenie", list(options.keys()))
        training = options[selected]

        col_info, col_status = st.columns([3, 1])
        with col_info:
            st.markdown(f"**Trener:** {training['trainer_name'] or '—'}")
            st.markdown(f"**Termin:** {training['date_start'] or '—'} → {training['date_end'] or '—'}")
            st.markdown(f"**Miejsce:** {training['location'] or '—'}")
            if training["description"]:
                st.markdown(f"**Opis:** {training['description']}")
        with col_status:
            new_status = st.selectbox("Status szkolenia", STATUSES,
                                       index=STATUSES.index(training["status"]))
            if st.button("Aktualizuj", use_container_width=True):
                update_training_status(training["id"], new_status)
                st.success("Status zaktualizowany.")
                st.rerun()

        st.divider()

        col_part, col_add = st.columns([2, 1])

        with col_part:
            count = get_participant_count(training["id"])
            st.subheader(f"Uczestnicy ({count} / {training['max_participants']})")
            participants = get_participants(training["id"])

            if participants:
                for p in participants:
                    c1, c2, c3 = st.columns([3, 2, 1])
                    with c1:
                        st.markdown(f"**{p['name']}** – {p['role']}, {p['department'] or '—'}")
                    with c2:
                        # Zmiana statusu uczestnika – zapis natychmiast po wyborze
                        new_p = st.selectbox(
                            "Status", PARTICIPANT_STATUSES,
                            index=PARTICIPANT_STATUSES.index(p["status"]),
                            key=f"pstatus_{p['id']}"
                        )
                        if new_p != p["status"]:
                            update_participant_status(p["id"], new_p)
                            st.rerun()
                    with c3:
                        if st.button("✕", key=f"pdel_{p['id']}", help="Wypisz"):
                            remove_participant(p["id"])
                            st.rerun()
            else:
                st.info("Brak zapisanych uczestników.")

        with col_add:
            st.subheader("Zapisz uczestnika")
            all_users   = get_all_users()
            current_ids = {p["user_id"] for p in get_participants(training["id"])}
            available   = [u for u in all_users if u["id"] not in current_ids]

            if available:
                user_opts = {f"{u['name']} ({u['role']})": u["id"] for u in available}
                chosen    = st.selectbox("Wybierz osobę", list(user_opts.keys()))
                if st.button("➕ Zapisz", use_container_width=True):
                    ok, msg = add_participant(training["id"], user_opts[chosen])
                    st.success(msg) if ok else st.warning(msg)
                    if ok:
                        st.rerun()
            else:
                st.info("Wszyscy użytkownicy są już zapisani.")

        st.divider()
        participants = get_participants(training["id"])
        if participants:
            st.subheader("📄 Lista obecności")
            df_att = pd.DataFrame(participants)[
                ["name", "role", "department", "status", "confirmed_at"]
            ]
            df_att.columns = ["Imię i nazwisko", "Rola", "Dział", "Status", "Potwierdzono"]
            st.dataframe(df_att, use_container_width=True, hide_index=True)
            csv = df_att.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Pobierz CSV", csv,
                               f"lista_{training['id']}.csv", "text/csv")

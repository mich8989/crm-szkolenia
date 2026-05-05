"""
pages/pg_users.py – Zarządzanie użytkownikami systemu.

Dział wybierany jest z predefiniowanej listy (selectbox) zamiast
wpisywany ręcznie – zapobiega literówkom i ujednolica dane.
Jeśli potrzebny dział nie jest na liście, można go dopisać do DEPARTMENTS.
"""

import streamlit as st
import pandas as pd
from modules.users import add_user, get_all_users, update_user, delete_user, ROLES

# Lista działów – edytuj tutaj jeśli firma ma inne działy
DEPARTMENTS = [
    "Zarząd", "Sprzedaż", "Szkolenia", "IT",
    "HR", "Administracja", "Marketing", "Finanse", "Operacje",
]


def render():
    st.header("👤 Użytkownicy systemu")
    st.caption(
        "Użytkownicy to wszystkie osoby w systemie: kierownicy, trenerzy, "
        "pracownicy IT, uczestnicy szkoleń i administratorzy. "
        "Rola decyduje o tym jakie zadania i szkolenia są do nich przypisywane."
    )

    tab_list, tab_add, tab_edit = st.tabs(["📋 Lista", "➕ Dodaj", "✏️ Edytuj / Usuń"])

    # ── LISTA ─────────────────────────────────────────────────────────────────
    with tab_list:
        users = get_all_users()
        if users:
            df = pd.DataFrame(users)

            # Filtr po roli – przydatny gdy lista jest długa
            role_filter = st.selectbox(
                "Filtruj po roli", ["Wszystkie"] + ROLES
            )
            if role_filter != "Wszystkie":
                df = df[df["role"] == role_filter]

            display_cols = {
                "id": "ID", "name": "Imię i nazwisko",
                "email": "E-mail", "role": "Rola",
                "department": "Dział", "created_at": "Dodany"
            }
            df_show = df[list(display_cols.keys())].rename(columns=display_cols)
            st.dataframe(df_show, use_container_width=True, hide_index=True)
            st.caption(f"Wyświetlanych: {len(df)} z {len(users)} użytkowników")

            st.subheader("Rozkład ról")
            role_counts = pd.DataFrame(users).groupby("role").size().reset_index(name="Liczba")
            st.bar_chart(role_counts.set_index("role"), color="#4e8cff")
        else:
            st.info("Brak użytkowników. Dodaj pierwszego w zakładce ➕ Dodaj.")

    # ── DODAWANIE ─────────────────────────────────────────────────────────────
    with tab_add:
        st.subheader("Nowy użytkownik")
        st.markdown(
            "Wypełnij formularz. Adres e-mail musi być unikalny – "
            "służy jako identyfikator użytkownika w systemie."
        )
        with st.form("form_add_user", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                name  = st.text_input("Imię i nazwisko *", placeholder="Anna Kowalska")
                email = st.text_input("Adres e-mail *",    placeholder="a.kowalska@firma.pl")
            with col2:
                role = st.selectbox("Rola *", ROLES)
                # Dział jako selectbox zamiast text_input
                dept = st.selectbox("Dział *", DEPARTMENTS)

            submitted = st.form_submit_button("➕ Dodaj użytkownika", use_container_width=True)

        if submitted:
            if not name.strip() or not email.strip():
                st.error("Pola Imię i E-mail są wymagane.")
            else:
                ok, msg = add_user(name, email, role, dept)
                st.success(msg) if ok else st.error(msg)
                if ok:
                    st.rerun()

    # ── EDYCJA / USUWANIE ─────────────────────────────────────────────────────
    with tab_edit:
        users = get_all_users()
        if not users:
            st.info("Brak użytkowników do edycji.")
            return

        st.markdown(
            "Wybierz użytkownika z listy, zmień dane i zapisz. "
            "Usunięcie użytkownika nie usuwa jego zadań – pole 'Przypisany' "
            "zostanie w nich puste (ON DELETE SET NULL)."
        )

        options = {f"[{u['id']}] {u['name']} – {u['role']}": u for u in users}
        selected_label = st.selectbox("Wybierz użytkownika", list(options.keys()))
        user = options[selected_label]

        with st.form("form_edit_user"):
            col1, col2 = st.columns(2)
            with col1:
                new_name  = st.text_input("Imię i nazwisko", value=user["name"])
                new_email = st.text_input("E-mail",          value=user["email"])
            with col2:
                new_role = st.selectbox("Rola", ROLES,
                                         index=ROLES.index(user["role"]))
                # Jeśli obecny dział nie jest na liście – dodaj go tymczasowo
                current_dept = user["department"] or DEPARTMENTS[0]
                dept_options = DEPARTMENTS if current_dept in DEPARTMENTS \
                               else [current_dept] + DEPARTMENTS
                new_dept = st.selectbox("Dział", dept_options,
                                         index=dept_options.index(current_dept))

            col_save, col_del = st.columns(2)
            with col_save:
                save   = st.form_submit_button("💾 Zapisz", use_container_width=True)
            with col_del:
                delete = st.form_submit_button("🗑️ Usuń",  use_container_width=True,
                                                type="secondary")

        if save:
            ok, msg = update_user(user["id"], new_name, new_email, new_role, new_dept)
            st.success(msg) if ok else st.error(msg)
            if ok:
                st.rerun()

        if delete:
            ok, msg = delete_user(user["id"])
            st.success(msg) if ok else st.error(msg)
            if ok:
                st.rerun()

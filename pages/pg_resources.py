"""
pages/pg_resources.py – Strona zarządzania zasobami (sale, sprzęt, materiały).
"""

import streamlit as st
import pandas as pd
from modules.resources import add_resource, get_all_resources, update_resource_availability, delete_resource, TYPES


def render():
    st.header("🏛️ Zasoby")
    st.caption("Sale, sprzęt, materiały dydaktyczne dostępne w organizacji.")

    tab_list, tab_add = st.tabs(["Lista zasobów", "Dodaj zasób"])

    with tab_list:
        resources = get_all_resources()
        if resources:
            df = pd.DataFrame(resources)

            type_filter = st.selectbox("Filtruj po typie", ["Wszystkie"] + TYPES)
            if type_filter != "Wszystkie":
                df = df[df["type"] == type_filter]

            for _, row in df.iterrows():
                with st.expander(f"{'✅' if row['available'] else '❌'} [{row['type']}] {row['name']}"):
                    c1, c2, c3 = st.columns(3)
                    with c1:
                        st.markdown(f"**Typ:** {row['type']}")
                        cap = row["capacity"]
                        # capacity może być None lub NaN (float) gdy nie podano wartości
                        # pd.isna() sprawdza oba przypadki bezpiecznie
                        if cap is not None and not pd.isna(cap) and int(cap) > 0:
                            st.markdown(f"**Pojemność:** {int(cap)} osób")
                    with c2:
                        st.markdown(f"**Opis:** {row['description'] or '—'}")
                    with c3:
                        avail = bool(row["available"])
                        new_avail = st.toggle("Dostępny", value=avail, key=f"avail_{row['id']}")
                        if new_avail != avail:
                            update_resource_availability(row["id"], new_avail)
                            st.rerun()
                        if st.button("🗑️ Usuń", key=f"del_res_{row['id']}"):
                            delete_resource(row["id"])
                            st.rerun()
        else:
            st.info("Brak zasobów w systemie.")

    with tab_add:
        st.subheader("Dodaj nowy zasób")
        with st.form("form_add_resource", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                name     = st.text_input("Nazwa *", placeholder="np. Sala A101")
                rtype    = st.selectbox("Typ *", TYPES)
            with col2:
                capacity = st.number_input("Pojemność (opcjonalnie)", min_value=0, value=0)
                desc     = st.text_input("Opis", placeholder="np. Projektor, klimatyzacja")

            submitted = st.form_submit_button("➕ Dodaj zasób", use_container_width=True)

        if submitted:
            if not name.strip():
                st.error("Podaj nazwę zasobu.")
            else:
                ok, msg = add_resource(name, rtype, capacity if capacity > 0 else None, desc)
                st.success(msg) if ok else st.error(msg)
                if ok:
                    st.rerun()

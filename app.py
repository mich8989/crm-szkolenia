"""
app.py – Główny plik aplikacji CRM.

Odpowiedzialność:
1. Konfiguracja strony Streamlit.
2. Inicjalizacja bazy danych przy starcie (init_db).
3. Nawigacja boczna (sidebar) – radio buttons.
4. Wywołanie funkcji render() wybranej strony.

Plik pages/ zawiera moduły stron – każdy eksportuje funkcję render().
Streamlit automatycznie wykryłby pliki w pages/ jako multipage app,
dlatego w .streamlit/config.toml ustawiono showSidebarNavigation=false
– nawigację obsługujemy sami przez st.radio w sidebarze.
"""

import sys, os, pathlib

# Wyłącz automatyczną nawigację Streamlita (multipage autodiscovery)
_cfg_dir = pathlib.Path(__file__).parent / ".streamlit"
_cfg_dir.mkdir(exist_ok=True)
_cfg = _cfg_dir / "config.toml"
if not _cfg.exists():
    _cfg.write_text("[client]\nshowSidebarNavigation = false\n\n[theme]\nbase = \"light\"\nprimaryColor = \"#4e8cff\"\n")

sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
from database import init_db
from pages.pg_users      import render as page_users
from pages.pg_trainings  import render as page_trainings
from pages.pg_resources  import render as page_resources
from pages.pg_tasks      import render as page_tasks
from pages.pg_scheduler  import render as page_scheduler
from pages.pg_reports    import render as page_reports

init_db()

st.set_page_config(
    page_title="CRM – Zarządzanie Szkoleniami",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── NAWIGACJA ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/training.png", width=60)
    st.title("CRM Szkolenia")
    st.caption("System zarządzania procesem szkoleń")
    st.divider()

    # Kolejność: Zasoby PRZED Zadaniami (zgodnie z uwagą)
    PAGES = {
        "👤 Użytkownicy":  page_users,
        "📚 Szkolenia":    page_trainings,
        "🏛️ Zasoby":      page_resources,
        "✅ Zadania":      page_tasks,
        "📅 Harmonogram":  page_scheduler,
        "📊 Raporty":      page_reports,
    }

    selected = st.radio(
        "Nawigacja",
        list(PAGES.keys()),
        label_visibility="collapsed",
    )
    # Uwaga: usunięto napis "Etap I · SQLite · Streamlit" z sidebar

# ── RENDER ────────────────────────────────────────────────────────────────────
PAGES[selected]()

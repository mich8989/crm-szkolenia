"""
seed_data.py – dane przykładowe, daty od jutra.

Tydzień roboczy startuje jutro (2026-05-06, środa).
Brak list obecności – uczestnicy są tylko zapisani na szkolenia.
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from datetime import date, timedelta, datetime
from database import init_db, get_conn
from modules.users import add_user
from modules.trainings import add_training, add_participant
from modules.resources import add_resource
from modules.tasks import add_task, add_dependency
from modules.scheduler import run_scheduler

# ── DATY ─────────────────────────────────────────────────────────────────────
tomorrow = date.today() + timedelta(days=1)
work_days = []
cursor = tomorrow
while len(work_days) < 5:
    if cursor.weekday() < 5:
        work_days.append(cursor)
    cursor += timedelta(days=1)

D1, D2, D3, D4, D5 = [d.strftime('%Y-%m-%d') for d in work_days]
print(f"Tydzień: {D1} – {D5}")

print("\n🚀 Inicjalizacja bazy...")
init_db()

# ── UŻYTKOWNICY ───────────────────────────────────────────────────────────────
print("\n👤 Użytkownicy...")
users_data = [
    ("Robert Kowalski",       "r.kowalski@firma.pl",       "Kierownik",     "Zarząd"),
    ("Agnieszka Wiśniewska",  "a.wisniewska@firma.pl",     "Kierownik",     "Sprzedaż"),
    ("Tomasz Dąbrowski",      "t.dabrowski@firma.pl",      "Kierownik",     "Operacje"),
    ("Jan Nowak",             "j.nowak@firma.pl",           "Trener",        "Szkolenia"),
    ("Monika Kowalczyk",      "m.kowalczyk@firma.pl",       "Trener",        "Szkolenia"),
    ("Piotr Zając",           "p.zajac@firma.pl",           "Trener",        "Szkolenia"),
    ("Łukasz Wróbel",         "l.wrobel@firma.pl",          "IT",            "IT"),
    ("Marta Kaczmarek",       "m.kaczmarek@firma.pl",       "IT",            "IT"),
    ("Ewa Lewandowska",       "e.lewandowska@firma.pl",     "Administrator", "Administracja"),
    ("Szymon Jankowski",      "s.jankowski@firma.pl",       "Administrator", "Administracja"),
    # Uczestnicy – bez działu
    ("Natalia Wojciechowska", "n.wojciechowska@firma.pl",   "Uczestnik",     ""),
    ("Michał Kamińska",       "m.kaminska@firma.pl",        "Uczestnik",     ""),
    ("Karolina Mazur",        "k.mazur@firma.pl",           "Uczestnik",     ""),
    ("Bartosz Pawlak",        "b.pawlak@firma.pl",          "Uczestnik",     ""),
    ("Zofia Sikora",          "z.sikora@firma.pl",          "Uczestnik",     ""),
    ("Aleksandra Nowicka",    "a.nowicka@firma.pl",         "Uczestnik",     ""),
    ("Damian Grabowski",      "d.grabowski@firma.pl",       "Uczestnik",     ""),
    ("Paulina Michalska",     "p.michalska@firma.pl",       "Uczestnik",     ""),
    ("Krzysztof Adamczyk",    "k.adamczyk@firma.pl",        "Uczestnik",     ""),
    ("Magdalena Piotrowska",  "m.piotrowska@firma.pl",      "Uczestnik",     ""),
    ("Grzegorz Wieczorek",    "g.wieczorek@firma.pl",       "Uczestnik",     ""),
    ("Anna Rutkowska",        "a.rutkowska@firma.pl",       "Uczestnik",     ""),
]
for name, email, role, dept in users_data:
    ok, msg = add_user(name, email, role, dept)
    print(f"  {'✅' if ok else '⚠️ '} {name}")

conn = get_conn()
udb = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM users").fetchall()}
conn.close()

# ── ZASOBY ────────────────────────────────────────────────────────────────────
print("\n🏛️  Zasoby...")
resources_data = [
    ("Sala konferencyjna A",     "Sala",     20, "Projektor, klimatyzacja"),
    ("Sala konferencyjna B",     "Sala",     12, "Rzutnik, flipchart"),
    ("Sala warsztatowa C",       "Sala",     10, "Stanowiska komputerowe"),
    ("Pokój spotkań D",          "Sala",      6, "TV 65'', Teams"),
    ("Laptop Dell – prezentacje","Sprzęt",  None, "i7, 32GB"),
    ("Laptop ThinkPad – backup", "Sprzęt",  None, "i5, 16GB"),
    ("Projektor przenośny",      "Sprzęt",  None, "Epson 3500lm"),
    ("Materiały sprzedażowe",    "Materiał", None, "Teczki, case studies – 20 kpl."),
    ("Materiały IT",             "Materiał", None, "Podręczniki Python – 10 kpl."),
    ("Materiały HR/miękkie",     "Materiał", None, "Workbooki feedback – 15 kpl."),
]
for name, rtype, cap, desc in resources_data:
    add_resource(name, rtype, cap, desc)
    print(f"  ✅ {name}")

conn = get_conn()
rdb = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM resources").fetchall()}
conn.close()

salaA   = rdb["Sala konferencyjna A"]
salaB   = rdb["Sala konferencyjna B"]
salaC   = rdb["Sala warsztatowa C"]
salaD   = rdb["Pokój spotkań D"]
laptopD = rdb["Laptop Dell – prezentacje"]
laptopT = rdb["Laptop ThinkPad – backup"]
matS    = rdb["Materiały sprzedażowe"]
matIT   = rdb["Materiały IT"]
matHR   = rdb["Materiały HR/miękkie"]

# ── SZKOLENIA ─────────────────────────────────────────────────────────────────
print("\n📚 Szkolenia...")
trainings_data = [
    {   "name":    "Techniki sprzedaży B2B",
        "desc":    "Negocjacje, prospecting, zamykanie transakcji.",
        "trainer": "Jan Nowak",
        "start": D1, "end": D2, "dur": 16.0,
        "loc": "Sala konferencyjna A", "max": 15,
        "participants": ["Natalia Wojciechowska","Michał Kamińska","Karolina Mazur",
                         "Bartosz Pawlak","Zofia Sikora","Magdalena Piotrowska"],
    },
    {   "name":    "Komunikacja i feedback w zespole",
        "desc":    "Model SBI, trudne rozmowy, feedback 360°.",
        "trainer": "Monika Kowalczyk",
        "start": D3, "end": D3, "dur": 8.0,
        "loc": "Sala konferencyjna B", "max": 12,
        "participants": ["Aleksandra Nowicka","Damian Grabowski","Agnieszka Wiśniewska",
                         "Tomasz Dąbrowski","Anna Rutkowska","Grzegorz Wieczorek"],
    },
    {   "name":    "Python dla analityków – podstawy",
        "desc":    "Pandas, wizualizacje, analiza danych w praktyce.",
        "trainer": "Piotr Zając",
        "start": D4, "end": D5, "dur": 16.0,
        "loc": "Sala warsztatowa C", "max": 8,
        "participants": ["Paulina Michalska","Krzysztof Adamczyk",
                         "Magdalena Piotrowska","Grzegorz Wieczorek"],
    },
]

for tr in trainings_data:
    tid = udb.get(tr["trainer"])
    ok, msg = add_training(tr["name"], tr["desc"], tid,
                           tr["start"], tr["end"], tr["dur"], tr["loc"], tr["max"])
    print(f"  {'✅' if ok else '⚠️ '} {tr['name']}")

conn = get_conn()
trdb = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM trainings").fetchall()}
conn.close()

print("  Uczestnicy...")
for tr in trainings_data:
    tr_id = trdb[tr["name"]]
    for pname in tr["participants"]:
        uid = udb.get(pname)
        if uid:
            add_participant(tr_id, uid)

tr_b2b = trdb["Techniki sprzedaży B2B"]
tr_kom = trdb["Komunikacja i feedback w zespole"]
tr_py  = trdb["Python dla analityków – podstawy"]

# ── ZADANIA ───────────────────────────────────────────────────────────────────
print("\n✅ Zadania...")
tasks_data = [

    # JAN NOWAK – szkolenie B2B (D1–D2) + inne
    {"t": "Finalizacja materiałów szkolenia B2B",
     "d": "Ostateczna wersja slajdów, case studies, druk agend.",
     "u": "Jan Nowak", "tr": tr_b2b, "r": laptopD,
     "p": 9, "h": 4.0, "dl": D1},
    {"t": "Prowadzenie szkolenia B2B – dzień 1",
     "d": "Blok: prospecting, pierwsze spotkanie, badanie potrzeb klienta.",
     "u": "Jan Nowak", "tr": tr_b2b, "r": salaA,
     "p": 10, "h": 8.0, "dl": D1},
    {"t": "Prowadzenie szkolenia B2B – dzień 2",
     "d": "Blok: negocjacje, obiekcje, zamykanie transakcji, role-play.",
     "u": "Jan Nowak", "tr": tr_b2b, "r": salaA,
     "p": 10, "h": 8.0, "dl": D2},
    {"t": "Opracowanie raportu po szkoleniu B2B",
     "d": "Wyniki ankiet ewaluacyjnych, wnioski, rekomendacje.",
     "u": "Jan Nowak", "tr": tr_b2b, "r": None,
     "p": 7, "h": 3.0, "dl": D4},
    {"t": "Konsultacje indywidualne z uczestnikami B2B",
     "d": "Sesje 1:1 z 3 uczestnikami którzy zgłosili potrzebę wsparcia.",
     "u": "Jan Nowak", "tr": tr_b2b, "r": salaD,
     "p": 6, "h": 3.0, "dl": D5},
    {"t": "Przegląd programu szkoleń na kolejny miesiąc",
     "d": "Analiza feedbacku, propozycje nowych tematów i formatów.",
     "u": "Jan Nowak", "tr": None, "r": None,
     "p": 6, "h": 4.0, "dl": D5},

    # MONIKA KOWALCZYK – szkolenie Komunikacja (D3) + przygotowanie
    {"t": "Przygotowanie warsztatu Komunikacja i feedback",
     "d": "Scenariusze do odgrywania ról, kwestionariusze stylów komunikacji.",
     "u": "Monika Kowalczyk", "tr": tr_kom, "r": laptopT,
     "p": 8, "h": 4.0, "dl": D2},
    {"t": "Prowadzenie szkolenia Komunikacja i feedback",
     "d": "Realizacja: model SBI, ćwiczenia w parach, trudne rozmowy.",
     "u": "Monika Kowalczyk", "tr": tr_kom, "r": salaB,
     "p": 10, "h": 8.0, "dl": D3},
    {"t": "Analiza ankiet po szkoleniu komunikacyjnym",
     "d": "Zebranie wyników, raport dla HR i zarządu.",
     "u": "Monika Kowalczyk", "tr": tr_kom, "r": None,
     "p": 6, "h": 3.0, "dl": D4},
    {"t": "Opracowanie programu onboardingu Q3",
     "d": "Aktualizacja materiałów dla nowych pracowników planowanych na lipiec.",
     "u": "Monika Kowalczyk", "tr": None, "r": laptopT,
     "p": 7, "h": 6.0, "dl": D5},
    {"t": "Sesja coachingowa z kierownikami",
     "d": "Sesje 45 min z Agnieszką i Tomaszem – follow-up po szkoleniu.",
     "u": "Monika Kowalczyk", "tr": None, "r": salaD,
     "p": 7, "h": 2.0, "dl": D5},

    # PIOTR ZAJĄC – kurs Python (D4–D5) + konfiguracja
    {"t": "Konfiguracja środowisk Python – sala C",
     "d": "Instalacja Anaconda, Jupyter, test notebooków na 8 stanowiskach.",
     "u": "Piotr Zając", "tr": tr_py, "r": salaC,
     "p": 9, "h": 4.0, "dl": D3},
    {"t": "Prowadzenie kursu Python – dzień 1",
     "d": "Podstawy Python, pandas: wczytywanie danych, filtrowanie, grupowanie.",
     "u": "Piotr Zając", "tr": tr_py, "r": salaC,
     "p": 10, "h": 8.0, "dl": D4},
    {"t": "Prowadzenie kursu Python – dzień 2",
     "d": "Wizualizacje (Matplotlib, Plotly), analiza eksploracyjna, projekt.",
     "u": "Piotr Zając", "tr": tr_py, "r": salaC,
     "p": 10, "h": 8.0, "dl": D5},
    {"t": "Ocena projektów końcowych Python",
     "d": "Przejrzenie 4 projektów grupowych, informacja zwrotna.",
     "u": "Piotr Zając", "tr": tr_py, "r": None,
     "p": 7, "h": 4.0, "dl": D5},

    # ŁUKASZ WRÓBEL – IT ~40h
    {"t": "Wdrożenie polityki haseł i MFA",
     "d": "Zmiana wymagań haseł (min 12 znaków), konfiguracja MFA w AD.",
     "u": "Łukasz Wróbel", "tr": None, "r": None,
     "p": 9, "h": 8.0, "dl": D1},
    {"t": "Audyt bezpieczeństwa infrastruktury sieciowej",
     "d": "Skan podatności, przegląd firewalla, analiza logów z ostatnich 30 dni.",
     "u": "Łukasz Wróbel", "tr": None, "r": None,
     "p": 9, "h": 8.0, "dl": D2},
    {"t": "Konfiguracja VPN dla pracowników zdalnych",
     "d": "Setup OpenVPN, certyfikaty dla 8 pracowników, dokumentacja.",
     "u": "Łukasz Wróbel", "tr": None, "r": None,
     "p": 8, "h": 6.0, "dl": D3},
    {"t": "Wsparcie techniczne podczas kursu Python",
     "d": "Obecność w sali C, rozwiązywanie problemów ze środowiskami.",
     "u": "Łukasz Wróbel", "tr": tr_py, "r": salaC,
     "p": 7, "h": 4.0, "dl": D4},
    {"t": "Aktualizacja dokumentacji IT i procedur bezpieczeństwa",
     "d": "Wiki: nowe procedury po audycie, aktualizacja diagramów sieci.",
     "u": "Łukasz Wróbel", "tr": None, "r": None,
     "p": 6, "h": 6.0, "dl": D5},

    # MARTA KACZMAREK – IT systemy ~40h
    {"t": "Konfiguracja środowiska Jira dla zespołu projektowego",
     "d": "Nowy projekt, szablony zadań, uprawnienia dla 10 użytkowników.",
     "u": "Marta Kaczmarek", "tr": None, "r": None,
     "p": 8, "h": 6.0, "dl": D1},
    {"t": "Migracja danych do nowego systemu CRM",
     "d": "Import kontaktów (850 rekordów), mapowanie pól, weryfikacja duplikatów.",
     "u": "Marta Kaczmarek", "tr": None, "r": None,
     "p": 9, "h": 8.0, "dl": D2},
    {"t": "Testowanie integracji CRM – Teams i e-mail",
     "d": "Konfiguracja webhooków, testy automatycznych powiadomień.",
     "u": "Marta Kaczmarek", "tr": None, "r": None,
     "p": 8, "h": 6.0, "dl": D3},
    {"t": "Przygotowanie demo-środowiska CRM na szkolenie",
     "d": "Konto demo z przykładowymi danymi dla 12 uczestników.",
     "u": "Marta Kaczmarek", "tr": None, "r": None,
     "p": 8, "h": 5.0, "dl": D4},
    {"t": "Backup i monitoring systemów – raport tygodniowy",
     "d": "Weryfikacja backupów, raport dostępności systemów, alerty.",
     "u": "Marta Kaczmarek", "tr": None, "r": None,
     "p": 7, "h": 4.0, "dl": D5},

    # EWA LEWANDOWSKA – Administracja ~40h
    {"t": "Koordynacja logistyki 3 szkoleń w tygodniu",
     "d": "Potwierdzenia uczestników, agendy, catering.",
     "u": "Ewa Lewandowska", "tr": None, "r": None,
     "p": 9, "h": 6.0, "dl": D1},
    {"t": "Obsługa administracyjna szkolenia B2B",
     "d": "Rejestracja uczestników, druk materiałów, certyfikaty po szkoleniu.",
     "u": "Ewa Lewandowska", "tr": tr_b2b, "r": None,
     "p": 8, "h": 4.0, "dl": D2},
    {"t": "Przygotowanie rozliczeń finansowych – bieżący miesiąc",
     "d": "Faktury za szkolenia, rozliczenie delegacji, zestawienie kosztów.",
     "u": "Ewa Lewandowska", "tr": None, "r": None,
     "p": 8, "h": 8.0, "dl": D3},
    {"t": "Aktualizacja bazy kontaktów klientów",
     "d": "Weryfikacja danych 200 kontaktów, usunięcie duplikatów.",
     "u": "Ewa Lewandowska", "tr": None, "r": None,
     "p": 6, "h": 6.0, "dl": D4},
    {"t": "Przygotowanie umów z nowymi trenerami zewnętrznymi",
     "d": "2 umowy o dzieło, konsultacja z prawnikiem, podpisanie.",
     "u": "Ewa Lewandowska", "tr": None, "r": None,
     "p": 7, "h": 4.0, "dl": D5},

    # SZYMON JANKOWSKI – Administracja/Sprzedaż ~40h
    {"t": "Zarządzanie kalendarzem szkoleń – aktualizacja",
     "d": "Wprowadzenie 12 nowych szkoleń do kalendarza, wysyłka do działów.",
     "u": "Szymon Jankowski", "tr": None, "r": None,
     "p": 7, "h": 4.0, "dl": D1},
    {"t": "Obsługa reklamacji i zapytań klientów",
     "d": "10 otwartych spraw: odpowiedzi e-mail, zwroty, przesunięcia terminów.",
     "u": "Szymon Jankowski", "tr": None, "r": None,
     "p": 8, "h": 6.0, "dl": D2},
    {"t": "Przygotowanie ofert handlowych dla 5 klientów",
     "d": "Spersonalizowane oferty szkoleń zamkniętych, kalkulacje, wysyłka.",
     "u": "Szymon Jankowski", "tr": None, "r": None,
     "p": 8, "h": 8.0, "dl": D3},
    {"t": "Raport aktywności sprzedażowej tygodniowy",
     "d": "Pipeline CRM, nowe leady, konwersja, prognoza.",
     "u": "Szymon Jankowski", "tr": None, "r": None,
     "p": 7, "h": 4.0, "dl": D4},
    {"t": "Negocjacje warunków umowy z klientem korporacyjnym",
     "d": "Spotkanie online, omówienie pakietu 10 szkoleń, finalizacja.",
     "u": "Szymon Jankowski", "tr": None, "r": salaD,
     "p": 9, "h": 3.0, "dl": D5},

    # ROBERT KOWALSKI – Zarząd ~35h
    {"t": "Przegląd strategiczny – plan szkoleń H2 2026",
     "d": "Analiza wyników H1, priorytety H2, alokacja budżetu.",
     "u": "Robert Kowalski", "tr": None, "r": None,
     "p": 9, "h": 6.0, "dl": D1},
    {"t": "Spotkanie z zarządem – prezentacja wyników Q1",
     "d": "Prezentacja KPI: przychody, liczba szkoleń, NPS, plany Q2.",
     "u": "Robert Kowalski", "tr": None, "r": salaA,
     "p": 10, "h": 3.0, "dl": D2},
    {"t": "Negocjacje kontraktu z partnerem szkoleniowym",
     "d": "Umowa ramowa na 2026, stawki, warunki wyłączności.",
     "u": "Robert Kowalski", "tr": None, "r": None,
     "p": 9, "h": 4.0, "dl": D3},
    {"t": "Zatwierdzenie budżetu działu szkoleń Q2",
     "d": "Przegląd wniosków budżetowych, decyzje alokacyjne, podpisy.",
     "u": "Robert Kowalski", "tr": None, "r": None,
     "p": 9, "h": 3.0, "dl": D4},
    {"t": "Rozmowy oceniające z kierownikami działów",
     "d": "Kwartalna ocena: Agnieszka i Tomasz – 1h każda.",
     "u": "Robert Kowalski", "tr": None, "r": salaD,
     "p": 8, "h": 2.0, "dl": D5},

    # AGNIESZKA WIŚNIEWSKA – Kierownik Sprzedaż ~35h
    {"t": "Tygodniowe spotkanie zespołu sprzedaży",
     "d": "Przegląd pipeline, omówienie wyników, podział leadów.",
     "u": "Agnieszka Wiśniewska", "tr": None, "r": salaB,
     "p": 8, "h": 2.0, "dl": D1},
    {"t": "Analiza wyników sprzedaży – kwiecień 2026",
     "d": "Raport: przychody vs plan, analiza odchyleń, plan naprawczy.",
     "u": "Agnieszka Wiśniewska", "tr": None, "r": None,
     "p": 9, "h": 5.0, "dl": D2},
    {"t": "Coaching handlowców – sesje indywidualne",
     "d": "Sesje 45 min z Natalią, Michałem i Karoliną.",
     "u": "Agnieszka Wiśniewska", "tr": None, "r": salaD,
     "p": 8, "h": 3.0, "dl": D3},
    {"t": "Przygotowanie strategii sprzedaży Q3",
     "d": "Nowe rynki docelowe, strategie ofertowania, cele per handlowiec.",
     "u": "Agnieszka Wiśniewska", "tr": None, "r": None,
     "p": 9, "h": 6.0, "dl": D4},
    {"t": "Weryfikacja i zatwierdzenie ofert handlowych",
     "d": "Przegląd 8 ofert przygotowanych przez Szymona, korekty, akceptacja.",
     "u": "Agnieszka Wiśniewska", "tr": None, "r": None,
     "p": 8, "h": 4.0, "dl": D5},

    # TOMASZ DĄBROWSKI – Kierownik Operacje ~35h
    {"t": "Planowanie harmonogramu sal szkoleniowych – czerwiec",
     "d": "Rozpisanie 15 szkoleń na czerwiec, unikanie konfliktów sal.",
     "u": "Tomasz Dąbrowski", "tr": None, "r": None,
     "p": 8, "h": 5.0, "dl": D1},
    {"t": "Przegląd i optymalizacja procesów operacyjnych",
     "d": "Mapowanie AS-IS, identyfikacja wąskich gardeł, propozycje usprawnień.",
     "u": "Tomasz Dąbrowski", "tr": None, "r": None,
     "p": 8, "h": 8.0, "dl": D2},
    {"t": "Zarządzanie dostawcami – ocena kwartalna",
     "d": "Ocena 6 dostawców (catering, druk, wynajem sal), decyzje.",
     "u": "Tomasz Dąbrowski", "tr": None, "r": None,
     "p": 7, "h": 6.0, "dl": D3},
    {"t": "Raport operacyjny Q1 – przygotowanie dla zarządu",
     "d": "Koszty operacyjne, efektywność zasobów, rekomendacje.",
     "u": "Tomasz Dąbrowski", "tr": None, "r": None,
     "p": 8, "h": 6.0, "dl": D4},
    {"t": "Wdrożenie procedury zarządzania zasobami szkoleniowymi",
     "d": "Nowy system rezerwacji sal i sprzętu, szkolenie dla administratorów.",
     "u": "Tomasz Dąbrowski", "tr": None, "r": None,
     "p": 7, "h": 4.0, "dl": D5},
]

task_ids = {}
for t in tasks_data:
    uid  = udb.get(t["u"])
    rids = [t["r"]] if t.get("r") else []
    ok, msg = add_task(t["t"], t["d"], uid, t.get("tr"), rids, t["p"], t["h"], t["dl"])
    if ok:
        tid = int(msg.split("ID: ")[1].replace(".", "").replace(")", "").strip())
        task_ids[t["t"]] = tid
        print(f"  ✅ {t['t'][:58]}")
    else:
        print(f"  ⚠️  {msg}")

# ── ZALEŻNOŚCI ────────────────────────────────────────────────────────────────
print("\n🔗 Zależności...")
deps = [
    ("Prowadzenie szkolenia B2B – dzień 1", "Finalizacja materiałów szkolenia B2B"),
    ("Prowadzenie szkolenia B2B – dzień 2", "Prowadzenie szkolenia B2B – dzień 1"),
    ("Opracowanie raportu po szkoleniu B2B", "Prowadzenie szkolenia B2B – dzień 2"),
    ("Konsultacje indywidualne z uczestnikami B2B", "Opracowanie raportu po szkoleniu B2B"),
    ("Prowadzenie szkolenia Komunikacja i feedback", "Przygotowanie warsztatu Komunikacja i feedback"),
    ("Analiza ankiet po szkoleniu komunikacyjnym", "Prowadzenie szkolenia Komunikacja i feedback"),
    ("Sesja coachingowa z kierownikami", "Analiza ankiet po szkoleniu komunikacyjnym"),
    ("Prowadzenie kursu Python – dzień 1", "Konfiguracja środowisk Python – sala C"),
    ("Prowadzenie kursu Python – dzień 2", "Prowadzenie kursu Python – dzień 1"),
    ("Ocena projektów końcowych Python", "Prowadzenie kursu Python – dzień 2"),
    ("Konfiguracja VPN dla pracowników zdalnych", "Audyt bezpieczeństwa infrastruktury sieciowej"),
    ("Aktualizacja dokumentacji IT i procedur bezpieczeństwa", "Konfiguracja VPN dla pracowników zdalnych"),
    ("Testowanie integracji CRM – Teams i e-mail", "Migracja danych do nowego systemu CRM"),
    ("Przygotowanie demo-środowiska CRM na szkolenie", "Testowanie integracji CRM – Teams i e-mail"),
    ("Weryfikacja i zatwierdzenie ofert handlowych", "Przygotowanie ofert handlowych dla 5 klientów"),
    ("Zatwierdzenie budżetu działu szkoleń Q2", "Raport operacyjny Q1 – przygotowanie dla zarządu"),
]
for b, a in deps:
    ib, ia = task_ids.get(b), task_ids.get(a)
    if ib and ia:
        ok, msg = add_dependency(ib, ia)
        print(f"  {'✅' if ok else '⚠️ '} {b[:38]} ← {a[:28]}")

# ── HARMONOGRAM ───────────────────────────────────────────────────────────────
print(f"\n📅 Generowanie harmonogramu od {D1} 07:00...")
start_dt = datetime.combine(work_days[0], datetime.min.time()).replace(hour=7)
result = run_scheduler(start_dt)
print(f"  ✅ Zaplanowano: {len(result['schedule'])} zadań")
print(f"  ⚠️  Konflikty rozwiązane: {len(result['conflicts'])}")

# ── PODSUMOWANIE ──────────────────────────────────────────────────────────────
conn = get_conn()
counts = {
    "users":     conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
    "trainings": conn.execute("SELECT COUNT(*) FROM trainings").fetchone()[0],
    "parts":     conn.execute("SELECT COUNT(*) FROM training_participants").fetchone()[0],
    "resources": conn.execute("SELECT COUNT(*) FROM resources").fetchone()[0],
    "tasks":     conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],
    "deps":      conn.execute("SELECT COUNT(*) FROM task_dependencies").fetchone()[0],
}
print(f"\nGodziny per pracownik:")
rows = conn.execute("""
    SELECT u.name, ROUND(SUM(t.duration_h),1) as h
    FROM tasks t JOIN users u ON t.assigned_to = u.id
    GROUP BY u.id ORDER BY h DESC
""").fetchall()
for r in rows:
    print(f"  {r['name']:<26} {r['h']:5.1f}h {'█'*int(r['h']/2)}")
conn.close()

print(f"""
╔══════════════════════════════════════════╗
║      BAZA DANYCH GOTOWA ✅               ║
╠══════════════════════════════════════════╣
║  Użytkownicy   {counts['users']:>4}  (10 pracowników)  ║
║  Szkolenia     {counts['trainings']:>4}  ({D1}–{D5})  ║
║  Uczestnictwa  {counts['parts']:>4}                    ║
║  Zasoby        {counts['resources']:>4}                    ║
║  Zadania       {counts['tasks']:>4}                    ║
║  Zależności    {counts['deps']:>4}                    ║
╚══════════════════════════════════════════╝
""")

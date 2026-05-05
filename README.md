# CRM – System zarządzania procesem szkoleń

Aplikacja webowa klasy CRM wspierająca organizację i realizację cyklu szkoleń w firmie.
Zbudowana w Pythonie z wykorzystaniem Streamlit jako warstwy prezentacji i SQLite jako bazy danych.

---

## Spis treści

1. [Uruchomienie](#uruchomienie)
2. [Struktura projektu](#struktura-projektu)
3. [Architektura systemu](#architektura-systemu)
4. [Baza danych](#baza-danych)
5. [Funkcjonalności – opis modułów](#funkcjonalności--opis-modułów)
6. [Automatyzacja statusów zadań](#automatyzacja-statusów-zadań)
7. [Algorytm harmonogramowania Etap I](#algorytm-harmonogramowania-etap-i)
8. [Etap II – planowane rozszerzenia](#etap-ii--planowane-rozszerzenia)

---

## Uruchomienie

### Wymagania

- Python 3.10+
- pip

### Instalacja i pierwsze uruchomienie

```bash
# 1. Utwórz i aktywuj wirtualne środowisko
python -m venv .venv

# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 2. Zainstaluj zależności
pip install -r requirements.txt

# 3. (Opcjonalnie) Wypełnij bazę przykładowymi danymi
python seed_data.py

# 4. Uruchom aplikację
streamlit run app.py
```

Aplikacja otworzy się automatycznie pod adresem: **http://localhost:8501**

### Dane przykładowe

Plik `seed_data.py` tworzy kompletny zestaw danych testowych:
- 22 użytkowników: 10 pracowników (Kierownicy, Trenerzy, IT, Administratorzy) + 12 uczestników szkoleń
- 3 szkolenia zaplanowane od dnia jutrzejszego (tydzień roboczy)
- 10 zasobów (sale, sprzęt, materiały)
- 50 zadań przypisanych wyłącznie do pracowników, z zależnościami i wygenerowanym harmonogramem

Daty startują od dnia jutrzejszego – harmonogram zawsze zaczyna się od następnego dnia roboczego.
Uczestnicy szkoleń mają wyłącznie status **Zapisany** – listę obecności uzupełnia się ręcznie
w zakładce Szkolenia po odbyciu szkolenia.

---

## Struktura projektu

```
crm-szkolenia/
├── app.py                    # punkt startowy: nawigacja, inicjalizacja bazy
├── database.py               # połączenie z SQLite, definicje tabel
├── seed_data.py              # skrypt wypełniający bazę danymi przykładowymi
├── requirements.txt          # zależności Python
├── .gitignore
├── .streamlit/
│   └── config.toml           # wyłącza automatyczną nawigację Streamlit
│
├── modules/                  # warstwa logiki i danych
│   ├── users.py              # CRUD: użytkownicy
│   ├── trainings.py          # CRUD: szkolenia i uczestnicy
│   ├── tasks.py              # CRUD: zadania, zależności, auto-statusy
│   ├── resources.py          # CRUD: zasoby
│   ├── scheduler.py          # algorytm harmonogramowania (Etap I)
│   └── reports.py            # zapytania raportowe
│
└── pages/                    # warstwa interfejsu użytkownika
    ├── _task_approval.py     # współdzielona sekcja zatwierdzania zadań
    ├── pg_users.py           # strona: użytkownicy
    ├── pg_trainings.py       # strona: szkolenia i lista obecności
    ├── pg_resources.py       # strona: zasoby
    ├── pg_tasks.py           # strona: zadania i zależności
    ├── pg_scheduler.py       # strona: harmonogram i wykres Gantta
    └── pg_reports.py         # strona: raporty i statystyki
```

---

## Architektura systemu

System zbudowany jest w trzech warstwach:

```
Warstwa UI       pages/pg_*.py      – formularze, tabele, wykresy (Streamlit)
     ↕
Warstwa logiki   modules/*.py       – CRUD, walidacja, algorytmy
     ↕
Warstwa danych   database.py        – połączenie SQLite, init_db(), get_conn()
                 crm.db             – plik bazy danych (tworzony automatycznie)
```

`database.py` udostępnia funkcję `get_conn()` używaną przez wszystkie moduły.
Ewentualna zamiana SQLite na PostgreSQL wymaga zmiany wyłącznie tego jednego pliku.

Każda strona eksportuje funkcję `render()` wywoływaną przez `app.py`
na podstawie wyboru użytkownika w nawigacji bocznej (sidebar).

---

## Baza danych

Plik `crm.db` tworzony jest automatycznie przy pierwszym uruchomieniu.
Nie jest wersjonowany – każdy członek zespołu tworzy go lokalnie.

### Tabele

| Tabela | Opis |
|---|---|
| `users` | Użytkownicy systemu z przypisaną rolą |
| `trainings` | Szkolenia z datami, trenerem, statusem i limitem miejsc |
| `training_participants` | Relacja wiele-do-wielu: użytkownicy ↔ szkolenia (status uczestnictwa) |
| `resources` | Zasoby fizyczne: sale, sprzęt, materiały |
| `tasks` | Zadania z priorytetem, czasem trwania, terminem i zaplanowanym harmonogramem |
| `task_resources` | Relacja wiele-do-wielu: zadania ↔ zasoby (jedno zadanie może wymagać wielu zasobów) |
| `task_dependencies` | Zależności: zadanie B nie startuje przed zakończeniem A |

### Role użytkowników

| Rola | Zakres |
|---|---|
| `Kierownik` | Zarządzanie, zatwierdzanie budżetów, przegląd raportów |
| `Trener` | Prowadzenie szkoleń, przygotowanie materiałów |
| `IT` | Wsparcie techniczne, konfiguracja systemów |
| `Administrator` | Koordynacja logistyczna, obsługa administracyjna |
| `Uczestnik` | Wyłącznie uczestnictwo w szkoleniach – brak przypisanych zadań, brak działu, niewidoczny na harmonogramie |

---

## Funkcjonalności – opis modułów

### Użytkownicy (👤)

- Przeglądanie listy z filtrowaniem po roli
- Dodawanie użytkowników: imię, e-mail, rola, dział (selectbox z predefiniowaną listą)
- Edycja i usuwanie (zadania nie są usuwane, pole `assigned_to` ustawiane na NULL)
- Wykres rozkładu ról w organizacji
- Uczestnicy szkoleń nie mają przypisanego działu – są tylko rejestrowani w szkoleniach

### Szkolenia (📚)

- Lista szkoleń z filtrowaniem po statusie (Planowane / W trakcie / Zakończone / Anulowane)
- Tworzenie szkoleń: prowadzący wybierany z listy trenerów, sala wybierana z listy zasobów typu Sala
- Aktualizacja statusu szkolenia
- Zarządzanie uczestnikami: zapisywanie z listy użytkowników, wypisywanie
- Zmiana statusu uczestnictwa: Zapisany → Potwierdzony → Obecny / Nieobecny (uzupełniane po szkoleniu)
- Eksport listy obecności do CSV (dostępny po oznaczeniu uczestników jako Obecny/Nieobecny)

Sala/miejsce wybierana z zasobów – unika wpisywania ręcznego i możliwych literówek.
Nowo dodani uczestnicy startują zawsze ze statusem **Zapisany** – bez wstępnie ustawionej obecności.

### Zasoby (🏛️)

- Lista zasobów z filtrowaniem po typie (Sala / Sprzęt / Materiał / Inne)
- Dodawanie zasobów z nazwą, typem, pojemnością i opisem
- Przełącznik dostępności (toggle)
- Zasoby używane w szkoleniach (jako sale) i w zadaniach (jako wyposażenie)
- Algorytm harmonogramowania wykrywa konflikty zasobów i automatycznie je rozwiązuje

### Zadania (✅)

**Lista zadań:**
- Filtrowanie po statusie, pracowniku i szkoleniu
- Kolumna „Koniec (plan)" oznacza `⚠️` zadania, których zaplanowany termin minął
- Pasek postępu dla priorytetu (1–10)

**Dodawanie zadań:**
- Przypisanie do pracownika, szkolenia i wielu zasobów jednocześnie (multiselect)
- Priorytet 1–10, czas trwania w godzinach, opcjonalny termin

**Zależności między zadaniami:**
- Relacja „zadanie B czeka na zakończenie zadania A"
- Wykrywanie cykli (A→B→A) – system blokuje niepoprawne konfiguracje
- Pełna tabela zależności w systemie

**Zatwierdzanie zakończenia (sekcja pod tabelą):**
- Alert z listą przeterminowanych zadań
- Lista zadań „W trakcie" z przyciskiem ✅ Zakończone
- Ręczna zmiana statusu (expander zaawansowane) – dla Wstrzymane i innych

### Harmonogram (📅)

**Generowanie:**
- Wybór daty startowej i uruchomienie algorytmu
- Informacja o liczbie wykrytych i rozwiązanych konfliktów

**Filtry widoku:**
- Przyciski toggle per rola – włączanie i wyłączanie całych grup pracowników
- Selectbox pojedynczej osoby – widok zadań wybranego pracownika

**Wykres Gantta:**
- Oś pionowa = pracownicy, oś pozioma = czas
- Domyślne okno: wczoraj – dziś – jutro (skupienie na bieżącym czasie)
- Czerwona przerywana linia „teraz HH:MM" wskazuje aktualny moment
- Zadania zakończone: wyszarzone i przezroczyste – widoczne, ale odróżnione od aktywnych
- Aktywne zadania kolorowane według kategorii (szkolenie / ogólne)
- Przeciąganie myszką przesuwa oś czasu
- Kółko myszy powiększa i pomniejsza
- Minipasek nawigacyjny pod wykresem

**Tabela harmonogramu** z eksportem do CSV i sekcją zatwierdzania zakończenia.

### Raporty (📊)

**Przegląd systemu:**
- Liczniki: użytkownicy, szkolenia, zadania, zasoby
- Wykres zadań według statusu z procentami
- Informacja o zadaniach przeterminowanych
- Rozkład ról użytkowników

**Lista obecności:**
- Metryki frekwencji (obecni / nieobecni / oczekujący) z paskiem procentowym
- Eksport do CSV

**Szkolenia:**
- Zestawienie z liczbą uczestników i wypełnieniem miejsc
- Wykres zapełnienia szkoleń

**Obciążenie pracowników:**
- Zakres: bieżący dzień / bieżący tydzień / wszystkie zadania
- Godziny wyliczane z harmonogramu (`scheduled_start`)
- Limity: 10h/dzień, 40h/tydzień
- Pasek postępu i oznaczenia: 🟢 OK / 🟡 Bliski limitu / 🔴 PRZEKROCZONY
- Alert przy przekroczeniu

---

## Automatyzacja statusów zadań

| Zmiana | Warunek | Kto decyduje |
|---|---|---|
| `Do zrobienia` → `W trakcie` | `scheduled_start ≤ teraz` | Automatycznie (przy wejściu na stronę) |
| `W trakcie` → `Zakończone` | praca faktycznie gotowa | Człowiek (przycisk ✅) |
| Alert przeterminowania | `scheduled_end < teraz` i status ≠ Zakończone | Automatycznie (alert) |

Zasada: maszyna stwierdza że czas nadszedł, człowiek stwierdza że praca jest gotowa.

Walidacja: nie można oznaczyć zadania jako Zakończone jeśli jego `scheduled_start` jest w przyszłości.

Sekcja zatwierdzania jest współdzielona między zakładką Zadania i Harmonogram –
zaimplementowana w `pages/_task_approval.py` i wywoływana w obu miejscach identycznie.

---

## Algorytm harmonogramowania Etap I

Algorytm deterministyczny: sortowanie topologiczne + zachłanne przypisanie czasu.

### Kroki

1. Wczytanie zadań i zależności z bazy
2. Budowanie grafu skierowanego bez cykli (DAG)
3. Sortowanie topologiczne algorytmem Kahna (BFS) – poprzednik zawsze przed następnikiem; równorzędne zadania sortowane malejąco po priorytecie
4. Dla każdego zadania (w kolejności topologicznej):
   - najwcześniejszy start = max(koniec poprzedników, data startowa)
   - szuka wolnego slotu **7:00–17:00**
   - sprawdza dostępność pracownika i zasobu
   - respektuje limit **10h/dzień** i **40h/tydzień**
   - przy konflikcie: przesuwa do następnego wolnego slotu (limit dzienny → następny dzień, limit tygodniowy → następny poniedziałek)
5. Zapis `scheduled_start` i `scheduled_end` do bazy

### Ograniczenia Etapu I

- Nie szuka rozwiązania optymalnego – pierwsze poprawne
- Weekendy nie są pomijane
- Zadania > 10h przycinane do limitu (powinny być dzielone na podzadania)

---

## Etap II – planowane rozszerzenia

- **Algorytm optymalizacyjny** – minimalizacja czasu realizacji (makespan) lub równoważenie obciążenia; ta sama struktura danych, bez zmian w modelu bazy
- **Pomijanie weekendów** w harmonogramowaniu
- **Logowanie i kontrola dostępu** – pracownik widzi tylko swoje zadania, kierownik widzi wszystko
- **Trwały hosting** – VPS z PostgreSQL zamiast SQLite dla wielu równoczesnych użytkowników

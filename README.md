# Małopolska Federacja Sportu – strona

Nowa strona MFS (dawniej MZSKF) na motywie 1 („Bieżnie”): strona główna, wszystkie zakładki
obecnej strony WordPress i aktualności z ostatnich 12 miesięcy. Strona statyczna, bez zależności.

Ta sama strona jest też gotowa do przeniesienia do WordPressa, gdzie można ją dalej rozwijać w edytorze
blokowym: zobacz [WordPress](#wordpress).

## Zakładki

| Adres | Zawartość | Dawniej w WordPressie |
| --- | --- | --- |
| `/` | Strona główna | Strona Główna |
| `/aktualnosci/` | Wpisy od 21 grudnia 2025 r., każdy na osobnej stronie | wpisy |
| `/druki/` | Zasady 2026, podział dofinansowania, ogłoszenia programów, wykazy | Druki → Druki |
| `/druki/kwm/` | Druki KWM (38 dokumentów) | Druki → Druki KWM |
| `/druki/kwjm-kwj-kwmld/` | Druki KWJm, KWJ i KWMłd (32) | Druki → Druki KWJm, KWJ i KWMłd |
| `/druki/ssm/` | Druki SSM (28) | Druki → Druki SSM |
| `/druki/rodo/` | Oświadczenia i klauzule RODO | RODO |
| `/regulaminy/` | Regulaminy współzawodnictwa (części A, B, C) | Regulaminy |
| `/wyniki/` | Aktualne wyniki SSM i archiwum 2008–2023 | Wyniki |
| `/federacja/` | Historia i najważniejsze informacje | Stowarzyszenie |
| `/federacja/statut/` | Statut MFS | Stowarzyszenie → Statut MFS |
| `/federacja/czlonkowie/` | 41 członków z adresami i wyszukiwarką | Stowarzyszenie → Członkowie |
| `/federacja/wladze/` | Zarząd i Komisja Rewizyjna | Stowarzyszenie → Władze |
| `/kontakt/` | Biuro, pracownicy, godziny pracy, konto | Kontakt |
| `/linki/` | Przydatne linki (w stopce) | Linki |

Nie przeniesiono stron ukrytych w menu WordPressa (Akty prawne, Druki MK Zima – program zakończony w 2020 r.)
ani wpisów starszych niż rok.

## Jak to działa

Strony powstają z plików w `content/`. Wygenerowanych stron (`index.html`, `aktualnosci/`, `druki/` itd.)
nie edytuj ręcznie: zmień treść i zbuduj stronę ponownie.

- `content/strony/*.html` – treść każdej zakładki; na górze nagłówek z tytułem, adresem i opisem.
  Link zaczynający się od `~/` prowadzi do strony w obrębie serwisu, np. `~/druki/kwm/`.
- `content/aktualnosci/*.html` – jeden plik na wpis (tytuł, data, zajawka, treść).
  `home: no` w nagłówku ukrywa wpis na stronie głównej.
- `content/pliki.json` – rozmiar i dostępność podlinkowanych dokumentów. Generator dopisuje przy każdym
  linku typ i rozmiar pliku („PDF · 276 kB”), a link do usuniętego pliku zamienia na „plik niedostępny”.
- `css/styles.css`, `js/main.js`, `favicon.svg` – wygląd i skrypty (tryb ciemny, menu, wyszukiwarka członków).
- `img/` – logo MFS (wersja pozioma na jasne i ciemne tło) i łuki z logo.

```bash
python3 tools/build.py
```

Nowe wpisy z WordPressa (te, których jeszcze nie ma w `content/aktualnosci/`), a potem przebudowanie strony:

```bash
python3 tools/import_wordpress.py
```

```bash
python3 tools/import_wordpress.py --files
```

```bash
python3 tools/build.py
```

Import bierze wpisy z ostatnich 12 miesięcy; `--od 2025-01-01` przesuwa tę granicę.

## Identyfikacja wizualna

Logo, kolory i krój pisma są z Księgi Znaku MFS:

- **Logo** w nagłówku i stopce to pliki SVG „postać cyfrowa, kolor, poziom” z przyciętym marginesem. Na ciemnym tle
  (tryb ciemny, stopka) jest wersja z białym napisem. Minimalna szerokość to 120 px.
- **Kolory**: granat `#192A67`, magenta `#E5007E`, cyan `#32BDEF`, zielony `#88BC24`, żółty `#FDC800`.
  Linki mają ciemniejszą magentę `#B80065`, bo mały tekst w `#E5007E` na szarym tle jest za mało czytelny.
- **Krój**: Saira – Medium w nagłówkach, Regular w tekście, Semibold jako pogrubienie. Ukośne znaczniki mają 12°, jak logo.
- **Łuki** przy tytułach stron pochodzą z okładki Księgi Znaku.

Kolory zmienia się na początku `css/styles.css`, a dla WordPressa także w `wordpress/motyw/theme.json`
i `wordpress/motyw/assets/css/edytor.css`.

## Pliki do pobrania

Dokumenty (druki, regulaminy, wyniki) są na razie linkowane z obecnego serwera
(`mzskf.krakow.pl/wordpress/wp-content/uploads/…`). Plik skopiowany do `pliki/` pod tą samą ścieżką
(np. `pliki/druki/KWM/zal_12b_prog_szk.docx`) generator podlinkuje lokalnie – tak można przenieść
dokumenty na nowy serwer przed wyłączeniem WordPressa.

## Przed publikacją

Strona ma `noindex`, żeby wyszukiwarki nie pokazywały projektu zamiast oficjalnej strony.
Przed publikacją na docelowej domenie ustaw `NOINDEX = False` w `tools/build.py` i zbuduj stronę.

Podgląd lokalny:

```bash
python3 -m http.server 4330
```

## WordPress

W `wordpress/` są dwa pliki do wgrania w panelu WordPressa:

- `mfs-motyw.zip` – motyw blokowy „Małopolska Federacja Sportu” (wygląd motywu 1, tryb ciemny, menu, zakładki działów),
- `mfs-tresc.xml` – treść do importu: 15 stron z zakładkami, 5 wpisów i 109 dokumentów (druki, regulaminy, wyniki).

Źródła motywu są w `wordpress/motyw/`. Oba pliki buduje `tools/build_wordpress.py` z tej samej treści (`content/`)
i tego samego CSS co stronę statyczną.

### Instalacja

Najlepiej na świeżej instalacji WordPressa 6.6 lub nowszego (albo na kopii testowej). Na stronie, która ma już
strony o tych samych adresach (np. „Kontakt”), WordPress doda nowym stronom końcówkę `-2`.

1. Ustawienia → Ogólne → Język witryny: Polski.
2. Wygląd → Motywy → Dodaj motyw → Wyślij motyw: `mfs-motyw.zip`, potem Włącz.
3. Narzędzia → Import → WordPress: Zainstaluj, potem „Włącz wtyczkę i uruchom importer”, plik `mfs-tresc.xml`.
   - Autora przypisz do swojego konta.
   - Zaznacz „Pobieranie i import plików załączników”: WordPress skopiuje 109 dokumentów (ok. 34 MB) z obecnego
     serwera do biblioteki mediów i przełączy na nie linki. Bez tej opcji linki zostaną na starym serwerze.
   - Jeśli import przerwie się w połowie (limit czasu na serwerze), uruchom go jeszcze raz: pominie to, co już jest.
4. Wygląd → Konfiguracja MFS → Skonfiguruj stronę: strona główna i strona aktualności, adresy wpisów
   `/aktualnosci/nazwa-wpisu/`, menu w nagłówku i stopce, strefa czasowa, format daty, kategoria „Komunikaty”.
5. Usuń przykładowe treści WordPressa (wpis „Witaj, świecie!”, „Przykładowa strona”), żeby nie pojawiały się
   w aktualnościach.
6. Do czasu publikacji: Ustawienia → Czytanie → „Proś wyszukiwarki o nieindeksowanie tej witryny”.

### Dalsza praca w WordPressie

- **Strony** edytuje się w edytorze blokowym. Sekcje to bloki Grupa z klasami motywu (Blok → Zaawansowane →
  Dodatkowe klasy CSS), więc wyglądają jak na stronie statycznej. 13 fragmentów, których nie da się złożyć ze
  zwykłych bloków (np. dane do faktury, pasek dyscyplin, wyszukiwarka członków, adresy), to bloki „Własny HTML”.
- **Zajawka** strony to tekst pod tytułem. Pole własne `opis` (albo zajawka) to opis dla wyszukiwarek.
- **Zakładki działu** (np. Druki → KWM, KWJm…, SSM, RODO) powstają same z podstron: ustaw stronie „Element
  nadrzędny” i „Kolejność”. Krótszą nazwę zakładki daje pole własne `etykieta_zakladki`, a nazwę działu
  w okruszkach `etykieta_dzialu` (pola własne włącza się w edytorze: ⋮ → Preferencje → Ogólne → Pola własne).
- **Dokumenty**: lista linków ze stylem „Dokumenty …” (Blok → Style) wygląda jak lista druków, z kolorem działu.
  Przy linku do PDF, DOC, XLS itp. motyw sam dopisuje typ i rozmiar pliku („PDF · 276 kB”).
- **Wzorce MFS** (Wstaw → Wzorce → MFS): sekcja dokumentów, dokument wyróżniony, karty programów, nota
  o dofinansowaniu.
- **Aktualności**: Wpisy → Dodaj wpis. Na stronie głównej są 4 najnowsze, wszystkie na stronie „Aktualności”.
- **Menu**: Wygląd → Menu („Menu główne” w nagłówku, „Stopka”). Pozycja z klasą CSS `btn btn--small`
  jest przyciskiem (jak „Kontakt”).
- **Stopka i szablony**: Wygląd → Edytor. Kolory i czcionka są w `theme.json`, style w `assets/css/`.

### Budowanie plików

```bash
python3 tools/build_wordpress.py
```

Gdy WordPress stoi w podkatalogu (np. `https://www.example.pl/wordpress`), linki między stronami muszą zawierać
ten katalog:

```bash
python3 tools/build_wordpress.py --adres https://www.example.pl/wordpress
```

`--bez-plikow` pomija dokumenty w pliku importu (zostają linki do starego serwera). Nową wersję motywu wgrywa się
jak pierwszą (Wyślij motyw), a WordPress zapyta, czy zastąpić obecną; treść stron zostaje. Pliku treści nie importuj ponownie
po zmianach w WordPressie: od tej chwili treść żyje w WordPressie, a `content/` jest tylko punktem startowym.

Na stronie głównej WordPress pokazuje 4 najnowsze wpisy, także „Wielkanoc 2026”, który strona statyczna ukrywa
(`home: no`). Czcionka Saira jest pobierana z Google Fonts, tak jak na stronie statycznej.

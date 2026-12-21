# Małopolska Federacja Sportu – strona

Nowa strona MFS (dawniej MZSKF) na motywie 1 („Bieżnie”): strona główna, wszystkie zakładki
obecnej strony WordPress i aktualności z ostatnich 12 miesięcy. Strona statyczna, bez zależności.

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

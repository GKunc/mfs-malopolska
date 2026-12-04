# Małopolska Federacja Sportu – projekt strony głównej

Propozycja nowego wyglądu strony głównej MFS (dawniej MZSKF), zrobiona na bazie `landing-template`.
Na razie jeden landing page, bez podstron.

Trzy motywy z tą samą treścią (przełącznik „Motyw 1 2 3” w prawym dolnym rogu):

| Motyw | Adres | Pomysł |
| --- | --- | --- |
| 1. Bieżnie | `/` | Cztery bieżnie w kolorach logo, po których „ścigają się” dyscypliny członków |
| 2. Mapa | `/motyw-2/` | Schematyczna mapa Małopolski z siedzibami członków; członkowie pogrupowani według miejscowości |
| 3. Numer startowy | `/motyw-3/` | Numer startowy „41” przypięty agrafkami; programy jako numery startowe, członkowie jako lista startowa |

- `index.html` + `css/styles.css` (motyw 1), `motyw-2/`, `motyw-3/` (własne `index.html` i `styles.css`),
  wspólne `js/main.js` i `favicon.svg`: strona statyczna, bez zależności.
- Treści pochodzą z obecnej strony federacji (mzskf.krakow.pl, stan na 4 grudnia 2026 r.).
  Linki do druków, regulaminów, wyników i wpisów prowadzą na tę stronę.
- Strona ma `noindex`, żeby wyszukiwarki nie pokazywały projektu zamiast oficjalnej strony.
  Usuń go przed publikacją na docelowej domenie.

Podgląd lokalny:

```bash
python3 -m http.server 4330
```

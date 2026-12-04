# Małopolska Federacja Sportu – projekt strony głównej

Propozycja nowego wyglądu strony głównej MFS (dawniej MZSKF), zrobiona na bazie `landing-template`.
Na razie jeden landing page, bez podstron.

- `index.html`, `css/styles.css`, `js/main.js`, `favicon.svg`: strona statyczna, bez zależności.
- Treści pochodzą z obecnej strony federacji (mzskf.krakow.pl, stan na 4 grudnia 2026 r.).
  Linki do druków, regulaminów, wyników i wpisów prowadzą na tę stronę.
- Strona ma `noindex`, żeby wyszukiwarki nie pokazywały projektu zamiast oficjalnej strony.
  Usuń go przed publikacją na docelowej domenie.

Podgląd lokalny:

```bash
python3 -m http.server 4330
```

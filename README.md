# Nie każdy musi być inżynierem

Kronika tematów prac inżynierskich WE PB (termin: koniec semestru zimowego 2027/2028),
które zmieniły status z „wolny” na „zajęty”.

## Jak to działa
- `.github/workflows/scrape.yml` – GitHub Actions co ~15 min uruchamia `scraper/scrape.py`
  (Python, tylko biblioteka standardowa).
- Scraper aktualizuje `public/data/*.json` i robi commit **tylko gdy coś się zmieniło**.
- Ten sam workflow publikuje katalog `public/` na **GitHub Pages**, gdy dane się zmieniły
  (oraz po każdym pushu z kodem):
  https://unnd02.github.io/nie-kazdy-musi-byc-inzynierem/

## Dane
| plik | zawartość |
|---|---|
| `public/data/topics.json` | aktualny stan tematów + `taken_before_tracking` |
| `public/data/events.json` | zdarzenia wolny → zajęty |
| `public/data/series.json` | liczba wolnych/zajętych w czasie |

Godziny zdarzeń to moment wykrycia (dokładność ≈ odstęp między sprawdzeniami;
GitHub potrafi opóźniać harmonogram).

## Lokalnie
```
python scraper/scrape.py                  # jedno sprawdzenie
python -m http.server -d public 8000      # podgląd na http://localhost:8000
```

## Uwagi
- GitHub wyłącza harmonogram w repozytorium bez aktywności przez 60 dni. Commity z danymi
  liczą się jako aktywność, ale jeśli lista długo się nie zmienia, workflow trzeba będzie
  włączyć ponownie w zakładce Actions.
- Repozytorium powinno być publiczne: wtedy GitHub Actions działa bez limitu minut, a GitHub Pages jest za darmo.

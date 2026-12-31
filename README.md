# Cyfra • jak rozpoznawać odręczne cyfry?

Aplikacja pokazuje decyzję klasyfikatora k-NN na przykładach testowych i własnym rysunku. Dla każdej odpowiedzi widać trzy najbliższe obrazy treningowe i ich głosy. Widok „Pomyłki modelu” pozwala prześledzić błędy.

## Uruchomienie lokalne z PowerShell

Potrzebujesz Pythona 3.12. Otwórz terminal w katalogu z app.py.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Otwórz http://localhost:8501. Zatrzymaj serwer przez Ctrl+C. Po instalacji aplikacja korzysta z danych dostarczonych z biblioteką scikit-learn.

## Docker

```powershell
docker build -t cyfra .
docker run --rm -p 127.0.0.1:8501:8501 cyfra
```

Ten sam adres działa przy uruchomieniu w kontenerze. Obraz korzysta z użytkownika bez uprawnień administratora. Kontrola stanu pod /_stcore/health sprawdza serwer. Jakość klasyfikacji sprawdzają osobne testy.

## Dane i metoda

Źródłem jest [Optical Recognition of Handwritten Digits](https://doi.org/10.24432/C50P49), E. Alpaydin i C. Kaynak (1998), UCI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Używamy 1797 próbek z [load_digits](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html). Każdy obraz 8 × 8 daje 64 cechy w tej samej skali 0–16. Tworzymy własny podział warstwowy z ziarnem 42.

| Zbiór | Liczba | Zastosowanie |
|---|---:|---|
| Treningowy | 1437 | Wyszukiwanie sąsiadów |
| Testowy | 360 | Ocena na odłożonych danych |

W lokalnym teście poprawnych było 355 z 360 odpowiedzi (98,61%). Test regresji wymaga co najmniej 95%. Próbki dzielimy losowo, więc ta sama osoba może wystąpić w obu częściach. Wynik nie określa skuteczności dla nowych autorów ani rysunków z przeglądarki. Aplikacja nie zbiera etykiet użytkowników i nie mierzy jakości w ruchu produkcyjnym.

## Mapa projektu

- model.py ładuje dane, dzieli próbki, buduje indeks k-NN i zwraca odpowiedź wraz z sąsiadami.
- app.py tworzy interfejs Streamlit. Cache przechowuje wytrenowany model w pamięci procesu.
- canvas/index.html obsługuje mysz i dotyk. Przekazuje do Pythona krycie kreski w polu 264 × 264. Funkcja prepare_drawing odcina puste marginesy, dopasowuje wysokość i ogranicza szerokość do pięciu kolumn. Po wycentrowaniu uśrednia krycie w 64 polach, wzmacnia kontrast o 25% i ogranicza jasność do 0–16. Parametry dobrano na małym zestawie rysunków z ekranu. Do niezależnej oceny potrzeba nowych rysunków.
- test_app.py sprawdza podział danych, jakość, głosowanie, nieprawidłowe wejścia i interfejs.
- Dockerfile definiuje środowisko aplikacji.
- infra/main.tf definiuje grupę zasobów, środowisko Azure Container Apps, aplikację i tożsamość dla wdrożeń.
- .github/workflows/deploy.yml uruchamia testy, waliduje Terraform, buduje i sprawdza obraz. Na main publikuje go w GitHub Container Registry (GHCR). Po konfiguracji Azure aktualizuje aplikację i sprawdza jej adres.

## Wdrożenie

Zobacz [WDROZENIE.md](WDROZENIE.md). Terraform zarządza infrastrukturą. Po utworzeniu aplikacji wersję obrazu zmienia GitHub Actions, dlatego Terraform ignoruje późniejsze zmiany pola image. Każdy obraz otrzymuje tag zgodny z pełnym identyfikatorem commitu.

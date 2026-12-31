# Wdrożenie aplikacji Cyfra w Azure Container Apps

[Aplikacja](https://cyfra.mangodesert-b0d6ee2f.austriaeast.azurecontainerapps.io) · [Historia wdrożeń](https://github.com/Jedras27/cyfra-suml/actions/workflows/deploy.yml) · [Uruchomienie lokalne](README.md)

Terraform tworzy infrastrukturę i wskazuje pierwszy obraz kontenera. Kolejne wersje aplikacji wdraża GitHub Actions. Polecenia PowerShell w tym dokumencie zakładają pracę w głównym katalogu repozytorium.

## Aktualizacja działającej aplikacji

Po zatwierdzeniu zmian na gałęzi `main` wystarczy wykonać `git push origin main`. Każdy push na tę gałąź, także zmiana samej dokumentacji, uruchamia [workflow Cyfra](.github/workflows/deploy.yml).

| Etap | Co sprawdza lub zmienia |
| --- | --- |
| `check` | Uruchamia testy jednostkowe w Pythonie 3.12 oraz sprawdza format i poprawność konfiguracji Terraform. |
| `image` | Buduje obraz Dockera, uruchamia kontener, sprawdza odpowiedź Streamlit i liczbę predykcji na zbiorze testowym. Publikuje obraz w GitHub Container Registry (GHCR) z pełnym SHA commitu jako tagiem. |
| `deploy` | Loguje się do Azure przez OIDC, aktualizuje obraz aplikacji i sprawdza publiczny adres `/_stcore/health`. |

Dla pull requestów workflow wykonuje testy i sprawdza obraz lokalnie na maszynie GitHub Actions. Publikacja i wdrożenie są dostępne po pushu na `main` lub ręcznym uruchomieniu na tej gałęzi. Bez zmiennej `AZURE_CLIENT_ID` workflow pomija etap `deploy`.

Zmiany w [infra/main.tf](infra/main.tf) wymagają osobnego przeglądu planu i zastosowania go przez operatora. Workflow nie wykonuje `terraform apply`. Pole `image` jest objęte regułą `ignore_changes`, dzięki czemu Terraform nie przywraca pierwszego obrazu przy zmianach infrastruktury.

## Weryfikacja wdrożenia

Poniższe polecenia pokazują ostatnie przebiegi, obraz najnowszej gotowej rewizji oraz odpowiedź serwera. Wymagają zalogowania do GitHuba i właściwej subskrypcji Azure.

```powershell
gh run list --workflow deploy.yml --branch main --limit 3
$rg = "rg-cyfra-suml"
$app = "cyfra"
$rev = az containerapp show -g $rg -n $app --query properties.latestReadyRevisionName -o tsv
az containerapp revision show -g $rg -n $app --revision $rev --query "properties.template.containers[0].image" -o tsv
$domain = az containerapp show -g $rg -n $app --query properties.configuration.ingress.fqdn -o tsv
Invoke-RestMethod -Uri "https://$domain/_stcore/health"
Start-Process "https://$domain"
```

Tag obrazu powinien odpowiadać SHA wdrożonego commitu. Jeśli lokalny katalog zawiera tę samą wersję, SHA można odczytać poleceniem `git rev-parse HEAD`.

Odpowiedź `ok` potwierdza dostępność serwera Streamlit. W przeglądarce warto dodatkowo wybrać przykład, narysować cyfrę, zmienić grubość kreski i wyczyścić pole. Po narysowaniu cyfry aplikacja powinna pokazać obraz 8 × 8, trzy głosy sąsiadów i wynik klasyfikacji.

## Konfiguracja Azure

| Zasób | Ustawienia |
| --- | --- |
| Grupa zasobów `rg-cyfra-suml` | `westeurope` |
| Środowisko `cyfra-env` | `austriaeast` |
| Aplikacja `cyfra` | Publiczny dostęp przez HTTPS, port kontenera 8501, 0,5 vCPU, 1 GiB pamięci, 0–1 replik |
| Tożsamość zarządzana `cyfra-deploy` | `austriaeast`, rola `Contributor` ograniczona do aplikacji `cyfra` |
| Poświadczenie federacyjne `github-main` | GitHub Actions dla gałęzi `main` repozytorium `Jedras27/cyfra-suml` |

Przy zerowej liczbie replik pierwsze żądanie po przerwie może trwać dłużej. Zasoby Azure mogą generować koszty.

## Pierwsze wdrożenie w nowym środowisku

Tę procedurę wykonuje się tylko przy tworzeniu infrastruktury. Do zarządzania istniejącym wdrożeniem potrzebny jest jego dotychczasowy stan Terraform.

### 1. Przygotowanie repozytorium i obrazu

Wymagane narzędzia to Git, GitHub CLI, Azure CLI i Terraform w wersji co najmniej 1.6. Workflow używa Terraform 1.12.2, a konfiguracja wymaga dostawcy AzureRM 4.35.0.

Przed wdrożeniem z innego repozytorium trzeba dostosować pole `subject` zasobu `azurerm_federated_identity_credential.github` do wartości `sub` wystawianej przez GitHub dla właściwego repozytorium i gałęzi. Obecna wartość zawiera identyfikatory właściciela i repozytorium. Zmiana samej zmiennej `TF_VAR_repo` wpływa na ścieżkę obrazu i nie zmienia zaufania OIDC.

Po zalogowaniu przez `gh auth login` należy wypchnąć kod do skonfigurowanego repozytorium na gałąź `main`. Po sukcesie etapu `image` trzeba sprawdzić w GitHub Packages, czy obraz ma tag odpowiadający lokalnemu `HEAD`. Konfiguracja zakłada publiczny obraz GHCR, ponieważ Azure pobiera go anonimowo.

### 2. Przygotowanie subskrypcji

Konto musi mieć uprawnienia do tworzenia zasobów i przypisywania ról. Przed utworzeniem zasobów należy sprawdzić dozwolone regiony i dostępny budżet.

```powershell
az login
az account show --query "{name:name,id:id}" -o table
az group exists --name rg-cyfra-suml
```

Jeżeli grupa już istnieje, przed kontynuacją trzeba ustalić, kto nią zarządza i gdzie znajduje się jej stan Terraform. Dla nowej instalacji oczekiwany wynik to `false`.

```powershell
foreach ($provider in "Microsoft.App","Microsoft.OperationalInsights","Microsoft.ManagedIdentity") {
    az provider register --namespace $provider --wait
    if ($LASTEXITCODE -ne 0) { throw "Nie udało się zarejestrować $provider" }
}
```

### 3. Utworzenie infrastruktury

W tej samej sesji PowerShell należy ustawić zmienne i przygotować plan. Wartość `TF_VAR_tag` musi wskazywać obraz dostępny w GHCR.

```powershell
$env:ARM_SUBSCRIPTION_ID = az account show --query id -o tsv
$env:TF_VAR_repo = gh repo view --json nameWithOwner -q .nameWithOwner
$env:TF_VAR_tag = git rev-parse HEAD
terraform "-chdir=infra" init
terraform "-chdir=infra" validate
terraform "-chdir=infra" plan -out "first.tfplan"
```

Dla pustego środowiska plan powinien utworzyć sześć zasobów. Przed zastosowaniem trzeba sprawdzić nazwy, regiony, obraz i zakres roli. Zastosowanie zapisanego planu nie wymaga dodatkowego potwierdzenia.

```powershell
terraform "-chdir=infra" apply "first.tfplan"
terraform "-chdir=infra" output -raw url
```

Stan jest przechowywany lokalnie w `infra/terraform.tfstate`. Należy zachować jego prywatną kopię. Pliki stanu i planów są wykluczone z Git. Po częściowo udanym wdrożeniu trzeba zachować stan, usunąć przyczynę błędu i wygenerować nowy plan.

### 4. Włączenie automatycznych wdrożeń

Po utworzeniu infrastruktury należy ustawić trzy zmienne repozytorium GitHub. Logowanie przez OIDC nie wymaga zapisywania hasła do Azure.

```powershell
gh variable set AZURE_TENANT_ID --body (terraform "-chdir=infra" output -raw AZURE_TENANT_ID)
gh variable set AZURE_SUBSCRIPTION_ID --body $env:ARM_SUBSCRIPTION_ID
gh variable set AZURE_CLIENT_ID --body (terraform "-chdir=infra" output -raw AZURE_CLIENT_ID)
gh workflow run deploy.yml --ref main
```

Po zakończeniu przebiegu należy sprawdzić wynik wszystkich trzech etapów i wykonać weryfikację opisaną powyżej.

## Diagnostyka

| Objaw | Co sprawdzić |
| --- | --- |
| GHCR zwraca `denied` przy publikacji | W ustawieniach pakietu w sekcji **Manage Actions access** sprawdzić prawo zapisu dla repozytorium oraz uprawnienie `packages: write` zadania `image`. |
| Azure nie pobiera obrazu | Sprawdzić widoczność pakietu, nazwę obrazu i pełny tag SHA. |
| Azure zwraca `RequestDisallowedByAzure` | Porównać region odrzuconego zasobu z listą dozwolonych regionów subskrypcji. |
| Logowanie kończy się błędem `AADSTS700213` | Porównać wartość `subject` z logu logowania z konfiguracją `github-main`, w tym identyfikatory, wielkość liter i gałąź. |
| Serwer odpowiada, ale aplikacja nie działa poprawnie | Sprawdzić obraz gotowej rewizji oraz logi kontenera w Azure Container Apps. |

## Wycofanie zmian i usunięcie środowiska

Aby wycofać błędną zmianę aplikacji, można użyć `git revert` z identyfikatorem commitu i wypchnąć nowy commit na `main`. Workflow zbuduje i wdroży nowy obraz.

Przed trwałym usunięciem środowiska należy wyłączyć automatyczne wdrożenia przez usunięcie zmiennej `AZURE_CLIENT_ID`, sprawdzić subskrypcję i przywrócić właściwy stan Terraform. Polecenie `terraform "-chdir=infra" plan -destroy` pozwala przejrzeć zakres operacji. Po weryfikacji można wykonać `terraform "-chdir=infra" destroy`. Usunięcie grupy zasobów obejmuje również zasoby dodane do niej poza Terraform.

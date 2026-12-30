# Od lokalnego projektu do publicznego adresu

Poniższe polecenia wykonuj w PowerShell w katalogu repozytorium. Użyj własnego konta GitHub i aktywnej subskrypcji Azure z prawem tworzenia zasobów i nadawania ról (np. Owner). Zasoby mogą generować koszty. Sprawdź saldo, region i ustaw alert budżetu. Skalowanie 0–1 ogranicza liczbę instancji, ale nie gwarantuje zerowego rachunku.

## 1. Narzędzia

Potrzebujesz Git, GitHub CLI, Azure CLI i Terraform. Docker i Python są opcjonalne przy publikacji z GitHub Actions. Jeżeli narzędzi brakuje, zainstaluj brakujące pozycje i otwórz PowerShell ponownie.

```powershell
winget install --id Git.Git -e
winget install --id GitHub.cli -e
winget install --id Microsoft.AzureCLI -e
winget install --id Hashicorp.Terraform -e
```

## 2. Repozytorium i pierwszy obraz

Zacznij od lokalnego repozytorium z gałęzią main. Upewnij się, że nie ma w nim prywatnych danych i uczelnia pozwala na publiczny kod. Polecenie publikuje kod i historię. Jeżeli repozytorium już istnieje, pomiń tworzenie i wykonaj git push na main do własnego origin.

```powershell
gh auth login --web --git-protocol https
gh auth setup-git
git status
gh repo create cyfra-suml --public --source=. --remote=origin --push
gh repo view --web
```

W zakładce Actions otwórz najnowszy przebieg Cyfra. Poczekaj na zielone check i image. Przy pierwszym uruchomieniu deploy będzie pominięty. Jeśli brakuje przebiegu, sprawdź, czy Actions są włączone i użyj Run workflow na main.

Na GitHubie otwórz profil → Packages → cyfra-suml → Package settings → Change visibility → Public. Publiczność obrazu ustawiasz oddzielnie od repozytorium. Azure będzie pobierać go anonimowo. Sprawdź, czy pakiet zawiera tag z git rev-parse HEAD. Jeśli zmieniłeś kod, najpierw go zatwierdź i wypchnij, a potem poczekaj na publikację nowego obrazu.

## 3. Infrastruktura Azure

```powershell
az login
az account show --query "{name:name,id:id}" -o table
```

Sprawdź subskrypcję. W razie potrzeby wybierz ją przez az account set --subscription "ID". Użyj pustej nazwy grupy zasobów w swojej subskrypcji, czyli sprawdź, czy poniższe polecenie zwraca false. Jeśli grupa już istnieje i nie jest zarządzana przez ten projekt, zatrzymaj się, aby uniknąć kolizji.

```powershell
az group exists --name rg-cyfra-suml
```

W tej samej sesji wykonaj poniższe polecenia. Rejestracja usług może potrwać kilka minut. W przypadku błędu zatrzymaj się na danym kroku.

```powershell
foreach ($p in "Microsoft.App","Microsoft.OperationalInsights","Microsoft.ManagedIdentity") {
    az provider register --namespace $p --wait
}
$env:ARM_SUBSCRIPTION_ID = az account show --query id -o tsv
$env:TF_VAR_repo = gh repo view --json nameWithOwner -q .nameWithOwner
$env:TF_VAR_tag = git rev-parse HEAD
terraform -chdir=infra init
terraform -chdir=infra validate
terraform -chdir=infra plan -out=first.tfplan
```

Przejrzyj plan. Przy pierwszym uruchomieniu powinno być 6 zasobów do utworzenia i 0 do usunięcia. Domyślny region to westeurope. Jeżeli polityka uczelni ogranicza regiony, zmień location w infra/main.tf na dozwolony region z obsługą Container Apps i powtórz plan. Poniższe polecenie stosuje zapisany plan bez dalszego pytania o zgodę.

```powershell
terraform -chdir=infra apply first.tfplan
$url = terraform -chdir=infra output -raw url
Start-Process $url
```

Zachowaj prywatną kopię infra/terraform.tfstate w bezpiecznym miejscu. Nie dodawaj stanu ani planu do Git. Przy kolejnym uruchomieniu użyj tego samego katalogu i stanu. Po błędzie apply napraw przyczynę i wygeneruj nowy plan. Nie kasuj stanu.

## 4. Włączenie automatycznych wdrożeń

Terraform skonfigurował tożsamość z rolą Contributor ograniczoną do tej aplikacji oraz zaufaniem do gałęzi main w konkretnym repozytorium. Logowanie działa przez OIDC, bez długoterminowego hasła. W tym workflow identyfikatory są zmiennymi repozytorium (Variables).

```powershell
gh variable set AZURE_TENANT_ID --body (terraform -chdir=infra output -raw AZURE_TENANT_ID)
gh variable set AZURE_SUBSCRIPTION_ID --body $env:ARM_SUBSCRIPTION_ID
gh variable set AZURE_CLIENT_ID --body (terraform -chdir=infra output -raw AZURE_CLIENT_ID)
```

Dodaj w README adres aplikacji i wykonaj własną zmianę, np. doprecyzuj instrukcję rysowania w app.py. Przed zatwierdzeniem skonfiguruj git config user.name i git config user.email swoimi danymi, jeśli jeszcze tego nie zrobiłeś.

```powershell
git add README.md app.py
git commit -m "Dodaj adres aplikacji i doprecyzuj instrukcję"
git push origin main
gh run list --limit 3
```

Otwórz Actions. Teraz wszystkie trzy zadania powinny być zielone. Sprawdź, czy zmiana pojawiła się w aplikacji oraz czy wdrożony tag odpowiada commitowi.

```powershell
git rev-parse HEAD
az containerapp show -g rg-cyfra-suml -n cyfra --query "properties.template.containers[0].image" -o tsv
gh repo view --json url -q .url
terraform -chdir=infra output -raw url
```

Ostatnie dwa wyniki to linki do maila. Otwórz oba w oknie prywatnym. Sprawdź próbki 1 i 52 oraz rysowanie i czyszczenie. Pierwsze otwarcie po przerwie może potrwać dłużej.

## 5. Diagnostyka i zakończenie

- Brak obrazu lub 401 przy pobieraniu w Azure oznacza, że warto sprawdzić widoczność pakietu i zgodność tagu.
- Przy 403 sprawdź uprawnienia do nadawania ról, właściwą subskrypcję i polityki uczelni. Po utworzeniu roli poczekaj kilka minut i ponów nieudane zadanie.
- Jeśli deploy jest pomijany, sprawdź zmienną AZURE_CLIENT_ID i gałąź main. Przy błędzie OIDC sprawdź dokładną pisownię właściciela i nazwy repo.
- Przy awarii aplikacji sprawdź w Azure Container Apps widok Revisions i Log stream. Zielony health check nie gwarantuje poprawności interfejsu.
- Aby cofnąć wadliwą zmianę kodu, użyj git revert z identyfikatorem commitu i git push. Zmiany infrastruktury wymagają osobnego terraform plan i apply.

Po zaliczeniu, kiedy link nie będzie już potrzebny, usuń zmienną przez gh variable delete AZURE_CLIENT_ID. Zaloguj się do właściwej subskrypcji, ustaw ponownie trzy zmienne środowiskowe z kroku 3 i z zachowanym stanem wykonaj terraform -chdir=infra destroy. Sprawdź listę zasobów przed potwierdzeniem. Usunięcie grupy usuwa też inne zasoby, które ktoś mógł do niej dodać.

[GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) · [Logowanie Azure z OIDC](https://learn.microsoft.com/en-us/azure/developer/github/connect-from-azure-openid-connect)

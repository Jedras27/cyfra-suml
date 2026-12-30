terraform {
  required_version = ">= 1.6"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "= 4.35.0"
    }
  }
}

provider "azurerm" {
  features {}
  resource_provider_registrations = "none"
}

variable "repo" {
  description = "GitHub owner/repo with original case"
  type        = string
}

variable "tag" {
  description = "Git commit SHA of the first image"
  type        = string
}

resource "azurerm_resource_group" "rg" {
  name     = "rg-cyfra-suml"
  location = "westeurope"
}

resource "azurerm_container_app_environment" "env" {
  name                = "cyfra-env"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
}

resource "azurerm_container_app" "app" {
  name                         = "cyfra"
  container_app_environment_id = azurerm_container_app_environment.env.id
  resource_group_name          = azurerm_resource_group.rg.name
  revision_mode                = "Single"

  template {
    min_replicas = 0
    max_replicas = 1
    container {
      name   = "cyfra"
      image  = "ghcr.io/${lower(var.repo)}:${var.tag}"
      cpu    = 0.5
      memory = "1Gi"
    }
  }
  ingress {
    external_enabled = true
    target_port      = 8501
    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  # After initial creation GitHub Actions manages the image.
  lifecycle {
    ignore_changes = [template[0].container[0].image]
  }
}

resource "azurerm_user_assigned_identity" "cd" {
  name                = "cyfra-deploy"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
}

resource "azurerm_federated_identity_credential" "github" {
  name                = "github-main"
  resource_group_name = azurerm_resource_group.rg.name
  parent_id           = azurerm_user_assigned_identity.cd.id
  issuer              = "https://token.actions.githubusercontent.com"
  audience            = ["api://AzureADTokenExchange"]
  subject             = "repo:${var.repo}:ref:refs/heads/main"
}

resource "azurerm_role_assignment" "deploy" {
  scope                            = azurerm_container_app.app.id
  role_definition_name             = "Contributor"
  principal_id                     = azurerm_user_assigned_identity.cd.principal_id
  skip_service_principal_aad_check = true
}

output "url" {
  value = "https://${azurerm_container_app.app.ingress[0].fqdn}"
}
output "AZURE_CLIENT_ID" {
  value = azurerm_user_assigned_identity.cd.client_id
}
output "AZURE_TENANT_ID" {
  value = azurerm_user_assigned_identity.cd.tenant_id
}

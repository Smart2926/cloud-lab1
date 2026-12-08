terraform {
  required_version = ">= 1.4"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.66.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

provider "azurerm" {
  features {}
}

resource "random_id" "suffix" {
  byte_length = 4
}

resource "random_password" "api_key" {
  length  = 48
  special = false
}

resource "azurerm_resource_group" "lab3" {
  name     = "rg-iot-lab3"
  location = var.location
}

resource "azurerm_storage_account" "storage" {
  name                     = "iotlab3${random_id.suffix.hex}"
  resource_group_name      = azurerm_resource_group.lab3.name
  location                 = var.location
  account_tier             = "Standard"
  account_replication_type = "LRS"

  allow_nested_items_to_be_public = false
}

resource "azurerm_storage_container" "deployment" {
  name                  = "functions"
  storage_account_id    = azurerm_storage_account.storage.id
  container_access_type = "private"
}

resource "azurerm_servicebus_namespace" "bus" {
  name                = "iotbus-${random_id.suffix.hex}"
  resource_group_name = azurerm_resource_group.lab3.name
  location            = var.location
  sku                 = "Basic"
}

resource "azurerm_servicebus_queue" "queue" {
  name               = "measurements"
  namespace_id       = azurerm_servicebus_namespace.bus.id
  max_delivery_count = 3
}

resource "azurerm_servicebus_namespace_authorization_rule" "functions" {
  name         = "functions-access"
  namespace_id = azurerm_servicebus_namespace.bus.id

  listen = true
  send   = true
  manage = false
}

resource "azurerm_service_plan" "plan" {
  name                = "iot-functions-plan"
  resource_group_name = azurerm_resource_group.lab3.name
  location            = var.location
  os_type             = "Linux"
  sku_name            = "FC1"
}

resource "azurerm_log_analytics_workspace" "logs" {
  name                = "iot-logs-${random_id.suffix.hex}"
  location            = var.location
  resource_group_name = azurerm_resource_group.lab3.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
}

resource "azurerm_application_insights" "insights" {
  name                = "iot-insights-${random_id.suffix.hex}"
  location            = var.location
  resource_group_name = azurerm_resource_group.lab3.name
  application_type    = "web"

  workspace_id = azurerm_log_analytics_workspace.logs.id
}

resource "azurerm_function_app_flex_consumption" "app" {
  name                = "iot-func-${random_id.suffix.hex}"
  resource_group_name = azurerm_resource_group.lab3.name
  location            = var.location
  service_plan_id     = azurerm_service_plan.plan.id

  storage_container_type      = "blobContainer"
  storage_container_endpoint  = "${azurerm_storage_account.storage.primary_blob_endpoint}${azurerm_storage_container.deployment.name}"
  storage_authentication_type = "StorageAccountConnectionString"
  storage_access_key          = azurerm_storage_account.storage.primary_access_key
  virtual_network_subnet_id   = azurerm_subnet.functions.id

  runtime_name           = "python"
  runtime_version        = "3.12"
  maximum_instance_count = 40
  instance_memory_in_mb  = 512

  https_only = true

  app_settings = {
    API_KEY = random_password.api_key.result

    SERVICE_BUS_CONNECTION = azurerm_servicebus_namespace_authorization_rule.functions.primary_connection_string

    APPLICATIONINSIGHTS_CONNECTION_STRING = azurerm_application_insights.insights.connection_string

    PG_HOST           = azurerm_postgresql_flexible_server.db.fqdn
    PG_DATABASE       = azurerm_postgresql_flexible_server_database.iot.name
    PG_USER           = azurerm_postgresql_flexible_server.db.administrator_login
    PG_PASSWORD       = random_password.db_password.result
    COSMOS_ENDPOINT   = azurerm_cosmosdb_account.telemetry.endpoint
    COSMOS_KEY        = azurerm_cosmosdb_account.telemetry.primary_key
    COSMOS_DATABASE   = azurerm_cosmosdb_sql_database.raw.name
    COSMOS_CONTAINER  = azurerm_cosmosdb_sql_container.raw.name
    BLOB_ACCOUNT_NAME = azurerm_storage_account.camera.name
    BLOB_ACCOUNT_KEY  = azurerm_storage_account.camera.primary_access_key
    BLOB_ENDPOINT     = azurerm_storage_account.camera.primary_blob_endpoint
    BLOB_CONTAINER    = azurerm_storage_container.camera.name
  }

  site_config {}

  depends_on = [
    azurerm_servicebus_queue.queue
  ]
}
resource "azurerm_cosmosdb_account" "telemetry" {
  name                = "iotcosmos-${random_id.suffix.hex}"
  location            = azurerm_postgresql_flexible_server.db.location
  resource_group_name = azurerm_postgresql_flexible_server.db.resource_group_name
  offer_type          = "Standard"
  kind                = "GlobalDocumentDB"
  free_tier_enabled   = true

  consistency_policy {
    consistency_level = "Session"
  }

  geo_location {
    location          = azurerm_postgresql_flexible_server.db.location
    failover_priority = 0
  }
}

resource "azurerm_cosmosdb_sql_database" "raw" {
  name                = "iot_raw"
  resource_group_name = azurerm_cosmosdb_account.telemetry.resource_group_name
  account_name        = azurerm_cosmosdb_account.telemetry.name
}

resource "azurerm_cosmosdb_sql_container" "raw" {
  name                = "measurements_raw"
  resource_group_name = azurerm_cosmosdb_account.telemetry.resource_group_name
  account_name        = azurerm_cosmosdb_account.telemetry.name
  database_name       = azurerm_cosmosdb_sql_database.raw.name

  partition_key_paths = ["/sensor_id"]
  throughput          = 1000

  indexing_policy {
    indexing_mode = "consistent"

    included_path {
      path = "/*"
    }
  }
}
resource "azurerm_storage_account" "camera" {
  name                = "iotcam${random_id.suffix.hex}"
  resource_group_name = azurerm_postgresql_flexible_server.db.resource_group_name
  location            = azurerm_postgresql_flexible_server.db.location

  account_tier             = "Standard"
  account_replication_type = "LRS"
  account_kind             = "StorageV2"

  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = true
}

resource "azurerm_storage_container" "camera" {
  name                  = "camera-images"
  storage_account_id    = azurerm_storage_account.camera.id
  container_access_type = "private"
}
resource "azurerm_virtual_network" "iot" {
  name                = "vnet-iot-lab3"
  resource_group_name = azurerm_resource_group.lab3.name
  location            = var.location
  address_space       = ["10.30.0.0/16"]
}

resource "azurerm_subnet" "functions" {
  name                 = "functions-subnet"
  resource_group_name  = azurerm_resource_group.lab3.name
  virtual_network_name = azurerm_virtual_network.iot.name
  address_prefixes     = ["10.30.1.0/26"]

  delegation {
    name = "functions-delegation"

    service_delegation {
      name = "Microsoft.App/environments"

      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action"
      ]
    }
  }
}

resource "azurerm_subnet" "database" {
  name                 = "database-subnet"
  resource_group_name  = azurerm_resource_group.lab3.name
  virtual_network_name = azurerm_virtual_network.iot.name
  address_prefixes     = ["10.30.2.0/24"]

  delegation {
    name = "postgresql-delegation"

    service_delegation {
      name = "Microsoft.DBforPostgreSQL/flexibleServers"

      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action"
      ]
    }
  }
}

resource "azurerm_private_dns_zone" "postgres" {
  name                = "iotlab3-${random_id.suffix.hex}.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.lab3.name
}

resource "azurerm_private_dns_zone_virtual_network_link" "postgres" {
  name                  = "iot-postgres-link"
  resource_group_name   = azurerm_resource_group.lab3.name
  private_dns_zone_name = azurerm_private_dns_zone.postgres.name
  virtual_network_id    = azurerm_virtual_network.iot.id
}

resource "random_password" "db_password" {
  length      = 32
  special     = false
  min_upper   = 1
  min_lower   = 1
  min_numeric = 1
}

resource "azurerm_postgresql_flexible_server" "db" {
  name                = "iotpg-${random_id.suffix.hex}"
  resource_group_name = azurerm_resource_group.lab3.name
  location            = var.location

  version = "16"

  administrator_login    = "iotadmin"
  administrator_password = random_password.db_password.result

  sku_name   = "B_Standard_B1ms"
  storage_mb = 32768

  backup_retention_days = 7

  delegated_subnet_id           = azurerm_subnet.database.id
  private_dns_zone_id           = azurerm_private_dns_zone.postgres.id
  public_network_access_enabled = false

  depends_on = [
    azurerm_private_dns_zone_virtual_network_link.postgres
  ]

  lifecycle {
    ignore_changes = [
      zone
    ]
  }
}

resource "azurerm_postgresql_flexible_server_database" "iot" {
  name      = "iot_lab3"
  server_id = azurerm_postgresql_flexible_server.db.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}
resource "azurerm_subnet" "private_endpoint" {
  name                 = "subnet-private-endpoint"
  resource_group_name  = azurerm_resource_group.lab.name
  virtual_network_name = azurerm_virtual_network.lab.name

  address_prefixes = ["10.40.3.0/27"]

  private_endpoint_network_policies = "Disabled"
}

resource "azurerm_private_dns_zone" "containerapps" {
  name                = azurerm_container_app_environment.music.default_domain
  resource_group_name = azurerm_resource_group.lab.name
}

resource "azurerm_private_dns_zone_virtual_network_link" "containerapps" {
  name                 = "containerapps-vnet-link"
  private_dns_zone_id  = azurerm_private_dns_zone.containerapps.id
  virtual_network_id   = azurerm_virtual_network.lab.id
  registration_enabled = false
}

resource "azurerm_private_dns_a_record" "containerapps" {
  name                = "*"
  private_dns_zone_id = azurerm_private_dns_zone.containerapps.id
  ttl                 = 300

  records = [
    azurerm_container_app_environment.music.static_ip_address
  ]
}

output "gateway_public_ip" {
  value = azurerm_public_ip.gateway_new.ip_address
}

output "gateway_url" {
  value = "http://${azurerm_public_ip.gateway_new.ip_address}"
}
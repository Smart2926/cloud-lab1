resource "azurerm_virtual_network" "gateway_new" {
  name                = "vnet-music-gateway-new"
  location            = "polandcentral"
  resource_group_name = azurerm_resource_group.lab.name
  address_space       = ["10.50.0.0/16"]
}

resource "azurerm_subnet" "gateway_new" {
  name                 = "subnet-appgateway"
  resource_group_name  = azurerm_resource_group.lab.name
  virtual_network_name = azurerm_virtual_network.gateway_new.name
  address_prefixes     = ["10.50.4.0/24"]
}

resource "azurerm_virtual_network_peering" "gateway_to_lab" {
  name                      = "gateway-to-lab"
  resource_group_name       = azurerm_resource_group.lab.name
  virtual_network_name      = azurerm_virtual_network.gateway_new.name
  remote_virtual_network_id = azurerm_virtual_network.lab.id

  allow_virtual_network_access = true
}

resource "azurerm_virtual_network_peering" "lab_to_gateway" {
  name                      = "lab-to-gateway"
  resource_group_name       = azurerm_resource_group.lab.name
  virtual_network_name      = azurerm_virtual_network.lab.name
  remote_virtual_network_id = azurerm_virtual_network.gateway_new.id

  allow_virtual_network_access = true
}

resource "azurerm_private_dns_zone_virtual_network_link" "gateway_new" {
  name                 = "containerapps-gateway-new-link"
  private_dns_zone_id  = azurerm_private_dns_zone.containerapps.id
  virtual_network_id   = azurerm_virtual_network.gateway_new.id
  registration_enabled = false
}

resource "azurerm_public_ip" "gateway_new" {
  name                = "pip-music-appgateway-new"
  location            = azurerm_virtual_network.gateway_new.location
  resource_group_name = azurerm_resource_group.lab.name

  allocation_method = "Static"
  sku               = "Standard"
}
resource "azurerm_application_gateway" "music_new" {
  name                = "agw-music-lab1-new"
  location            = azurerm_virtual_network.gateway_new.location
  resource_group_name = azurerm_resource_group.lab.name

  sku {
    name     = "Standard_v2"
    tier     = "Standard_v2"
    capacity = 1
  }

  gateway_ip_configuration {
    name      = "gateway-ip-config"
    subnet_id = azurerm_subnet.gateway_new.id
  }

  frontend_ip_configuration {
    name                 = "public-frontend"
    public_ip_address_id = azurerm_public_ip.gateway_new.id
  }

  frontend_port {
    name = "http-port"
    port = 80
  }

  backend_address_pool {
    name = "music-api-backend"

    fqdns = [
      azurerm_container_app.music.ingress[0].fqdn
    ]
  }

  backend_http_settings {
    name                  = "music-api-https"
    cookie_based_affinity = "Disabled"

    port     = 443
    protocol = "Https"

    host_name = azurerm_container_app.music.ingress[0].fqdn

    request_timeout = 60
    probe_name      = "music-health-probe"
  }

  probe {
    name     = "music-health-probe"
    protocol = "Https"
    path     = "/health"

    host = azurerm_container_app.music.ingress[0].fqdn

    interval            = 30
    timeout             = 30
    unhealthy_threshold = 3

    match {
      status_code = ["200"]
    }
  }

  http_listener {
    name                           = "music-http-listener"
    frontend_ip_configuration_name = "public-frontend"
    frontend_port_name             = "http-port"
    protocol                       = "Http"
  }

  request_routing_rule {
    name                       = "music-routing-rule"
    rule_type                  = "Basic"
    http_listener_name         = "music-http-listener"
    backend_address_pool_name  = "music-api-backend"
    backend_http_settings_name = "music-api-https"
    priority                   = 100
  }

  depends_on = [
    azurerm_virtual_network_peering.gateway_to_lab,
    azurerm_virtual_network_peering.lab_to_gateway,
    azurerm_private_dns_zone_virtual_network_link.gateway_new,
    azurerm_private_dns_a_record.containerapps
  ]
}

output "gateway_new_url" {
  value = "http://${azurerm_public_ip.gateway_new.ip_address}"
}
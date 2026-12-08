output "function_app_name" {
  value = azurerm_function_app_flex_consumption.app.name
}

output "ingest_url" {
  value = "https://${azurerm_function_app_flex_consumption.app.default_hostname}/measurements"
}

output "resource_group" {
  value = azurerm_resource_group.lab3.name
}

output "service_bus_namespace" {
  value = azurerm_servicebus_namespace.bus.name
}

output "api_key" {
  value     = random_password.api_key.result
  sensitive = true
}
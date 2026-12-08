resource "terraform_data" "deploy_functions" {
  triggers_replace = [
    azurerm_function_app_flex_consumption.app.id,
    filesha256("${path.module}/../functions/requirements.txt"),
    filesha256("${path.module}/../functions/host.json"),
    sha256(join("", [
      for f in sort(tolist(fileset("${path.module}/../functions", "*.py"))) :
      filesha256("${path.module}/../functions/${f}")
    ]))
  ]

  provisioner "local-exec" {
    working_dir = abspath("${path.module}/../functions")

    interpreter = [
      "PowerShell",
      "-NoProfile",
      "-Command"
    ]

    command = "func azure functionapp publish ${azurerm_function_app_flex_consumption.app.name} --python; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }"
  }
}
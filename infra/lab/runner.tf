locals {
  fixture_permissions = toset([
    "iaas.project.get", "iaas.request.get", "iaas.quota.get",
    "iaas.machine-type.get", "iaas.machine-type.list",
    "iaas.volume-performance-class.get", "iaas.volume-performance-class.list",
    "iaas.image.create", "iaas.image.get", "iaas.image.list", "iaas.image.update", "iaas.image.delete",
    "iaas.network.create", "iaas.network.get", "iaas.network.list", "iaas.network.delete",
    "iaas.nic.create", "iaas.nic.get", "iaas.nic.list", "iaas.nic.update", "iaas.nic.delete",
    "iaas.security-group.create", "iaas.security-group.get", "iaas.security-group.list", "iaas.security-group.delete",
    "iaas.security-group.rule.create", "iaas.security-group.rule.get", "iaas.security-group.rule.list", "iaas.security-group.rule.delete",
    "iaas.public-ip.create", "iaas.public-ip.get", "iaas.public-ip.list", "iaas.public-ip.update", "iaas.public-ip.delete",
    "iaas.volume.create", "iaas.volume.get", "iaas.volume.list", "iaas.volume.delete",
    "iaas.server.create", "iaas.server.get", "iaas.server.list", "iaas.server.delete",
    "iaas.server.console-url.get", "iaas.server.nic.list", "iaas.server.volume.list", "iaas.server.volume.get",
    "iaas.server.metadata.get", "iaas.server.service-account.list",
  ])
}

resource "stackit_service_account" "runner" {
  for_each   = stackit_resourcemanager_project.lab
  project_id = each.value.project_id
  name       = "opnrunner${each.key}"
}

resource "stackit_authorization_project_custom_role" "runner" {
  for_each    = stackit_resourcemanager_project.lab
  resource_id = each.value.project_id
  name        = "opnrunner${each.key}"
  description = "Disposable OPNsense ${each.key} qualification resources"
  permissions = setunion(local.fixture_permissions, each.key == "ha" ? ["iaas.server.stop", "iaas.server.start"] : [])
}

resource "stackit_authorization_project_role_assignment" "runner" {
  for_each    = stackit_resourcemanager_project.lab
  resource_id = each.value.project_id
  role        = stackit_authorization_project_custom_role.runner[each.key].name
  subject     = stackit_service_account.runner[each.key].email
}

output "runner_emails" {
  value = { for key, account in stackit_service_account.runner : key => account.email }
}

variable "github_federation" {
  description = "Reviewed private GitHub repository and immutable subject prefix. Omit for local-only labs."
  type = object({
    repository     = string
    subject_prefix = string
  })
  default = null
  validation {
    condition = var.github_federation == null ? true : (
      can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_federation.repository)) &&
      can(regex("^repo:[A-Za-z0-9_.-]+@[0-9]+/[A-Za-z0-9_.-]+@[0-9]+$", var.github_federation.subject_prefix)) &&
      replace(trimprefix(var.github_federation.subject_prefix, "repo:"), "/@[0-9]+/", "") == var.github_federation.repository
    )
    error_message = "Use the repository name and matching immutable GitHub subject prefix."
  }
}

resource "stackit_service_account_federated_identity_provider" "runner" {
  for_each              = var.github_federation == null ? {} : stackit_service_account.runner
  project_id            = each.value.project_id
  service_account_email = each.value.email
  name                  = "opnsense-lab-${each.key}"
  issuer                = "https://token.actions.githubusercontent.com"
  assertions = [
    for item, value in {
      aud                = "sts.accounts.stackit.cloud"
      sub                = "${var.github_federation.subject_prefix}:environment:${each.key == "ha" ? "opnsense-lab-ha" : "opnsense-lab"}"
      workflow_ref       = "${var.github_federation.repository}/.github/workflows/live.yml@refs/heads/main"
      event_name         = "workflow_dispatch"
      runner_environment = "github-hosted"
    } : { item = item, operator = "equals", value = value }
  ]
}

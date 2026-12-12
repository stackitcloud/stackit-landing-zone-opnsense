terraform {
  required_version = "= 1.12.6"
  required_providers {
    stackit = {
      source  = "stackitcloud/stackit"
      version = "= 0.124.0"
    }
  }
}

provider "stackit" {
  default_region = "eu01"
  experiments    = ["iam"]
}

variable "organization_id" {
  type        = string
  description = "Parent organization of the persistent OPNsense test folder."
  nullable    = false
  validation {
    condition     = can(regex("^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$", var.organization_id))
    error_message = "Use an organization UUID."
  }
}

variable "owner_email" {
  type        = string
  description = "Initial owner of the dedicated folder and both test projects."
  nullable    = false
}

resource "stackit_resourcemanager_folder" "lab" {
  name                = "OPNSense"
  parent_container_id = var.organization_id
  owner_email         = var.owner_email

  lifecycle {
    prevent_destroy = true
    ignore_changes  = [labels]
  }
}

resource "stackit_resourcemanager_project" "lab" {
  for_each            = toset(["single", "ha"])
  name                = "opnsense-test-${each.key}"
  parent_container_id = stackit_resourcemanager_folder.lab.container_id
  owner_email         = var.owner_email
  labels = {
    managed_by = "opentofu"
    purpose    = "opnsense-qualification"
    topology   = each.key
  }

  lifecycle {
    prevent_destroy = true
  }
}

output "project_ids" {
  value = { for k, project in stackit_resourcemanager_project.lab : k => project.project_id }
}

output "folder_id" {
  value = stackit_resourcemanager_folder.lab.folder_id
}

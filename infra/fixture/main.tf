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
  default_region        = "eu01"
  enable_beta_resources = true
}


variable "project_id" { type = string }
variable "topology" {
  type = string
  validation {
    condition     = contains(["single", "ha"], var.topology)
    error_message = "Choose single or ha."
  }
}
variable "client_cidr" {
  type = string
  validation {
    condition     = can(cidrnetmask(var.client_cidr)) && endswith(var.client_cidr, "/32")
    error_message = "Use an individual IPv4 address."
  }
}
variable "image_path" { type = string }

locals {
  name  = "opnsense-qualification-${var.topology}"
  nodes = var.topology == "ha" ? 2 : 1
}

resource "stackit_image" "test" {
  project_id      = var.project_id
  name            = local.name
  local_file_path = var.image_path
  disk_format     = "qcow2"
  min_disk_size   = 16
  min_ram         = 2
  config          = { uefi = false }
}
resource "stackit_network" "wan" {
  project_id  = var.project_id
  name        = "wan"
  ipv4_prefix = "10.98.16.0/27"
  routed      = true
}
resource "stackit_network" "lan" {
  project_id  = var.project_id
  name        = "lan"
  ipv4_prefix = "10.98.17.0/27"
  routed      = false
}
resource "stackit_security_group" "admin" {
  project_id = var.project_id
  name       = "private-bootstrap"
  stateful   = true
}
resource "stackit_security_group_rule" "https" {
  project_id        = var.project_id
  security_group_id = stackit_security_group.admin.security_group_id
  direction         = "ingress"
  ether_type        = "IPv4"
  ip_range          = var.client_cidr
  protocol          = { name = "tcp" }
  port_range        = { min = 443, max = 443 }
}
resource "stackit_network_interface" "wan" {
  count              = local.nodes
  project_id         = var.project_id
  name               = "wan-${count.index}"
  network_id         = stackit_network.wan.network_id
  ipv4               = cidrhost("10.98.16.0/27", 4 + count.index)
  security           = true
  security_group_ids = [stackit_security_group.admin.security_group_id]
}
resource "stackit_network_interface" "lan" {
  count      = local.nodes
  project_id = var.project_id
  name       = "lan-${count.index}"
  network_id = stackit_network.lan.network_id
  ipv4       = cidrhost("10.98.17.0/27", 4 + count.index)
  security   = false
}
resource "stackit_public_ip" "test" {
  count                = local.nodes
  project_id           = var.project_id
  network_interface_id = stackit_network_interface.wan[count.index].network_interface_id
}
resource "stackit_volume" "test" {
  count             = local.nodes
  project_id        = var.project_id
  name              = "${local.name}-${count.index}"
  availability_zone = count.index == 0 ? "eu01-m" : "eu01-1"
  size              = 16
  performance_class = "storage_premium_perf4"
  source            = { id = stackit_image.test.image_id, type = "image" }
}
resource "stackit_server" "test" {
  count              = local.nodes
  project_id         = var.project_id
  name               = "${local.name}-${count.index}"
  boot_volume        = { source_type = "volume", source_id = stackit_volume.test[count.index].volume_id }
  availability_zone  = count.index == 0 ? "eu01-m" : "eu01-1"
  machine_type       = "c1.2"
  network_interfaces = [stackit_network_interface.wan[count.index].network_interface_id, stackit_network_interface.lan[count.index].network_interface_id]
  depends_on         = [stackit_security_group_rule.https]
}
output "fixture" {
  value = { project = var.project_id, servers = stackit_server.test[*].server_id, public_ips = stackit_public_ip.test[*].ip }
}

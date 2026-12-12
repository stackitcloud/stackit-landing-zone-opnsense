mock_provider "stackit" {
  mock_resource "stackit_security_group" {
    defaults = { security_group_id = "22222222-1111-4111-8111-111111111111" }
  }
  mock_resource "stackit_network" {
    defaults = { network_id = "33333333-1111-4111-8111-111111111111" }
  }
  mock_resource "stackit_network_interface" {
    defaults = { network_interface_id = "44444444-1111-4111-8111-111111111111" }
  }
  mock_resource "stackit_volume" {
    defaults = { volume_id = "55555555-1111-4111-8111-111111111111" }
  }
  mock_resource "stackit_image" {
    defaults = { image_id = "66666666-1111-4111-8111-111111111111" }
  }
}

variables {
  project_id  = "11111111-1111-4111-8111-111111111111"
  image_path  = "main.tf"
  client_cidr = "192.0.2.11/32"
  topology    = "single"
}

run "single" {
  command = plan
  assert {
    condition = (
      length(stackit_server.test) == 1 &&
      length(stackit_public_ip.test) == 1 &&
      stackit_network_interface.wan[0].security &&
      stackit_security_group_rule.https.ip_range == var.client_cidr &&
      stackit_security_group_rule.https.port_range.min == 443 &&
      stackit_security_group_rule.https.port_range.max == 443
    )
    error_message = "Single requires one node with restricted management access."
  }
}

run "ha" {
  command = plan
  variables {
    topology = "ha"
  }
  assert {
    condition = (
      length(stackit_server.test) == 2 &&
      length(distinct(stackit_server.test[*].availability_zone)) == 2 &&
      length(stackit_public_ip.test) == 2 &&
      alltrue(stackit_network_interface.wan[*].security) &&
      !stackit_network.lan.routed
    )
    error_message = "HA requires two zones and an isolated LAN."
  }
}

run "reject_broad_access" {
  command = plan
  variables {
    client_cidr = "0.0.0.0/0"
  }
  expect_failures = [var.client_cidr]
}

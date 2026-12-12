mock_provider "stackit" {}

run "topology_isolation" {
  command = plan
  variables {
    organization_id = "11111111-1111-4111-8111-111111111111"
    owner_email     = "owner@example.com"
  }

  assert {
    condition = (
      stackit_resourcemanager_folder.lab.parent_container_id == var.organization_id &&
      stackit_resourcemanager_folder.lab.name == "OPNSense" &&
      toset(keys(stackit_resourcemanager_project.lab)) == toset(["single", "ha"]) &&
      alltrue([for k, p in stackit_resourcemanager_project.lab :
        p.labels.topology == k &&
        p.owner_email == var.owner_email && p.name == "opnsense-test-${k}"
      ])
    )
    error_message = "Expected the dedicated folder and both labeled test projects."
  }
}

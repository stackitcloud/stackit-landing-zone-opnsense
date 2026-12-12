mock_provider "stackit" {
  mock_resource "stackit_resourcemanager_project" {
    defaults = { project_id = "22222222-2222-4222-8222-222222222222" }
  }
  mock_resource "stackit_service_account" {
    defaults = { email = "test@sa.stackit.cloud" }
  }
}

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

run "runner_scope" {
  command = plan
  variables {
    organization_id = "11111111-1111-4111-8111-111111111111"
    owner_email     = "owner@example.com"
  }

  assert {
    condition = (
      length(stackit_service_account.runner) == 2 &&
      length(stackit_authorization_project_role_assignment.runner) == 2 &&
      alltrue([for k, role in stackit_authorization_project_custom_role.runner :
        role.name == "opnrunner${k}" &&
        contains(role.permissions, "iaas.server.stop") == (k == "ha") &&
        contains(role.permissions, "iaas.server.start") == (k == "ha") &&
        alltrue([for p in role.permissions : startswith(p, "iaas.") && !strcontains(p, ".share.") && !strcontains(p, "service-account.add")])
      ])
    )
    error_message = "Use isolated IaaS roles with power operations restricted to the HA test."
  }
}

run "separate_oidc_subjects" {
  command = plan
  variables {
    organization_id = "11111111-1111-4111-8111-111111111111"
    owner_email     = "owner@example.com"
    github_federation = {
      repository     = "example/lab"
      subject_prefix = "repo:example@1/lab@2"
    }
  }
  assert {
    condition = length(stackit_service_account_federated_identity_provider.runner) == 2 && alltrue([
      for key, binding in stackit_service_account_federated_identity_provider.runner :
      length(binding.assertions) == 5 && alltrue([for a in binding.assertions : a.operator == "equals"]) &&
      one([for a in binding.assertions : a.value if a.item == "sub"]) == "repo:example@1/lab@2:environment:${key == "ha" ? "opnsense-lab-ha" : "opnsense-lab"}"
    ])
    error_message = "GitHub trust must separate the two approved environments."
  }
}

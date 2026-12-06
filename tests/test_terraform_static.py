"""Static guard-rails for infra/terraform (no AWS, no terraform binary needed).

These tests parse the .tf files and assert the security/cost decisions the project depends on.
They do NOT replace `terraform validate` / `terraform plan` (run those locally; see infra/terraform/README.md).
Skipped automatically when python-hcl2 is not installed (pip install python-hcl2).
"""
import glob
import re
from pathlib import Path

import pytest

hcl2 = pytest.importorskip("hcl2")

TF_DIR = Path(__file__).resolve().parent.parent / "infra" / "terraform"


def _s(v):
    """Strip the quotes python-hcl2 keeps around string literals."""
    return v.strip('"') if isinstance(v, str) else v


def _load():
    docs = {}
    for f in sorted(glob.glob(str(TF_DIR / "*.tf"))):
        with open(f) as fh:
            docs[Path(f).name] = hcl2.load(fh)
    return docs


@pytest.fixture(scope="module")
def tf():
    return _load()


@pytest.fixture(scope="module")
def resources(tf):
    out = {}
    for doc in tf.values():
        for block in doc.get("resource", []):
            for rtype, named in block.items():
                for name, body in named.items():
                    out[(_s(rtype), _s(name))] = body
    return out


@pytest.fixture(scope="module")
def variables(tf):
    out = {}
    for doc in tf.values():
        for block in doc.get("variable", []):
            for name, body in block.items():
                out[_s(name)] = body
    return out


def _of_type(resources, rtype):
    return [b for (t, _), b in resources.items() if t == rtype]


def test_all_files_parse(tf):
    assert {"versions.tf", "variables.tf", "network.tf", "s3.tf", "rds.tf", "iam.tf", "lambda.tf", "ec2.tf", "monitoring.tf", "outputs.tf"} <= set(tf)


def test_rds_is_private_encrypted_and_password_comes_from_a_variable(resources):
    db = resources[("aws_db_instance", "this")]
    assert db["publicly_accessible"] is False
    assert db["storage_encrypted"] is True
    assert db["password"] == "${var.db_password}"
    assert _s(db["instance_class"]) == "db.t4g.micro"
    assert db["allocated_storage"] == 20 and _s(db["storage_type"]) == "gp3"


def test_secret_variables_are_sensitive_and_db_password_has_no_default(variables):
    assert variables["db_password"]["sensitive"] is True
    assert "default" not in variables["db_password"]
    assert variables["api_key"]["sensitive"] is True
    assert _s(variables["api_key"]["default"]) == ""


def test_no_ingress_rule_is_open_to_the_internet(resources):
    for body in _of_type(resources, "aws_vpc_security_group_ingress_rule"):
        assert _s(body.get("cidr_ipv4", "")) != "0.0.0.0/0"
        assert "cidr_ipv6" not in body
    for body in _of_type(resources, "aws_security_group"):
        assert "ingress" not in body, "use standalone ingress rules so they can be audited"


def test_no_ssh_port_is_opened(resources):
    for body in _of_type(resources, "aws_vpc_security_group_ingress_rule"):
        assert body.get("from_port") != 22


def test_allowed_cidr_rejects_the_whole_internet(variables):
    cond = variables["allowed_cidr"]["validation"][0]["condition"]
    assert "0.0.0.0/0" in cond


def test_ec2_is_off_by_default_and_hardened(variables, resources):
    assert variables["create_ec2"]["default"] is False
    inst = resources[("aws_instance", "api")]
    assert inst["count"] == "${local.ec2_count}"
    assert _s(inst["instance_type"]) == "t4g.micro"
    assert _s(inst["metadata_options"][0]["http_tokens"]) == "required"
    root = inst["root_block_device"][0]
    assert root["encrypted"] is True and root["volume_size"] == 8


def test_bucket_is_private_encrypted_and_versioned(resources):
    pab = resources[("aws_s3_bucket_public_access_block", "raw")]
    assert all(pab[k] is True for k in ("block_public_acls", "ignore_public_acls", "block_public_policy", "restrict_public_buckets"))
    assert ("aws_s3_bucket_server_side_encryption_configuration", "raw") in resources
    assert _s(resources[("aws_s3_bucket_versioning", "raw")]["versioning_configuration"][0]["status"]) == "Enabled"


def test_trigger_is_limited_to_raw_json(resources):
    cfg = resources[("aws_s3_bucket_notification", "raw")]["lambda_function"][0]
    assert _s(cfg["filter_prefix"]) == "raw/" and _s(cfg["filter_suffix"]) == ".json"


def test_log_groups_have_retention(resources, variables):
    assert variables["log_retention_days"]["default"] == 7
    for name in ("etl", "db_admin"):
        assert resources[("aws_cloudwatch_log_group", name)]["retention_in_days"] == "${var.log_retention_days}"


def test_no_nat_gateway_or_elastic_ip(resources):
    types = {t for (t, _) in resources}
    assert not types & {"aws_nat_gateway", "aws_eip", "aws_instance_profile_nat"}


def test_no_wildcard_iam_actions():
    for f in glob.glob(str(TF_DIR / "*.tf")):
        text = Path(f).read_text()
        assert not re.search(r'actions\s*=\s*\[\s*"\*"', text), f
        assert '"s3:*"' not in text and '"ec2:*"' not in text, f


def test_no_hard_coded_secrets():
    for f in glob.glob(str(TF_DIR / "*.tf")) + [str(TF_DIR / "terraform.tfvars.example")]:
        text = Path(f).read_text()
        assert not re.search(r"AKIA[0-9A-Z]{16}", text), f
        assert not re.search(r'(password|api_key|secret)\s*=\s*"[^"$]+"', text, re.I) or "tfvars" in f, f


def test_alarms_cover_lambda_rds_and_ec2(resources):
    names = {n for (t, n) in resources if t == "aws_cloudwatch_metric_alarm"}
    assert {"etl_errors", "etl_duration", "rds_cpu", "rds_free_storage", "api_status_check"} <= names


def test_bucket_force_destroy_is_opt_in(variables, resources):
    assert variables["force_destroy"]["default"] is False
    assert resources[("aws_s3_bucket", "raw")]["force_destroy"] == "${var.force_destroy}"

"""Intent: the captain's goal asks that the aws-ebs disk check be tested "against aws-local-lab's LocalStack 4.14.0 (real API answers)": the instance ID
comes through IMDSv2, then ec2:DescribeVolumes must show every attached volume Encrypted under the configured KMS key, and setup and unlock refuse when
it does not. Fixtures: LocalStack 4.14.0 (the lab's pinned tokenless image) answering the real EC2 and KMS APIs, a root volume and a data volume
created and attached the way a server's are; IMDS is a local stand-in that, like the real service, refuses any read without the v2 session token.
Skipped when Docker cannot start the image; set LOCALSTACK_URL to use a lab that is already running."""
import http.server
import os
import shutil
import subprocess
import threading
import time
import urllib.request

import pytest
from fastapi.testclient import TestClient

boto3 = pytest.importorskip("boto3")

from conftest import PASSPHRASE, PASSWORD
from taipilot import config, disk
from taipilot.web import create_app

IMAGE = "localstack/localstack:4.14.0"
TOKEN = "AQAEAHtestsessiontoken=="


@pytest.fixture(scope="module")
def localstack():
    url = os.environ.get("LOCALSTACK_URL")
    name = None
    if not url:
        if not shutil.which("docker") or subprocess.run(["docker", "info"], capture_output=True).returncode:
            pytest.skip("needs Docker to run LocalStack 4.14.0")
        name = f"tai-localstack-{os.getpid()}"
        out = subprocess.run(["docker", "run", "-d", "--rm", "--name", name, "-p", "127.0.0.1:0:4566", IMAGE], capture_output=True, text=True)
        if out.returncode:
            pytest.skip(f"LocalStack 4.14.0 would not start: {out.stderr.strip()[:200]}")
        port = subprocess.run(["docker", "port", name, "4566/tcp"], capture_output=True, text=True).stdout.strip().rsplit(":", 1)[-1]
        url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(url + "/_localstack/health", timeout=2)
                break
            except OSError:
                time.sleep(1)
        else:
            pytest.fail("LocalStack did not become healthy in 60 seconds")
        yield url
    finally:
        if name:
            subprocess.run(["docker", "stop", name], capture_output=True)


def api(url, service):
    return boto3.client(service, endpoint_url=url, region_name="us-east-1", aws_access_key_id="test", aws_secret_access_key="test")


@pytest.fixture(autouse=True)
def lab_credentials(monkeypatch):
    """On the server the instance role's credentials come from IMDS on their own; LocalStack accepts any pair, so the lab's dummy one stands in."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")


class Imds(http.server.BaseHTTPRequestHandler):
    instance = ""

    def log_message(self, *a):
        pass

    def reply(self, body, code=200):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_PUT(self):
        self.reply(TOKEN) if self.path == "/latest/api/token" and self.headers.get("X-aws-ec2-metadata-token-ttl-seconds") else self.reply("", 400)

    def do_GET(self):
        if self.headers.get("X-aws-ec2-metadata-token") != TOKEN:
            return self.reply("", 401)  # IMDSv2 only: no session token, no answer
        self.reply({"/latest/meta-data/instance-id": self.instance, "/latest/meta-data/placement/region": "us-east-1"}.get(self.path, ""), 200 if self.path.startswith("/latest/meta-data/") else 404)


@pytest.fixture
def imds():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Imds)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def launch(url, key, data_key=None, data_encrypted=True):
    """A server like the firm's: an encrypted root volume under `key` and one data volume, attached."""
    ec2 = api(url, "ec2")
    r = ec2.run_instances(ImageId="ami-12c6146b", MinCount=1, MaxCount=1, InstanceType="t3.micro",
                          BlockDeviceMappings=[{"DeviceName": "/dev/sda1", "Ebs": {"VolumeSize": 8, "Encrypted": True, "KmsKeyId": key}}])
    inst = r["Instances"][0]
    vol = ec2.create_volume(AvailabilityZone=inst["Placement"]["AvailabilityZone"], Size=10, Encrypted=data_encrypted, **({"KmsKeyId": data_key or key} if data_encrypted else {}))
    ec2.attach_volume(VolumeId=vol["VolumeId"], InstanceId=inst["InstanceId"], Device="/dev/sdf")
    return inst["InstanceId"], vol["VolumeId"]


@pytest.fixture(scope="module")
def keys(localstack):
    kms = api(localstack, "kms")
    return kms.create_key()["KeyMetadata"]["Arn"], kms.create_key()["KeyMetadata"]["Arn"]


def settings_for(tmp_path, key):
    return config.Settings(home=tmp_path / "home", disk_check="aws-ebs", kms_key_arn=key).validate()


def check(localstack, imds_pair, instance, settings):
    srv, imds_url = imds_pair
    srv.RequestHandlerClass.instance = instance
    return disk.aws_ebs_result(settings, imds_url=imds_url, ec2_endpoint=localstack)


def test_every_attached_volume_encrypted_under_the_firms_key_passes(localstack, keys, imds, tmp_path):
    inst, _ = launch(localstack, keys[0])
    r = check(localstack, imds, inst, settings_for(tmp_path, keys[0]))
    assert r.ok and "2 of 2 volumes encrypted with key ..." + keys[0][-4:] in r.detail


def test_the_key_may_be_given_as_its_id_alone(localstack, keys, imds, tmp_path):
    inst, _ = launch(localstack, keys[0])
    assert check(localstack, imds, inst, settings_for(tmp_path, keys[0].rsplit("key/", 1)[1])).ok


def test_an_unencrypted_data_volume_fails_and_is_named(localstack, keys, imds, tmp_path):
    inst, vol = launch(localstack, keys[0], data_encrypted=False)
    r = check(localstack, imds, inst, settings_for(tmp_path, keys[0]))
    assert not r.ok and vol in r.reason


def test_a_volume_under_another_key_fails_and_is_named(localstack, keys, imds, tmp_path):
    inst, vol = launch(localstack, keys[0], data_key=keys[1])
    r = check(localstack, imds, inst, settings_for(tmp_path, keys[0]))
    assert not r.ok and vol in r.reason


def test_a_server_whose_identity_cannot_be_read_is_not_proven_encrypted(localstack, keys, tmp_path):
    r = disk.aws_ebs_result(settings_for(tmp_path, keys[0]), imds_url="http://127.0.0.1:9", ec2_endpoint=localstack)
    assert not r.ok and "identity" in r.reason


def test_an_instance_with_no_volumes_in_the_listing_is_not_proven_encrypted(localstack, keys, imds, tmp_path):
    r = check(localstack, imds, "i-00000000000000000", settings_for(tmp_path, keys[0]))
    assert not r.ok and "no volume" in r.reason


def test_setup_and_unlock_refuse_on_the_real_answer_and_open_on_a_good_one(localstack, keys, imds, tmp_path):
    good, _ = launch(localstack, keys[0])
    bad, vol = launch(localstack, keys[0], data_encrypted=False)
    s = config.Settings(home=tmp_path / "home", network_mode="server", server_names=["intake.firm.example"], admin_logins=["alice"], disk_check="aws-ebs",
                        kms_key_arn=keys[0]).validate()
    s.watch_dir = tmp_path / "inbox"
    srv, imds_url = imds
    which = {"id": bad}

    def disk_ok():
        srv.RequestHandlerClass.instance = which["id"]
        return disk.aws_ebs_result(s, imds_url=imds_url, ec2_endpoint=localstack)

    app = create_app(s, filevault_check=disk_ok, start_worker=False, whois=lambda addr: "alice")
    c = TestClient(app, base_url="https://intake.firm.example:8445", client=("127.0.0.1", 5), follow_redirects=False, headers={"x-forwarded-for": "100.64.0.2"})
    form = {"passphrase": PASSPHRASE, "passphrase2": PASSPHRASE, "username": "avery", "password": PASSWORD}
    r = c.post("/setup", data=form)
    assert r.status_code == 400 and vol in r.text and not s.db_path.exists()
    which["id"] = good
    assert c.post("/setup", data=form).status_code == 200
    app.state.vault.lock()
    which["id"] = bad
    r = c.post("/unlock", data={"passphrase": PASSPHRASE})
    assert r.status_code == 400 and vol in r.text and not app.state.vault.unlocked
    which["id"] = good
    assert c.post("/unlock", data={"passphrase": PASSPHRASE}).status_code == 303

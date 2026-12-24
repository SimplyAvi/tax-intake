"""The disk check: client data may be created or opened only when the disk under it is encrypted. Three kinds, one per way the firm runs the app:
filevault (the office Mac), aws-ebs (every volume of this AWS server is encrypted under the firm's key) and luks (the data folder sits on dm-crypt)."""
from __future__ import annotations

import json
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass

from .config import Settings

IMDS = "http://169.254.169.254"


@dataclass(frozen=True)
class DiskResult:
    ok: bool
    reason: str = ""
    detail: str = ""  # what a pass shows on the setup and unlock pages

    def __bool__(self) -> bool:
        return self.ok


def filevault_result() -> DiskResult:
    try:
        out = subprocess.run(["/usr/bin/fdesetup", "status"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return DiskResult(False, "FileVault status could not be read.")
    ok = "FileVault is On" in out
    return DiskResult(ok, "" if ok else "FileVault is off. Turn it on in System Settings, Privacy & Security, FileVault.")


def _imds(path: str, token: str | None = None, base: str = IMDS, method: str = "GET") -> str:
    """IMDSv2 only: a session token is fetched with PUT and sent on every read; the server's own setting refuses v1 reads anyway."""
    headers = {"X-aws-ec2-metadata-token-ttl-seconds": "60"} if method == "PUT" else {"X-aws-ec2-metadata-token": token or ""}
    req = urllib.request.Request(base + path, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=3) as r:
        return r.read().decode()


def same_key(volume_key: str | None, configured: str) -> bool:
    """DescribeVolumes names the key by its full ARN; the firm may have configured the ARN or only the key's ID."""
    if not volume_key:
        return False
    tail = lambda k: k.rsplit("key/", 1)[-1]
    return volume_key == configured or tail(volume_key) == tail(configured)


def aws_ebs_result(settings: Settings, imds_url: str = IMDS, ec2_endpoint: str | None = None, client=None) -> DiskResult:
    """Instance ID through IMDSv2, then ec2:DescribeVolumes: every volume attached to this server must be Encrypted under the configured key."""
    try:
        token = _imds("/latest/api/token", base=imds_url, method="PUT")
        instance = _imds("/latest/meta-data/instance-id", token, imds_url)
        region = _imds("/latest/meta-data/placement/region", token, imds_url)
    except (OSError, urllib.error.URLError, ValueError):
        return DiskResult(False, "This server's own identity could not be read from AWS, so its disks cannot be checked.")
    try:
        if client is None:
            import boto3
            client = boto3.client("ec2", region_name=region, endpoint_url=ec2_endpoint)
        volumes = client.describe_volumes(Filters=[{"Name": "attachment.instance-id", "Values": [instance]}])["Volumes"]
    except Exception as e:  # botocore raises its own tree; any failure to ask means the disks are unproven
        return DiskResult(False, f"AWS did not answer the disk question ({type(e).__name__}), so the disks cannot be checked.")
    if not volumes:
        return DiskResult(False, f"AWS lists no volume attached to {instance}, so the disks cannot be checked.")
    bad = [v["VolumeId"] for v in volumes if not (v.get("Encrypted") and same_key(v.get("KmsKeyId"), settings.kms_key_arn or ""))]
    if bad:
        return DiskResult(False, f"Volume {', '.join(sorted(bad))} is not encrypted under the firm's key. Client data stays closed until every volume is.")
    keys = {v.get("KmsKeyId", "").rsplit("key/", 1)[-1] for v in volumes}
    return DiskResult(True, detail=f"Checked just now with AWS: {len(volumes)} of {len(volumes)} volumes encrypted with key ...{sorted(keys)[0][-4:]} (the firm's own).")


def luks_result(settings: Settings, run=subprocess.run) -> DiskResult:
    """The data folder's disk, followed down through its parents (lsblk -s), must include a dm-crypt layer."""
    try:
        src = run(["findmnt", "-n", "-o", "SOURCE", "--target", str(settings.home)], capture_output=True, text=True, timeout=10).stdout.strip()
        tree = json.loads(run(["lsblk", "-s", "-J", "-o", "NAME,TYPE", src], capture_output=True, text=True, timeout=10).stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return DiskResult(False, "The disk under the data folder could not be read.")

    def types(nodes):
        for n in nodes:
            yield n.get("type")
            yield from types(n.get("children") or [])
    if "crypt" in set(types(tree.get("blockdevices") or [])):
        return DiskResult(True)
    return DiskResult(False, "The data folder is not on an encrypted (dm-crypt) disk.")


def disk_result(settings: Settings) -> DiskResult:
    if settings.disk_check == "aws-ebs":
        return aws_ebs_result(settings)
    if settings.disk_check == "luks":
        return luks_result(settings)
    return filevault_result()


def what_is_checked(settings: Settings) -> str:
    return {"aws-ebs": "Every disk of this server is encrypted under the firm's key", "luks": "The data folder is on an encrypted disk",
            "filevault": "FileVault is on"}[settings.disk_check]


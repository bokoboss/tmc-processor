"""Run the same browser acceptance checks against desktop and HTTPS Studio.

Only binds to 127.0.0.1 and uses synthetic data. For package acceptance,
point --bundles at a directory with both unpacked Studio distributions.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]


def tls(folder):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.now(timezone.utc)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=2))
            .not_valid_after(now + timedelta(hours=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address("127.0.0.1"))]), False)
            .sign(key, hashes.SHA256()))
    path = folder / "local.pem"
    secret = folder / "local.key"
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    secret.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                         serialization.NoEncryption()))
    return ["--online", "--allowed-host", "127.0.0.1", "--cert", str(path), "--key", str(secret)]


def run(args, online):
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    directory = ROOT
    executable = args.server_python.resolve() if online and args.server_python else Path(sys.executable)
    env = {**os.environ, "PYTHONNOUSERSITE": "1", "MPLBACKEND": "Agg"}
    if args.bundles:
        directory = args.bundles.resolve() / ("TMC-Studio-HTTPS" if online else "TMC-Studio")
        if not online:
            executable = directory / "runtime/python.exe"
    env["PYTHONPATH"] = str(directory / "src")
    with TemporaryDirectory(dir=out) as temp:
        temp = Path(temp)
        wb = load_workbook(ROOT / "samples/demo/DEMO_TMC1_FourLeg.xlsx")
        for i in range(5, 21):
            duplicate = wb.copy_worksheet(wb.worksheets[(i - 1) % 4])
            duplicate.title = f"ทิศ {i}"
        wb.save(temp / "twenty.xlsx")
        cmd = [str(executable), "-B", "-X", "utf8", "-m", "tmc_processor.studio"]
        if online:
            cmd.extend(tls(temp))
        process = subprocess.Popen(cmd, cwd=directory, env=env, text=True, encoding="utf-8", stdout=subprocess.PIPE)
        try:
            line = process.stdout.readline()
            url = re.search(r"https?://127\.0\.0\.1:\d+/", line)
            if not url:
                raise RuntimeError(f"Server did not start: {line}")
            subprocess.run(["node", str(ROOT / "scripts/check_studio.mjs"), url.group(), str(out),
                            str(temp / "twenty.xlsx")], check=True, cwd=ROOT, timeout=420)
        finally:
            process.terminate()
            process.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/tmc-run/browser")
    parser.add_argument("--bundles", type=Path)
    parser.add_argument("--server-python", type=Path, help="Isolated HTTPS runtime for dependency checks")
    parser.add_argument("--mode", choices=("local", "https", "both"), default="both")
    parsed = parser.parse_args()
    for is_online in [False, True]:
        if parsed.mode == "both" or (parsed.mode == "https") == is_online:
            run(parsed, is_online)

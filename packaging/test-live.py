"""Boot a disposable ext4 system and exercise API tool calls without a model."""
import argparse
import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


def reply(name, **args):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": name, "type": "function",
         "function": {"name": name, "arguments": json.dumps(args)}}
    ]}


def responses():
    done = {"role": "assistant", "content": "Ready"}
    issue = "Unresolved UUID=bad"
    yield reply("read_file", path="findings-latest.json")
    yield reply("execute_cmd_r", command="cat /etc/fstab")
    yield done
    yield reply("submit_verification_report", complete=True, results=[
        dict(finding=issue, verdict="CONFIRMED", boot_critical="YES", evidence="fstab /data")
    ])
    yield done
    yield reply("submit_planning_report", complete=True, steps=[
        dict(step=1, action="Remove fixture entry", evidence=issue)
    ])
    yield reply("execute_cmd_wr", command="sed -i '/UUID=bad/d' /etc/fstab")
    yield done
    yield reply("submit_repair_report", repaired=True, summary="Mock completed")


class FixtureAPI(BaseHTTPRequestHandler):
    def do_HEAD(self):
        assert self.path == "/v1/chat/completions"
        assert "Authorization" not in self.headers
        self.send_response(405)
        self.end_headers()

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert request["model"] == "fixture"
        last = request["messages"][-1]
        if last["role"] == "tool":
            if last["name"] == "execute_cmd_wr":
                assert "Exit code: 0" in last["content"], last
            else:
                assert "UUID=bad" in last["content"], last
        message = next(self.server.responses)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"choices": [{"message": message}]}).encode())


def make_disk(work, port):
    root = work / "root"
    for path in ("etc/alt-ai-rescue", "boot", "dev", "proc", "sys", "run", "bin"):
        (root / path).mkdir(parents=True)
    busybox = root / "bin/busybox"
    with busybox.open("wb") as stream:
        subprocess.run(["docker", "run", "--rm", "ai-resque-live:p11", "cat",
                        "/usr/bin/busybox"], stdout=stream, check=True)
    busybox.chmod(0o755)
    for name in ("sh", "cat", "sed"):
        (root / "bin" / name).symlink_to("busybox")
    (root / "etc/os-release").write_text("ID=altlinux\n")
    connections = root / "etc/NetworkManager/system-connections"
    connections.mkdir(parents=True)
    (connections / "wired.nmconnection").write_text(
        "[connection]\ntype=ethernet\n[ipv4]\nmethod=manual\n"
        "address1=10.0.2.16/24,10.0.2.2\ndns=10.0.2.3;\n"
    )
    (root / "etc/fstab").write_text("/dev/vda / ext4 defaults 0 1\nUUID=bad /data ext4 defaults 0 2\n")
    config = root / "etc/alt-ai-rescue/model.conf"
    config.write_text(f"[model]\nlocal=false\nmodel=fixture\nurl=http://10.0.2.2:{port}/v1/chat/completions\n")
    config.chmod(0o600)
    for name in ("vmlinuz-test", "initrd-test"):
        (root / "boot" / name).touch()
    disk = work / "target.raw"
    subprocess.run(["mkfs.ext4", "-q", "-F", "-d", root, disk, "128M"], check=True)
    return disk


def expect(vm, marker):
    deadline = time.monotonic() + 180
    output = b""
    while time.monotonic() < deadline:
        if not select.select([vm.stdout], [], [], 1)[0]:
            continue
        chunk = os.read(vm.stdout.fileno(), 8192)
        if not chunk:
            break
        output += chunk
        if marker.encode() in output:
            print("OK", marker, flush=True)
            return
    raise RuntimeError(f"Missing {marker}: " + output[-2000:].decode(errors="replace"))


def exercise(image, work, disk, uefi):
    command = ["qemu-system-x86_64", "-m", "2048", "-smp", "2", "-display", "none",
               "-serial", "stdio", "-monitor", "none", "-no-reboot", "-accel", "kvm",
               "-cpu", "host", "-nic", "user,model=virtio-net-pci",
               "-drive", f"file={disk},format=raw,if=virtio,snapshot=on"]
    if image.is_dir():
        command += ["-kernel", image / "vmlinuz", "-initrd", image / "initrd.img",
                    "-append", "console=ttyS0,115200 rdinit=/init"]
    else:
        command += ["-cdrom", image, "-boot", "d"]
    if uefi:
        ovmf = Path("/usr/share/OVMF")
        variables = work / "vars.fd"
        variables.write_bytes((ovmf / "OVMF_VARS_4M.fd").read_bytes())
        command += ["-drive", f"if=pflash,unit=0,format=raw,readonly=on,file={ovmf}/OVMF_CODE_4M.fd",
                    "-drive", f"if=pflash,unit=1,format=raw,file={variables}"]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as vm:
        try:
            if not image.is_dir():
                expect(vm, "ttyS0")
                time.sleep(0.3)
                vm.stdin.write(b"s")
                vm.stdin.flush()
            for marker, action in [
                ("Select action:", "1"), ("Select trusted", "1"),
                ("Select action:", "3"), ("Use model.conf", "y"), ("Send diagnostics", "y"),
                ("(y/n)", "y"), ("Approve this command", "y"),
                ("Static checks passed", "8"), ("Network action:", "4"),
                ("Read profile number", "1"), ("Apply in RAM", "y"),
                ("10.0.2.16/24", "6"), ("Use model.conf", "y"),
                ("Server reachable (HTTP 405)", ""), ("Select action:", "p"),
            ]:
                expect(vm, marker)
                vm.stdin.write(action.encode() + b"\r")
                vm.stdin.flush()
            if vm.wait(timeout=20):
                raise RuntimeError("QEMU failed")
        finally:
            if vm.poll() is None:
                vm.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--uefi", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, HTTPServer(("127.0.0.1", 0), FixtureAPI) as api:
        api.responses = responses()
        threading.Thread(target=api.serve_forever, daemon=True).start()
        workspace = Path(tmp)
        exercise(args.image, workspace, make_disk(workspace, api.server_port), args.uefi)
        assert next(api.responses, None) is None

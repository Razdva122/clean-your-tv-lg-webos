"""Read-only download audit of issue build 1.34.1137. Never launch an installer."""
import hashlib
import json
import plistlib
import runpy
import subprocess
import tempfile
import zipfile
from pathlib import Path

from PyInstaller.archive.readers import CArchiveReader

REPO = "Razdva122/clean-your-tv-lg-webos"
SOURCE = "ffaf3617944c5099de871f490edd60f7e2a60552"
RUN = 50073046591
VERSIONS = json.loads(Path("release-versions.json").read_text())
VERIFY = runpy.run_path("scripts/assemble-release.py")
PACKAGE = VERIFY["package"]


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}"]))


def check_home(data):
    for filename in ("launcher.ipk", "launcher-720p.ipk"):
        members = PACKAGE.data_files(data(filename))
        for suffix in ("/no-root-window.js", "/com.gathin.tvhome.renewal/service.js"):
            assert any(n.endswith(suffix) and b"presentationHandoff" in v for n, v in members.items()), (filename, suffix)
    helper = PACKAGE.data_files(data("helper.ipk"))
    assert any(b"presentation-handoff" in item for item in helper.values())
    for directory in ("root", "root-720p", "root-c1", "root-c1-720p"):
        path = directory + "/runtime/shutdown_state.py"
        assert data(path) == Path("root-edition/runtime/shutdown_state.py").read_bytes(), path
        if directory.startswith("root-c1"):
            path = directory + "/runtime/c1_keyfilter.py"
            assert data(path) == Path("root-edition/runtime/compositor_home.py").read_bytes(), path


def verify(data):
    count = VERIFY["verify_embedded"](data, VERSIONS)
    check_home(data)
    return count


def inspect(outer, folder, name):
    def save(filename):
        output = folder / filename
        output.write_bytes(outer.read(filename))
        return output

    if name == "cytv-android-arm64":
        apk = save(name + ".apk")
        count = VERIFY["verify_android_package"](apk, save(name + ".build.json"), VERSIONS, SOURCE)
        with zipfile.ZipFile(apk) as pkg:
            check_home(lambda key: pkg.read("assets/payload/" + key))
        return count
    if name == "cytv-windows-x64-desktop":
        inner = save(name + ".zip")
        count = VERIFY["verify_windows_desktop"](inner, VERSIONS)
        with zipfile.ZipFile(inner) as pkg:
            check_home(lambda key: pkg.read("cytv-desktop/_internal/payload/" + key))
        return count
    if name.startswith("cytv-macos-") and name.endswith("-desktop"):
        with zipfile.ZipFile(save(name.removesuffix("-desktop") + ".zip")) as pkg:
            info = plistlib.loads(pkg.read("cytv.app/Contents/Info.plist"))
            assert info["CFBundleShortVersionString"] == VERSIONS["cytv"]
            return verify(lambda key: pkg.read("cytv.app/Contents/Resources/payload/" + key))
    if name == "cytv-linux-x64-desktop":
        parts = PACKAGE.read_ar(outer.read("cytv-linux-x64.deb"))
        with VERIFY["open_deb_tar"](parts, "control") as archive:
            control = archive.extractfile(next(m for m in archive if m.name in ("control", "./control"))).read().decode()
            assert "\nVersion: " + VERSIONS["cytv"] + "\n" in control
        with VERIFY["open_deb_tar"](parts, "data") as archive:
            prefix = next(m.name.removesuffix("payload.json") for m in archive if m.name.endswith("/payload/payload.json"))
            return verify(lambda key: archive.extractfile(prefix + key).read())
    cli = CArchiveReader(str(save("cytv.exe" if "windows" in name else "cytv")))
    keys = {n.replace("\\", "/"): n for n in cli.toc}
    return verify(lambda key: cli.extract(keys["payload/" + key]))


def audit(artifact):
    assert not artifact["expired"] and artifact["workflow_run"]["head_sha"] == SOURCE
    name = artifact["name"]
    with tempfile.TemporaryDirectory() as work:
        archive = Path(work) / "artifact.zip"
        path = f"repos/{REPO}/actions/artifacts/{artifact['id']}/zip"
        with archive.open("wb") as stream:
            subprocess.run(["gh", "api", path], stdout=stream, check=True)
        assert archive.stat().st_size == artifact["size_in_bytes"]
        with archive.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        assert "sha256:" + digest == artifact["digest"]
        with zipfile.ZipFile(archive) as outer:
            assert outer.testzip() is None
            count = inspect(outer, Path(work), name)
        print("PASS", name, artifact["id"], count, digest)


if __name__ == "__main__":
    run = api(f"actions/runs/{RUN}")
    assert run["head_sha"] == SOURCE and run["head_branch"] == "codex/home-feedback-1137"
    assert run["event"] == "workflow_dispatch" and run["path"] == ".github/workflows/cytv.yml"
    assert VERSIONS["release"] == "1.34.1137" and VERSIONS["cytv"] == "0.28.137"
    artifacts = api(f"actions/runs/{RUN}/artifacts?per_page=100")["artifacts"]
    platforms = ("macos-arm64", "windows-x64", "linux-x64", "macos-x64")
    names = ["cytv-" + os + suffix for os in platforms for suffix in ("", "-desktop")] + ["cytv-android-arm64"]
    for name in names:
        matches = [art for art in artifacts if art["name"] == name]
        assert len(matches) == 1, name
        audit(matches[0])

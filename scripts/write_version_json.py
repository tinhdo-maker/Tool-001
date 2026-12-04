"""CI: ghi version.json SAU KHI Release đã publish. Dùng: python scripts/write_version_json.py X.Y.Z dist/OutboundMasterPicking.exe changelog.txt"""
import hashlib, json, os, sys

version, exe, changelog = sys.argv[1:4]
repo = os.environ["GITHUB_REPOSITORY"]
sha = hashlib.sha256(open(exe, "rb").read()).hexdigest()
data = {"version": version,
        "download_url": f"https://github.com/{repo}/releases/download/v{version}/OutboundMasterPicking.exe",
        "sha256": sha,
        "changelog": open(changelog, encoding="utf-8").read().strip()}
json.dump(data, open("version.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
with open("version.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

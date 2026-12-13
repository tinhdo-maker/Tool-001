"""CI: ghi version.json SAU KHI Release đã publish. Dùng: python scripts/write_version_json.py X.Y.Z dist/OutboundMasterPicking.exe changelog.txt"""
import hashlib, json, os, re, sys


def short_release_notes(text, version, max_items=2, max_chars=105):
    """Only publish the tagged version's short notes, not the full changelog history."""
    header = re.compile(r"^v?(\d+(?:\.\d+){1,3})(?:\s*:\s*(.*))?$", re.IGNORECASE)
    sections, current_version, current_lines = [], None, []
    for raw in text.splitlines():
        line = raw.strip()
        match = header.match(line)
        if match:
            if current_version is not None:
                sections.append((current_version, current_lines))
            current_version = match.group(1)
            current_lines = [match.group(2).strip()] if match.group(2) else []
        elif current_version is not None and line:
            current_lines.append(line)
    if current_version is not None:
        sections.append((current_version, current_lines))

    target = str(version).lstrip("v")
    selected = next((lines for number, lines in sections if number == target), None)
    if selected is None and sections:
        selected = sections[0][1]
    if selected is None:
        selected = [line.strip() for line in text.splitlines() if line.strip()]

    items = []
    for line in selected:
        item = re.sub(r"^[-•]\s*", "", line).strip()
        if item:
            items.append(item[:max_chars - 1].rstrip() + "…" if len(item) > max_chars else item)
        if len(items) >= max_items:
            break
    return "\n".join(f"• {item}" for item in items) or "Bản cập nhật có một số cải tiến mới."

version, exe, changelog = sys.argv[1:4]
repo = os.environ["GITHUB_REPOSITORY"]
with open(exe, "rb") as f:
    sha = hashlib.sha256(f.read()).hexdigest()
with open(changelog, encoding="utf-8") as f:
    notes = short_release_notes(f.read(), version)
data = {"version": version,
        "download_url": f"https://github.com/{repo}/releases/download/v{version}/OutboundMasterPicking.exe",
        "sha256": sha,
        "changelog": notes}
with open("version.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write("\n")
# Không print() nội dung tiếng Việt: console Windows cp1252 sẽ UnicodeEncodeError
print(f"OK: version.json -> {version}, sha256={sha[:12]}...")

# Environment: local repository, read-only. Not a Fabric run.
# Decision: whether the same trimmed enum key occurs in more than one sector, or two keys differ only by spacing (proposal questions 6 and 7, invariant I4).
# Input: docs/context/master-data-amentity/amentity/*.json. Keep the directory spelling amentity.
# Output: one row per collision. No sample payload values beyond the enum key. Paste the whole stdout.
# Save as: .ai/tasks/20261202-portal-master-amenity-place-type/evidence/results/p4-enum-collisions.txt
# Run: python .ai/tasks/20261202-portal-master-amenity-place-type/evidence/probes/p4-enum-collisions.py

from pathlib import Path

ROOT = Path("docs/context/master-data-amentity/amentity")


def walk(node, path, found):
    if not isinstance(node, dict):
        return
    enum = node.get("enum")
    if isinstance(enum, dict) and path:
        found.append((path[-1], ".".join(path), tuple(enum)))
    for key, child in node.items():
        if key == "enum":
            continue
        walk(child, path + [key], found)


def main():
    by_field = {}
    for path in sorted(ROOT.glob("*.json")):
        import json
        data = json.loads(path.read_text(encoding="utf-8"))
        found = []
        walk(data, [], found)
        for field, full_path, keys in found:
            by_field.setdefault(field, []).append((path.stem, full_path, keys))

    print("field\tsectors\tkey")
    cross = 0
    for field, entries in sorted(by_field.items()):
        owners = {}
        for sector, _full_path, keys in entries:
            for key in keys:
                owners.setdefault(key, set()).add(sector)
        for key, sectors in sorted(owners.items()):
            if len(sectors) > 1:
                cross += 1
                print(f"{field}\t{','.join(sorted(sectors))}\t{key}")
    print(f"cross_sector_keys={cross}")

    print("field\tsector_a\tkey_a\tsector_b\tkey_b")
    spacing = 0
    for field, entries in sorted(by_field.items()):
        flat = []
        for sector, _full_path, keys in entries:
            for key in keys:
                flat.append((sector, key, "".join(key.split())))
        for index, (sector_a, key_a, folded_a) in enumerate(flat):
            for sector_b, key_b, folded_b in flat[index + 1:]:
                if key_a != key_b and folded_a == folded_b and folded_a:
                    spacing += 1
                    print(f"{field}\t{sector_a}\t{key_a}\t{sector_b}\t{key_b}")
    print(f"spacing_pairs={spacing}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Validate mirrored Skill files, source licenses, image previews and style metadata."""
import json
import hashlib
import re
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[1]

def validate_poster_styles(root, presets):
    """Validate the mirrored inventory against the upstream style index when present."""
    poster = root / "skills/poster-generator"
    keys = [x["key"] for x in presets if x["skill_id"] == "poster-generator"]
    actual = {p.stem for p in (poster / "references/styles").glob("*.md")}
    assert len(keys) == len(set(keys)), "duplicate poster style key"
    assert set(keys) == actual, "poster catalogue differs from mirrored style cards"
    index = poster / "references/style-index.md"
    if index.is_file():
        declared = re.findall(r"(?m)^\|\s*`([a-z0-9-]+)`\s*\|", index.read_text(encoding="utf-8"))
        assert len(declared) >= 20 and len(declared) == len(set(declared)), "poster style index incomplete or duplicate"
        assert set(declared) == actual, "poster style index differs from mirrored cards"
        for helper in ("festival_year.py", "composite_overlay.py"):
            assert (poster / "scripts" / helper).is_file(), "missing poster helper: " + helper
    else:
        # Preserve validation of the previous 20-style snapshot before it is synchronized.
        assert len(actual) == 20, "legacy poster inventory differs from 20 styles"


def main():
    sources=yaml.safe_load((ROOT/"config/sources.yaml").read_text(encoding="utf-8"))["sources"]
    lock=json.loads((ROOT/"config/upstream-lock.json").read_text(encoding="utf-8"))["sources"]
    catalog=json.loads((ROOT/"catalog/skills.json").read_text(encoding="utf-8"))["skills"]
    presets=json.loads((ROOT/"catalog/styles.json").read_text(encoding="utf-8"))["presets"]
    ids=[x["id"] for x in catalog]
    assert len(ids)==len(set(ids)), "duplicate skill id"
    assert len(catalog)>=80, "incomplete Skill import"
    assert sum(x["source_id"]=="wibi-style" for x in catalog)>=51, "Wibi Skills incomplete"
    assert sum(x["source_id"]=="photo-to-poster" for x in catalog)==14, "Photo-to-Poster 14 Skills incomplete"
    assert sum(x["skill_id"]=="image-style-transfer" for x in presets)==80, "80 image styles missing"
    assert sum(x["skill_id"]=="anime-image-restyle" for x in presets)==71, "71 anime styles missing"
    validate_poster_styles(ROOT, presets)
    assert sum(x["skill_id"]=="photo-editing-craft" for x in presets)==14, "14 retouch recipes missing"
    assert len(sources)==len(lock), "source lock count differs"
    new_ids={"xxg-portrait-rebuild-light", "portrait-light", "genai-portrait",
             "photo-retouch-pro", "atlas-portrait-suite"}
    assert new_ids.issubset(set(ids)), "missing portrait lighting Skills"
    assert "photo-retouch" not in ids, "unlicensed external Skill must not be vendored"
    local=yaml.safe_load((ROOT/"catalog/local-skills.yaml").read_text(encoding="utf-8"))["skills"]
    assert {x["id"] for x in local} == {x["id"] for x in catalog if x["source_id"]=="atlas-original"}
    assert all((ROOT / x["path"] / "SKILL.md").is_file() for x in local)
    recipes=json.loads((ROOT/"skills/atlas-portrait-suite/references/presets.json").read_text(encoding="utf-8"))
    assert len(recipes["presets"]) == 5
    extern=yaml.safe_load((ROOT/"catalog/external-skills.yaml").read_text(encoding="utf-8"))
    assert len(extern["skills"])>=5 and len(extern["tools"])>=1
    for x in catalog:
        parent=ROOT/x["path"]
        assert (parent/"SKILL.md").is_file(), "missing Skill: "+x["id"]
        assert x["upstream_commit"], "missing provenance for "+x["id"]
        if x.get("preview"):
            assert (ROOT/x["preview"]).is_file(), "broken preview: "+x["id"]
        if x["source_id"]=="wibi-style":
            assert (parent/"LICENSE").is_file(), "Wibi LICENSE missing: "+x["id"]
            assert (parent/"NOTICE").is_file(), "Wibi NOTICE missing: "+x["id"]
            assert x["preview"] and (ROOT/x["preview"]).is_file(), "Wibi preview missing: "+x["id"]
    for s in sources:
        assert (ROOT/"LICENSES"/s["id"]/"LICENSE").is_file(), "upstream LICENSE missing"
        snap=lock[s["id"]]
        manifest_digest=hashlib.sha256(
            json.dumps(s, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        assert snap.get("manifest_sha256")==manifest_digest, "manifest drift: "+s["id"]
        for path, digest in snap.get("files", {}).items():
            file=ROOT/path
            assert file.is_file(), "missing mirrored file: "+path
            assert hashlib.sha256(file.read_bytes()).hexdigest()==digest, "mirror drift: "+path
    for p in (ROOT/"skills").rglob("*"):
        assert not p.is_symlink(), "symlink not allowed: "+str(p)
    print("OK:",len(catalog),"Skills,",len(presets),"style presets,",len(sources),"sources")

if __name__=="__main__":
    main()

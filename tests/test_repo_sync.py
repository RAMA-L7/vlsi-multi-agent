"""Sync guards: website/public copies must byte-match their canonical sources.

The discovery files (llms.txt, llms-full.txt, robots.txt, sitemap.xml) live at
the repo root and are copied into website/public/ so GitHub Pages serves them
at the site root. The hosted dashboard demo is a copy of
weft-dashboard/dashboard.html. These tests fail on drift so the copies can
never silently diverge (regenerate with: cp llms.txt llms-full.txt robots.txt
sitemap.xml website/public/ && cp weft-dashboard/dashboard.html
website/public/dashboard.html).
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DISCOVERY_FILES = ["llms.txt", "llms-full.txt", "robots.txt", "sitemap.xml"]


def test_discovery_copies_in_sync():
    for name in DISCOVERY_FILES:
        root_file = ROOT / name
        public_file = ROOT / "website" / "public" / name
        assert root_file.exists(), f"missing canonical {name}"
        assert public_file.exists(), f"missing website/public/{name} (copy the root file)"
        assert root_file.read_bytes() == public_file.read_bytes(), (
            f"website/public/{name} drifted from {name} — re-copy it"
        )


def test_dashboard_demo_copy_in_sync():
    src = ROOT / "weft-dashboard" / "dashboard.html"
    copy = ROOT / "website" / "public" / "dashboard.html"
    assert copy.exists(), "missing website/public/dashboard.html demo copy"
    assert src.read_bytes() == copy.read_bytes(), (
        "website/public/dashboard.html drifted from weft-dashboard/dashboard.html — re-copy it"
    )


def test_pages_workflow_builds_with_basepath():
    workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert "NEXT_PUBLIC_BASE_PATH: /vlsi-multi-agent" in workflow
    assert "deploy-pages" in workflow
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "website-build" in ci, "CI must build the website on PRs (job: website-build)"

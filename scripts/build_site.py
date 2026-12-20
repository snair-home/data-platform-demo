"""Assemble the deployable site into public/.

- copies site/ (page, script, styles)
- vendors DuckDB-WASM and Chart.js from node_modules (no third-party CDN at runtime)
- inlines data/summary.md into the page so non-JavaScript readers get the findings
- writes robots.txt and llms.txt

Run after: npm ci, and scripts/export_marts.py.
"""
import html
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PUBLIC = ROOT / "public"
NM = ROOT / "node_modules"

# duckdb-browser.mjs imports "apache-arrow" by bare name, which a plain static page
# cannot resolve, so it is bundled with esbuild (see bundle_duckdb below).
VENDOR = {
    "duckdb": [
        NM / "@duckdb/duckdb-wasm/dist/duckdb-eh.wasm",
        NM / "@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js",
    ],
    "chart": [NM / "chart.js/dist/chart.umd.min.js"],
}


def bundle_duckdb() -> None:
    esbuild = NM / ".bin" / "esbuild"
    if not esbuild.exists():
        raise SystemExit("Missing esbuild. Run `npm ci` first.")
    out = PUBLIC / "vendor" / "duckdb"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            str(esbuild),
            str(NM / "@duckdb/duckdb-wasm/dist/duckdb-browser.mjs"),
            "--bundle", "--format=esm", "--minify",
            f"--outfile={out / 'duckdb-browser.mjs'}",
        ],
        check=True,
    )


def main() -> None:
    site_url = os.environ.get("SITE_URL", "").rstrip("/")
    for f in SITE.iterdir():
        if f.is_file() and f.name != "llms.template.txt":
            shutil.copy(f, PUBLIC / f.name)
    for folder, files in VENDOR.items():
        dest = PUBLIC / "vendor" / folder
        dest.mkdir(parents=True, exist_ok=True)
        for f in files:
            if not f.exists():
                raise SystemExit(f"Missing {f}. Run `npm ci` first.")
            shutil.copy(f, dest / f.name)

    bundle_duckdb()

    summary = (PUBLIC / "data" / "summary.md").read_text(encoding="utf-8")
    page = (PUBLIC / "index.html").read_text(encoding="utf-8")
    page = page.replace("<!--SUMMARY-->", html.escape(summary))
    hooks = [
        line.lstrip("- ").strip()
        for line in summary.splitlines()
        if line.startswith(("- The rush hour crawl", "- Highest recorded tipping"))
    ]
    tldr = " ".join(hooks)
    page = page.replace("<!--TLDR-->", html.escape(tldr))
    (PUBLIC / "index.html").write_text(page, encoding="utf-8")
    shutil.copy(PUBLIC / "data" / "summary.md", PUBLIC / "summary.md")

    llms = (SITE / "llms.template.txt").read_text(encoding="utf-8")
    llms = llms.replace("{{SITE_URL}}", site_url or ".").replace("{{SUMMARY}}", summary.strip())
    (PUBLIC / "llms.txt").write_text(llms, encoding="utf-8")
    sitemap = f"{site_url}/sitemap.xml" if site_url else None
    (PUBLIC / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n" + (f"Sitemap: {sitemap}\n" if sitemap else ""), encoding="utf-8"
    )
    if site_url:
        (PUBLIC / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"  <url><loc>{site_url}/</loc></url>\n</urlset>\n",
            encoding="utf-8",
        )
    print(f"Site assembled in {PUBLIC}")


if __name__ == "__main__":
    main()

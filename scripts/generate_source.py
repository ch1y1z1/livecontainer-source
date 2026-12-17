#!/usr/bin/env python3
"""Generate an AltStore / LiveContainer / SideStore compatible apps.json from GitHub Releases."""

from __future__ import annotations

import argparse
import json
import os
import plistlib
import re
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from typing import Any

USER_AGENT = "ch1y1z1-livecontainer-source-generator/1.0"


def http_get_bytes(url: str, token: str | None = None, accept: str | None = None) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if accept:
        headers["Accept"] = accept
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def http_get_json(url: str, token: str | None = None) -> Any:
    raw = http_get_bytes(url, token=token, accept="application/vnd.github+json")
    return json.loads(raw.decode("utf-8"))


def normalize_version(raw: str) -> str:
    return raw.strip().lstrip("vV")


def short_date(iso_ts: str) -> str:
    if not iso_ts:
        return ""
    return iso_ts.split("T", 1)[0]


def inspect_ipa_info_plist(download_url: str) -> dict[str, Any]:
    """Fallback when a release does not ship ios-metadata.json: read Info.plist from the .ipa."""
    data = http_get_bytes(download_url)
    with tempfile.NamedTemporaryFile(suffix=".ipa") as tmp:
        tmp.write(data)
        tmp.flush()
        with zipfile.ZipFile(tmp.name, "r") as zf:
            for name in zf.namelist():
                if re.match(r"^Payload/[^/]+\.app/Info\.plist$", name):
                    with zf.open(name) as pf:
                        return plistlib.load(pf)
    return {}


def build_versions_for_app(
    app_cfg: dict[str, Any],
    releases: list[dict[str, Any]],
    *,
    max_versions: int,
    token: str | None = None,
    fetch_json_fn=http_get_json,
    inspect_ipa_fn=inspect_ipa_info_plist,
) -> list[dict[str, Any]]:
    pattern = re.compile(app_cfg.get("ipaAssetPattern", r"\.ipa$"))
    meta_name = app_cfg.get("metadataAssetName", "ios-metadata.json")
    include_pre = bool(app_cfg.get("includePrereleases", False))
    default_min_os = str(app_cfg.get("minOSVersion", "17.0"))

    ordered = sorted(
        releases,
        key=lambda r: r.get("published_at") or r.get("created_at") or "",
        reverse=True,
    )

    versions: list[dict[str, Any]] = []
    for rel in ordered:
        if rel.get("draft"):
            continue
        if rel.get("prerelease") and not include_pre:
            continue

        assets = rel.get("assets") or []
        ipa_asset = next((a for a in assets if pattern.search(a.get("name", ""))), None)
        if not ipa_asset:
            continue

        download_url = ipa_asset.get("browser_download_url", "").strip()
        if not download_url:
            continue

        meta: dict[str, Any] = {}
        meta_asset = next((a for a in assets if a.get("name") == meta_name), None)
        if meta_asset and meta_asset.get("browser_download_url"):
            try:
                meta = fetch_json_fn(meta_asset["browser_download_url"], token=None)
            except Exception as exc:
                print(
                    f"[warn] failed to fetch {meta_name} for {app_cfg['repo']} {rel.get('tag_name')}: {exc}",
                    file=sys.stderr,
                )

        if not meta and app_cfg.get("inspectIpaFallback", True):
            try:
                plist = inspect_ipa_fn(download_url)
                if plist:
                    meta = {
                        "version": plist.get("CFBundleShortVersionString"),
                        "buildNumber": str(plist.get("CFBundleVersion", "")),
                        "minOSVersion": str(plist.get("MinimumOSVersion", default_min_os)),
                    }
            except Exception as exc:
                print(
                    f"[warn] failed to inspect IPA Info.plist for {app_cfg['repo']} {rel.get('tag_name')}: {exc}",
                    file=sys.stderr,
                )

        version = normalize_version(str(meta.get("version") or rel.get("tag_name") or ""))
        if not version:
            continue

        build_number = str(meta.get("buildNumber") or "").strip()
        min_os = str(meta.get("minOSVersion") or default_min_os).strip()
        release_date = rel.get("published_at") or rel.get("created_at") or ""
        size = int(ipa_asset.get("size") or meta.get("ipaSize") or 0)
        description = (rel.get("body") or "").strip()

        entry: dict[str, Any] = {
            "version": version,
            "date": release_date,
            "localizedDescription": description,
            "downloadURL": download_url,
            "size": size,
            "minOSVersion": min_os,
        }
        if build_number:
            # LiveContainer's LCAltStoreSourcesView decodes "buildNumber",
            # while AltStore / SideStore v2 spec reads "buildVersion".
            entry["buildNumber"] = build_number
            entry["buildVersion"] = build_number

        versions.append(entry)
        if len(versions) >= max_versions:
            break

    return versions


def build_source(
    config: dict[str, Any],
    *,
    token: str | None = None,
    strict: bool = False,
    fetch_json_fn=http_get_json,
    inspect_ipa_fn=inspect_ipa_info_plist,
) -> dict[str, Any]:
    max_versions = int(config.get("maxVersionsPerApp", 20))
    apps_out: list[dict[str, Any]] = []

    for app_cfg in config.get("apps", []):
        repo = app_cfg["repo"]
        api_url = f"https://api.github.com/repos/{repo}/releases?per_page=30"
        releases = fetch_json_fn(api_url, token=token)
        if not isinstance(releases, list):
            raise RuntimeError(f"Unexpected GitHub Releases response for {repo}: {type(releases).__name__}")

        versions = build_versions_for_app(
            app_cfg,
            releases,
            max_versions=max_versions,
            token=token,
            fetch_json_fn=fetch_json_fn,
            inspect_ipa_fn=inspect_ipa_fn,
        )
        if not versions:
            msg = f"No releases with matching .ipa asset found for {repo}"
            if strict:
                raise RuntimeError(msg)
            print(f"[warn] {msg}; skipping app entry.", file=sys.stderr)
            continue

        latest = versions[0]
        app_entry: dict[str, Any] = {
            "name": app_cfg["name"],
            "bundleIdentifier": app_cfg["bundleIdentifier"],
            "developerName": app_cfg.get("developerName", ""),
            "subtitle": app_cfg.get("subtitle", ""),
            "localizedDescription": app_cfg.get("localizedDescription", ""),
            "iconURL": app_cfg.get("iconURL", ""),
            "tintColor": app_cfg.get("tintColor", config.get("tintColor", "#1A56DB")),
            "category": app_cfg.get("category", "utilities"),
            "beta": bool(app_cfg.get("includePrereleases", False)),
            # Top-level legacy fields mirror versions[0] for maximum compatibility.
            "version": latest["version"],
            "versionDate": short_date(latest["date"]),
            "versionDescription": latest["localizedDescription"],
            "downloadURL": latest["downloadURL"],
            "size": latest["size"],
            "versions": versions,
        }
        if app_cfg.get("screenshotURLs"):
            app_entry["screenshotURLs"] = app_cfg["screenshotURLs"]

        apps_out.append(app_entry)

    source: dict[str, Any] = {
        "name": config["name"],
        "identifier": config["identifier"],
        "subtitle": config.get("subtitle", ""),
        "description": config.get("description", ""),
        "iconURL": config.get("iconURL", ""),
        "tintColor": config.get("tintColor", "#1A56DB"),
        "website": config.get("website", ""),
        "sourceURL": config.get("sourceURL", ""),
        "apps": apps_out,
        "news": config.get("news", []),
    }
    if config.get("headerURL"):
        source["headerURL"] = config["headerURL"]
    return source


def validate_source(source: dict[str, Any]) -> None:
    if not source.get("name") or not source.get("identifier"):
        raise ValueError("Source must have non-empty name and identifier")
    if not isinstance(source.get("apps"), list):
        raise ValueError("Source apps must be a list")
    for app in source["apps"]:
        for key in ("name", "bundleIdentifier", "downloadURL", "version"):
            if not app.get(key):
                raise ValueError(f"App entry missing required field {key}: {app}")
        versions = app.get("versions")
        if not isinstance(versions, list) or not versions:
            raise ValueError(f"App {app['bundleIdentifier']} must have non-empty versions array")
        for v in versions:
            if not v.get("version") or not v.get("downloadURL"):
                raise ValueError(f"Version entry missing version or downloadURL: {v}")
            if not str(v["downloadURL"]).startswith("https://"):
                raise ValueError(f"downloadURL must be HTTPS: {v['downloadURL']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate LiveContainer / AltStore apps.json")
    parser.add_argument("--config", default="sources.config.json", help="Path to sources.config.json")
    parser.add_argument("--output", default="apps.json", help="Output path for apps.json")
    parser.add_argument("--strict", action="store_true", help="Fail if any configured app has no .ipa releases")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as f:
        config = json.load(f)

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or None
    source = build_source(config, token=token, strict=args.strict)
    validate_source(source)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(source, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"Generated {args.output} with {len(source['apps'])} app(s).")
    for app in source["apps"]:
        v0 = app["versions"][0]
        bn = f" ({v0['buildNumber']})" if v0.get("buildNumber") else ""
        print(f"  - {app['name']} [{app['bundleIdentifier']}]: {v0['version']}{bn} ({len(app['versions'])} version(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

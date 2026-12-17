#!/usr/bin/env python3
"""Unit tests for generate_source.py."""

import unittest

from generate_source import build_source, validate_source


class GenerateSourceTests(unittest.TestCase):
    def test_dual_build_fields_and_newest_first_ordering(self) -> None:
        config = {
            "name": "ch1y1z1 Apps",
            "identifier": "dev.ch1y1z1.livecontainer-source",
            "sourceURL": "https://ch1y1z1.github.io/livecontainer-source/apps.json",
            "apps": [
                {
                    "repo": "ch1y1z1/luci-shell",
                    "name": "LuCI Shell",
                    "bundleIdentifier": "dev.ch1y1z1.lucishell",
                    "developerName": "ch1y1z1",
                    "subtitle": "OpenWrt LuCI 免密安全壳客户端",
                    "iconURL": "https://raw.githubusercontent.com/ch1y1z1/luci-shell/main/resources/icon.png",
                    "ipaAssetPattern": r"^luci-shell-.*\.ipa$",
                    "metadataAssetName": "ios-metadata.json",
                    "minOSVersion": "17.0",
                }
            ],
        }

        releases = [
            {
                "tag_name": "v1.0.0",
                "draft": False,
                "prerelease": False,
                "published_at": "2026-12-10T10:00:00Z",
                "body": "Initial release",
                "assets": [
                    {
                        "name": "luci-shell-1.0.0.ipa",
                        "size": 15000000,
                        "browser_download_url": "https://github.com/ch1y1z1/luci-shell/releases/download/v1.0.0/luci-shell-1.0.0.ipa",
                    }
                ],
            },
            {
                "tag_name": "v1.1.0",
                "draft": False,
                "prerelease": False,
                "published_at": "2026-12-17T08:00:00Z",
                "body": "Add iOS target",
                "assets": [
                    {
                        "name": "luci-shell-1.1.0.ipa",
                        "size": 16200000,
                        "browser_download_url": "https://github.com/ch1y1z1/luci-shell/releases/download/v1.1.0/luci-shell-1.1.0.ipa",
                    },
                    {
                        "name": "ios-metadata.json",
                        "size": 256,
                        "browser_download_url": "https://github.com/ch1y1z1/luci-shell/releases/download/v1.1.0/ios-metadata.json",
                    },
                ],
            },
        ]

        def fake_fetch(url: str, token=None):
            if url.endswith("/releases?per_page=30"):
                return releases
            if url.endswith("/ios-metadata.json"):
                return {
                    "version": "1.1.0",
                    "buildNumber": "6",
                    "minOSVersion": "17.0",
                }
            raise AssertionError(f"Unexpected URL: {url}")

        src = build_source(
            config,
            strict=True,
            fetch_json_fn=fake_fetch,
            inspect_ipa_fn=lambda _: {},
        )
        validate_source(src)

        self.assertEqual(len(src["apps"]), 1)
        app = src["apps"][0]
        self.assertEqual(app["version"], "1.1.0")
        self.assertEqual(app["versionDate"], "2026-12-17")
        self.assertEqual(app["size"], 16200000)
        self.assertEqual(len(app["versions"]), 2)
        latest = app["versions"][0]
        self.assertEqual(latest["version"], "1.1.0")
        self.assertEqual(latest["buildNumber"], "6")
        self.assertEqual(latest["buildVersion"], "6")
        self.assertEqual(latest["minOSVersion"], "17.0")
        self.assertEqual(app["versions"][1]["version"], "1.0.0")


if __name__ == "__main__":
    unittest.main()

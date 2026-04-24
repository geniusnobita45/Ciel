"""
Ciel — Host Browser Runtime (Live Host Integration)

Real Playwright browser execution. Detect installed browsers.
Save outputs physically. No hardcoded titles. No fake proofs.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass

from runtime.live_host.host_paths import HostPaths
from runtime.audit.immutable_chain import ImmutableChain

try:
    from playwright.sync_api import sync_playwright
    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    _PLAYWRIGHT_AVAILABLE = False


@dataclass(frozen=True)
class BrowseResult:
    success: bool
    url: str
    title: str
    content: str
    content_length: int
    saved_file: str
    rationale: str


class HostBrowserRuntime:
    """Real browser execution on real host."""

    @classmethod
    def detect_browsers(cls) -> dict[str, bool]:
        """Detect installed browsers on host."""
        local = os.environ.get("LOCALAPPDATA", "")
        prog = os.environ.get("PROGRAMFILES", "")
        prog86 = os.environ.get("PROGRAMFILES(X86)", "")

        return {
            "chrome": os.path.exists(os.path.join(prog, "Google", "Chrome", "Application", "chrome.exe"))
                      or os.path.exists(os.path.join(prog86, "Google", "Chrome", "Application", "chrome.exe")),
            "edge": os.path.exists(os.path.join(prog86, "Microsoft", "Edge", "Application", "msedge.exe"))
                     or os.path.exists(os.path.join(prog, "Microsoft", "Edge", "Application", "msedge.exe")),
            "playwright_chromium": _PLAYWRIGHT_AVAILABLE,
        }

    @classmethod
    def navigate_and_extract(cls, url: str, save_to: str = "") -> BrowseResult:
        """Navigate to URL, extract title + content, optionally save to file."""
        if not _PLAYWRIGHT_AVAILABLE:
            return BrowseResult(
                success=False, url=url, title="", content="", content_length=0,
                saved_file="",
                rationale="FAIL CLOSED: Playwright not installed.",
            )

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                page.goto(url, timeout=15000)
                page.wait_for_load_state("domcontentloaded")

                title = page.title()
                content = page.inner_text("body")
                content_length = len(content)

                browser.close()
        except Exception as e:
            ImmutableChain.append("HOST_BROWSER", "NAVIGATE_FAILED", url,
                                   True, False, str(e)[:200])
            return BrowseResult(
                success=False, url=url, title="", content="", content_length=0,
                saved_file="",
                rationale=f"FAILED: {e}",
            )

        ImmutableChain.append("HOST_BROWSER", "NAVIGATE", url,
                               True, True, f"title='{title}', chars={content_length}")

        # Save to file if requested
        saved_file = ""
        if save_to:
            try:
                os.makedirs(os.path.dirname(save_to) or ".", exist_ok=True)
                with open(save_to, "w", encoding="utf-8") as f:
                    f.write(f"URL: {url}\n")
                    f.write(f"Title: {title}\n")
                    f.write(f"Extracted: {time.ctime()}\n")
                    f.write(f"Content Length: {content_length}\n\n")
                    f.write(content)
                saved_file = save_to
                ImmutableChain.append("HOST_BROWSER", "SAVE", save_to,
                                       True, True, f"size={os.path.getsize(save_to)}")
            except Exception as e:
                ImmutableChain.append("HOST_BROWSER", "SAVE_FAILED", save_to,
                                       True, False, str(e)[:200])

        return BrowseResult(
            success=True, url=url, title=title,
            content=content, content_length=content_length,
            saved_file=saved_file,
            rationale=f"REAL: Navigated to {url}. Title='{title}'. "
                       f"{content_length} chars extracted.",
        )

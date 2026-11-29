"""Uji antarmuka otomatis: muat halaman, klik stasiun, ganti lapisan, animasi timeline."""
# Jalankan:  python tools/ui_test.py
import sys
import time

from playwright.sync_api import sync_playwright

BASE = "http://localhost:5000"
SHOTS = "cache/shots"
import os as _os
_os.makedirs(SHOTS, exist_ok=True)
errors = []


def launch_browser(p):
    """Pakai browser yang tersedia di mesin (Chrome, Edge, lalu Chromium)."""
    for channel in ("chrome", "msedge", None):
        try:
            kwargs = {"headless": True}
            if channel:
                kwargs["channel"] = channel
            return p.chromium.launch(**kwargs)
        except Exception:
            continue
    raise RuntimeError("Tidak ada browser Playwright yang bisa dipakai")


def main():
    with sync_playwright() as p:
        browser = launch_browser(p)
        page = browser.new_page(viewport={"width": 1600, "height": 900})

        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}")
                if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector(".layer-btn", timeout=20000)
        page.wait_for_timeout(1200)

        print("layer buttons :", page.locator(".layer-btn").count())
        print("timeline max  :", page.get_attribute("#slider", "max"))
        print("default date  :", page.inner_text("#tl-date"))
        page.screenshot(path=f"{SHOTS}/01_default.png")

        # ── pilih stasiun lewat pencarian ──
        page.fill("#search", "Juanda")
        page.wait_for_selector("#search-results button", timeout=8000)
        page.click("#search-results button")
        page.wait_for_timeout(2600)

        print("panel open    :", "with-panel" in page.get_attribute(".stage", "class"))
        print("station name  :", page.inner_text("#st-name"))
        print("readout cells :", page.locator(".ro-cell").count())
        print("fc cards      :", page.locator(".fc-card").count())
        print("charts        :", page.locator(".chart-block svg").count())
        print("plain summary :", page.locator(".plain-card p").first.inner_text()[:110])
        page.screenshot(path=f"{SHOTS}/02_station.png")

        # ── panduan untuk pembaca awam ──
        page.click("#btn-guide")
        print("guide title   :", page.inner_text("#modal-title"))
        print("guide items   :", page.locator(".guide-item").count())
        page.screenshot(path=f"{SHOTS}/02a_guide.png")
        page.click("#modal-close")

        # ── proyeksi musiman mingguan (1-3 tahun) ──
        page.wait_for_selector("#seasonal-body svg", timeout=45000)
        print("seasonal svgs :", page.locator("#seasonal-body svg").count())
        print("seasonal 1y   :", page.locator("#seasonal-body .seasonal-chart .u").first.inner_text())
        page.click('#seasonal-years button[data-years="3"]')
        page.wait_for_function(
            "document.querySelector('#seasonal-body')?.textContent.includes('2023')",
            timeout=30000,
        )
        print("seasonal 3y   :", page.locator("#seasonal-body .seasonal-chart .u").first.inner_text())
        print("seasonal bars :", page.locator("#seasonal-body .seasonal-chart rect").count())
        page.screenshot(path=f"{SHOTS}/02b_seasonal.png")

        # ── pindah ke lapisan angin ──
        page.wait_for_timeout(600)          # tunggu transisi panel selesai
        page.click('.layer-btn[data-var="ff_avg"]')
        page.wait_for_function("state.var === 'ff_avg'", timeout=10000)
        page.wait_for_timeout(1800)
        print("wind arrows   :", page.locator(".wind-arrow").count())
        print("legend label  :", page.inner_text("#legend-label"))
        page.screenshot(path=f"{SHOTS}/03_wind.png")

        # ── lapisan kondisi cuaca ──
        page.click('.layer-btn[data-var="kondisi"]')
        page.wait_for_function("state.var === 'kondisi'", timeout=10000)
        page.wait_for_timeout(1800)
        print("cat legend rows:", page.locator(".cat-row").count())
        print("cond markers   :", page.locator(".stn-dot").count())
        page.screenshot(path=f"{SHOTS}/07_condition.png")

        # ── lapisan arah mata angin ──
        page.click('.layer-btn[data-var="arah"]')
        page.wait_for_function("state.var === 'arah'", timeout=10000)
        page.wait_for_timeout(2000)
        print("dir rows       :", page.evaluate("(state.dirRows||[]).length"))
        print("dir arrows     :", page.locator(".dir-arrow").count())
        print("dir legend     :", page.locator(".cat-row").count())
        page.screenshot(path=f"{SHOTS}/09_direction.png")

        # ── lompat ke prakiraan ──
        page.click('.jump[data-jump="fc"]')
        page.wait_for_timeout(2400)
        print("badge         :", page.inner_text("#tl-badge"))
        print("lead          :", page.inner_text("#tl-lead"))
        print("date          :", page.inner_text("#tl-date"))
        print("band paths    :", page.locator('.chart-block svg path[fill-opacity="0.16"]').count())
        print("fc ranges     :", page.locator(".fc-card .r").count())
        page.screenshot(path=f"{SHOTS}/04_forecast.png")

        # ── metrik model ──
        page.click("#btn-metrics")
        page.wait_for_timeout(1200)
        print("metric rows   :", page.locator(".metric-table tbody tr").count())
        print("cm cells      :", page.locator(".cm-cell").count())
        page.screenshot(path=f"{SHOTS}/05_metrics.png")
        page.click("#modal-close")

        # ── mode seluler ──
        page.set_viewport_size({"width": 414, "height": 896})
        page.wait_for_timeout(1500)
        page.screenshot(path=f"{SHOTS}/06_mobile.png")

        browser.close()

    print("\n--- console errors ---")
    print("\n".join(errors) if errors else "(tidak ada)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

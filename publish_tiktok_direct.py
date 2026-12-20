"""TikTok 直发脚本：基于诊断验证路径（有头 + page 级 locator + 关自动检查弹窗）。"""
import asyncio
import sys
import conf
from patchright.async_api import async_playwright
from utils.base_social_media import set_init_script

VIDEO = sys.argv[1] if len(sys.argv) > 1 else r"D:\AI\Video\每日成语视频工作流\09_数字人工作流\成片\2026-12-20_持续胜过猛烈.mp4"
TITLE = sys.argv[2] if len(sys.argv) > 2 else "持续胜过猛烈 Daily Wisdom"
ACCOUNT = sys.argv[3] if len(sys.argv) > 3 else "creator"
COOKIE = rf"D:\AI\social-auto-upload\cookies\tk_uploader\{ACCOUNT}.json"
STATE = r"D:\AI\Video\每日成语视频工作流\09_数字人工作流\状态"


async def dismiss(page):
    """关闭所有可能拦截的浮层弹窗。"""
    for label in ("Cancel", "Got it", "Turn on", "Continue", "Okay", "I understand", "Done"):
        btn = page.get_by_role("button", name=label, exact=True)
        if await btn.count() > 0:
            try:
                await btn.first.click(timeout=1500)
                print(f"  [dismiss] 点了: {label}", flush=True)
                return
            except Exception:
                pass
    try:
        x = page.locator('button[aria-label="Close"], [role="dialog"] button[aria-label="Close"]')
        if await x.count() > 0:
            await x.first.click(timeout=1500)
            print("  [dismiss] 点了 Close", flush=True)
    except Exception:
        pass


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=False)
        ctx = await b.new_context(storage_state=COOKIE)
        ctx = await set_init_script(ctx)
        page = await ctx.new_page()
        page.set_default_timeout(15000)

        await page.goto("https://www.tiktok.com/tiktokstudio/upload", wait_until="domcontentloaded", timeout=40000)
        await page.wait_for_timeout(5000)
        await dismiss(page)
        print("[1] 上传页就绪", flush=True)

        # 选文件
        sel = page.locator('button:has-text("Select video"):visible')
        if await sel.count() == 0:
            sel = page.locator('button[aria-label="Select video"]')
        async with page.expect_file_chooser() as fc:
            await sel.first.click()
        fc = await fc.value
        await fc.set_files(VIDEO)
        print("[2] 文件已上传", flush=True)
        await page.wait_for_timeout(8000)
        await dismiss(page)

        # 填标题
        ed = page.locator('div.public-DraftEditor-content')
        await ed.first.wait_for(state='visible', timeout=20000)
        await ed.first.evaluate("el => el.focus()")
        await page.keyboard.press("Control+A")
        await page.keyboard.insert_text(TITLE)
        await page.wait_for_timeout(2000)
        print("[3] 标题已填:", TITLE, flush=True)

        # 关自动检查弹窗 + 等 Post 可用
        await dismiss(page)
        post = page.locator('button[data-e2e="post_video_button"]')
        for i in range(15):
            await dismiss(page)
            if await post.count() > 0:
                if await post.first.get_attribute("disabled") is None:
                    break
            await page.wait_for_timeout(1000)
        print("[4] Post按钮就绪, disabled:", await post.first.get_attribute("disabled") if await post.count() else "N/A", flush=True)

        await page.screenshot(path=STATE + r"\tiktok_direct_before_post.png")
        await dismiss(page)

        # 点 Post
        await post.first.click(timeout=8000)
        print("[5] Post 已点击", flush=True)

        # 等发布成功（URL 跳 content）
        ok = False
        for i in range(40):
            if "/tiktokstudio/content" in page.url:
                ok = True
                break
            await page.wait_for_timeout(1000)
            if i % 5 == 0:
                print(f"  [wait] {i+1}s url={page.url[:70]}", flush=True)
        print("[6] 跳转成功:", ok, "URL:", page.url, flush=True)

        if ok:
            await page.wait_for_timeout(3000)
            txt = (await page.locator('body').inner_text())[:600]
            print("[7] content页含标题:", "持续胜过猛烈" in txt, flush=True)

        await page.screenshot(path=STATE + r"\tiktok_direct_after_post.png")
        await ctx.storage_state(path=COOKIE)
        print("[8] cookie 已保存", flush=True)
        await b.close()
        if not ok:
            raise RuntimeError("TikTok 发布超时：未跳转到 content 页")

asyncio.run(main())

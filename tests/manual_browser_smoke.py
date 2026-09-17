"""Final navigation test - properly click sidebar items via JS includes() match."""
import asyncio
import json
import time
import urllib.request

from websockets.asyncio.client import connect


class CDPSession:
    def __init__(self, ws):
        self.ws = ws
        self.msg_id = 0
        self.futures = {}
        self.events = asyncio.Queue()

    async def start(self):
        asyncio.create_task(self._listen())

    async def _listen(self):
        try:
            while True:
                raw = await self.ws.recv()
                data = json.loads(raw)
                if "id" in data and data["id"] in self.futures:
                    self.futures.pop(data["id"]).set_result(data)
                else:
                    await self.events.put(data)
        except Exception:
            pass

    async def call(self, method, params=None, timeout=20):
        self.msg_id += 1
        mid = self.msg_id
        fut = asyncio.get_event_loop().create_future()
        self.futures[mid] = fut
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        try:
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            self.futures.pop(mid, None)
            return {"_timeout": True}

    async def eval_js(self, expr):
        r = await self.call("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if "result" in r and "result" in r["result"]:
            return r["result"]["result"].get("value")
        return None

    async def collect_events(self, sec):
        out = []
        deadline = time.time() + sec
        while time.time() < deadline:
            try:
                ev = await asyncio.wait_for(self.events.get(), timeout=0.2)
                out.append(ev)
            except asyncio.TimeoutError:
                pass
        return out

    async def stop(self):
        await self.ws.close()


async def main():
    tabs_raw = urllib.request.urlopen("http://127.0.0.1:9222/json").read()
    tabs = json.loads(tabs_raw)
    page_tab = next((t for t in tabs if t.get("type") == "page"), None)
    ws_url = page_tab["webSocketDebuggerUrl"]
    ws = await connect(ws_url, max_size=10 * 1024 * 1024)
    cdp = CDPSession(ws)
    await cdp.start()
    try:
        await cdp.call("Runtime.enable")
        await cdp.call("Page.enable")
        await cdp.call("Network.enable")

        # Load home
        print("Loading home /")
        await cdp.call("Page.navigate", {"url": "http://127.0.0.1:8501/"})
        await cdp.collect_events(8)

        # Get list of all labels
        labels_list = await cdp.eval_js("""(() => {
            const group = document.querySelector('[data-testid=stSidebar] [role=radiogroup]');
            if (!group) return 'no_group';
            return Array.from(group.querySelectorAll('label')).map(l => l.innerText.trim());
        })()""")
        print(f"Available labels: {labels_list}")

        async def click_and_verify(label_match, expected_content):
            click_js = f"""(() => {{
                const group = document.querySelector('[data-testid=stSidebar] [role=radiogroup]');
                for (const lbl of group.querySelectorAll('label')) {{
                    if (lbl.innerText && lbl.innerText.includes('{label_match}')) {{
                        lbl.click();
                        return 'clicked: ' + lbl.innerText.trim();
                    }}
                }}
                return 'not_found';
            }})()"""
            click_result = await cdp.eval_js(click_js)
            await cdp.collect_events(5)
            body = await cdp.eval_js("document.body.innerText") or ""
            has_exception_el = await cdp.eval_js('!!document.querySelector(".stException")')
            has_recursion = "RecursionError" in body
            has_expected = expected_content in body
            print(f"  click '{label_match}': {click_result}")
            print(f"  body_len={len(body)} | expected '{expected_content}': {has_expected} | RecursionError: {has_recursion} | stException: {has_exception_el}")
            return not has_exception_el and not has_recursion and has_expected

        # Each page has unique content
        results = []
        results.append(await click_and_verify("Upload & Create Job", "Upload Excel"))
        results.append(await click_and_verify("Jobs", "Kontrol Job"))
        results.append(await click_and_verify("Job Detail", "recipient"))
        results.append(await click_and_verify("Scheduler", "Queue"))
        results.append(await click_and_verify("Settings", "Kontrol operasional"))
        results.append(await click_and_verify("Setup", "OpenWA"))

        # Logs / Audit
        results.append(await click_and_verify("Logs", "Audit"))

        # Back to Upload to ensure roundtrip works
        results.append(await click_and_verify("Upload & Create Job", "Upload Excel"))

        print("\n" + "="*60)
        passed = sum(1 for r in results if r)
        print(f"VERDICT: {passed}/{len(results)} navigations PASS")
        if passed == len(results):
            print("All page transitions work, no RecursionError, no stException")
        else:
            fails = [i for i, r in enumerate(results) if not r]
            print(f"FAILED: {fails}")
    finally:
        await cdp.stop()


if __name__ == "__main__":
    asyncio.run(main())

/** Browser checks that never start or contact the local studio. */
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

export async function testShowcase(browser) {
  const page = await browser.newPage({ offline: true, acceptDownloads: true });
  const dir = new URL("../public-demo/", import.meta.url);
  const errors = [], requests = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("console", msg => { if (msg.type() === "error") errors.push(msg.text()); });
  page.on("request", r => requests.push(r.url()));
  page.setDefaultTimeout(7500);
  const by = id => page.locator("#" + id);
  const click = id => by(id).click();
  const disabled = id => by(id).isDisabled();
  await page.goto(new URL("index.html", dir).href);
  await page.waitForFunction(() => document.querySelector("video")?.readyState >= 2);
  assert.deepEqual(await by("video").evaluate(v=>[v.duration,v.videoWidth,v.videoHeight]),[12,360,640]);
  assert.deepEqual(await by("video").evaluate(v => Array.from(v.textTracks, track => {
    track.mode = "hidden";
    return [track.language, track.cues.length];
  })), [["ru",3],["en",3]]);
  await by("video").evaluate(async v => { await v.play(); });
  await page.waitForFunction(() => document.querySelector("video").currentTime > .4);
  await by("video").evaluate(v => v.pause());

  for (const width of [1440, 900, 768, 375, 320]) {
    await page.setViewportSize({width,height:900});
    for (const locale of ["ru","en"]) {
      if (await page.locator("html").getAttribute("lang") !== locale) await click("lang");
      await click("reset");
      for (const track of ["ru","en"]) {
        await click("track-" + track);
        assert.equal(await disabled("download"),true);
        for (const i of [1,2,3]) {
          await by("scene-" + i).press("Space");
          await page.waitForFunction(n => {
            const v = document.querySelector("video");
            return !v.seeking && v.currentTime >= (n-1)*4 && v.currentTime < (n-1)*4+1;
          },i);
          assert.equal(await by("line").textContent(),await by("cue-"+i).inputValue());
        }
        await click("approve");
        assert.equal(await disabled("download"),false);
        await click("alternate");
        assert.equal(await disabled("download"),true);
        const changed = await by("cue-1").inputValue();
        assert.equal(await by("line").textContent(),changed);
        await click("approve");
        const event = page.waitForEvent("download");
        await click("download");
        const download = await event;
        assert.equal(download.suggestedFilename(),"northline-"+track+"-v2.srt");
        const srt=await readFile(await download.path(),"utf8");
        assert.equal(srt.trim().split("\n\n").length,3);
        assert.ok(srt.includes(changed));
        assert.ok(srt.includes("00:00:08,000 --> 00:00:12,000"));
        await by("cue-2").fill(" ");
        assert.equal(await disabled("approve"),true);
        assert.equal(await disabled("download"),true);
        await by("cue-2").fill("<b>test</b>");
        assert.equal(await disabled("approve"),true);
        await by("cue-2").fill("Studio test");
        assert.equal(await disabled("approve"),false);
        await click("approve");
        assert.equal(await disabled("download"),false);
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
      }
      await click("track-ru");
      assert.equal(await by("cue-2").inputValue(),"Studio test");
      await click("reset");
      assert.equal(await disabled("download"),true);
      assert.equal(await by("cue-2").inputValue(),"Наклон одним движением");
      await click("track-en");
      assert.equal(await by("cue-2").inputValue(),"Adjust the angle in one motion");
    }
  }
  await page.reload();
  assert.equal(await disabled("download"),true);
  assert.ok(requests.every(url => url.startsWith(dir.href)),JSON.stringify(requests));
  assert.deepEqual(errors,[]);
  await page.close();
  console.log("PASS offline: 12s MP4, dual tracks, seek, approve → edit → revoke → export, reset, 320–1440 px");
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const { chromium } = await import("playwright");
  const browser = await chromium.launch({executablePath:process.env.MF_CHROMIUM});
  try { await testShowcase(browser); } finally { await browser.close(); }
}

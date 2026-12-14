import assert from "node:assert/strict";
import path from "node:path";
const modules=process.env.PLAYWRIGHT_MODULES;
const {chromium}=await import(modules?path.join(modules,"playwright/index.mjs"):"playwright");
const cloud=modules?(await import(path.join(modules,"@sparticuz/chromium/build/index.js")).catch(async()=>
  import(path.join(modules,"@sparticuz/chromium/build/esm/index.js")))).default:null;
const launch=cloud?{args:cloud.args,executablePath:await cloud.executablePath(),headless:true}:{headless:true};
const browser=await chromium.launch(launch), out=process.env.SCREENSHOTS||"docs";
try{
 const desktop=await browser.newPage({viewport:{width:1366,height:900}});
 const errors=[];desktop.on("pageerror",e=>errors.push(e.message));
 await desktop.goto(process.env.DEMO_URL||"http://127.0.0.1:8188/");
 await desktop.getByText("Рабочая область готова.").waitFor();
 await desktop.getByRole("button",{name:"Создать кампанию"}).click();
 await desktop.getByText("Кампания создана.").waitFor();
 await desktop.screenshot({path:out+"/01-campaign.png",fullPage:true});
 await desktop.locator("#scenes").fill(JSON.stringify([{text:"Проверка сценария",seconds:2},{text:"Переход и субтитры",seconds:2}]));
 await desktop.getByRole("button",{name:"Проверить",exact:true}).click();
 await desktop.getByText("Сценарий прошёл проверку.").waitFor();
 await desktop.screenshot({path:out+"/02-storyboard.png",fullPage:true});
 await desktop.getByRole("button",{name:"Сделать предпросмотр"}).click();
 await desktop.getByRole("button",{name:"Посмотреть"}).waitFor({timeout:35000});
 await desktop.getByRole("button",{name:"Посмотреть"}).click();
 await desktop.locator("video").waitFor();
 await desktop.waitForFunction(()=>document.querySelector("video")?.readyState>=2,{},{timeout:25000});
 assert.equal(await desktop.locator("video").evaluate(v=>v.videoWidth),360);
 await desktop.getByText("360×640").waitFor();
 await desktop.locator("video").evaluate(v=>{v.currentTime=0.65;});
 await desktop.waitForFunction(()=>{const v=document.querySelector("video");return v?.currentTime>=.64&&!v.seeking&&v.readyState>=2;});
 await desktop.screenshot({path:out+"/03-review.png",fullPage:true});
 assert.deepEqual(errors,[]);
 const mobile=await browser.newPage({viewport:{width:375,height:812},isMobile:true,deviceScaleFactor:1});
 await mobile.goto(process.env.DEMO_URL||"http://127.0.0.1:8188/");
 await mobile.getByRole("heading",{name:"Кампании и рендер"}).waitFor();
 const fits=await mobile.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth);
 assert.equal(fits,true);
 await mobile.screenshot({path:out+"/04-mobile.png",fullPage:true});
 console.log("PASS browser: campaign, validation, preview playback/QC, 375px, no page errors");
}finally{await browser.close();}

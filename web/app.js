"use strict";
const $=id=>document.getElementById(id);
const status=(s)=>$("status").textContent=s;
const text=(tag,x,p)=>{const e=document.createElement(tag);e.textContent=x;p?.append(e);return e;};
const formJSON=f=>Object.fromEntries(new FormData(f));
const op=async (url, body, isform=false)=>{
  const r=await fetch(url, body===undefined?{}:{method:"POST",headers:isform?{}:{"content-type":"application/json"},body:isform?body:JSON.stringify(body)});
  const d=await r.json();if(!r.ok){if(r.status===401)$("auth").hidden=false;throw Error(typeof d.detail==="string"?d.detail:JSON.stringify(d.detail));}return d;
};
const option=(select,value,label)=>{const e=text("option",label,select);e.value=value;};
async function init(){
  const [campaigns,assets]=await Promise.all([op("/campaigns"),op("/assets")]);
  for(const [id,list,empty] of [["current",campaigns,"Создайте кампанию"],["visual",assets.filter(a=>a.kind!=="audio"&&a.approved),"Синтетическая анимация"],["audio",assets.filter(a=>a.kind==="audio"&&a.approved),"Тон для демо"],["logo",assets.filter(a=>a.kind==="image"&&a.approved),"Без логотипа"],["music",assets.filter(a=>a.kind==="audio"&&a.approved),"Без фона"]]){
    const s=$(id),before=s.value;s.replaceChildren();if(id!=="current"||!list.length)option(s,"",empty);
    list.forEach(a=>option(s,a.id,a.name));if([...s.options].some(o=>o.value===before))s.value=before;
  }
  $("assetlist").replaceChildren();if(!assets.length)text("p","Нет загруженных файлов. Можно использовать синтетическую анимацию.",$("assetlist"));
  assets.forEach(a=>{const item=text("p",a.name+" · "+a.kind+" · "+a.license+" · "+(a.approved?"права отмечены":"не допущен"),$("assetlist"));if(a.kind!=="audio"){const img=document.createElement("img");img.src="/assets/"+a.id+"/thumb";img.alt="";item.prepend(img);}else if(a.approved){action("Распознать EN",item,async()=>{const d=await op("/assets/"+a.id+"/transcribe",{});status(d.text?"Распознано, проверь вручную: "+d.text:"Речь не распознана; доступен ручной SRT.");});}});
}
function bind(id,cb){$(id).addEventListener("submit",async ev=>{ev.preventDefault();try{await cb(ev); }catch(e){status(e.message);}});}
bind("campaign",async()=>{const d=formJSON($("campaign"));d.color=d.color.slice(1);d.duration=+d.duration;d.logo_id=d.logo_id||null;const made=await op("/campaigns",d);await init();$("current").value=made.id;status("Кампания создана.");});
bind("voice",async()=>{await op("/assets/voice",formJSON($("voice")));await init();status("Англоязычная дорожка добавлена.");});
bind("upload",async()=>{await op("/assets",new FormData($("upload")),true);await init();status("Файл добавлен.");});
bind("editor",async ev=>{
 const campaign=$("current").value;if(!campaign)throw Error("Сначала выбери кампанию.");
 const b=formJSON($("editor")), scenes=JSON.parse(b.scenes);
 delete b.scenes;
 const campaigns=await op('/campaigns');const lang=campaigns.find(c=>c.id===campaign)?.language||'ru';
 const c={...b,scenes,lang};let arr=[c];
 const mode=ev.submitter.value;
 if(mode==="batch"){
   const templates=["showcase","explainer","kinetic"];const translated=[
     [{text:"A cleaner workshop",seconds:scenes[0]?.seconds||6},...scenes.slice(1).map((s,i)=>({text:i?"Compare Northline models":"Set the right mode",seconds:s.seconds}))],
     [{text:"Мастерская без лишнего",seconds:scenes[0]?.seconds||6},...scenes.slice(1)]
   ];
   arr=Array.from({length:12},(_,i)=>({...c,template:templates[i%3],lang:i%2?"en":"ru",scenes:Math.floor(i/3)%2===0&&i%2===0?scenes:translated[i%2===0?1:0]}));
 }
 const r=await op({check:"/scripts/validate",preview:"/previews",batch:"/renders/batch"}[mode],{campaign,configs:arr});
 status(mode==="check"?"Сценарий прошёл проверку.":"В очереди: "+r.jobs.length);await update();
});
bind("uploadStats",async()=>{const m=await op("/metrics/import",new FormData($("uploadStats")),true);status("Импортировано: "+m.imported);await update();});
const action=(label,parent,fn)=>{const b=text("button",label,parent);b.type="button";b.onclick=async()=>{try{await fn();}catch(e){status(e.message);}};return b;};
async function update(){
 const r=await op("/renders"), p=$("jobs");
 if(!r.length){p.replaceChildren();text("li","Очередь пуста. Создай первый предпросмотр.",p);}
 else{
   const signature=JSON.stringify(r.map(({id,status,review,error,progress})=>[id,status,review,error,progress]));
   if(p.dataset.signature!==signature){p.dataset.signature=signature;p.replaceChildren();
   for(const j of r){const l=text("li","",p);const states={ready:"Готово",queued:"Ожидает",rendering:"Рендерится",failed:"Ошибка",cancelled:"Отменено"};text("span",j.id.slice(0,7)+" · "+j.config.template+" · "+j.config.lang+" · "+states[j.status]+(j.status==="rendering"?" "+j.progress+"%":"")+(j.error?" · "+j.error:""),l);
    if(j.status==="ready")action("Посмотреть",l,()=>review(j));
    if(["queued","rendering"].includes(j.status))action("Отменить",l,async()=>{await op("/renders/"+j.id+"/cancel",{});await update();});
    if(j.status==="failed"&&j.attempt<3)action("Повторить",l,async()=>{await op("/renders/"+j.id+"/retry",{});await update();});
   }}
 }
 const m=await op("/metrics");$("metrics").textContent="Готово: "+m.ready+" из "+m.jobs+" · Ошибок: "+m.failed+" · "+(m.bytes/1024/1024).toFixed(1)+" МБ · Внешние расходы: "+m.api_cost+" · Строк статистики: "+m.owned_publications.length;
}
async function review(j){
 const p=$("review");p.replaceChildren();text("h3","Результат "+j.id.slice(0,8),p);const vid=document.createElement("video");vid.controls=true;vid.src="/artifacts/"+j.id+"/preview";vid.poster="/artifacts/"+j.id+"/thumbnail";
 const track=document.createElement("track");track.kind="captions";track.label="Субтитры";track.srclang=j.config.lang;track.src="/artifacts/"+j.id+"/captions";vid.append(track);p.append(vid);
 text("p",j.qc.width+"×"+j.qc.height+" · "+j.qc.duration+" с · "+j.qc.video_codec+"/"+j.qc.audio_codec+" · "+(j.qc.passed?"QC пройден":"Проверьте QC"),p);
 const field=document.createElement("textarea");field.rows=5;field.setAttribute("aria-label","Редактор SRT");field.value=await fetch("/artifacts/"+j.id+"/captions?format=srt").then(r=>r.text());p.append(field);
 action("Сохранить SRT",p,async()=>{await op("/artifacts/"+j.id+"/captions",{captions:field.value});status("Субтитры обновлены. Понадобится новое принятие.");await review(await op("/renders/"+j.id));});
 if(!j.config.preview&&j.qc.passed){action("Принять",p,async()=>{await review(await op("/artifacts/"+j.id+"/approve",{approved:true}));});action("Отклонить",p,async()=>{await review(await op("/artifacts/"+j.id+"/approve",{approved:false}));});}
 if(j.review==="approved"){const a=text("a","Скачать ZIP",p);a.href="/artifacts/"+j.id+"/download";}
}
init().then(()=>{status("Рабочая область готова.");return update();}).catch(e=>status(e.message));
setInterval(()=>update().catch(()=>{}),1700);

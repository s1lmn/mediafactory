"use strict";
const $=id=>document.getElementById(id);
const status=(s)=>{for(const id of ["status","editor-status","queue-status"])$(id).textContent=s;};
const text=(tag,x,p)=>{const e=document.createElement(tag);e.textContent=x;p?.append(e);return e;};
const formJSON=f=>Object.fromEntries(new FormData(f));
const op=async (url, body, isform=false)=>{
  const r=await fetch(url, body===undefined?{}:{method:"POST",headers:isform?{}:{"content-type":"application/json"},body:isform?body:JSON.stringify(body)});
  const d=await r.json();if(!r.ok){if(r.status===401)$("auth").hidden=false;throw Error(typeof d.detail==="string"?d.detail:JSON.stringify(d.detail));}return d;
};
const option=(select,value,label)=>{const e=text("option",label,select);e.value=value;};
async function init(){
  const [campaigns,assets]=await Promise.all([op("/campaigns"),op("/assets")]);
  for(const [id,list,empty] of [["current",campaigns,"Создайте кампанию"],["visual",assets.filter(a=>a.kind!=="audio"&&a.approved),"Цвет кампании"],["audio",assets.filter(a=>a.kind==="audio"&&a.approved),"Тон для демо"],["logo",assets.filter(a=>a.kind==="image"&&a.approved),"Без логотипа"],["music",assets.filter(a=>a.kind==="audio"&&a.approved),"Без фона"]]){
    const s=$(id),before=s.value;s.replaceChildren();if(id!=="current"||!list.length)option(s,"",empty);
    list.forEach(a=>option(s,a.id,a.name));if([...s.options].some(o=>o.value===before))s.value=before;
  }
  $("assetlist").replaceChildren();if(!assets.length)text("p","Нет загруженных файлов. Можно использовать синтетическую анимацию.",$("assetlist"));
  assets.forEach(a=>{const item=text("p",a.name+" · "+a.kind+" · "+a.license+" · "+(a.approved?"права отмечены":"не допущен"),$("assetlist"));if(a.kind!=="audio"){const img=document.createElement("img");img.src="/assets/"+a.id+"/thumb";img.alt="";item.prepend(img);}else if(a.approved){action("Распознать EN",item,async()=>{const d=await op("/assets/"+a.id+"/transcribe",{});status(d.text?"Распознано, проверь вручную: "+d.text:"Речь не распознана; доступен ручной SRT.");});}});
}
function bind(id,cb){
  const form=$(id);
  form.addEventListener("submit",async ev=>{
    ev.preventDefault();
    if(form.getAttribute("aria-busy")==="true")return;
    form.setAttribute("aria-busy","true");
    const buttons=[...form.querySelectorAll('button:not([type=button])')];
    buttons.forEach(b=>b.disabled=true);
    try{await cb(ev);}catch(e){status(e.message);}
    finally{form.removeAttribute("aria-busy");buttons.forEach(b=>b.disabled=false);}
  });
}
bind("campaign",async()=>{const d=formJSON($("campaign"));d.color=d.color.slice(1);d.duration=+d.duration;d.logo_id=d.logo_id||null;const made=await op("/campaigns",d);await init();$("current").value=made.id;status("Кампания создана.");});
bind("voice",async()=>{await op("/assets/voice",formJSON($("voice")));await init();status("Англоязычная дорожка добавлена.");});
bind("upload",async()=>{await op("/assets",new FormData($("upload")),true);await init();status("Файл добавлен.");});
const sceneRows=()=>[...$("rows").children].map(row=>({
  text:row.querySelector("input[type=text]").value.trim(),
  seconds:Number(row.querySelector("input[type=number]").value)
}));
function refreshRows(){
  const rows=$("rows").children;
  [...rows].forEach((row,i)=>{
    row.querySelector("input[type=text]").setAttribute("aria-label","Текст сцены "+(i+1));
    row.querySelector("input[type=number]").setAttribute("aria-label","Секунд в сцене "+(i+1));
    row.querySelector("button").setAttribute("aria-label","Убрать сцену "+(i+1));
    row.querySelector("button").disabled=rows.length===1;
  });
  $("timing").textContent=sceneRows().reduce((n,s)=>n+s.seconds,0)+" с";
  $("add-scene").disabled=rows.length>=6;
}
function addScene(title="",duration=4){
  const row=text("div","",$("rows"));
  const body=text("input","",row);
  body.type="text";body.required=true;body.maxLength=72;body.value=title;
  body.placeholder="Текст в кадре";
  const length=text("input","",row);
  length.type="number";length.required=true;length.min="2";length.max="15";length.value=duration;
  const remove=text("button","Убрать",row);
  remove.type="button";remove.onclick=()=>{row.remove();refreshRows();};
  refreshRows();
  return body;
}
$("add-scene").onclick=()=>addScene().focus();
$("rows").oninput=refreshRows;
["Три идеи для мастерской","Настройте нужный режим","Сравните модели Northline"].forEach(t=>addScene(t,6));
const hooks=()=>$("hooks").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
$("hooks").oninput=()=>{
  const n=hooks().length;
  $("batch").textContent=n>3?"Не больше 3 вступлений":"Собрать "+((n+1)*3)+(n===0?" варианта":" вариантов");
};
bind("editor",async ev=>{
 const campaign=$("current").value;if(!campaign)throw Error("Сначала выбери кампанию.");
 const b=formJSON($("editor")), scenes=sceneRows();
 const campaigns=await op('/campaigns');const lang=campaigns.find(c=>c.id===campaign)?.language||'ru';
 const c={...b,scenes,lang};let arr=[c];
 const mode=ev.submitter?.value||"check";
 if(mode==="batch"){
   const openings=[scenes[0].text,...hooks()];
   if(openings.length>4 || openings.some(x=>x.length>72))throw Error("Добавьте до трёх вступлений по 72 знака.");
   const key=x=>x.normalize("NFC").toLowerCase().replace(/\s+/g," ");
   if(new Set(openings.map(key)).size!==openings.length)throw Error("Первые фразы совпадают. Серия не запущена.");
   arr=openings.flatMap(body=>["showcase","explainer","kinetic"].map(template=>({
     ...c,template,scenes:[{...scenes[0],text:body},...scenes.slice(1)]
   })));
 }
 const r=await op({check:"/scripts/validate",preview:"/previews",single:"/renders/batch",batch:"/renders/batch"}[mode],{campaign,configs:arr});
 status(mode==="check"?"Сценарий прошёл проверку.":"В очереди: "+r.jobs.length);await update();
});
bind("uploadStats",async()=>{const m=await op("/metrics/import",new FormData($("uploadStats")),true);status("Импортировано: "+m.imported);await update();});
const action=(label,parent,fn)=>{const b=text("button",label,parent);b.type="button";b.onclick=async()=>{try{await fn();}catch(e){status(e.message);}};return b;};
async function update(){
 const r=await op("/renders"), p=$("jobs");
 if(!r.length){p.replaceChildren();text("li","Очередь пуста. Создай первый предпросмотр.",p);}
 else{
   const signature=JSON.stringify(r.map(({id,status,review,error,progress,seal})=>[id,status,review,error,progress,seal]));
   if(p.dataset.signature!==signature){p.dataset.signature=signature;p.replaceChildren();
   for(const j of r){const l=text("li","",p);const states={ready:"Готово",queued:"Ожидает",rendering:"Рендерится",failed:"Ошибка",cancelled:"Отменено"};text("span",(j.config.preview?"Превью":"Ролик")+" · "+j.config.scenes[0].text+" · "+j.config.template+" · "+j.config.lang+" · "+(j.review==="approved"?"Принят":states[j.status])+(j.status==="rendering"?" "+j.progress+"%":"")+(j.error?" · "+j.error:""),l);
    if(j.status==="ready")action("Посмотреть",l,async()=>review(await op("/renders/"+j.id)));
    if(["queued","rendering"].includes(j.status))action("Отменить",l,async()=>{await op("/renders/"+j.id+"/cancel",{});await update();});
    if(j.status==="failed"&&j.attempt<3)action("Повторить",l,async()=>{await op("/renders/"+j.id+"/retry",{});await update();});
   }}
 }
 const m=await op("/metrics");$("metrics").textContent="Готово: "+m.ready+" из "+m.jobs+" · Ошибок: "+m.failed+" · "+(m.bytes/1024/1024).toFixed(1)+" МБ · Внешние расходы: "+m.api_cost+" · Строк статистики: "+m.owned_publications.length;
}
async function review(j){
 const p=$("review");p.replaceChildren();
 const marker=Symbol();p.renderToken=marker;text("h3","Результат "+j.id.slice(0,8),p);const vid=document.createElement("video");vid.controls=true;vid.src="/artifacts/"+j.id+"/preview";vid.poster="/artifacts/"+j.id+"/thumbnail";
 const track=document.createElement("track");track.kind="captions";track.label="Субтитры";track.srclang=j.config.lang;track.src="/artifacts/"+j.id+"/captions";vid.append(track);p.append(vid);
 text("p",j.qc.width+"×"+j.qc.height+" · "+j.qc.duration+" с · "+j.qc.video_codec+"/"+j.qc.audio_codec+" · "+(j.qc.passed?"QC пройден":"Проверьте QC"),p);
 text("p","SRT и VTT — отдельные дорожки. Чтобы изменить текст в самом кадре, исправьте сцену и соберите ролик заново.",p);
 const field=document.createElement("textarea");field.rows=5;field.setAttribute("aria-label","Редактор SRT");const response=await fetch("/artifacts/"+j.id+"/captions?format=srt",{cache:"no-store"});
 if(!response.ok)throw Error("Не удалось загрузить SRT. Откройте ролик заново.");
 field.value=await response.text();
 if(p.renderToken!==marker)return;
 p.append(field);
 const saved=field.value;
 const clean=()=>{if(field.value!==saved)throw Error("Сначала сохраните изменения SRT.");};
 const note=text("p","",p);
 field.oninput=()=>{
   const dirty=field.value!==saved;
   note.textContent=dirty?"Есть изменения. Сохраните SRT перед приёмкой и выгрузкой.":"";
   const link=p.querySelector("a");if(link)link.hidden=dirty;
   for(const btn of p.querySelectorAll("button[data-approval]"))btn.disabled=dirty;
 };
 action("Сохранить SRT",p,async()=>{await op("/artifacts/"+j.id+"/captions",{captions:field.value,expected_seal:j.seal});status("Субтитры обновлены. Понадобится новое принятие.");await review(await op("/renders/"+j.id));});
 if(!j.config.preview&&j.qc.passed){
   for(const [label,approved] of [["Принять",true],["Отклонить",false]]){
     const button=action(label,p,async()=>{
       clean();
       await review(await op("/artifacts/"+j.id+"/approve",{approved,expected_seal:j.seal}));
       status(approved?"Ролик принят. Архив готов к скачиванию.":"Ролик отклонён. Выгрузка закрыта.");
       await update();
     });
     button.dataset.approval=String(approved);
   }
 }
 if(j.review==="approved"){text("p","Проверены файлы версии "+j.seal.slice(0,10),p);const a=text("a","Скачать ZIP",p);a.href="/artifacts/"+j.id+"/download?expected_seal="+encodeURIComponent(j.seal);}
}
init().then(()=>{status("Рабочая область готова.");return update();}).catch(e=>status(e.message));
let polling=false;
setInterval(async()=>{
  if(polling||document.hidden)return;
  polling=true;
  try{await update();$("offline").hidden=true;}
  catch{$("offline").hidden=false;}
  finally{polling=false;}
},1700);

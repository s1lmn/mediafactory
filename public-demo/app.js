"use strict";
const $ = id => document.getElementById(id);
const video = $("video");
const words = {
  ru: {
    title:"Настольный свет", project:"Northline / Учебный ролик", local:"Редактор без сервера", reset:"Сбросить", lang:"Switch interface to English",
    intro:"Примите субтитры, затем поменяйте первую фразу. Экспорт откроется только после повторного согласования.",
    preview:"Просмотр / 12 с", noVideo:"Браузер не открыл MP4. Дорожку всё равно можно отредактировать и скачать.",
    track:"Субтитры", trackLabel:"Язык субтитров", help:"Нажмите на время, чтобы проверить сцену. Меняется только дорожка SRT, не текст в кадре.",
    seek:"Перейти к сцене", caption:"Подпись к сцене", progress:"Время воспроизведения", player:"Готовый ролик Northline. На звуковой дорожке музыка без речи.",
    another:"Другая первая фраза", revert:"Вернуть первую фразу", revision:"Версия", approve:"Принять версию", approved:"Версия принята",
    download:"Скачать SRT", initial:"На проверке. Сверьте три подписи с роликом.",
    accepted:"Согласовано. Можно скачать эту версию SRT.", changed:"Текст изменён. Проверьте и примите новую версию.",
    revoked:"Согласование снято. После правок нужна новая проверка.",
    empty:"Пустая подпись в сцене", invalid:"Для подписи нужен обычный текст без разметки. Сцена",
    boundary:"Правки хранятся только в этой вкладке. Сброс очищает обе дорожки. Не вводите личные данные.",
    measured:"На локальном стенде:", evidence:"12 роликов по 18 секунд, три шаблона, два языка. Все 12 прошли автоматическую проверку.",
    foot:"Здесь открыт отдельный сжатый пример 360 × 640. Браузер не загружает исходники и не запускает рендер."
  },
  en: {
    title:"Desk light", project:"Northline / Sample film", local:"Offline editor", reset:"Reset", lang:"Переключить интерфейс на русский",
    intro:"Approve the subtitles, then change the opening line. Export unlocks only after the new text is approved.",
    preview:"Preview / 12 s", noVideo:"MP4 playback is unavailable. You can still edit and download the subtitles.",
    track:"Subtitles", trackLabel:"Subtitle language", help:"Select a time to review that scene. Edits change the SRT track, not the titles in the video.",
    seek:"Jump to scene", caption:"Caption for scene", progress:"Playback position", player:"Pre-rendered Northline clip. Music only, no speech.",
    another:"Try another opening", revert:"Restore opening line", revision:"Version", approve:"Approve version", approved:"Approved",
    download:"Download SRT", initial:"In review. Check all three captions against the clip.",
    accepted:"Approved. Download this version of the SRT file.", changed:"The text has changed. Check and approve the new version.",
    revoked:"Approval removed. Review your edits before downloading.",
    empty:"Empty caption in scene", invalid:"Use plain text without markup. Check scene",
    boundary:"Edits stay in this tab. Reset clears both tracks. Do not enter personal information.",
    measured:"Local test:", evidence:"12 videos, 18 seconds each, three templates and two languages. All 12 passed automated checks.",
    foot:"This is a separate, compressed 360 × 640 preview. The browser does not upload media or render video."
  }
};
const originals = {
  ru: ["Мягкий свет на столе", "Наклон одним движением", "Посмотрите движение"],
  en: ["Soft light on your desk", "Adjust the angle in one motion", "See it in action"]
};
const variations = { ru:"Мягкий свет для вечерней работы", en:"A softer light for late evenings" };
const time = sec => "00:" + String(sec).padStart(2, "0");
const inputs = [];
let locale = "ru", language = "ru", tracks;
// Fixed 3×4 seconds. No imports, local storage, server calls or render jobs.
function defaults() {
  tracks = {};
  for (const [key, cues] of Object.entries(originals)) {
    tracks[key] = { cues:[...cues], revision:1, approved:null, status:"initial" };
    syncCues(key);
  }
}
function srt() {
  return tracks[language].cues.map((line, index) =>
    (index + 1) + "\n00:" + time(index*4) + ",000 --> 00:" + time(index*4 + 4) + ",000\n" + line.trim()
  ).join("\n\n") + "\n";
}
function problem() {
  for (const [i, line] of tracks[language].cues.entries()) {
    if (!line.trim()) return ["empty", i + 1];
    if (line.length > 56 || /[<>\u0000-\u001f\u007f\u2028\u2029]/u.test(line)) return ["invalid", i + 1];
  }
  return null;
}
function make(tag, className, parent) {
  const node = document.createElement(tag);
  node.className = className;
  parent.append(node);
  return node;
}
function buildEditor() {
  for (let i=0; i<3; i++) {
    const row = make("li", "cue", $("cues"));
    const jump = make("button", "time mono", row);
    jump.type = "button";
    jump.id = "scene-" + (i+1);
    jump.textContent = time(i*4);
    jump.addEventListener("click", () => {
      if (!Number.isFinite(video.duration)) return;
      video.pause();
      video.currentTime = i * 4 + 0.35;
      syncPlayer();
    });
    const input = make("input", "phrase", row);
    input.type = "text";
    input.id = "cue-" + (i+1);
    input.maxLength = 56;
    input.autocomplete = "off";
    input.spellcheck = false;
    input.setAttribute("aria-describedby", "help");
    input.addEventListener("input", () => edit(i, input.value));
    inputs.push(input);
  }
}
function syncCues(key) {
  // Native captions remain available in fullscreen, even offline.
  if (!("VTTCue" in window)) return;
  const track = $("cc-" + key).track;
  if (!track) return;
  const mode = track.mode;
  if (mode === "disabled") track.mode = "hidden";
  for (const cue of Array.from(track.cues || [])) track.removeCue(cue);
  tracks[key].cues.forEach((value,i) => {
    const plain = value.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
    track.addCue(new VTTCue(i * 4, i * 4 + 4, plain));
  });
  track.mode = mode;
}
function syncPlayer() {
  const position = Math.max(0, Math.min(12, video.currentTime || 0));
  const index = Math.min(2, Math.floor(position / 4));
  $("playhead").textContent = time(Math.floor(position));
  $("progress").value = position;
  $("line").lang = language;
  $("line").textContent = tracks[language].cues[index].trim() || "…";
  for (let i=0; i<3; i++) {
    $("scene-"+(i+1)).setAttribute("aria-current", String(index === i));
  }
}
function updateReview() {
  const track = tracks[language];
  const l = words[locale];
  const issue = problem();
  const valid = !issue && track.approved === srt();
  $("result").dataset.state = issue ? "error" : valid ? "accepted" : "pending";
  $("result").textContent = issue ? l[issue[0]] + " " + issue[1] + "." : l[track.status];
  $("version").textContent = l.revision + " " + track.revision;
  $("approve").textContent = valid ? l.approved : l.approve;
  $("approve").disabled = !!issue || valid;
  $("download").disabled = !valid;
  $("alternate").textContent = track.cues[0] === variations[language] ? l.revert : l.another;
  inputs.forEach((input,i) => input.setAttribute("aria-invalid",String(!!issue && issue[1] === i+1)));
}
function edit(index, value) {
  const track = tracks[language];
  if (track.cues[index] === value) return;
  if (track.approved !== null) {
    track.approved = null;
    track.revision++;
    track.status = "revoked";
  } else if (track.status !== "revoked") track.status = "changed";
  track.cues[index] = value.slice(0,56);
  syncCues(language);
  updateReview();
  syncPlayer();
}
function render() {
  const l = words[locale];
  document.documentElement.lang = locale;
  document.title = "MediaFactory / " + l.title;
  document.querySelectorAll("[data-i]").forEach(node => { node.textContent = l[node.dataset.i]; });
  $("lang").textContent = locale === "ru" ? "EN" : "RU";
  $("lang").setAttribute("aria-label",l.lang);
  video.setAttribute("aria-label",l.player);
  $("progress").setAttribute("aria-label",l.progress);
  $("tracks").setAttribute("aria-label",l.trackLabel);
  for (const button of $("tracks").children) button.setAttribute("aria-pressed", String(button.dataset.track === language));
  inputs.forEach((input,i) => {
    input.lang = language;
    input.value = tracks[language].cues[i];
    input.setAttribute("aria-label",l.caption + " " + (i+1) + " · " + language.toUpperCase());
    $("scene-" + (i+1)).setAttribute("aria-label",l.seek + " " + (i+1) + " · " + time(i*4));
  });
  updateReview();
  syncPlayer();
}
$("alternate").onclick = () => {
  const line = tracks[language].cues[0] === variations[language] ? originals[language][0] : variations[language];
  inputs[0].value = line;
  edit(0, line);
  if (!video.error) $("scene-1").click();
};
$("approve").onclick = () => {
  if (problem()) return;
  const track = tracks[language];
  track.approved = srt();
  track.status = "accepted";
  updateReview();
  $("download").focus({preventScroll:true});
};
$("download").onclick = () => {
  const track = tracks[language];
  if (problem() || track.approved !== srt()) return;
  const file = document.createElement("a");
  file.download = "northline-" + language + "-v" + track.revision + ".srt";
  file.href = URL.createObjectURL(new Blob([track.approved], {type:"text/plain;charset=utf-8"}));
  file.click();
  const url = file.href;
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
$("lang").onclick = () => { locale = locale === "ru" ? "en" : "ru"; render(); };
for (const button of $("tracks").children) {
  button.onclick = () => { language = button.dataset.track; render(); };
}
$("reset").onclick = () => {
  video.pause();
  video.muted = true;
  if (Number.isFinite(video.duration)) video.currentTime = 0;
  language = "ru";
  defaults();
  render();
};
function playbackState() {
  if (Number.isFinite(video.duration)) { syncCues("ru"); syncCues("en"); }
  $("no-video").hidden = !video.error;
  for (let n=1;n<=3;n++) $("scene-"+n).disabled = !!video.error || !Number.isFinite(video.duration);
}
defaults();
buildEditor();
render();
playbackState();
for (const event of ["loadedmetadata","error","canplay"]) video.addEventListener(event,playbackState);
for (const event of ["timeupdate","seeked","ended"]) video.addEventListener(event,syncPlayer);

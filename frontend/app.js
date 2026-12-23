const elements = Object.fromEntries(
  ["sound", "ipa", "variant-buttons", "practice-form", "answer", "submit", "feedback", "next", "hint-area", "meaning-hint", "image-hint", "reveal", "mode", "scope-grade", "scope-unit", "text-prompt"].map(
    id => [id, document.getElementById(id)]
  )
);
let currentQuestion = null;
let busy = false;
let activeAudio = null;
let pronunciationWord = null;
let hintStage = 0;
let groups = [];

function updateUnits() {
  const grade = elements["scope-grade"].value;
  const select = elements["scope-unit"];
  const old = select.value;
  select.replaceChildren(new Option("全部单元", "all"));
  const units = [...new Set(groups.filter(g => !grade || (grade === "none" ? g.grade == null : String(g.grade) === grade)).map(g => g.unit))];
  units.sort((a, b) => (a || "zzz").localeCompare(b || "zzz", undefined, {numeric: true}));
  for (const unit of units) select.add(new Option(unit || "未分单元", "unit:" + (unit || "")));
  select.value = [...select.options].some(option => option.value === old) ? old : "all";
}

async function loadGroups() {
  try {
    const response = await fetch("/api/groups");
    if (!response.ok) throw new Error();
    groups = await response.json();
    const grades = [...new Set(groups.map(g => g.grade).filter(g => g != null))].sort((a, b) => a - b);
    for (const grade of grades) elements["scope-grade"].add(new Option(grade + " 年级", String(grade)));
    if (groups.some(g => g.grade == null)) elements["scope-grade"].add(new Option("未分年级", "none"));
    updateUnits();
  } catch { feedback("范围加载失败，请刷新页面重试。", "bad"); }
}

function options() {
  const grade = elements["scope-grade"].value;
  const unit = elements["scope-unit"].value;
  return {grade: grade || null, unit: unit === "all" ? null : unit.slice(5),
    mode: elements.mode.value, previous: currentQuestion?.id || null};
}

function resetHints() {
  hintStage = 0;
  elements["hint-area"].hidden = true;
  elements["meaning-hint"].hidden = true;
  elements["meaning-hint"].textContent = "";
  elements["image-hint"].hidden = true;
  elements["image-hint"].removeAttribute("src");
  elements.reveal.hidden = true;
  elements.reveal.textContent = "显示中文解释";
}

function enableHints(id) {
  if (currentQuestion?.id !== id) return;
  elements["hint-area"].hidden = false;
  elements.reveal.hidden = false;
}

elements.reveal.addEventListener("click", async () => {
  if (!currentQuestion || elements.reveal.disabled) return;
  const id = currentQuestion.id;
  elements.reveal.disabled = true;
  try {
    const kind = hintStage === 0 ? "meaning" : "image";
    const result = await request("/api/hint", {id, kind});
    if (currentQuestion?.id !== id) return;
    if (kind === "meaning") {
      elements["meaning-hint"].textContent = result.meaning ? "中文解释 · " + result.meaning : "暂无中文解释";
      elements["meaning-hint"].hidden = false;
      hintStage = 1;
      elements.reveal.hidden = !result.has_image;
      elements.reveal.textContent = "显示图片";
    } else {
      if (result.image) {
        elements["image-hint"].src = result.image;
        elements["image-hint"].hidden = false;
      } else feedback("暂无图片提示。");
      hintStage = 2;
      elements.reveal.hidden = true;
    }
  } catch (error) {
    feedback(error.message || "提示加载失败，请重试。", "bad");
  } finally {
    elements.reveal.disabled = false;
  }
});

async function request(path, data = {}) {
  const response = await fetch(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "请求失败");
  return result;
}

function feedback(message, type = "") {
  elements.feedback.textContent = message;
  elements.feedback.className = "feedback " + type;
}

function setBusy(value) {
  busy = value;
  elements.next.disabled = value;
  for (const control of [elements.mode, elements["scope-grade"], elements["scope-unit"]]) control.disabled = value;
  elements.sound.disabled = value || !currentQuestion;
  for (const button of elements["variant-buttons"].querySelectorAll("button")) button.disabled = value;
  elements.answer.disabled = value || !currentQuestion;
  elements.submit.disabled = value || !currentQuestion;
}

async function nextQuestion() {
  if (busy) return;
  if (activeAudio) { activeAudio.pause(); activeAudio = null; }
  window.speechSynthesis?.cancel();
  const settings = options();
  currentQuestion = null;
  pronunciationWord = null;
  elements["text-prompt"].hidden = true;
  elements.sound.hidden = true;
  elements["variant-buttons"].replaceChildren();
  elements["variant-buttons"].hidden = true;
  resetHints();
  setBusy(true);
  feedback("");
  elements.ipa.textContent = "加载中…";
  try {
    currentQuestion = await request("/api/question", settings);
    elements.answer.value = "";
    if (currentQuestion.mode === "ipa") {
      elements.sound.hidden = false;
      elements.ipa.textContent = currentQuestion.prompt;
      const variants = currentQuestion.variants || [];
      if (variants.length > 1) {
        elements.sound.hidden = true;
        const container = elements["variant-buttons"];
        variants.forEach((ipa, index) => {
          const button = document.createElement("button");
          button.type = "button";
          button.className = "secondary";
          button.textContent = "🔊 " + ipa;
          button.addEventListener("click", () => playPronunciation(index));
          container.append(button);
        });
        container.hidden = false;
      }
      const id = currentQuestion.id;
      request("/api/pronunciation", {id}).then(result => {
        if (currentQuestion?.id === id) pronunciationWord = result.word;
      }).catch(() => {});
    } else {
      elements["text-prompt"].textContent = currentQuestion.prompt;
      elements["text-prompt"].hidden = false;
      hintStage = 1;
      if (currentQuestion.has_image) {
        elements["hint-area"].hidden = false;
        elements.reveal.hidden = false;
        elements.reveal.textContent = "显示图片";
      }
    }
  } catch (error) {
    feedback(error.message || "加载失败，请调整范围或换一题。", "bad");
  } finally {
    setBusy(false);
    if (currentQuestion) elements.answer.focus();
  }
}

elements["practice-form"].addEventListener("submit", async event => {
  event.preventDefault();
  if (busy || !currentQuestion || !elements.answer.value.trim()) return;
  const answer = elements.answer.value;
  setBusy(true);
  try {
    const result = await request("/api/check", {id: currentQuestion.id, answer});
    feedback(result.correct ? "✓ 答对了，真棒！" : "再试一次，注意拼写。", result.correct ? "good" : "bad");
  } catch (error) {
    feedback(error.message || "提交失败，请重试。", "bad");
  } finally {
    setBusy(false);
  }
});

function speakWithBrowser() {
  if (!("speechSynthesis" in window) || !pronunciationWord) {
    feedback("语音暂不可用，可以继续查看提示。", "bad");
    enableHints(currentQuestion?.id);
    return;
  }
  window.speechSynthesis.cancel();
  const id = currentQuestion?.id;
  const speech = new SpeechSynthesisUtterance(pronunciationWord);
  speech.onend = () => enableHints(id);
  const voices = window.speechSynthesis.getVoices();
  const voice = voices.find(v => v.lang === "en-GB") || voices.find(v => v.lang.startsWith("en"));
  if (voice) speech.voice = voice;
  speech.lang = voice?.lang || "en-GB";
  speech.rate = 0.8;
  speech.onerror = () => {
    if (currentQuestion?.id !== id) return;
    feedback("播放失败，可以重试或继续查看提示。", "bad");
    enableHints(id);
  };
  window.speechSynthesis.speak(speech);
}

async function playPronunciation(index = 0) {
  if (busy || !currentQuestion) return;
  const id = currentQuestion.id;
  if (activeAudio) activeAudio.pause();
  window.speechSynthesis?.cancel();
  setBusy(true);
  let url;
  try {
    const response = await fetch("/api/audio", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({id, index})
    });
    if (!response.ok) throw new Error("音频不可用");
    url = URL.createObjectURL(await response.blob());
    const audio = new Audio(url);
    activeAudio = audio;
    audio.onended = () => {
      URL.revokeObjectURL(url);
      if (activeAudio === audio) activeAudio = null;
      enableHints(id);
    };
    audio.onerror = () => {
      URL.revokeObjectURL(url);
      if (currentQuestion?.id !== id) return;
      if ((currentQuestion.variants?.length || 0) <= 1) speakWithBrowser();
      else { feedback("音标播放失败，请检查服务器语音服务。", "bad"); enableHints(id); }
    };
    await audio.play();
  } catch (error) {
    if (url) URL.revokeObjectURL(url);
    if (currentQuestion?.id === id) {
      if ((currentQuestion.variants?.length || 0) <= 1) speakWithBrowser();
      else { feedback("音标播放失败，请检查服务器语音服务。", "bad"); enableHints(id); }
    }
  } finally {
    setBusy(false);
  }
}
elements.sound.addEventListener("click", () => playPronunciation());

elements.next.addEventListener("click", nextQuestion);
elements.mode.onchange = nextQuestion;
elements["scope-grade"].onchange = () => { updateUnits(); nextQuestion(); };
elements["scope-unit"].onchange = nextQuestion;
loadGroups();
nextQuestion();

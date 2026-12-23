const byId = id => document.getElementById(id);
let words = [];
let original = null;
let pending = false;
let removeImage = false;
let existingImage = "";

function showPreview(src) {
  byId("preview").hidden = !src;
  byId("remove-image").hidden = !src;
  if (src) byId("preview").src = src;
  else byId("preview").removeAttribute("src");
}

function readImage(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("图片读取失败"));
    reader.readAsDataURL(file);
  });
}

byId("image-file").onchange = async () => {
  const file = byId("image-file").files[0];
  if (!file) { showPreview(removeImage ? "" : existingImage); return; }
  if (file.size > 2 * 1024 * 1024 || !["image/png", "image/jpeg", "image/webp", "image/gif"].includes(file.type)) {
    byId("image-file").value = "";
    notice("请选择不超过 2 MB 的 PNG、JPEG、WebP 或 GIF 图片。", true);
    showPreview(removeImage ? "" : existingImage);
    return;
  }
  try {
    const src = await readImage(file);
    if (byId("image-file").files[0] === file) showPreview(src);
  } catch (error) { notice(error.message, true); }
};

byId("remove-image").onclick = () => {
  byId("image-file").value = "";
  removeImage = true;
  showPreview("");
};

function notice(message, bad = false) {
  byId("notice").textContent = message;
  byId("notice").className = "feedback " + (bad ? "bad" : "good");
}

async function api(path, data) {
  const response = await fetch(path, data === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json", "X-Requested-With": "XMLHttpRequest"}, body: JSON.stringify(data)
  });
  if (response.status === 401) {
    location.replace("/login.html");
    throw new Error("请重新登录");
  }
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "请求失败");
  return result;
}

function resetForm() {
  original = null;
  removeImage = false;
  existingImage = "";
  showPreview("");
  byId("word-form").reset();
  byId("save").textContent = "添加词句";
  byId("cancel").hidden = true;
}

const expanded = new Map();
let renderedQuery = "";

function rememberOpen() {
  if (renderedQuery) return;
  for (const detail of byId("word-list").querySelectorAll("details[data-key]")) {
    expanded.set(detail.dataset.key, detail.open);
  }
}

function groupKey(grade, unit) {
  return JSON.stringify([grade || null, unit || ""]);
}

function makeRow(entry) {
  const row = document.createElement("li");
  const text = document.createElement("span");
  text.textContent = entry.word + " · " + entry.ipa + (entry.meaning ? " · " + entry.meaning : "");
  const edit = document.createElement("button");
  edit.type = "button";
  edit.className = "secondary";
  edit.textContent = "编辑";
  edit.onclick = () => {
    resetForm();
    original = entry.word;
    existingImage = entry.image || "";
    showPreview(existingImage);
    byId("meaning").value = entry.meaning || "";
    byId("grade").value = entry.grade || "";
    byId("unit").value = entry.unit || "";
    byId("word").value = entry.word;
    byId("ipa-input").value = entry.ipa;
    byId("save").textContent = "保存修改";
    byId("cancel").hidden = false;
    byId("editor").open = true;
    byId("word").focus();
  };
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "danger";
  remove.textContent = "删除";
  remove.onclick = async () => {
    if (pending || !confirm("确定删除 " + entry.word + " 吗？")) return;
    pending = true;
    try {
      await api("/api/words/delete", {word: entry.word});
      if (original === entry.word) resetForm();
      await load();
      notice("已删除词句");
    } catch (error) { notice(error.message, true); }
    finally { pending = false; }
  };
  row.append(text, edit, remove);
  return row;
}

function render() {
  rememberOpen();
  const list = byId("word-list");
  list.replaceChildren();
  const query = byId("search").value.trim().toLowerCase();
  renderedQuery = query;
  const filtered = words.filter(w =>
    (w.word + " " + w.ipa + " " + (w.meaning || "")).toLowerCase().includes(query));
  byId("count").textContent = "(" + filtered.length + " / " + words.length + ")";
  if (!filtered.length) {
    const empty = document.createElement("p");
    empty.textContent = "暂无匹配的词句";
    list.append(empty);
    return;
  }
  const grades = new Map();
  for (const entry of filtered) {
    const grade = entry.grade || 0;
    const unit = entry.unit || "";
    if (!grades.has(grade)) grades.set(grade, new Map());
    const units = grades.get(grade);
    if (!units.has(unit)) units.set(unit, []);
    units.get(unit).push(entry);
  }
  for (const [grade, units] of [...grades].sort((a, b) => (a[0] || 99) - (b[0] || 99))) {
    const gradeDetail = document.createElement("details");
    gradeDetail.className = "grade-group";
    const gradeKey = groupKey(grade, null) + ":grade";
    gradeDetail.dataset.key = gradeKey;
    gradeDetail.open = !!query || (expanded.get(gradeKey) ?? true);
    const gradeTitle = document.createElement("summary");
    const count = [...units.values()].reduce((sum, rows) => sum + rows.length, 0);
    gradeTitle.textContent = (grade ? grade + " 年级" : "未分年级") + " · " + count + " 条";
    gradeDetail.append(gradeTitle);
    for (const [unit, entries] of [...units].sort((a, b) => (a[0] || "zzz").localeCompare(b[0] || "zzz", undefined, {numeric: true}))) {
      const detail = document.createElement("details");
      detail.className = "unit-group";
      const key = groupKey(grade, unit) + ":unit";
      detail.dataset.key = key;
      detail.open = !!query || (expanded.get(key) ?? false);
      const summary = document.createElement("summary");
      summary.textContent = (unit || "未分单元") + " · " + entries.length + " 条";
      const add = document.createElement("button");
      add.type = "button";
      add.className = "secondary";
      add.textContent = "在此单元新增";
      add.onclick = () => {
        resetForm();
        byId("grade").value = grade || "";
        byId("unit").value = unit;
        byId("editor").open = true;
        byId("word").focus();
      };
      const rows = document.createElement("ul");
      rows.className = "word-list";
      for (const entry of entries) rows.append(makeRow(entry));
      detail.append(summary, add, rows);
      gradeDetail.append(detail);
    }
    list.append(gradeDetail);
  }
}

function updateGroups() {
  const datalist = byId("units");
  datalist.replaceChildren();
  const units = [...new Set(words.map(w => w.unit).filter(Boolean))].sort((a, b) => a.localeCompare(b, undefined, {numeric: true}));
  for (const unit of units) {
    const option = document.createElement("option");
    option.value = unit;
    datalist.append(option);
  }
}

function setAllGroups(open) {
  for (const detail of byId("word-list").querySelectorAll("details")) {
    detail.open = open;
    expanded.set(detail.dataset.key, open);
  }
}
byId("expand-all").onclick = () => setAllGroups(true);
byId("collapse-all").onclick = () => setAllGroups(false);

async function load() {
  words = await api("/api/words");
  updateGroups();
  render();
}

for (let grade = 1; grade <= 12; grade++) {
  byId("grade").add(new Option(grade + " 年级", String(grade)));
}
byId("logout").onclick = async () => {
  try {
    await fetch("/api/logout", {method: "POST", headers: {"X-Requested-With": "XMLHttpRequest"}});
  } finally { location.replace("/login.html"); }
};

byId("word-form").onsubmit = async event => {
  event.preventDefault();
  if (pending) return;
  pending = true;
  try {
    const file = byId("image-file").files[0];
    if (file && (file.size > 2 * 1024 * 1024 || !["image/png", "image/jpeg", "image/webp", "image/gif"].includes(file.type))) {
      throw new Error("图片格式或大小不符合要求");
    }
    const image_data = file ? await readImage(file) : undefined;
    const savedGrade = Number(byId("grade").value) || null;
    const savedUnit = byId("unit").value.trim();
    await api("/api/words/save", {word: byId("word").value, ipa: byId("ipa-input").value,
      meaning: byId("meaning").value, grade: byId("grade").value, unit: byId("unit").value,
      original, image_data, remove_image: removeImage});
    resetForm();
    await load();
    if (!byId("search").value.trim()) {
      const gradeKey = groupKey(savedGrade, null) + ":grade";
      const unitKey = groupKey(savedGrade, savedUnit) + ":unit";
      for (const detail of byId("word-list").querySelectorAll("details[data-key]")) {
        if (detail.dataset.key === gradeKey || detail.dataset.key === unitKey) detail.open = true;
      }
    }
    notice("保存成功");
  } catch (error) { notice(error.message, true); }
  finally { pending = false; }
};
byId("cancel").onclick = resetForm;
byId("search").oninput = render;
load().catch(error => notice("加载失败：" + error.message, true));

let importPayload = null;
let importing = false;

byId("import-file").onchange = () => {
  importPayload = null;
  byId("confirm-import").disabled = true;
  byId("import-result").textContent = "";
};

async function readTable(file) {
  if (!file || !/\.(csv|xlsx)$/i.test(file.name)) throw new Error("请选择 CSV 或 XLSX 文件");
  if (file.size > 5 * 1024 * 1024) throw new Error("文件不能超过 5 MB");
  const data = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(new Error("文件读取失败"));
    reader.readAsDataURL(file);
  });
  return {filename: file.name, content: data};
}

function showImportResult(result, preview) {
  const message = result.errors.length
    ? "检查未通过，未导入。\n" + result.errors.join("\n")
    : (preview ? "检查通过。可新增 " : "导入完成，新增 ") + result.added + " 条，重复跳过 " + result.skipped + " 条。";
  byId("import-result").textContent = message;
}

byId("validate-import").onclick = async () => {
  if (importing) return;
  importing = true;
  importPayload = null;
  byId("confirm-import").disabled = true;
  byId("import-file").disabled = true;
  try {
    const payload = await readTable(byId("import-file").files[0]);
    const result = await api("/api/import", payload);
    showImportResult(result, true);
    if (!result.errors.length && result.added > 0) {
      importPayload = payload;
      byId("confirm-import").disabled = false;
    }
  } catch (error) { byId("import-result").textContent = error.message; }
  finally { importing = false; byId("import-file").disabled = false; }
};

byId("confirm-import").onclick = async () => {
  if (importing || !importPayload) return;
  importing = true;
  byId("confirm-import").disabled = true;
  byId("import-file").disabled = true;
  try {
    const result = await api("/api/import", {...importPayload, confirm: true});
    showImportResult(result, false);
    importPayload = null;
    if (!result.errors.length) await load();
  } catch (error) { byId("import-result").textContent = error.message; }
  finally { importing = false; byId("import-file").disabled = false; }
};

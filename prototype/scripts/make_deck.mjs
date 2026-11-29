import pptxgenjs from "pptxgenjs";
import { createRequire } from "module";
import fs from "fs";

const require = createRequire(import.meta.url);
const { applyTheme } = require("/mnt/c/Users/vs/.claude/skills/synced/0a35dc82-6a35-4419-9259-02f126cd4533_3c635f84-06f0-4df0-9c38-6b88438bcaa7/pptx/scripts/apply_theme.js");

const OUT = "/home/vs/SCIENCE/Business/tb/prototype/docs/radar_emitenta_demo.pptx";
const QR = "/home/vs/SCIENCE/Business/tb/prototype/docs/qr_demo.png";
const DEMO = "https://vladislavscv.github.io/radar-emitenta-demo/";

const THEME = {
  name: "Radar Dark",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "F5F5F7",
    lt1: "0E0E0F",
    dk2: "A1A1A6",
    lt2: "1C1C1E",
    accent1: "FFDD2D",
    accent2: "FF453A",
    accent3: "5AC8FA",
    accent4: "64D2FF",
    accent5: "30D158",
    accent6: "BF5AF2",
    hlink: "5AC8FA",
    folHlink: "64D2FF",
  },
};

const pres = new pptxgenjs();
pres.layout = "LAYOUT_16x9";
pres.author = "Радар эмитента";
pres.title = "Радар эмитента — демо";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };

const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "DARK",
  background: { color: C.background1 },
  objects: [],
});

function addNotes(slide, text) {
  slide.addNotes(text);
}

// 1 Title
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Радар эмитента", {
    x: 0.6, y: 1.8, w: 8.8, h: 0.9,
    fontSize: 40, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText("Пост в Пульсе: что случилось с вашей облигацией — со ссылкой и цитатой", {
    x: 0.6, y: 2.8, w: 8.8, h: 0.7,
    fontSize: 18, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Инвест. Премаркет · демо для жюри", {
    x: 0.6, y: 4.8, w: 8.8, h: 0.4,
    fontSize: 14, color: C.text2, margin: 0, isTextBox: true,
  });
  addNotes(s, "Одна фраза: мы пишем пост по событию эмитента из Избранного, со ссылками и кнопкой в ассистента банка.");
}

// 2 Problem
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Проблема", {
    x: 0.6, y: 0.4, w: 9, h: 0.5, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Документ вышел. Смысл для вашей бумаги — нет.", {
    x: 0.6, y: 1.2, w: 9, h: 1.0, fontSize: 28, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText("Бот в Пульсе даёт сводку. Ассистент банка отвечает по запросу. Мы пишем первыми и ведём в действие.", {
    x: 0.6, y: 2.5, w: 8.5, h: 1.2, fontSize: 18, color: C.text2, margin: 0, isTextBox: true,
  });
  addNotes(s, "Не продаём скоростью. Ценность — интерпретация и следующий шаг.");
}

// 3 Demo flow
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Сценарий", {
    x: 0.6, y: 0.4, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  const steps = ["Избранное", "Раскрытие", "Пост в Пульсе", "Ассистент банка", "Бумага / заявка"];
  steps.forEach((t, i) => {
    const x = 0.45 + i * 1.9;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x, y: 2.1, w: 1.7, h: 1.1, rectRadius: 0.12,
      fill: { color: C.background2 }, objectName: `step${i}`,
    });
    s.addText(`${i + 1}\n${t}`, {
      x, y: 2.2, w: 1.7, h: 0.95, fontSize: 13, color: C.text1, align: "center", valign: "middle", margin: 0, isTextBox: true,
    });
  });
  addNotes(s, "Показ на телефоне: лента Пульса → пост → спросить ассистента → открыть бумагу.");
}

// 4 Pulse post
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Формат = пост Пульса", {
    x: 0.6, y: 0.4, w: 9, h: 0.5, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Ссылки внутри поста: $тикер, документ, бумага. Комментарии — нативные.", {
    x: 0.6, y: 1.1, w: 9, h: 0.7, fontSize: 22, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText([
    { text: "Цитата из сообщения эмитента — проверяется кодом", options: { breakLine: true } },
    { text: "Кнопка «Спросить ассистента» открывает чат банка с готовым вопросом", options: { breakLine: true } },
    { text: "Не наш чат — у Т‑Инвестиций уже есть нейронка", options: {} },
  ], {
    x: 0.6, y: 2.2, w: 8.8, h: 2.2, fontSize: 16, color: C.text2, margin: 0, isTextBox: true, paraSpaceAfter: 10,
  });
  addNotes(s, "Показать экран демо. Подчеркнуть: мы не конкурируем с Алисой, а даём ей контекст.");
}

// 5 Trust metric
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Доверие", {
    x: 0.6, y: 0.4, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("93%", {
    x: 0.6, y: 1.4, w: 4, h: 1.2, fontSize: 72, bold: true, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("цитат подтверждены кодом\nна 15 синтетических сообщениях\n0 выдуманных дат и сумм", {
    x: 5, y: 1.6, w: 4.5, h: 1.5, fontSize: 18, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText("Нет цитаты — нет факта в ленте.", {
    x: 0.6, y: 3.6, w: 9, h: 0.5, fontSize: 18, color: C.text2, margin: 0, isTextBox: true,
  });
  addNotes(s, "Живой демо-корпус: 4 поста по МГКЛ, графики из песочницы T-Invest.");
}

// 6 vs competitors
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Чем отличаемся", {
    x: 0.6, y: 0.35, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addTable([
    [
      { text: "Кто", options: { bold: true } },
      { text: "Даёт", options: { bold: true } },
      { text: "Нет", options: { bold: true } },
    ],
    ["Бот в Пульсе", "Сводка + сентимент", "Позиция, срок, действие"],
    ["ED Tracker", "«Вышел документ»", "Смысл"],
    ["Ассистент банка", "Ответ по запросу", "Инициатива"],
    ["Радар", "Пост + цитата + вопрос в ИИ", "—"],
  ], {
    x: 0.5, y: 1.0, w: 9.0, h: 3.6,
    colW: [2.0, 3.5, 3.5],
    border: [
      { pt: 0.5, color: "2C2C2E" },
      { pt: 0.5, color: "2C2C2E" },
      { pt: 0.5, color: "2C2C2E" },
      { pt: 0.5, color: "2C2C2E" },
    ],
    fontFace: "Arial",
    fontSize: 13,
    color: C.text1,
    fill: { color: C.background2 },
  });
  addNotes(s, "Одна фраза: они говорят что вышло, мы — что это значит и куда нажать.");
}

// 7 Bank fit
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Как встраиваемся", {
    x: 0.6, y: 0.4, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Пульс + ассистент Т‑Инвестиций + MCP", {
    x: 0.6, y: 1.1, w: 9, h: 0.7, fontSize: 24, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText("Мы готовим текст, ссылки и уровень. Банк сопоставляет с Избранным и показывает пост. Клиент спрашивает свою нейронку — уже с контекстом события. Для внешних агентов — check_issuer.", {
    x: 0.6, y: 2.1, w: 8.8, h: 2.0, fontSize: 16, color: C.text2, margin: 0, isTextBox: true,
  });
  addNotes(s, "152-ФЗ: данных клиента у нас нет. Заявку подтверждает человек.");
}

// 8 Honest limits
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Честно на демо", {
    x: 0.6, y: 0.4, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  const cols = [
    { t: "По-настоящему", items: "Цитата\nУровень\nЦены API\nПост UI\nПромпт в ИИ" },
    { t: "Имитируем", items: "Поток раскрытий\nИзбранное\nКомменты Пульса" },
    { t: "Не делаем", items: "Парсинг e-disclosure\nПрогноз цены\nСвой чат вместо банка" },
  ];
  cols.forEach((c, i) => {
    const x = 0.5 + i * 3.15;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x, y: 1.1, w: 3.0, h: 3.5, rectRadius: 0.1, fill: { color: C.background2 },
    });
    s.addText(c.t, { x: x + 0.15, y: 1.3, w: 2.7, h: 0.5, fontSize: 16, bold: true, color: C.accent1, margin: 0, isTextBox: true });
    s.addText(c.items, { x: x + 0.15, y: 2.0, w: 2.7, h: 2.3, fontSize: 15, color: C.text1, margin: 0, isTextBox: true });
  });
  addNotes(s, "Жюри любит честные границы. ЦКИ/НРД — после ключа.");
}

// 9 QR
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Попробуйте сами", {
    x: 0.6, y: 0.45, w: 5.5, h: 0.5, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Отсканируйте QR", {
    x: 0.6, y: 1.1, w: 5.5, h: 0.7, fontSize: 28, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText(DEMO, {
    x: 0.6, y: 1.9, w: 5.5, h: 0.6, fontSize: 14, color: C.accent3, margin: 0, isTextBox: true,
  });
  s.addText("Лента постов · ссылки на бумагу · вопрос в Алису AI", {
    x: 0.6, y: 2.7, w: 5.5, h: 0.8, fontSize: 16, color: C.text2, margin: 0, isTextBox: true,
  });
  if (fs.existsSync(QR)) {
    s.addImage({ path: QR, x: 6.5, y: 1.1, w: 2.8, h: 2.8 });
  }
  addNotes(s, "Запасной локальный запуск: python run.py serve");
}

await pres.writeFile({ fileName: OUT });
console.log("wrote", OUT);
console.log("run: node scripts/apply_deck_theme.cjs");

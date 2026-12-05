import pptxgenjs from "pptxgenjs";
import { createRequire } from "module";
import fs from "fs";

const require = createRequire(import.meta.url);
const { applyTheme } = require("/mnt/c/Users/vs/.claude/skills/synced/0a35dc82-6a35-4419-9259-02f126cd4533_3c635f84-06f0-4df0-9c38-6b88438bcaa7/pptx/scripts/apply_theme.js");

const OUT = "/home/vs/SCIENCE/Business/tb/prototype/docs/radar_emitenta_demo.pptx";
const QR = "/home/vs/SCIENCE/Business/tb/prototype/docs/qr_learn.png";
const PUSH_IMG = "/home/vs/SCIENCE/Business/tb/prototype/docs/push_screenshot_2026-12-04.jpg";
const LEARN = "https://t-invest-radar.duckdns.org/learn.html";
const DEMO = "https://t-invest-radar.duckdns.org/";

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
pres.title = "Радар эмитента — к защите 4–5.12";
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
    x: 0.6, y: 1.7, w: 8.8, h: 0.85,
    fontSize: 40, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText("Пишем первыми — по твоим бумагам из Избранного", {
    x: 0.6, y: 2.7, w: 8.8, h: 0.6,
    fontSize: 20, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Инвест. Премаркет · к защите 4–5.12", {
    x: 0.6, y: 4.7, w: 8.8, h: 0.35,
    fontSize: 14, color: C.text2, margin: 0, isTextBox: true,
  });
  s.addText("92,1% рынка хотят это в приложении брокера (АВО, n=708)  ·  счётчики раздельно: 4 живых · 23 публичных (3 кейса потерь) · пилот 5 из 8", {
    x: 0.6, y: 3.7, w: 8.8, h: 0.7,
    fontSize: 13, color: C.text2, margin: 0, isTextBox: true,
  });
  addNotes(s, "Одна фраза: Радар пишет первым по твоим облигациям и бумагам из Избранного. Три счётчика кастдева — раздельно, не сумма.");
}

// 2 Scene
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Сцена", {
    x: 0.6, y: 0.4, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Узнал о дефолте слишком поздно.\nНе успел зафиксировать убыток.", {
    x: 0.6, y: 1.3, w: 9, h: 1.4, fontSize: 28, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText("Кастдев #1: «Узнал слишком поздно и не успел зафиксировать убыток»", {
    x: 0.6, y: 3.2, w: 9, h: 0.7, fontSize: 16, color: C.text2, margin: 0, isTextBox: true,
  });
  addNotes(s, "Oil Resource. Не продаём скоростью — продаём тем, что сигнал личный и вовремя.");
}

// 3 Why
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Почему так", {
    x: 0.6, y: 0.4, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  const reasons = [
    ["Раскрытия", "сложные, без смысла для вашей бумаги"],
    ["Пульс", "шумный и субъективный"],
    ["Ассистент", "молчит, пока не спросишь"],
  ];
  reasons.forEach((r, i) => {
    const y = 1.2 + i * 0.95;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: 0.6, y, w: 8.8, h: 0.8, rectRadius: 0.1, fill: { color: C.background2 },
    });
    s.addText(r[0], {
      x: 0.85, y: y + 0.18, w: 2.2, h: 0.45, fontSize: 18, bold: true, color: C.accent1, margin: 0, isTextBox: true,
    });
    s.addText(r[1], {
      x: 3.2, y: y + 0.18, w: 5.8, h: 0.45, fontSize: 18, color: C.text1, margin: 0, isTextBox: true,
    });
  });
  s.addText("Информация есть — персонального сигнала нет", {
    x: 0.6, y: 4.4, w: 9, h: 0.45, fontSize: 16, color: C.text2, margin: 0, isTextBox: true,
  });
  addNotes(s, "Одна строка в конце: персонального сигнала нет.");
}

// 4 Solution + QR
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Решение", {
    x: 0.6, y: 0.4, w: 5.5, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Событие по Избранному → push → понятный пост → следующий шаг", {
    x: 0.6, y: 1.0, w: 5.8, h: 1.3, fontSize: 22, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText("Они говорят, что произошло.\nМы — что это значит для ваших бумаг.", {
    x: 0.6, y: 2.5, w: 5.8, h: 1.0, fontSize: 16, color: C.text2, margin: 0, isTextBox: true,
  });
  s.addText(LEARN, {
    x: 0.6, y: 4.6, w: 5.8, h: 0.35, fontSize: 12, color: C.accent3, margin: 0, isTextBox: true,
  });
  if (fs.existsSync(QR)) {
    s.addImage({ path: QR, x: 6.7, y: 1.3, w: 2.6, h: 2.6 });
  }
  s.addText("QR → обучение", {
    x: 6.7, y: 4.1, w: 2.6, h: 0.35, fontSize: 13, color: C.text2, align: "center", margin: 0, isTextBox: true,
  });
  addNotes(s, "Сейчас — зачем. QR — как это чувствуется. Live — по просьбе.");
}

// 4b Push screenshot (пример вида)
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Сигнал на телефоне", {
    x: 0.6, y: 0.4, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Пуш приходит по твоим бумагам\nи только с проверенной цитатой", {
    x: 0.6, y: 1.1, w: 5.6, h: 1.3, fontSize: 24, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText("Они говорят, что произошло.\nМы — что это значит для ваших бумаг.", {
    x: 0.6, y: 2.6, w: 5.6, h: 0.9, fontSize: 16, color: C.text2, margin: 0, isTextBox: true,
  });
  s.addText("Пример вида уведомления: системное оформление задаёт ОС. Установка PWA улучшает вид, но не делает его «нашим».", {
    x: 0.6, y: 3.9, w: 5.6, h: 1.0, fontSize: 12, color: C.text2, margin: 0, isTextBox: true,
  });
  if (fs.existsSync(PUSH_IMG)) {
    s.addImage({ path: PUSH_IMG, x: 7.0, y: 0.65, w: 1.93, h: 4.3 });
  }
  addNotes(s, "Скрин — пример вида push (вид задаёт ОС). Пуш по избранному: 3 за, 1 против.");
}

// 5 Important = rules
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Важно = правила, не ИИ", {
    x: 0.6, y: 0.35, w: 9, h: 0.45, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("ИИ читает текст. Важность считает код.", {
    x: 0.6, y: 0.95, w: 9, h: 0.55, fontSize: 24, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  const rules = [
    "Тип события → красный / жёлтый / к сведению",
    "Код выплаты D или TD → сразу красный",
    "Пуш только если цитата проверена кодом и уровень red/yellow",
    "Нет дословной цитаты — нет сигнала",
  ];
  rules.forEach((t, i) => {
    s.addText(`${i + 1}.  ${t}`, {
      x: 0.6, y: 1.8 + i * 0.55, w: 8.8, h: 0.45,
      fontSize: 17, color: C.text1, margin: 0, isTextBox: true,
    });
  });
  addNotes(s, "Обязательный слайд. Не «ИИ решил, что важно».");
}

// 6 vs others
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Почему не ещё один ассистент", {
    x: 0.6, y: 0.35, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addTable([
    [
      { text: "Сейчас", options: { bold: true } },
      { text: "Радар", options: { bold: true } },
    ],
    ["По запросу", "Пишет первым"],
    ["Summary рынка", "Ваша бумага из Избранного"],
    ["Шум ленты", "Только сигнал"],
    ["Что случилось", "Что значит для вас"],
  ], {
    x: 0.6, y: 1.1, w: 8.8, h: 3.5,
    colW: [4.4, 4.4],
    border: [
      { pt: 0.5, color: "2C2C2E" },
      { pt: 0.5, color: "2C2C2E" },
      { pt: 0.5, color: "2C2C2E" },
      { pt: 0.5, color: "2C2C2E" },
    ],
    fontFace: "Arial",
    fontSize: 15,
    color: C.text1,
    fill: { color: C.background2 },
  });
  addNotes(s, "Одна фраза отличия на каждом экране.");
}

// 7 Evidence
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Доказательства", {
    x: 0.6, y: 0.35, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Живой прогон на боевом токене", {
    x: 0.6, y: 0.9, w: 9, h: 0.45, fontSize: 22, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  const points = [
    "Портфель и избранное — MCP; позиций по облигациям 0 — долю не рисуем",
    "Watch 60 с: GetBondEvents + price alerts + Cbonds demo (не ЦРКИ)",
    "Пуш по избранному: 3 за, 1 против (4 живых интервью)",
    "Цитата #1: узнал о дефолте слишком поздно",
    "Цитата #2: в Пульсе видно, что случилось; здесь — что делать",
  ];
  points.forEach((t, i) => {
    s.addText("•  " + t, {
      x: 0.6, y: 1.55 + i * 0.5, w: 8.8, h: 0.45,
      fontSize: 15, color: C.text1, margin: 0, isTextBox: true,
    });
  });
  addNotes(s, "Не выдуманные штуки. Долю не рисуем.");
}

// 8 Honest + ask
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Честно + ask", {
    x: 0.6, y: 0.35, w: 9, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  const cols = [
    {
      t: "Работает",
      items: "Цитата проверяется кодом\nMCP избранное\nGetBondEvents + price\nWatch 60 с → сайт\nTelegram deep link /demo",
    },
    {
      t: "Ограничения",
      items: "Пуш банка — макет\nПозиций облигаций 0\nЦРКИ автоматом нет\nCbonds = demo-база\nVPS РФ → TG недоступен",
    },
    {
      t: "Ask",
      items: "Пилот в Т‑Инвестициях:\nпроактивный радар\nпо избранному\nс журналом «нового нет»",
    },
  ];
  cols.forEach((c, i) => {
    const x = 0.45 + i * 3.15;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x, y: 1.0, w: 3.0, h: 3.7, rectRadius: 0.1, fill: { color: C.background2 },
    });
    s.addText(c.t, {
      x: x + 0.15, y: 1.2, w: 2.7, h: 0.45, fontSize: 16, bold: true, color: C.accent1, margin: 0, isTextBox: true,
    });
    s.addText(c.items, {
      x: x + 0.15, y: 1.85, w: 2.7, h: 2.5, fontSize: 14, color: C.text1, margin: 0, isTextBox: true,
    });
  });
  addNotes(s, "Жюри любит честные границы. Ask — пилот.");
}

// 9 Link
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Попробуйте", {
    x: 0.6, y: 0.45, w: 5.5, h: 0.4, fontSize: 14, color: C.accent1, margin: 0, isTextBox: true,
  });
  s.addText("Продукт и обучение", {
    x: 0.6, y: 1.1, w: 5.5, h: 0.6, fontSize: 28, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s.addText(DEMO, {
    x: 0.6, y: 2.0, w: 5.5, h: 0.4, fontSize: 14, color: C.accent3, margin: 0, isTextBox: true,
  });
  s.addText(LEARN, {
    x: 0.6, y: 2.5, w: 5.5, h: 0.4, fontSize: 14, color: C.accent3, margin: 0, isTextBox: true,
  });
  s.addText("Live: Telegram /demo → кнопка «Открыть разбор»", {
    x: 0.6, y: 3.3, w: 5.5, h: 0.5, fontSize: 16, color: C.text2, margin: 0, isTextBox: true,
  });
  if (fs.existsSync(QR)) {
    s.addImage({ path: QR, x: 6.6, y: 1.2, w: 2.7, h: 2.7 });
  }
  addNotes(s, "Запасной локальный запуск: python run.py serve");
}

await pres.writeFile({ fileName: OUT });
await applyTheme(OUT, THEME);
console.log("wrote", OUT);

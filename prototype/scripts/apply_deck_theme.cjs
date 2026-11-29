const path = require("path");
process.env.NODE_PATH = path.join(__dirname, "..", "node_modules");
require("module").Module._initPaths();
const { applyTheme } = require("/mnt/c/Users/vs/.claude/skills/synced/0a35dc82-6a35-4419-9259-02f126cd4533_3c635f84-06f0-4df0-9c38-6b88438bcaa7/pptx/scripts/apply_theme.js");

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

applyTheme("/home/vs/SCIENCE/Business/tb/prototype/docs/radar_emitenta_demo.pptx", THEME)
  .then(() => console.log("theme ok"))
  .catch((e) => {
    console.error(e);
    process.exit(1);
  });

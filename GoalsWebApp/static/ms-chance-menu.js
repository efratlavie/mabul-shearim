(function () {
  if (document.getElementById("ms-chance-corner-bar")) return;

  var style = document.createElement("style");
  style.textContent = [
    ".ms-hidden-until-pick { display: none !important; }",
    "#ms-chance-corner-bar {",
    "  position: fixed; top: 88px; right: 12px; z-index: 9985;",
    "  width: 270px; padding: 14px; border-radius: 18px;",
    "  border: 2.5px solid #FFF3B0; direction: rtl; box-sizing: border-box;",
    "  background: linear-gradient(180deg, #1B170E 0%, #09090B 100%);",
    "  box-shadow: 0 8px 0 #4A3204, 0 18px 34px rgba(0,0,0,0.85);",
    "  display: none; flex-direction: column; gap: 12px;",
    "}",
    "#ms-chance-corner-bar.ms-show { display: flex; }",
    ".ms-side-head {",
    "  font-size: 20px; font-weight: 900; text-align: center;",
    "  color: #FFF3B0; padding-bottom: 8px;",
    "  border-bottom: 2px solid rgba(245,208,97,0.55);",
    "  text-shadow: 0 2px 0 #5C4005, 0 4px 0 #261902, 0 6px 12px #000;",
    "}",
    ".ms-side-opt {",
    "  width: 100%; padding: 15px 12px; border-radius: 14px;",
    "  border: 2px solid #F5D061; cursor: pointer; text-align: right;",
    "  font-size: 18px; font-weight: 900; line-height: 1.25;",
    "  background: linear-gradient(180deg, #2C271C 0%, #111115 100%);",
    "  color: #FFF8D6;",
    "  box-shadow: 0 5px 0 #3E2A03, 0 10px 18px rgba(0,0,0,0.75);",
    "  text-shadow: 0 2px 0 #2B1D02, 0 4px 6px rgba(0,0,0,0.9);",
    "}",
    ".ms-side-opt.ms-active {",
    "  background: linear-gradient(180deg, #FFFBE0 0%, #F5D061 42%, #B8860B 100%);",
    "  color: #140D00; border-color: #FFFFFF;",
    "  box-shadow: 0 5px 0 #5C4005, 0 10px 20px rgba(245,208,97,0.4);",
    "  text-shadow: 0 1px 0 rgba(255,255,255,0.75);",
    "}",
    "#ms-day-grid {",
    "  display: none; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 6px;",
    "}",
    "#ms-day-grid.ms-open { display: grid; }",
    ".ms-day-chip {",
    "  padding: 9px 2px; border-radius: 10px; border: 1.5px solid #F5D061;",
    "  background: #18181D; color: #FFF3B0; font-size: 15px; font-weight: 900;",
    "  cursor: pointer; box-shadow: 0 3px 0 #3E2A03;",
    "}",
    ".ms-day-chip.ms-on { background: #FFFFFF; color: #09090B; }",
    "#ms-pool-draw-box {",
    "  display: none; max-width: 520px; margin: 14px auto; padding: 16px;",
    "  border-radius: 16px; border: 2px solid #F5D061; direction: rtl;",
    "  background: #111115; color: #FFF8D6; text-align: center;",
    "  font-size: 18px; font-weight: 900;",
    "  box-shadow: 0 6px 0 #4A3204, 0 12px 24px rgba(0,0,0,0.75);",
    "}",
    "#ms-pool-draw-box.ms-open { display: block; }",
    "@media (min-width: 980px) { body.ms-chance-mode { padding-right: 294px !important; } }",
    "@media (max-width: 979px) {",
    "  #ms-chance-corner-bar { position: static; width: calc(100% - 14px); margin: 10px auto; }",
    "  .ms-side-opt { font-size: 17px; padding: 14px 12px; }",
    "}"
  ].join("\n");
  document.head.appendChild(style);

  var DAYS = [
    { id: "sun", short: "א'", label: "יום ראשון", rx: /^א['׳]?$|ראשון/ },
    { id: "mon", short: "ב'", label: "יום שני", rx: /^ב['׳]?$|שני/ },
    { id: "tue", short: "ג'", label: "יום שלישי", rx: /^ג['׳]?$|שלישי/ },
    { id: "wed", short: "ד'", label: "יום רביעי", rx: /^ד['׳]?$|רביעי/ },
    { id: "thu", short: "ה'", label: "יום חמישי", rx: /^ה['׳]?$|חמישי/ },
    { id: "fri", short: "ו'", label: "יום שישי", rx: /^ו['׳]?$|שישי/ },
    { id: "sat", short: "שבת", label: "שבת", rx: /^שבת$/ }
  ];
  var currentDay = DAYS[new Date().getDay()];

  var bar = document.createElement("aside");
  bar.id = "ms-chance-corner-bar";
  bar.innerHTML =
    '<div class="ms-side-head">תפריט צ\'אנס</div>' +
    '<button type="button" class="ms-side-opt" data-opt="daily">המלצות יומיות רב-צ\'אנס</button>' +
    '<button type="button" class="ms-side-opt" data-opt="methods">שיטות לפי ימים וסכומים</button>' +
    '<button type="button" class="ms-side-opt" data-opt="pool">שליפה אקראית ממאגר היום</button>' +
    '<div id="ms-day-grid">' +
      DAYS.map(function (d) {
        var cls = "ms-day-chip" + (d.id === currentDay.id ? " ms-on" : "");
        return '<button type="button" class="' + cls + '" data-day="' + d.id + '">' + d.short + "</button>";
      }).join("") +
    "</div>";
  document.body.appendChild(bar);

  var drawBox = document.createElement("div");
  drawBox.id = "ms-pool-draw-box";
  document.body.appendChild(drawBox);

  function findBtn(rx) {
    return Array.prototype.slice.call(document.querySelectorAll("button, a")).find(function (el) {
      if (bar.contains(el)) return false;
      return rx.test((el.textContent || "").trim());
    });
  }

  function findPane(marker) {
    var list = Array.prototype.slice.call(document.querySelectorAll("div, section")).filter(function (el) {
      if (el === bar || el === drawBox || el.contains(bar)) return false;
      var t = el.textContent || "";
      return t.indexOf(marker) !== -1 && t.length < 4000;
    });
    return list.length ? list[list.length - 1] : null;
  }

  function hideAllCenterPanes() {
    ["המלצות לפי יום (שנתיים)", "בחירת מחיר לצירוף"].forEach(function (m) {
      var p = findPane(m);
      if (p) p.classList.add("ms-hidden-until-pick");
    });
    drawBox.classList.remove("ms-open");
  }

  function pickRandomFromDayPool() {
    var dayBtn = findBtn(currentDay.rx);
    if (dayBtn) dayBtn.click();
    var archivePane = findPane("המלצות לפי יום (שנתיים)");
    var lines = [];
    if (archivePane) {
      Array.prototype.slice.call(archivePane.querySelectorAll("div, li, p")).forEach(function (el) {
        var t = (el.textContent || "").replace(/\s+/g, " ").trim();
        if (/^#\d+/.test(t) && t.length < 110 && lines.indexOf(t) === -1) lines.push(t);
      });
    }
    drawBox.classList.add("ms-open");
    if (!lines.length) {
      drawBox.textContent = "אין כרגע צירופים טעונים במאגר של " + currentDay.label + ".";
      return;
    }
    var chosen = lines[Math.floor(Math.random() * lines.length)];
    drawBox.textContent = "נשלף אקראית ממאגר " + currentDay.label + ": " + chosen;
  }

  function selectOption(opt) {
    bar.querySelectorAll(".ms-side-opt").forEach(function (b) {
      b.classList.toggle("ms-active", b.getAttribute("data-opt") === opt);
    });
    document.getElementById("ms-day-grid").classList.toggle("ms-open", opt === "pool");
    hideAllCenterPanes();
    if (opt === "daily") {
      var b1 = findBtn(/רב-צ'אנס רגיל|טופס כחול/);
      if (b1) b1.click();
      var p1 = findPane("בחירת מחיר לצירוף");
      if (p1) p1.classList.remove("ms-hidden-until-pick");
    } else if (opt === "methods") {
      var b2 = findBtn(/צ'אנס שיטות|טופס ירוק/);
      if (b2) b2.click();
      var p2 = findPane("בחירת מחיר לצירוף");
      if (p2) p2.classList.remove("ms-hidden-until-pick");
    } else if (opt === "pool") {
      pickRandomFromDayPool();
    }
  }

  bar.querySelectorAll(".ms-side-opt").forEach(function (btn) {
    btn.addEventListener("click", function () {
      selectOption(btn.getAttribute("data-opt"));
    });
  });

  bar.querySelectorAll(".ms-day-chip").forEach(function (chip) {
    chip.addEventListener("click", function () {
      var id = chip.getAttribute("data-day");
      var hit = DAYS.find(function (d) { return d.id === id; });
      if (!hit) return;
      currentDay = hit;
      bar.querySelectorAll(".ms-day-chip").forEach(function (c) {
        c.classList.toggle("ms-on", c.getAttribute("data-day") === id);
      });
      pickRandomFromDayPool();
    });
  });

  document.addEventListener("click", function (e) {
    var tab = e.target && e.target.closest ? e.target.closest("button, a") : null;
    if (!tab || bar.contains(tab) || drawBox.contains(tab)) return;
    var txt = (tab.textContent || "").trim();
    if (/צ'אנס|צאנס/.test(txt) && tab.id !== "vip-top-nav-btn" && txt.length < 38) {
      bar.classList.add("ms-show");
      document.body.classList.add("ms-chance-mode");
      bar.querySelectorAll(".ms-side-opt").forEach(function (b) { b.classList.remove("ms-active"); });
      hideAllCenterPanes();
    } else if (/ווינר|VIP|קהילה|צ'אט|חדר/.test(txt)) {
      bar.classList.remove("ms-show");
      document.body.classList.remove("ms-chance-mode");
      drawBox.classList.remove("ms-open");
    }
  });
})();

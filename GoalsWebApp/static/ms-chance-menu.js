(function () {
  var oldBar = document.getElementById("ms-chance-corner-bar");
  if (oldBar) oldBar.remove();
  var oldView = document.getElementById("ms-chance-stage");
  if (oldView) oldView.remove();

  var style = document.createElement("style");
  style.textContent = [
    ".ms-ch-hide { display: none !important; }",
    "#ms-chance-corner-bar {",
    "  position: fixed; top: 12px; right: 12px; z-index: 9988;",
    "  width: 268px; padding: 11px 12px; border-radius: 16px;",
    "  border: 2px solid #FFF3B0; direction: rtl; box-sizing: border-box;",
    "  background: linear-gradient(180deg, #1B170E 0%, #09090B 100%);",
    "  box-shadow: 0 6px 0 #4A3204, 0 14px 28px rgba(0,0,0,0.85);",
    "  display: none; flex-direction: column; gap: 8px;",
    "}",
    "#ms-chance-corner-bar.ms-show { display: flex; }",
    ".ms-gold-3d-txt {",
    "  display: inline-block; font-family: 'Heebo', Arial, sans-serif;",
    "  font-weight: 900; letter-spacing: 0.4px;",
    "  color: #F5D061;",
    "  text-shadow: 0 2px 0 #4A3203, 0 4px 10px rgba(0,0,0,0.9);",
    "}",
    ".ms-side-head {",
    "  text-align: center; font-size: 22px; padding-bottom: 6px;",
    "  border-bottom: 1.5px solid rgba(245,208,97,0.5);",
    "}",
    ".ms-side-opt {",
    "  width: 100%; padding: 11px 10px; border-radius: 12px;",
    "  border: 2px solid #F5D061; cursor: pointer; text-align: center;",
    "  font-size: 19px; line-height: 1.2;",
    "  background: linear-gradient(180deg, #241E12 0%, #0D0D11 100%);",
    "  box-shadow: 0 4px 0 #3E2A03, 0 8px 16px rgba(0,0,0,0.75);",
    "}",
    ".ms-side-opt.ms-active {",
    "  border-color: #FFFFFF;",
    "  background: linear-gradient(180deg, #3A2D10 0%, #141007 100%);",
    "  box-shadow: 0 4px 0 #5C4005, 0 0 16px rgba(245,208,97,0.45);",
    "}",
    "#ms-chance-stage {",
    "  display: none; max-width: 820px; width: calc(100% - 16px);",
    "  margin: 12px auto; padding: 14px; border-radius: 16px;",
    "  border: 1.5px solid #D4AF37; background: #0D0D11;",
    "  color: #F5F5F5; direction: rtl; box-sizing: border-box;",
    "}",
    "#ms-chance-stage.ms-open { display: block; }",
    ".ms-st-title { color: #F5D061; font-size: 18px; font-weight: 900; margin: 0 0 8px; }",
    ".ms-st-row { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }",
    ".ms-chip {",
    "  padding: 8px 12px; border-radius: 9px; border: 1px solid #D4AF37;",
    "  background: #17171D; color: #FFF3B0; font-size: 14px;",
    "  font-weight: 800; cursor: pointer;",
    "}",
    ".ms-chip.ms-on { background: #F5D061; color: #140D00; border-color: #FFF; }",
    ".ms-card-box {",
    "  background: #14141A; border: 1px solid rgba(212,175,55,0.55);",
    "  border-radius: 12px; padding: 11px 13px; margin-bottom: 9px;",
    "  font-family: Arial, sans-serif; font-size: 19px; font-weight: 900;",
    "  line-height: 1.45; letter-spacing: 0.4px;",
    "}",
    ".ms-slip-grid {",
    "  display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 8px;",
    "  margin-top: 8px; direction: ltr;",
    "}",
    ".ms-slip-cell {",
    "  background: #FFFFFF; color: #09090B; border: 1.5px solid #D4AF37;",
    "  border-radius: 10px; padding: 10px 6px; text-align: center;",
    "  font-family: Arial, sans-serif; font-weight: 900; font-size: 21px;",
    "  line-height: 1.35; direction: rtl;",
    "}",
    "@media (min-width: 980px) { body.ms-chance-mode { padding-right: 292px !important; } }",
    "@media (max-width: 979px) {",
    "  #ms-chance-corner-bar { position: static; width: calc(100% - 14px); margin: 8px auto; }",
    "  .ms-slip-grid { grid-template-columns: repeat(2, minmax(0,1fr)); }",
    "  .ms-card-box { font-size: 17px; }",
    "  .ms-slip-cell { font-size: 19px; }",
    "}"
  ].join("\n");
  document.head.appendChild(style);
    var DAYS = new Array(
    { wd: 6, short: "א'", label: "יום ראשון" },
    { wd: 0, short: "ב'", label: "יום שני" },
    { wd: 1, short: "ג'", label: "יום שלישי" },
    { wd: 2, short: "ד'", label: "יום רביעי" },
    { wd: 3, short: "ה'", label: "יום חמישי" },
    { wd: 4, short: "ו'", label: "יום שישי" },
    { wd: 5, short: "שבת", label: "שבת" }
  );
  var AMOUNTS = new Array(10, 15, 20, 30, 40, 45, 60, 80, 90, 120);
  var SHAPES = {
    10: new Array(2, 1, 1, 1),
    15: new Array(3, 1, 1, 1),
    20: new Array(2, 2, 1, 1),
    30: new Array(3, 2, 1, 1),
    40: new Array(2, 2, 2, 1),
    45: new Array(3, 3, 1, 1),
    60: new Array(3, 2, 2, 1),
    80: new Array(2, 2, 2, 2),
    90: new Array(3, 3, 2, 1),
    120: new Array(3, 2, 2, 2)
  };
  var SUITS = new Array(
    { key: "spade", alt: "עלה", label: "♠ עלה", col: "#09090B" },
    { key: "heart", alt: "לב", label: "♥ לב", col: "#B50920" },
    { key: "diamond", alt: "יהלום", label: "♦ יהלום", col: "#B50920" },
    { key: "club", alt: "תלתן", label: "♣ תלתן", col: "#09090B" }
  );
  var ALL_CARDS = new Array("7", "8", "9", "10", "J", "Q", "K", "A");
  var jsDayToPy = new Array(6, 0, 1, 2, 3, 4, 5);
  var todayPyWd = jsDayToPy[new Date().getDay()];
  var todayObj = DAYS.find(function (d) { return d.wd === todayPyWd; }) || DAYS[0];
  var st = {
    opt: "",
    amount: 20,
    dailyDay: todayObj,
    autoDay: todayObj,
    autoGame: "rav",
    archive: null
  };

  var bar = document.createElement("aside");
  bar.id = "ms-chance-corner-bar";
  bar.innerHTML =
    '<div class="ms-side-head"><span class="ms-gold-3d-txt">תפריט צ\'אנס</span></div>' +
    '<button type="button" class="ms-side-opt" data-opt="daily">' +
      '<span class="ms-gold-3d-txt">המלצות יומיות רב צ\'אנס</span></button>' +
    '<button type="button" class="ms-side-opt" data-opt="auto">' +
      '<span class="ms-gold-3d-txt">שליפה אקראית</span></button>';
  document.body.appendChild(bar);

  var stage = document.createElement("section");
  stage.id = "ms-chance-stage";
  document.body.appendChild(stage);

  function loadArchive() {
    if (st.archive) return Promise.resolve(st.archive);
    return fetch("/api/chance-archive")
      .then(function (r) { return r.json(); })
      .then(function (j) {
        st.archive = (j && j.data) ? j.data : {};
        return st.archive;
      })
      .catch(function () {
        st.archive = {};
        return st.archive;
      });
  }

  function findNativeChanceContainers() {
    var markers = new Array(
      "המלצות לפי יום (שנתיים)",
      "בחירת מחיר לצירוף",
      "רב-צ'אנס רגיל (טופס כחול)"
    );
    var hits = new Array();
    Array.prototype.slice.call(document.querySelectorAll("div, section")).forEach(function (el) {
      if (el === bar || el === stage || el.contains(bar) || el.contains(stage)) return;
      var t = el.textContent || "";
      var hasMarker = markers.some(function (m) { return t.indexOf(m) !== -1; });
      if (hasMarker && t.length < 7500) hits.push(el);
    });
    return hits.filter(function (el) {
      return !hits.some(function (other) { return other !== el && other.contains(el); });
    });
  }

  function setNativeChanceHidden(hide) {
    findNativeChanceContainers().forEach(function (el) {
      el.classList.toggle("ms-ch-hide", hide);
    });
  }

  function parseRowPyWeekday(row) {
    var rawDate = String(row.date || row.draw_date || row["תאריך"] || "").trim();
    var m = rawDate.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})$/);
    if (m) {
      var yr = Number(m[3]) < 100 ? 2000 + Number(m[3]) : Number(m[3]);
      var dt = new Date(yr, Number(m[2]) - 1, Number(m[1]));
      if (!isNaN(dt.getTime())) return jsDayToPy[dt.getDay()];
    }
    var iso = rawDate.match(/^(\d{4})-(\d{1,2})-(\d{1,2})/);
    if (iso) {
      var dtIso = new Date(Number(iso[1]), Number(iso[2]) - 1, Number(iso[3]));
      if (!isNaN(dtIso.getTime())) return jsDayToPy[dtIso.getDay()];
    }
    return null;
  }

  function normalizeDayData(arch, dayObj) {
    if (arch && arch.by_weekday) {
      return arch.by_weekday[String(dayObj.wd)] || arch.by_weekday[dayObj.wd] || {};
    }
    var allRows = Array.isArray(arch)
      ? arch
      : (arch && Array.isArray(arch.rows) ? arch.rows : new Array());
    if (!allRows.length) return {};

    var filtered = allRows.filter(function (r) {
      var wd = parseRowPyWeekday(r);
      return wd === null || wd === dayObj.wd;
    });
    var useRows = filtered.length ? filtered : allRows;

    var counts = { spade: {}, heart: {}, diamond: {}, club: {} };
    var combos = new Array();
    useRows.forEach(function (row) {
      var rec = {};
      SUITS.forEach(function (s) {
        var val = String(row[s.key] || row[s.alt] || "").trim();
        if (ALL_CARDS.indexOf(val) !== -1) {
          rec[s.key] = val;
          counts[s.key][val] = (counts[s.key][val] || 0) + 1;
        }
      });
      if (rec.spade && rec.heart && rec.diamond && rec.club) combos.push(rec);
    });
    var method = {};
    SUITS.forEach(function (s) {
      method[s.key] = Object.keys(counts[s.key]).sort(function (a, b) {
        return counts[s.key][b] - counts[s.key][a];
      }).slice(0, 4);
    });
    return {
      regular_5: combos.slice(-5).reverse(),
      methods: new Array(method)
    };
  }
    function extractPools(dayData) {
    var pools = {
      spade: new Array(),
      heart: new Array(),
      diamond: new Array(),
      club: new Array()
    };
    function addCard(suitKey, val) {
      var v = String(val || "").trim();
      if (ALL_CARDS.indexOf(v) !== -1 && pools[suitKey].indexOf(v) === -1) {
        pools[suitKey].push(v);
      }
    }
    (dayData.regular_5 || new Array()).forEach(function (r) {
      SUITS.forEach(function (s) { addCard(s.key, r[s.key]); });
    });
    (dayData.methods || new Array()).forEach(function (m) {
      SUITS.forEach(function (s) {
        var arr = Array.isArray(m[s.key]) ? m[s.key] : String(m[s.key] || "").split(",");
        arr.forEach(function (c) { addCard(s.key, c); });
      });
    });
    SUITS.forEach(function (s) {
      ALL_CARDS.forEach(function (c) {
        if (pools[s.key].length < 4 && pools[s.key].indexOf(c) === -1) {
          pools[s.key].push(c);
        }
      });
    });
    return pools;
  }

  function renderDaily() {
    loadArchive().then(function (arch) {
      var curDay = st.dailyDay;
      var dayData = normalizeDayData(arch, curDay);
      var regs = dayData.regular_5 || new Array();
      var pools = extractPools(dayData);
      var sh = SHAPES[st.amount] || new Array(2, 2, 1, 1);

      var dayBtns = DAYS.map(function (d) {
        var cls = "ms-chip" + (curDay.wd === d.wd ? " ms-on" : "");
        return '<button type="button" class="' + cls + '" data-dday="' + d.wd + '">' +
          d.short + "</button>";
      }).join("");

      var listHtml = regs.length
        ? regs.map(function (r, idx) {
            return '<div class="ms-card-box" style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;direction:rtl;text-align:right;">' +
              '<span style="color:#F5D061;min-width:34px;">#' + (idx + 1) + '</span>' +
              '<span>♣️ ' + (r.club || "-") + '</span>' +
              '<span style="color:#ff6b6b;">♦️ ' + (r.diamond || "-") + '</span>' +
              '<span style="color:#ff6b6b;">♥️ ' + (r.heart || "-") + '</span>' +
              '<span>♠️ ' + (r.spade || "-") + '</span>' +
              '</div>';
          }).join("")
        : '<div class="ms-card-box">אין עדיין צירופים טעונים עבור ' + curDay.label + ".</div>";

      var methodsHtml = new Array(0, 1).map(function (mIdx) {
        var cells = SUITS.map(function (s, sIdx) {
          var pool = pools[s.key];
          var picked = new Array();
          for (var i = 0; i < sh[sIdx]; i++) {
            picked.push(pool[(mIdx + i) % pool.length]);
          }
          return '<div class="ms-slip-cell" style="color:' + s.col + ';">' +
            s.label + "<br>" + picked.join(", ") + "</div>";
        }).join("");
        return '<div class="ms-card-box"><strong>שיטה #' + (mIdx + 1) +
          " (" + st.amount + " ₪ • " + curDay.label + ")</strong>" +
          '<div class="ms-slip-grid">' + cells + "</div></div>";
      }).join("");

      var amtBtns = AMOUNTS.map(function (a) {
        var cls = "ms-chip" + (st.amount === a ? " ms-on" : "");
        return '<button type="button" class="' + cls + '" data-amt="' + a + '">' +
          a + " ₪</button>";
      }).join("");

      stage.innerHTML =
        '<div class="ms-st-title">המלצות יומיות רב צ\'אנס — ' + curDay.label + "</div>" +
        '<div class="ms-st-row">' + dayBtns + "</div>" +
        listHtml +
        '<div class="ms-st-title" style="margin-top:12px;">2 שיטות לבחירה מאותה סטטיסטיקה לפי סכום</div>' +
        '<div class="ms-st-row">' + amtBtns + "</div>" +
        methodsHtml;

      stage.querySelectorAll("[data-dday]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var wd = Number(btn.getAttribute("data-dday"));
          st.dailyDay = DAYS.find(function (d) { return d.wd === wd; }) || DAYS[0];
          renderDaily();
        });
      });

      stage.querySelectorAll("[data-amt]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          st.amount = Number(btn.getAttribute("data-amt"));
          renderDaily();
        });
      });
    });
  }

  function renderAuto() {
    loadArchive().then(function (arch) {
      var dayData = normalizeDayData(arch, st.autoDay);
      var pools = extractPools(dayData);
      var activeSuits = st.autoGame === "c3"
        ? new Array(SUITS[0], SUITS[1], SUITS[3])
        : SUITS;
      var cells = activeSuits.map(function (s) {
        var pool = pools[s.key].slice(0, Math.min(4, pools[s.key].length));
        var pick = pool[Math.floor(Math.random() * pool.length)];
        return '<div class="ms-slip-cell" style="color:' + s.col + ';">' +
          s.label + "<br>" + pick + "</div>";
      }).join("");

      var dayBtns = DAYS.map(function (d) {
        var cls = "ms-chip" + (st.autoDay.wd === d.wd ? " ms-on" : "");
        return '<button type="button" class="' + cls + '" data-aday="' + d.wd + '">' +
          d.short + "</button>";
      }).join("");

      var gRav = "ms-chip" + (st.autoGame === "rav" ? " ms-on" : "");
      var gC3 = "ms-chip" + (st.autoGame === "c3" ? " ms-on" : "");

      stage.innerHTML = new Array(
        '<div class="ms-st-title">שליפה אקראית — ' + st.autoDay.label + "</div>",
        '<div class="ms-st-row">' + dayBtns + "</div>",
        '<div class="ms-st-row">',
        '  <button type="button" class="' + gRav + '" data-agame="rav">רב צ\'אנס</button>',
        '  <button type="button" class="' + gC3 + '" data-agame="c3">צ\'אנס 3</button>',
        '  <button type="button" class="ms-chip" data-reroll="1">שליפה חדשה</button>',
        "</div>",
        '<div class="ms-slip-grid">' + cells + "</div>"
      ).join("");

      stage.querySelectorAll("[data-aday]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var wd = Number(btn.getAttribute("data-aday"));
          st.autoDay = DAYS.find(function (d) { return d.wd === wd; }) || DAYS[0];
          renderAuto();
        });
      });
      stage.querySelectorAll("[data-agame]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          st.autoGame = btn.getAttribute("data-agame");
          renderAuto();
        });
      });
      var rr = stage.querySelector("[data-reroll]");
      if (rr) rr.addEventListener("click", renderAuto);
    });
  }

  bar.querySelectorAll(".ms-side-opt").forEach(function (btn) {
    btn.addEventListener("click", function () {
      st.opt = btn.getAttribute("data-opt");
      bar.querySelectorAll(".ms-side-opt").forEach(function (b) {
        b.classList.toggle("ms-active", b === btn);
      });
      setNativeChanceHidden(true);
      stage.classList.add("ms-open");
      if (st.opt === "daily") renderDaily();
      else renderAuto();
    });
  });

  document.addEventListener("click", function (e) {
    var tab = e.target && e.target.closest ? e.target.closest("button, a") : null;
    if (!tab) return;
    if (
      bar.contains(tab) ||
      stage.contains(tab) ||
      tab.classList.contains("ms-chip") ||
      tab.hasAttribute("data-agame") ||
      tab.hasAttribute("data-aday") ||
      tab.hasAttribute("data-dday") ||
      tab.hasAttribute("data-reroll") ||
      tab.hasAttribute("data-amt")
    ) {
      return;
    }
    var txt = (tab.textContent || "").trim();
    var isChance = txt.indexOf("צ'אנס") !== -1 || txt.indexOf("צאנס") !== -1;
    if (isChance && tab.id !== "vip-top-nav-btn" && txt.length < 38) {
      bar.classList.add("ms-show");
      document.body.classList.add("ms-chance-mode");
      bar.querySelectorAll(".ms-side-opt").forEach(function (b) {
        b.classList.remove("ms-active");
      });
      setNativeChanceHidden(true);
      stage.classList.remove("ms-open");
      stage.innerHTML = "";
    } else if (
      txt.indexOf("ווינר") !== -1 ||
      txt.indexOf("VIP") !== -1 ||
      txt.indexOf("קהילה") !== -1 ||
      txt.indexOf("צ'אט") !== -1 ||
      txt.indexOf("חדר") !== -1
    ) {
      bar.classList.remove("ms-show");
      document.body.classList.remove("ms-chance-mode");
      stage.classList.remove("ms-open");
    }
  });
})();

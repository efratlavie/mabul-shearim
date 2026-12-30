/* VIP form presentation only. Server selections, prices and account rules remain unchanged. */
(function () {
  "use strict";
  const CARDS = ["A", "K", "Q", "J", "10", "9", "8", "7"];
  const SUITS = [
    { key: "עלה", symbol: "♠", color: "black", num: 1 },
    { key: "לב", symbol: "♥", color: "red", num: 2 },
    { key: "יהלום", symbol: "♦", color: "red", num: 3 },
    { key: "תלתן", symbol: "♣", color: "black", num: 4 }
  ];
  const escapeHtml = value => String(value == null ? "" : value)
    .replace(/[&<>"']/g, ch => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" })[ch]);

  function parseSuitCards(val) {
    if (!val) return [];
    return (Array.isArray(val) ? val : String(val).split(","))
      .map(v => String(v).trim().toUpperCase()).filter(Boolean);
  }

  // Same title and price rules as the previous form renderer.
  function detectTitle(item, mode) {
    if (mode === "c2") return "צ'אנס 2 - VIP";
    if (mode === "c3") return "צ'אנס 3 - VIP";
    if (mode === "rav") return "רב-צ'אנס - VIP";
    const suits = item.suits || {};
    const active = SUITS.filter(s => parseSuitCards(suits[s.key]).length > 0).length;
    if (active === 2) return "צ'אנס 2 - VIP";
    if (active === 3 || String(item.layout || "").includes("סדרה 1 ריקה")) return "צ'אנס 3 - VIP";
    if (Number(item.price) <= 10 && active === 4) return "צ'אנס 4 - VIP";
    return "רב-צ'אנס - VIP";
  }

  // Compact VIP cards: same four suit positions, only the server-selected ranks.
  // Inline styles are limited to this renderer so no shared CSS/HTML edit is needed.
  function renderRow(suit, values) {
    const chosen = parseSuitCards(values);
    const tiles = CARDS.filter(card => chosen.includes(card)).map(card =>
      `<span class="vip-compact-rank" style="display:inline-flex;align-items:center;justify-content:center;min-width:28px;height:29px;padding:0 5px;border:1px solid #bf9b42;border-radius:7px;background:#11151d;color:#f7d66b;font-size:16px;font-weight:900;line-height:1;box-shadow:0 1px 2px rgba(0,0,0,.16);">${card}</span>`
    ).join("");
    return `<div class="vip-compact-row" role="group" aria-label="${suit.key}" style="display:flex;direction:rtl;align-items:center;justify-content:space-between;gap:6px;min-width:0;min-height:41px;padding:5px 8px;border-radius:10px;background:#f7f8fa;color:#141821;text-shadow:none;">
      <span class="vip-compact-suit" style="flex:0 0 auto;white-space:nowrap;font-size:15px;font-weight:900;color:${suit.color === "red" ? "#bf1526" : "#141821"};"><span aria-hidden="true">${suit.symbol}</span> ${suit.key}</span>
      <div class="vip-compact-ranks" dir="ltr" style="display:flex;align-items:center;justify-content:flex-start;flex-wrap:wrap;gap:4px;min-width:0;">${tiles || '<span class="vip-compact-empty" dir="rtl" style="font-size:13px;color:#666b74;font-weight:700;">לא לסמן</span>'}</div>
    </div>`;
  }

  window.renderRoyalVipTicket = function (item, opts) {
    const options = opts || {};
    const title = options.title || detectTitle(item, options.mode);
    const date = options.date || item.updated_at || new Date().toLocaleDateString("he-IL");
    const price = item.price !== undefined && item.price !== null && item.price !== ""
      ? item.price : (options.mode === "c2" ? 10 : "");
    const priceText = price === "" ? "—" : escapeHtml(price) + ' ₪';
    const role = item.display_role;
    const label = options.mode === "c2" ? (item.id ? "צמד #" + item.id : "") :
      role === "hot" ? "🔥 השיטה החמה" : role === "complementary" ? "💎 השיטה המשלימה" : "";
    const suits = item.suits || {};
    const rows = SUITS.map(s => renderRow(s, suits[s.key])).join("");
    return `<div class="royal-vip-wrapper vip-compact-ticket" dir="rtl" style="box-sizing:border-box;direction:rtl;width:100%;max-width:820px;min-width:0;margin:10px auto 14px;padding:9px 10px;border:1px solid #a88c39;border-radius:15px;background:#11151d;box-shadow:none;color:#f7d66b;text-shadow:none;font-family:'Heebo','Assistant',Arial,sans-serif;">
      <div class="vip-compact-header" style="display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:5px 10px;margin:0 0 8px;line-height:1.35;">
        <div style="min-width:0;"><div class="vip-compact-title" style="font-size:16px;font-weight:900;color:#f7d66b;">${escapeHtml(label || title)}</div>${label ? `<div style="font-size:12px;color:#dbc994;font-weight:700;margin-top:2px;">${escapeHtml(title)}</div>` : ""}</div>
        <strong class="vip-compact-price" dir="rtl" style="font-size:16px;font-weight:900;white-space:nowrap;color:#f7d66b;">${priceText}</strong>
      </div>
      <div class="vip-compact-rows" style="display:grid;grid-template-columns:minmax(0,1fr);gap:5px;min-width:0;box-sizing:border-box;">${rows}</div>
      <div class="vip-compact-date" style="margin-top:7px;font-size:11px;font-weight:700;color:#d6c690;text-align:right;">תאריך: <bdi>${escapeHtml(date)}</bdi></div>
    </div>`;
  };

  function buildRoyalSlipNode(m, mode, dt) {
    const holder = document.createElement("div");
    holder.innerHTML = window.renderRoyalVipTicket(m, { mode: mode, date: dt });
    return holder.firstElementChild;
  }

  /* Daily Efrat is retired from the VIP menu, not deleted from storage.
     The HTML still has two legacy menu implementations. Keep their DOM nodes
     hidden so the old sidebar observer does not recreate the extra button. */
  function hideRetiredDailyMenu() {
    const output = document.getElementById("vip-methods-output");
    if (!output) return;
    output.querySelectorAll(".vip-sidebar button").forEach(function (button) {
      const name = (button.textContent || "").replace(/\s+/g, " ").trim();
      if (button.id !== "ms-efrat-vip-tab-btn" && !name.includes("ההמלצה היומית של אפרת")) return;
      button.hidden = true;
      button.tabIndex = -1;
      button.setAttribute("aria-hidden", "true");
      button.style.setProperty("display", "none", "important");
    });

    const retiredViews = Array.from(output.querySelectorAll("#efrat-vip-native-host, #ms-efrat-daily-box"));
    const activeRetiredView = retiredViews.some(view => !view.hidden && view.style.display !== "none");
    retiredViews.forEach(function (view) {
      view.hidden = true;
      view.setAttribute("aria-hidden", "true");
      view.style.setProperty("display", "none", "important");
    });

    // If the removed category was still selected, return to an existing tab.
    // In all other cases keep the selected mode and amount exactly as they were.
    const state = window.vipState;
    if (state && (state.type === "efrat" || activeRetiredView) && typeof window.vipRender === "function") {
      if (state.type === "efrat") state.type = "rav";
      window.vipRender();
    }
  }

  /* Ranked forms and the authenticated archive. This layer only groups the
     existing server slips; it never chooses cards, recalculates or fetches data. */
  function makeVipElement(tag, text, css) {
    const el = document.createElement(tag);
    if (text != null) el.textContent = text;
    if (css) el.style.cssText = css;
    return el;
  }

  function addRankedPresentation(container, cards) {
    if (!cards.length) return;
    // Keep every real server ticket visible, stacked in the original rank order.
    const shell = makeVipElement("div", null, "display:grid;grid-template-columns:minmax(0,1fr);width:100%;min-width:0;");
    shell.className = "vip-ranked-choices";
    container.insertBefore(shell, cards[0]);
    cards.forEach(card => shell.appendChild(card));
    if (cards.length < 2) {
      shell.appendChild(makeVipElement("div", "לא נמצאה כרגע שיטה משלימה חוקית ושונה בסכום זה לפי האוטומטים שפורסמו.", "border:1px solid #a18340;border-radius:10px;background:#17140e;padding:12px;color:#f5e5bd;line-height:1.6;font-size:13px;text-align:center;"));
    }
    shell.appendChild(makeVipElement("div", "התאמה לאוטומטים בלבד, לא חיזוי הגרלה. אין חובה לשלוח את שתי השיטות.", "color:#d4d4d8;font-size:12px;line-height:1.5;text-align:center;margin:0 0 8px;"));
  }

  function appendArchiveSlipList(container, snapshot, mode, amount) {
    const map = mode === "rav" ? snapshot.rav_by_amount : snapshot.c3_by_amount;
    const list = mode === "c2" ? snapshot.c2_pairs : (map && map[amount]);
    if (!Array.isArray(list) || !list.length) {
      container.appendChild(makeVipElement("div", "לא נשמרו שיטות בפרסום הזה עבור הבחירה.", "padding:16px 10px;color:#d4d4d8;text-align:center;"));
      return;
    }
    // Archive snapshots preserve ranked list order but omit display_role.
    const cards = list.map((item, index) => window.vipBuildSlipNode(
      mode === "c2" ? item : { ...item, display_role: item.display_role || (index === 0 ? "hot" : "complementary") },
      mode, snapshot.updated_at
    ));
    cards.forEach(card => container.appendChild(card));
    if (mode !== "c2") addRankedPresentation(container, cards);
  }

  function daySortKey(value) {
    const parts = String(value || "").split(".");
    return parts.length === 3 ? parts.slice().reverse().join("-") : "";
  }

  function publicationLabel(snapshot, index) {
    let time = "";
    try {
      const date = new Date(snapshot.published_at);
      if (!isNaN(date.getTime())) time = date.toLocaleTimeString("he-IL", {
        timeZone: "Asia/Jerusalem", hour:"2-digit", minute:"2-digit", second:"2-digit"
      });
    } catch (_) {}
    return "פרסום " + (index + 1) + (time ? " · " + time : "");
  }

  function makeArchiveSelect(label, items, onChange) {
    const wrapper = makeVipElement("label", null, "display:flex;flex-direction:column;gap:5px;min-width:0;color:#f5d061;font-size:12px;font-weight:800;");
    wrapper.appendChild(makeVipElement("span", label));
    const select = makeVipElement("select", null, "width:100%;min-width:0;padding:9px 7px;border:1px solid #b99b52;background:#191715;color:#fff;border-radius:9px;font-size:15px;font-weight:800;");
    select.setAttribute("aria-label", label);
    items.forEach(([value, label]) => {
      const option = makeVipElement("option", label);
      option.value = value;
      select.appendChild(option);
    });
    wrapper.appendChild(select);
    if (onChange) select.addEventListener("change", onChange);
    return {wrapper, select};
  }

  function showVipArchive(output, sidebar, button) {
    const state = window.vipState;
    const main = output.querySelector(".vip-layout > .vip-main");
    if (!state || !state.data || !main) return;
    main.dataset.vipArchiveView = "1";
    main.dataset.vipRankedEnhanced = "1";
    // Existing category buttons keep their original handlers. Pressing one
    // rebuilds the regular view. The retired Efrat button remains hidden.
    sidebar.querySelectorAll("button").forEach(btn => {
      if (btn === button || btn.hidden) return;
      btn.style.background = "#141414";
      btn.style.color = "#fff";
    });
    const amountGrid = sidebar.querySelector(".vip-amt-grid");
    if (amountGrid) {
      amountGrid.style.display = "none";
      if (amountGrid.previousElementSibling) amountGrid.previousElementSibling.style.display = "none";
    }
    button.style.background = "linear-gradient(135deg,#f5d061,#b8860b)";
    button.style.color = "#0a0a0a";
    main.replaceChildren();
    main.appendChild(makeVipElement("div", "📅 ארכיון שיטות VIP", "color:#f5d061;font-size:20px;font-weight:900;margin:0 0 5px;"));
    main.appendChild(makeVipElement("div", "הטפסים המקוריים כפי שפורסמו, ללא חישוב מחדש.", "color:#d4d4d8;font-size:13px;margin-bottom:12px;line-height:1.5;"));
    if (state.data.archive_storage === "local") {
      main.appendChild(makeVipElement("div", "הארכיון נשמר כרגע באחסון מקומי. הוא עלול שלא להישמר לאחר פריסה מחדש.", "color:#f5d061;font-size:12px;margin-bottom:10px;"));
    }
    const archive = Array.isArray(state.data.vip_archive) ? state.data.vip_archive.filter(x => x && x.updated_at && x.published_at) : [];
    if (!archive.length) {
      main.appendChild(makeVipElement("div", "הארכיון יתחיל להתמלא מהפרסום הבא של האוטומטים. לא שוחזרו טפסים ישנים שלא נשמרו.", "border:1px solid #5b4a27;border-radius:10px;padding:14px;color:#fff;line-height:1.6;"));
      return;
    }
    const days = [...new Set(archive.map(x => x.updated_at))].sort((a,b) => daySortKey(b).localeCompare(daySortKey(a)));
    const filters = makeVipElement("div", null, "display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,135px),1fr));gap:9px;background:#15130f;border:1px solid #a18340;border-radius:12px;padding:10px;min-width:0;margin-bottom:10px;");
    const dateControl = makeArchiveSelect("תאריך", days.map(d => [d,d]));
    const revision = makeArchiveSelect("גרסת פרסום", []);
    const modeControl = makeArchiveSelect("סוג שיטה", [
      ["rav","רב־צ'אנס"],["c3","צ'אנס 3"],["c2","צמדים חוזרים"]
    ]);
    const amountControl = makeArchiveSelect("סכום", []);
    filters.appendChild(dateControl.wrapper);
    filters.appendChild(revision.wrapper);
    filters.appendChild(modeControl.wrapper);
    filters.appendChild(amountControl.wrapper);
    main.appendChild(filters);
    const results = makeVipElement("div", null, "min-width:0;");
    main.appendChild(results);
    let revisions = [];
    modeControl.select.value = ["rav","c3","c2"].includes(state.type) ? state.type : "rav";
    let selectedAmount = String(state.amount || "30");

    function refreshRevisions() {
      revisions = archive.filter(x => x.updated_at === dateControl.select.value)
        .sort((a,b) => a.published_at.localeCompare(b.published_at));
      revision.select.replaceChildren();
      revisions.forEach((snapshot, i) => {
        const option = makeVipElement("option", publicationLabel(snapshot, i));
        option.value = String(i);
        revision.select.appendChild(option);
      });
      revision.select.value = String(revisions.length - 1);
      revision.wrapper.style.display = revisions.length > 1 ? "flex" : "none";
      refreshAmounts();
    }
    function refreshAmounts() {
      const snapshot = revisions[Number(revision.select.value)];
      if (!snapshot) return;
      const mode = modeControl.select.value;
      amountControl.wrapper.style.display = mode === "c2" ? "none" : "flex";
      const map = mode === "rav" ? snapshot.rav_by_amount : snapshot.c3_by_amount;
      const amounts = Object.keys(map || {}).sort((a,b) => Number(a) - Number(b));
      amountControl.select.replaceChildren();
      amounts.forEach(amount => {
        const option = makeVipElement("option", amount + " ₪");
        option.value = amount;
        amountControl.select.appendChild(option);
      });
      amountControl.select.value = amounts.includes(selectedAmount) ? selectedAmount : (amounts[0] || "");
      renderResults();
    }
    function renderResults() {
      results.replaceChildren();
      const snapshot = revisions[Number(revision.select.value)];
      if (!snapshot) return;
      appendArchiveSlipList(results, snapshot, modeControl.select.value, amountControl.select.value);
    }
    dateControl.select.addEventListener("change", refreshRevisions);
    revision.select.addEventListener("change", refreshAmounts);
    modeControl.select.addEventListener("change", refreshAmounts);
    amountControl.select.addEventListener("change", () => { selectedAmount = amountControl.select.value; renderResults(); });
    dateControl.select.value = days[0];
    refreshRevisions();
  }

  function enhanceVipViews() {
    const output = document.getElementById("vip-methods-output");
    if (!output) return;
    hideRetiredDailyMenu();
    const state = window.vipState;
    const sidebar = output.querySelector(".vip-layout > .vip-sidebar");
    const main = output.querySelector(".vip-layout > .vip-main");
    if (!state || !state.data || !sidebar || !main) return;
    if (!sidebar.querySelector("#vip-methods-archive-btn")) {
      const days = new Set((Array.isArray(state.data.vip_archive) ? state.data.vip_archive : []).filter(x => x && x.updated_at).map(x => x.updated_at)).size;
      const archiveButton = makeVipElement("button", "📅 ארכיון שיטות VIP" + (days ? " (" + days + " תאריכים)" : ""), "width:100%;padding:12px 9px;margin:4px 0 8px;border-radius:9px;border:2px solid #d4af37;background:#241c0a;color:#f8df8c;font-weight:900;font-size:14px;cursor:pointer;white-space:normal;line-height:1.3;");
      archiveButton.style.setProperty("display", "block", "important");
      archiveButton.id = "vip-methods-archive-btn";
      archiveButton.type = "button";
      archiveButton.addEventListener("click", () => showVipArchive(output, sidebar, archiveButton));
      // Place the archive with game modes, before the price grid.
      const grid = sidebar.querySelector(".vip-amt-grid");
      sidebar.insertBefore(archiveButton, grid && grid.previousElementSibling ? grid.previousElementSibling : null);
    }
    if (main.dataset.vipRankedEnhanced || main.dataset.vipArchiveView) return;
    if (!["rav","c3"].includes(state.type)) return;
    const map = state.type === "rav" ? state.data.rav_by_amount : state.data.c3_by_amount;
    const methods = map && map[state.amount];
    // On an old server, leave all forms unchanged instead of pretending a
    // legacy result has the newly ranked "hot" designation.
    if (!Array.isArray(methods) || !methods.length || methods[0].display_role !== "hot") return;
    let cards = Array.from(main.children).filter(node => node.classList.contains("royal-vip-wrapper"));
    // Older HTML variants sometimes truncate the displayed list. Recover
    // only the exact server-provided methods, never compute a new choice in JS.
    if (cards.length > 0 && cards.length !== methods.length) {
      const replacement = methods.map(item => buildRoyalSlipNode(item, state.type, state.data.updated_at || ""));
      if (replacement.some(node => !node)) return;
      replacement.forEach(node => main.insertBefore(node, cards[0]));
      cards.forEach(node => node.remove());
      cards = replacement;
    }
    if (!cards.length) return;
    main.dataset.vipRankedEnhanced = "1";
    addRankedPresentation(main, cards);
  }


  function installRetiredDailyMenuGuard() {
    const output = document.getElementById("vip-methods-output");
    if (!output) return;
    // Integrate immediately after the original render (including its
    // subscriber/admin wrapper), as well as after asynchronous legacy changes.
    const previousRender = window.vipRender;
    if (typeof previousRender === "function" && !previousRender.vipChoiceGuard) {
      const wrapped = function () {
        const result = previousRender.apply(this, arguments);
        enhanceVipViews();
        return result;
      };
      wrapped.vipChoiceGuard = true;
      window.vipRender = wrapped;
    }
    enhanceVipViews();
    if (window.MutationObserver) {
      new MutationObserver(enhanceVipViews).observe(output, { childList: true, subtree: true });
    }
  }

  // Preserve the original site's renderer registration order and public API.
  window.vipBuildSlipNode = buildRoyalSlipNode;
  document.addEventListener("DOMContentLoaded", function () {
    window.vipBuildSlipNode = buildRoyalSlipNode;
    installRetiredDailyMenuGuard();
  });
  setTimeout(function () {
    window.vipBuildSlipNode = buildRoyalSlipNode;
  }, 300);
})();

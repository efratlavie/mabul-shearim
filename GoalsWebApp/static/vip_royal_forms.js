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

  function renderRow(suit, values) {
    const chosen = parseSuitCards(values);
    const tiles = CARDS.map(card => {
      const marked = chosen.includes(card);
      // The check mark and contrasting color are redundant visual cues.
      return `<div class="royal-card-cell${marked ? " selected" : ""}" aria-label="${escapeHtml(card)} — ${marked ? "מסומן" : "לא מסומן"}">
        <span class="card-val">${card}</span>
        <span class="card-check" aria-hidden="true">${marked ? "✓" : ""}</span>
      </div>`;
    }).join("");
    return `<div class="royal-suit-row" role="group" aria-label="${suit.key}">
      <div class="royal-row-badge" aria-hidden="true"><span class="royal-row-num">${suit.num}</span></div>
      <div class="royal-suit-info"><div class="royal-suit-name"><span>${suit.key}</span><span class="suit-sym ${suit.color}" aria-hidden="true">${suit.symbol}</span></div></div>
      <div class="royal-cards-grid">${tiles}</div>
    </div>`;
  }

  window.renderRoyalVipTicket = function (item, opts) {
    const options = opts || {};
    const title = options.title || detectTitle(item, options.mode);
    const date = options.date || item.updated_at || new Date().toLocaleDateString("he-IL");
    const price = item.price !== undefined && item.price !== null && item.price !== ""
      ? item.price : (options.mode === "c2" ? 10 : "");
    const priceText = price === "" ? "—" : escapeHtml(price) + ' ₪';
    const suits = item.suits || {};
    // Always display all four positions; empty suits have no marked cards.
    const rows = SUITS.map(s => renderRow(s, suits[s.key])).join("");
    return `<div class="royal-vip-wrapper" dir="ltr">
      <div class="royal-vip-inner">
        <div class="royal-vip-header">
          <div class="royal-title-plaque">
            <span class="royal-crown-icon" aria-hidden="true">♛</span>
            <span class="royal-title-text" dir="rtl">${escapeHtml(title)}</span>
          </div>
        </div>
        <div class="royal-rows-container">${rows}</div>
        <div class="royal-vip-footer">
          <div class="royal-footer-pill royal-price"><span class="royal-footer-label">מחיר השיטה</span><strong dir="rtl">${priceText}</strong></div>
          <div class="royal-footer-pill royal-date"><span class="royal-footer-label">תאריך</span><strong dir="ltr">${escapeHtml(date)}</strong></div>
        </div>
      </div>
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
    const mainLabel = makeVipElement("div", "🔥 השיטה החמה", "margin:14px 0 3px;text-align:center;color:#f5d061;font-weight:900;font-size:20px;line-height:1.3;");
    const note = makeVipElement("div", "לפי דירוג ההתאמה לאוטומטים • לא חיזוי הגרלה", "margin:0 0 4px;text-align:center;color:#d4d4d8;font-size:12px;line-height:1.5;");
    container.insertBefore(mainLabel, cards[0]);
    container.insertBefore(note, cards[0]);
    if (cards.length > 1) {
      const details = makeVipElement("details", null, "margin:12px 0 20px;padding:0;border:1px solid #d4af37;border-radius:12px;background:#12110e;min-width:0;");
      details.className = "vip-complementary-details";
      const summary = makeVipElement("summary", "💎 השיטה המשלימה — הצגת שיטה נוספת", "padding:13px 10px;color:#f5d061;font-weight:900;font-size:14px;cursor:pointer;line-height:1.5;text-align:center;");
      details.appendChild(summary);
      const inside = makeVipElement("div", null, "padding:0 5px 5px;min-width:0;");
      inside.appendChild(makeVipElement("div", "כיוון נוסף לבחירה, לא חובה לשלוח את שתי השיטות.", "color:#d4d4d8;font-size:12px;text-align:center;padding:3px 8px 0;"));
      container.insertBefore(details, cards[1]);
      // Move actual nodes without rewriting any selected values.
      for (let i = 1; i < cards.length; i++) inside.appendChild(cards[i]);
      details.appendChild(inside);
    }
  }

  function appendArchiveSlipList(container, snapshot, mode, amount) {
    const map = mode === "rav" ? snapshot.rav_by_amount : snapshot.c3_by_amount;
    const list = mode === "c2" ? snapshot.c2_pairs : (map && map[amount]);
    if (!Array.isArray(list) || !list.length) {
      container.appendChild(makeVipElement("div", "לא נשמרו שיטות בפרסום הזה עבור הבחירה.", "padding:16px 10px;color:#d4d4d8;text-align:center;"));
      return;
    }
    const cards = list.map(item => window.vipBuildSlipNode(item, mode, snapshot.updated_at));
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
      const archiveButton = makeVipElement("button", "📅 ארכיון שיטות VIP", "width:100%;padding:11px 9px;margin:4px 0 6px;border-radius:9px;border:1.5px solid #d4af37;background:#141414;color:#f5d061;font-weight:900;font-size:13px;cursor:pointer;");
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
    const cards = Array.from(main.children).filter(node => node.classList.contains("royal-vip-wrapper"));
    if (cards.length !== methods.length) return;
    main.dataset.vipRankedEnhanced = "1";
    addRankedPresentation(main, cards);
  }


  function installRetiredDailyMenuGuard() {
    const output = document.getElementById("vip-methods-output");
    if (!output) return;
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

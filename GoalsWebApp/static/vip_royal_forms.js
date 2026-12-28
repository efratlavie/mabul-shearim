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

  function installRetiredDailyMenuGuard() {
    const output = document.getElementById("vip-methods-output");
    if (!output) return;
    hideRetiredDailyMenu();
    if (window.MutationObserver) {
      new MutationObserver(hideRetiredDailyMenu).observe(output, { childList: true, subtree: true });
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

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

  /* The existing site also has two independent DAILY EFRAT display templates.
     Restyle only already-rendered, fully recognized read-only tickets. Do not
     touch the editor, authentication, original data, notes, fetch or calculation.
     Unrecognized markup is left completely unchanged. */
  function readDailyRow(row, suit) {
    if (row.children.length !== 2) return null;
    const label = row.children[0], grid = row.children[1];
    if (!label.textContent.includes(suit.key) || !label.textContent.includes(suit.symbol)) return null;
    if (grid.children.length !== CARDS.length) return null;
    const selected = [];
    for (let i = 0; i < CARDS.length; i++) {
      const el = grid.children[i];
      if (el.tagName !== "SPAN" || el.textContent.trim() !== CARDS[i]) return null;
      if (el.classList.contains("ms-efrat-cell")) {
        if (el.classList.contains("on")) selected.push(CARDS[i]);
      } else {
        const bg = (el.style.backgroundColor || el.style.background || "").toLowerCase().replace(/\s+/g, "");
        if (bg === "#111827" || bg === "rgb(17,24,39)") selected.push(CARDS[i]);
        else if (bg !== "#ffffff" && bg !== "white" && bg !== "rgb(255,255,255)") return null;
      }
    }
    return selected;
  }

  function upgradeDailyTicket(root) {
    if (!root || root.querySelector(":scope > .royal-vip-wrapper")) return;
    const children = Array.from(root.children);
    let header = null, footer = null, title = "", date = "", price = "";
    children.forEach(child => {
      const items = Array.from(child.children);
      if (items.length !== 2 || items.some(el => el.tagName !== "SPAN")) return;
      const first = items[0].textContent.trim();
      const second = items[1].textContent.trim();
      const game = first.match(/^👑\s*(.+?)\s*•\s*\d+\s*צירופים$/u);
      if (game && second.startsWith("עודכן:")) {
        header = child;
        title = game[1] + " - VIP";
        date = second.replace(/^עודכן:\s*/, "");
      }
      const cost = first.match(/^מחיר שיטה:\s*(\d+(?:\.\d+)?)\s*₪$/u);
      if (cost && second.startsWith("יחידה:")) {
        footer = child;
        price = cost[1];
      }
    });
    if (!header || !footer) return;
    const first = children.indexOf(header), last = children.indexOf(footer);
    if (last <= first) return;
    // Read four consecutive rows, in the original position order, immediately before the footer.
    const rows = children.slice(last - 4, last);
    if (rows.length !== 4 || last - 4 <= first) return;
    const suits = {};
    for (let i = 0; i < SUITS.length; i++) {
      const values = readDailyRow(rows[i], SUITS[i]);
      if (!values) return;
      suits[SUITS[i].key] = values;
    }
    const holder = document.createElement("div");
    holder.innerHTML = window.renderRoyalVipTicket({ suits, price }, { title, date: date || "—" });
    const ticket = holder.firstElementChild;
    if (!ticket) return;
    // Leave the published note and editor at their original locations.
    root.insertBefore(ticket, rows[0]);
    rows.forEach(row => row.remove());
    header.remove();
    footer.remove();
  }

  function refreshDailyViews() {
    const oldBox = document.getElementById("ms-efrat-daily-box");
    if (oldBox) upgradeDailyTicket(oldBox);
    const nativeHost = document.getElementById("efrat-vip-native-host");
    if (nativeHost) upgradeDailyTicket(nativeHost.firstElementChild);
  }

  function installDailyViewObserver() {
    const output = document.getElementById("vip-methods-output");
    if (!output || !window.MutationObserver) return;
    refreshDailyViews();
    // Only watch insertion of VIP content. No polling and no network calls.
    new MutationObserver(refreshDailyViews).observe(output, { childList: true, subtree: true });
  }

  // Preserve the original site's renderer registration order and public API.
  window.vipBuildSlipNode = buildRoyalSlipNode;
  document.addEventListener("DOMContentLoaded", function () {
    window.vipBuildSlipNode = buildRoyalSlipNode;
    installDailyViewObserver();
  });
  setTimeout(function () {
    window.vipBuildSlipNode = buildRoyalSlipNode;
  }, 300);
})();

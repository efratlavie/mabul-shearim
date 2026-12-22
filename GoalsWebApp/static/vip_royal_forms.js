(function () {
  const FIXED_CARD_ORDER = ["A", "K", "Q", "J", "10", "9", "8", "7"];
  const SUITS_META = [
    { key: "עלה", symbol: "♠", colorClass: "black", num: 1 },
    { key: "לב", symbol: "♥", colorClass: "red", num: 2 },
    { key: "יהלום", symbol: "♦", colorClass: "red", num: 3 },
    { key: "תלתן", symbol: "♣", colorClass: "black", num: 4 }
  ];

  const LION_SVG = `
    <svg viewBox="0 0 140 110" xmlns="http://w3.org">
      <defs>
        <linearGradient id="goldCrown" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#fff4b8"/>
          <stop offset="50%" stop-color="#e6b43b"/>
          <stop offset="100%" stop-color="#8c5e08"/>
        </linearGradient>
        <linearGradient id="lionFur" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#3a3020"/>
          <stop offset="55%" stop-color="#14110b"/>
          <stop offset="100%" stop-color="#050403"/>
        </linearGradient>
      </defs>
      <path d="M36 28 L30 10 L46 20 L56 6 L66 20 L82 10 L76 28 Z" fill="url(#goldCrown)" stroke="#fff0a6" stroke-width="1.5"/>
      <rect x="35" y="27" width="42" height="5" rx="2" fill="url(#goldCrown)"/>
      <path d="M25 98 C18 76, 22 44, 44 33 C62 25, 84 31, 95 45 L118 52 L114 64 L98 65 L112 76 L94 82 C85 95, 62 104, 25 98 Z"
            fill="url(#lionFur)" stroke="#e6b43b" stroke-width="2"/>
      <path d="M38 45 C30 58, 30 76, 40 90 M50 40 C42 56, 42 78, 52 93 M64 38 C56 54, 56 76, 65 92"
            stroke="#c99626" stroke-width="1.6" fill="none" opacity="0.75"/>
      <polygon points="82,47 92,49 85,53" fill="#ffd859"/>
    </svg>`;

  const CROWN_SVG = `
    <svg class="royal-crown-icon" viewBox="0 0 32 24" xmlns="http://w3.org">
      <path d="M3 19 L1 5 L9 12 L16 2 L23 12 L31 5 L29 19 Z" fill="#ffd859" stroke="#fff5c0" stroke-width="1.2"/>
      <rect x="3" y="20" width="26" height="3" rx="1.5" fill="#e0a928"/>
    </svg>`;

  const LAUREL_SVG = `
    <svg viewBox="0 0 48 48" xmlns="http://w3.org">
      <circle cx="24" cy="24" r="20" fill="none" stroke="#d4af37" stroke-width="2.2" stroke-dasharray="4 2.5"/>
      <path d="M12 36 C6 28, 7 15, 16 9 M36 36 C42 28, 41 15, 32 9" fill="none" stroke="#f5cf5b" stroke-width="2.5" stroke-linecap="round"/>
    </svg>`;

  function parseSuitCards(val) {
    if (!val) return [];
    if (Array.isArray(val)) return val.map(v => String(v).trim().toUpperCase()).filter(Boolean);
    return String(val).split(",").map(v => v.trim().toUpperCase()).filter(Boolean);
  }

  function detectDynamicTitle(methodObj, mode) {
    if (mode === "c2") return "צ'אנס 2 - VIP";
    if (mode === "c3") return "צ'אנס 3 - VIP";
    if (mode === "rav") return "רב-צ'אנס - VIP";
    const suits = methodObj.suits || {};
    const activeSuits = SUITS_META.filter(s => parseSuitCards(suits[s.key]).length > 0).length;
    if (activeSuits === 2) return "צ'אנס 2 - VIP";
    if (activeSuits === 3) return "צ'אנס 3 - VIP";
    if (String(methodObj.layout || "").includes("סדרה 1 ריקה")) return "צ'אנס 3 - VIP";
    if (Number(methodObj.price) <= 10 && activeSuits === 4) return "צ'אנס 4 - VIP";
    return "רב-צ'אנס - VIP";
  }

  window.renderRoyalVipTicket = function (item, opts) {
    const options = opts || {};
    const title = options.title || detectDynamicTitle(item, options.mode);
    const dateStr = options.date || item.updated_at || new Date().toLocaleDateString("he-IL");
    const priceVal = item.price || (options.mode === "c2" ? 10 : "");
    const priceStr = priceVal ? `${priceVal} ₪` : "—";
    const suitsObj = item.suits || {};
    const isChance3 = title.includes("צ'אנס 3");

    const rowsHtml = SUITS_META.map((s) => {
      const selectedCards = parseSuitCards(suitsObj[s.key]);
      const isEmpty = selectedCards.length === 0;

      const cardsHtml = FIXED_CARD_ORDER.map((cardLabel) => {
        const isSel = selectedCards.includes(cardLabel);
        return `
          <div class="royal-card-cell ${isSel ? "selected" : ""}">
            <span class="card-val">${cardLabel}</span>
            <span class="card-dash"></span>
          </div>`;
      }).join("");

      let tagHtml = "";
      if (isEmpty) {
        tagHtml = `<span class="royal-suit-tag empty-suit">${isChance3 ? "(ריק - צ'אנס 3)" : "(ללא סימון)"}</span>`;
      } else if (selectedCards.length === 1) {
        tagHtml = `<span class="royal-suit-tag">באנקר 1x</span>`;
      } else {
        tagHtml = `<span class="royal-suit-tag">חיזוק ${selectedCards.length}x</span>`;
      }

      return `
        <div class="royal-suit-row">
          <div class="royal-row-badge">
            ${LAUREL_SVG}
            <span class="royal-row-num">${s.num}</span>
          </div>
          <div class="royal-cards-grid">${cardsHtml}</div>
          <div class="royal-suit-info">
            <div class="royal-suit-name">
              <span class="suit-sym ${s.colorClass}">${s.symbol}</span>
              <span>${s.key}</span>
            </div>
            ${tagHtml}
          </div>
        </div>`;
    }).join("");

    return `
      <div class="royal-vip-wrapper">
        <div class="royal-vip-inner">
          <div class="royal-vip-header">
            <div class="royal-lion left">${LION_SVG}</div>
            <div class="royal-title-plaque">
              ${CROWN_SVG}
              <span class="royal-title-text">${title}</span>
              ${CROWN_SVG}
            </div>
            <div class="royal-lion right">${LION_SVG}</div>
          </div>

          <div class="royal-rows-container">
            ${rowsHtml}
          </div>

          <div class="royal-vip-footer">
            <div class="royal-footer-pill">מחיר שיטה: ${priceStr}</div>
            <div class="royal-footer-pill">📅 תאריך: ${dateStr}</div>
          </div>
        </div>
      </div>`;
  };

  function buildRoyalSlipNode(m, mode, dt) {
    const holder = document.createElement("div");
    holder.innerHTML = window.renderRoyalVipTicket(m, { mode: mode, date: dt });
    return holder.firstElementChild;
  }

  // מחבר אוטומטית לפונקציית הרינדור הקיימת באתר (שורה 1096 ב-index.html)
  window.vipBuildSlipNode = buildRoyalSlipNode;
  document.addEventListener("DOMContentLoaded", function () {
    window.vipBuildSlipNode = buildRoyalSlipNode;
  });
  setTimeout(function () {
    window.vipBuildSlipNode = buildRoyalSlipNode;
  }, 300);
})();

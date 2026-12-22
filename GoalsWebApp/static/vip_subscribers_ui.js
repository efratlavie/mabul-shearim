(function () {
  const OWNER_WA_PHONE = "972524455010";
  const MONTHLY_PRICE = 50;
  function buildWaLink(phone, text) {
    return ["https:", "", "wa.me", phone].join("/") + "?text=" + encodeURIComponent(text);
  }

  let myDeviceId = localStorage.getItem("vip_device_uid");
  if (!myDeviceId) {
    myDeviceId = "dev_" + Math.random().toString(36).substring(2, 12) + "_" + Date.now();
    localStorage.setItem("vip_device_uid", myDeviceId);
  }

  function normalizeIlPhone(raw) {
    let digits = String(raw || "").replace(/\D/g, "");
    if (digits.startsWith("972")) digits = "0" + digits.slice(3);
    return (digits.length === 10 && digits.startsWith("05")) ? digits : "";
  }

  const style = document.createElement("style");
  style.textContent = `
    .vip-days-banner { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; margin:10px auto 14px; padding:10px 16px; max-width:780px; border-radius:14px; background:linear-gradient(135deg,#1b160b,#0b0905); border:1.5px solid #d4af37; color:#ffe58f; font-weight:800; font-size:14px; direction:rtl; }
    .vip-days-pill { padding:4px 12px; border-radius:999px; font-weight:900; font-size:13px; background:linear-gradient(180deg,#ffe787,#c89624); color:#120e05; }
    .vip-reg-box { max-width:540px; margin:12px auto; padding:16px; border-radius:18px; background:linear-gradient(180deg,#18130a,#0b0905); border:2px solid #d4af37; color:#fff; direction:rtl; text-align:right; box-shadow:0 8px 26px rgba(0,0,0,0.8); }
    .vip-price-tag { display:inline-block; padding:4px 12px; border-radius:999px; background:linear-gradient(180deg,#ffe484,#c99624); color:#120e05; font-weight:900; font-size:14px; margin-bottom:10px; }
    .vip-warning-banner { background:linear-gradient(180deg,#3b0d0d,#220606); border:1.5px solid #ef4444; border-radius:12px; padding:10px 12px; margin:8px 0 10px; color:#fecaca; font-size:13px; line-height:1.5; font-weight:800; }
    .vip-terms-box { background:rgba(255,255,255,0.05); border:1px solid rgba(212,175,55,0.45); border-radius:12px; padding:10px 12px; margin:8px 0 12px; font-size:12.5px; line-height:1.55; color:#f3e6c0; max-height:165px; overflow-y:auto; }
    .vip-terms-box ul { margin:4px 0 0; padding-right:18px; }
    .vip-reg-box input[type="text"], .vip-reg-box input[type="tel"] { width:100%; box-sizing:border-box; margin:5px 0 10px; padding:10px 12px; border-radius:10px; border:1px solid #b58d2b; background:#090805; color:#fff; font-size:14px; }
    .vip-agree-row { display:flex; align-items:flex-start; gap:8px; margin:8px 0 12px; font-size:13px; color:#ffe699; font-weight:700; cursor:pointer; }
    .vip-agree-row input { margin-top:3px; width:17px; height:17px; accent-color:#d4af37; }
    .vip-wa-pay-btn { width:100%; padding:12px 14px; border:none; border-radius:12px; cursor:pointer; background:linear-gradient(180deg,#25d366,#128c7e); color:#fff; font-weight:900; font-size:15px; }
    .vip-gold-btn { width:100%; padding:10px 14px; border:none; border-radius:10px; cursor:pointer; background:linear-gradient(180deg,#ffe37e,#c99624); color:#141005; font-weight:900; font-size:14px; }
    .vip-sub-card { background:#14110a; border:1px solid #8c6a1c; border-radius:12px; padding:10px 12px; margin-bottom:8px; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px; color:#f8ebc2; font-size:13px; direction:rtl; }
    .vip-sub-card.alert-border { border:1.5px solid #ef4444; background:#220d0d; }
    .vip-code-badge { font-family:monospace; font-size:16px; font-weight:900; letter-spacing:2px; background:#000; color:#ffd659; border:1px solid #d4af37; padding:3px 10px; border-radius:8px; }
    .vip-mini-btn { padding:5px 9px; border-radius:8px; font-size:12px; font-weight:800; cursor:pointer; border:none; }
  `;
  document.head.appendChild(style);

  const origFetch = window.fetch;
  window.fetch = async function (input, init) {
    let modInit = init;
    try {
      const url = typeof input === "string" ? input : (input && input.url) || "";
      if (url.includes("/api/vip-methods") && init && init.body && typeof init.body === "string") {
        const parsed = JSON.parse(init.body);
        parsed.device_id = myDeviceId;
        modInit = Object.assign({}, init, { body: JSON.stringify(parsed) });
      }
    } catch (e) {}
    const res = await origFetch.call(this, input, modInit);
    try {
      const url = typeof input === "string" ? input : (input && input.url) || "";
      if (url.includes("/api/vip-methods")) {
        const data = await res.clone().json();
        if (data && data.ok) setTimeout(function () { showDaysBanner(data); }, 150);
      }
    } catch (e) {}
    return res;
  };

  function showDaysBanner(data) {
    let banner = document.getElementById("vip-active-days-banner");
    if (!banner) {
      banner = document.createElement("div");
      banner.id = "vip-active-days-banner";
      banner.className = "vip-days-banner";
      const target = document.querySelector(".royal-vip-wrapper") || document.body;
      if (target && target.parentNode && target !== document.body) target.parentNode.insertBefore(banner, target);
    }
    if (data.is_admin) {
      banner.innerHTML = "<span>👑 שלום " + data.subscriber_name + " (VIP צ'אנס)</span><span class='vip-days-pill'>גישת מנהלת • ללא הגבלת זמן</span>";
    } else {
      const devTxt = data.devices_used ? " • מכשירים: " + data.devices_used + "/2" : "";
      const expTxt = data.expires_date ? " (עד " + data.expires_date + ")" : "";
      banner.innerHTML = "<span>👑 שלום " + data.subscriber_name + devTxt + "</span><span class='vip-days-pill'>⏳ נותרו לך " + data.days_left + " ימים במנוי" + expTxt + "</span>";
    }
  }
    window.checkVipRemainingDays = async function () {
    const code = prompt("הזן את הקוד האישי שלך (6 ספרות) לבדיקת הימים שנותרו במנוי VIP של הצ'אנס:");
    if (!code) return;
    const r = await fetch("/api/vip-check-status", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code: code.trim() }) });
    const d = await r.json();
    if (!d.ok) { alert(d.error || "לא נמצאו נתונים עבור קוד זה"); return; }
    if (d.days_left <= 0) { alert("שלום " + d.name + ", תוקף המנוי החודשי שלך הסתיים (" + d.expires_date + ") והקוד אינו פעיל."); return; }
    alert("שלום " + d.name + "!\n⏳ נותרו לך " + d.days_left + " ימים למנוי ה-VIP של הצ'אנס (בתוקף עד " + d.expires_date + ").\n📱 מכשירים מחוברים: " + d.devices_used + "/2");
  };

  window.forgotVipCodeFlow = async function () {
    const rawPhone = prompt("שכחת את הקוד האישי? הזן את מספר הוואטסאפ העדכני שאיתו נרשמת למנוי (לדוגמה 0501234567):");
    if (!rawPhone) return;
    const cleanPhone = normalizeIlPhone(rawPhone);
    if (!cleanPhone) { alert("נא להזין מספר וואטסאפ ישראלי תקין בן 10 ספרות (מתחיל ב-05)."); return; }
    const r = await fetch("/api/vip-forgot-code", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ phone: cleanPhone }) });
    const d = await r.json();
    if (!d.ok) { alert(d.error || "מספר הוואטסאפ לא נמצא במערכת."); return; }
    try { await fetch("/api/admin-inbox", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: d.name, whatsapp: cleanPhone, type: "🔑 שחזור קוד VIP שנשכח", message: "המנוי " + d.name + " (" + cleanPhone + ") שכח את קוד ה-VIP שלו ומבקש לשלוח לו את הקוד בוואטסאפ." }) }); } catch (e) {}
    const txt = "שלום, שכחתי את קוד הכניסה האישי שלי למועדון VIP צ'אנס.\nשם המנוי: " + d.name + "\nמספר וואטסאפ רשום: " + cleanPhone + "\nאשמח לקבל את הקוד שלי חזרה בוואטסאפ.";
    alert("בקשת השחזור נרשמה עבור " + d.name + "!\nכעת ייפתח וואטסאפ להנהלת האתר כדי לשלוח לך את הקוד חזרה למספר " + cleanPhone + ".");
    window.open(buildWaLink(OWNER_WA_PHONE, txt), "_blank");
  };

  window.openVipRegisterModal = function () {
    let box = document.getElementById("vip-reg-modal");
    if (box) { box.style.display = box.style.display === "none" ? "block" : "none"; return; }
    box = document.createElement("div");
    box.id = "vip-reg-modal";
    box.className = "vip-reg-box";
    box.innerHTML = '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;"><span style="font-weight:900;font-size:17px;color:#ffd659;">👑 הרשמה למנוי VIP צ\'אנס חודשי</span><button type="button" onclick="document.getElementById(\'vip-reg-modal\').style.display=\'none\'" style="background:none;border:none;color:#fff;font-size:18px;cursor:pointer;">✕</button></div>'
      + '<div class="vip-price-tag">💎 עלות מנוי חודשי: ' + MONTHLY_PRICE + ' ₪ בלבד (ל-30 ימים • פייבוקס או העברה בנקאית)</div>'
      + '<div class="vip-warning-banner">⚠️ אזהרה חשובה: הקוד האישי בן 6 הספרות הוא אישי בהחלט ומיועד לעד 2 מכשירים שלך בלבד (נייד + מחשב). חל איסור מוחלט להעביר או לשתף את הקוד לאחרים — המערכת מזהה כניסות ממכשירים נוספים והדבר גורר חסימה מיידית של המנוי ללא החזר כספי!</div>'
      + '<div class="vip-terms-box"><div style="font-weight:900;color:#ffd659;margin-bottom:4px;">📜 תקנון לנרשמי מועדון VIP (צ\'אנס):</div><ul>'
      + '<li>השירות מיועד לבגירים מעל גיל 18 בלבד ותקף לקטגוריית ה-VIP של הצ\'אנס.</li>'
      + '<li>עלות המנוי היא <b>' + MONTHLY_PRICE + ' ₪ לחודש (30 ימים)</b>. התשלום מתבצע באמצעות <b>פייבוקס (PayBox) או העברה בנקאית</b> בלבד.</li>'
      + '<li><b>חובה להזין מספר וואטסאפ תקין ועדכני:</b> הקוד האישי (וגם שחזור קוד) נשלחים אך ורק למספר הוואטסאפ הרשום במנוי.</li>'
      + '<li>עם אישור התשלום יונפק עבורך <b>קוד אישי בן 6 ספרות</b> המוגבל לעד <b>2 מכשירים אישיים בלבד</b>, וביום סיום התקופה הקוד ננעל אוטומטית.</li>'
      + '<li>אין להעביר או לשתף את הקוד האישי או את טפסי ה-VIP — שיתוף גורר חסימה מיידית ללא החזר כספי.</li></ul></div>'
      + '<input id="vip-reg-name" type="text" placeholder="שם מלא">'
      + '<input id="vip-reg-phone" type="tel" placeholder="מספר וואטסאפ עדכני (10 ספרות, לדוגמה 0501234567)">'
      + '<label class="vip-agree-row"><input id="vip-reg-agree" type="checkbox"><span>קראתי ואני מאשר/ת את תקנון נרשמי ה-VIP, מבין/ה שאין להעביר את הקוד האישי וששיתוף קוד גורר חסימה, ומאשר/ת תשלום חודשי של ' + MONTHLY_PRICE + ' ₪ בפייבוקס או העברה בנקאית.</span></label>'
      + '<button type="button" class="vip-wa-pay-btn" onclick="submitVipAndGoWhatsApp()">💬 המשך לתשלום (' + MONTHLY_PRICE + ' ₪ בפייבוקס / העברה בנקאית) בוואטסאפ</button>'
      + '<div id="vip-reg-status" style="margin-top:8px;font-size:13px;font-weight:700;"></div>';
    const anchor = Array.from(document.querySelectorAll("button")).find(b => b.textContent.includes("כניסה לשיטת VIP"));
    if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(box, anchor.nextSibling);
    else document.body.appendChild(box);
  };

  window.submitVipAndGoWhatsApp = async function () {
    const name = document.getElementById("vip-reg-name").value.trim();
    const cleanPhone = normalizeIlPhone(document.getElementById("vip-reg-phone").value.trim());
    const agreed = document.getElementById("vip-reg-agree").checked;
    const st = document.getElementById("vip-reg-status");
    if (name.length < 2) { st.style.color = "#fca5a5"; st.textContent = "נא למלא שם מלא תקין."; return; }
    if (!cleanPhone) { st.style.color = "#fca5a5"; st.textContent = "נא להזין מספר וואטסאפ עדכני ותקין בן 10 ספרות (מתחיל ב-05)."; return; }
    if (!agreed) { st.style.color = "#fca5a5"; st.textContent = "חובה לסמן אישור לתקנון ולאזהרת אי-העברת קוד אישי."; return; }
    st.style.color = "#ffe484"; st.textContent = "שומר הרשמה ומעביר לוואטסאפ לתשלום...";
    try { await fetch("/api/vip-register", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: name, phone: cleanPhone }) }); } catch (e) {}
    const txt = "שלום, אשמח להצטרף למנוי VIP צ'אנס החודשי (" + MONTHLY_PRICE + " ₪) דרך פייבוקס או העברה בנקאית ולקבל קוד אישי בן 6 ספרות.\nשם מלא: " + name + "\nוואטסאפ עדכני: " + cleanPhone + "\nאישרתי את תקנון נרשמי ה-VIP ואת איסור העברת הקוד האישי.";
    const waUrl = buildWaLink(OWNER_WA_PHONE, txt);
    st.style.color = "#6ee7b7"; st.innerHTML = 'ההרשמה נרשמה! <a href="' + waUrl + '" target="_blank" style="color:#ffd659;text-decoration:underline;">לחצו כאן אם הוואטסאפ לא נפתח</a>';
    window.open(waUrl, "_blank");
  };
    window.openVipSubscribersManager = async function () {
    const pwd = prompt("הזיני קוד מנהלת לפתיחת ניהול מנויי VIP צ'אנס:");
    if (!pwd) return;
    const r = await fetch("/api/vip-subs/list", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ admin_code: pwd }) });
    const d = await r.json();
    if (!d.ok) { alert(d.error || "קוד שגוי"); return; }
    let panel = document.getElementById("vip-subs-admin-panel");
    if (!panel) { panel = document.createElement("div"); panel.id = "vip-subs-admin-panel"; panel.className = "vip-reg-box"; panel.style.maxWidth = "740px"; document.body.appendChild(panel); }
    window._vipAdminPwd = pwd;
    renderSubsAdminPanel(panel, d.subscribers);
    panel.scrollIntoView({ behavior: "smooth" });
  };

  async function refreshSubsPanel() {
    const r = await fetch("/api/vip-subs/list", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ admin_code: window._vipAdminPwd }) });
    const d = await r.json();
    if (d.ok) renderSubsAdminPanel(document.getElementById("vip-subs-admin-panel"), d.subscribers);
  }

  window.sendCodeToSubscriberWA = function (phone, name, code, daysLeft, expDate) {
    let clean = String(phone || "").replace(/\D/g, "");
    if (clean.startsWith("0")) clean = "972" + clean.slice(1);
    const txt = "שלום " + name + " 👑\nהמנוי שלך למועדון VIP צ'אנס פעיל (" + daysLeft + " ימים נותרו, עד " + expDate + ").\nהקוד האישי שלך לכניסה הוא: *" + code + "*\n⚠️ הקוד אישי ומיועד לעד 2 מכשירים שלך בלבד — אין להעביר אותו לאחרים.";
    window.open(buildWaLink(clean, txt), "_blank");
  };

  function renderSubsAdminPanel(panel, subs) {
    const rows = subs.map(function (s) {
      const devCount = Array.isArray(s.device_ids) ? s.device_ids.length : 0;
      const alerts = Number(s.share_alerts || 0);
      const isBlocked = s.status === "blocked";
      const isExpired = Boolean(s.code) && Number(s.days_left) <= 0;
      const safeName = String(s.name || "").replace(/'/g, "");
      let statusLine = "🕒 ממתין לתשלום (פייבוקס / העברה)";
      if (s.code) statusLine = isExpired ? "⛔ <b>פג תוקף</b> (הסתיים ב-" + (s.expires_date || "") + ") — לא פעיל" : "⏳ נותרו <b>" + s.days_left + "</b> ימים (עד " + (s.expires_date || "") + ") • 📱 מכשירים: <b>" + devCount + "/2</b>";
      return '<div class="vip-sub-card ' + (alerts > 0 || isBlocked || isExpired ? "alert-border" : "") + '">'
        + '<div style="flex:1;min-width:210px;"><div style="font-weight:900;font-size:14px;">' + s.name + ' • <span dir="ltr">' + s.phone + '</span>' + (isBlocked ? '<span style="color:#f87171;font-size:12px;"> (⛔ חסום)</span>' : '') + '</div>'
        + '<div style="font-size:12px;color:#bfa96a;margin-top:2px;">' + statusLine + '</div>'
        + (s.forgot_request ? '<div style="color:#38bdf8;font-size:12px;font-weight:800;margin-top:2px;">🔑 ביקש שחזור קוד (' + s.forgot_request + ')</div>' : '')
        + (alerts > 0 ? '<div style="color:#f87171;font-size:12px;font-weight:800;margin-top:2px;">🚨 התראת שיתוף: ' + alerts + ' ניסיונות כניסה ממכשיר 3+!</div>' : '') + '</div>'
        + '<div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">'
        + (s.code ? '<span class="vip-code-badge">' + s.code + '</span>' : '')
        + '<button class="vip-mini-btn" onclick="issueVipSubCode(\'' + s.id + '\')" style="background:#d4af37;color:#000;">' + (s.code ? "+30 יום" : "צור קוד 6 ספרות") + '</button>'
        + (s.code && !isExpired ? '<button class="vip-mini-btn" onclick="sendCodeToSubscriberWA(\'' + s.phone + '\',\'' + safeName + '\',\'' + s.code + '\',' + s.days_left + ',\'' + (s.expires_date || "") + '\')" style="background:#16a34a;color:#fff;">📤 שלח בוואטסאפ</button>' : '')
        + (s.code ? '<button class="vip-mini-btn" onclick="vipSubSecAction(\'' + s.id + '\',\'reset_devices\')" style="background:#334155;color:#fff;">🔄 אפס מכשירים</button>' : '')
        + (isBlocked ? '<button class="vip-mini-btn" onclick="vipSubSecAction(\'' + s.id + '\',\'unblock\')" style="background:#16a34a;color:#fff;">✅ שחרר</button>' : '<button class="vip-mini-btn" onclick="vipSubSecAction(\'' + s.id + '\',\'block\')" style="background:#991b1b;color:#fff;">⛔ חסום</button>')
        + '<button class="vip-mini-btn" onclick="deleteVipSub(\'' + s.id + '\')" style="background:transparent;border:1px solid #ef4444;color:#fca5a5;">🗑</button></div></div>';
    }).join("");

    panel.innerHTML = '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;"><span style="font-weight:900;font-size:16px;color:#ffd659;">👑 ניהול מנויי VIP צ\'אנס (' + MONTHLY_PRICE + ' ₪/חודש • עד 2 מכשירים)</span><button onclick="document.getElementById(\'vip-subs-admin-panel\').remove()" style="background:none;border:none;color:#fff;font-size:18px;cursor:pointer;">✕</button></div>'
      + '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px;"><input id="new-sub-name" placeholder="שם מנוי חדש" style="flex:1;min-width:130px;margin:0;"><input id="new-sub-phone" placeholder="וואטסאפ (10 ספרות)" style="flex:1;min-width:130px;margin:0;"><button onclick="createDirectVipSub()" class="vip-gold-btn" style="width:auto;padding:8px 14px;">+ הנפק קוד 6 ספרות</button></div>'
      + '<div>' + (rows || '<div style="text-align:center;color:#aaa;">אין מנויים רשומים עדיין</div>') + '</div>';
  }

  window.createDirectVipSub = async function () {
    const name = document.getElementById("new-sub-name").value.trim();
    const cleanPhone = normalizeIlPhone(document.getElementById("new-sub-phone").value.trim());
    if (!name || !cleanPhone) { alert("נא למלא שם מנוי ומספר וואטסאפ תקין בן 10 ספרות."); return; }
    await fetch("/api/vip-subs/issue", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ admin_code: window._vipAdminPwd, name: name, phone: cleanPhone, days: 30 }) });
    refreshSubsPanel();
  };
  window.issueVipSubCode = async function (id) { await fetch("/api/vip-subs/issue", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ admin_code: window._vipAdminPwd, id: id, days: 30 }) }); refreshSubsPanel(); };
  window.vipSubSecAction = async function (id, action) { await fetch("/api/vip-subs/action", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ admin_code: window._vipAdminPwd, id: id, action: action }) }); refreshSubsPanel(); };
  window.deleteVipSub = async function (id) { if (!confirm("למחוק מנוי זה לצמיתות?")) return; await fetch("/api/vip-subs/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ admin_code: window._vipAdminPwd, id: id }) }); refreshSubsPanel(); };

  document.addEventListener("DOMContentLoaded", function () {
    const enterBtn = Array.from(document.querySelectorAll("button")).find(b => b.textContent.includes("כניסה לשיטת VIP"));
    if (enterBtn && enterBtn.parentNode) {
      const wrap = document.createElement("div");
      wrap.style.cssText = "display:flex;flex-wrap:wrap;justify-content:center;gap:8px;margin-top:10px;";
      const regBtn = document.createElement("button"); regBtn.type = "button"; regBtn.textContent = "👑 הרשמה למנוי VIP צ'אנס (" + MONTHLY_PRICE + " ₪ לחודש)"; regBtn.style.cssText = "padding:10px 16px;border-radius:12px;border:1.5px solid #d4af37;background:linear-gradient(180deg,#261e0f,#0f0c06);color:#ffe285;font-weight:900;cursor:pointer;"; regBtn.onclick = window.openVipRegisterModal;
      const checkBtn = document.createElement("button"); checkBtn.type = "button"; checkBtn.textContent = "⏳ בדיקת ימים שנותרו"; checkBtn.style.cssText = "padding:10px 12px;border-radius:12px;border:1px solid #9c7c28;background:#120f08;color:#f3dca0;font-weight:800;cursor:pointer;"; checkBtn.onclick = window.checkVipRemainingDays;
      const forgotBtn = document.createElement("button"); forgotBtn.type = "button"; forgotBtn.textContent = "🔑 שכחתי את הקוד שלי"; forgotBtn.style.cssText = "padding:10px 12px;border-radius:12px;border:1px solid #6b5823;background:#0e0c07;color:#d6c08d;font-weight:800;cursor:pointer;"; forgotBtn.onclick = window.forgotVipCodeFlow;
      wrap.appendChild(regBtn); wrap.appendChild(checkBtn); wrap.appendChild(forgotBtn);
      enterBtn.parentNode.insertBefore(wrap, enterBtn.nextSibling);
    }
    const adminOpenBtn = Array.from(document.querySelectorAll("button")).find(b => b.textContent.includes("פתח תיבת הודעות"));
    if (adminOpenBtn && adminOpenBtn.parentNode) {
      const subsBtn = document.createElement("button"); subsBtn.type = "button"; subsBtn.textContent = "👑 ניהול מנויים וקודי 6 ספרות"; subsBtn.style.cssText = "margin-right:8px;margin-top:6px;padding:8px 14px;border-radius:10px;border:1px solid #d4af37;background:#1f180b;color:#ffd659;font-weight:800;cursor:pointer;"; subsBtn.onclick = window.openVipSubscribersManager;
      adminOpenBtn.parentNode.insertBefore(subsBtn, adminOpenBtn.nextSibling);
    }
  });
})();

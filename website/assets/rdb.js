/* RDB Recipes: servings box, costing, kitchen mode, allergen finder, prep list,
   tags, large text, print, screen-on and offline support. */
(function () {
  "use strict";
  var DATA = window.RDB || { base: 4, dishes: [], prices: {}, allergens: [] };
  var BASE = DATA.base || 8;
  var SCRIPT = document.currentScript && document.currentScript.src;
  var ROOT = SCRIPT ? new URL("../", SCRIPT) : new URL("./", location.href);

  /* ------------------------------------------------------------ helpers */
  function $(sel, el) { return (el || document).querySelector(sel); }
  function $$(sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }
  function el(tag, attrs, html) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (html != null) e.innerHTML = html;
    return e;
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function link(href) { return new URL(href, ROOT).href; }
  function store(key, val) {
    try { if (val === undefined) return JSON.parse(localStorage.getItem(key)); localStorage.setItem(key, JSON.stringify(val)); }
    catch (e) { return null; }
  }

  function parseQty(text) {
    text = (text || "").trim();
    if (!text) return null;
    var total = 0, parts = text.split(/\s+/);
    for (var i = 0; i < parts.length; i++) {
      var p = parts[i], m = p.match(/^(\d+)\/(\d+)$/);
      if (m) { if (+m[2] === 0) return null; total += m[1] / m[2]; }
      else if (/^\d+(\.\d+)?$/.test(p)) total += parseFloat(p);
      else return null;
    }
    return total;
  }
  function fmt(v) {
    if (Number.isInteger(v)) return String(v);
    if (v >= 10) return String(Math.round(v));
    return v.toFixed(2).replace(/0+$/, "").replace(/\.$/, "");
  }
  function money(v) { return "£" + v.toFixed(2); }

  /* Convert a recipe quantity to the price's unit; null if they don't match. */
  var UNIT = { g: ["kg", 0.001], kg: ["kg", 1], ml: ["l", 0.001], l: ["l", 1], each: ["each", 1],
               sprig: ["sprig", 1], pinch: ["pinch", 1], tsp: ["tsp", 1], tbsp: ["tbsp", 1] };
  function lineCost(ing, factor) {
    if (ing.q == null) return { skip: true };
    var price = DATA.prices[(ing.n || "").trim().toLowerCase()];
    if (!price) return { missing: true };
    var u = UNIT[(ing.u || "").trim().toLowerCase()] || [(ing.u || "").trim().toLowerCase(), 1];
    var pu = (price.unit || "").trim().toLowerCase();
    if (u[0] !== pu) return { missing: true, mismatch: true };
    return { cost: ing.q * factor * u[1] * price.price, estimate: price.estimate };
  }
  function dishCost(d, servings) {
    var f = servings / BASE, total = 0, missing = [], estimate = false;
    d.ingredients.forEach(function (ing) {
      var c = lineCost(ing, f);
      if (c.missing) { if (missing.indexOf(ing.n) < 0) missing.push(ing.n); }
      else if (!c.skip) { total += c.cost; if (c.estimate) estimate = true; }
    });
    return { total: total, missing: missing, estimate: estimate };
  }
  function pageDishes() {
    var path = decodeURIComponent(location.pathname);
    return DATA.dishes.filter(function (d) {
      return path.endsWith("/" + d.page.replace(/\.md$/, ".html")) && d.ingredients.length;
    });
  }

  /* ------------------------------------------------------------ recipe facts as tiles */
  // The "**Category:** … **Servings:** … **Allergens:** …" lines become tiles. The
  // label and its text are moved (not copied), so the servings box still finds them.
  var FACT_KEYS = { "category:": "", "servings:": "", "prep time:": "", "cook time:": "",
    "allergens:": "rdb-fact-wide rdb-fact-allergens", "tags:": "rdb-fact-wide rdb-fact-tags" };
  function setupFacts() {
    var article = $(".md-content article");
    if (!article) return;
    $$("p", article).forEach(function (p) {
      var first = p.firstElementChild;
      if (!first || first.tagName !== "STRONG" || !(first.textContent.trim().toLowerCase() in FACT_KEYS)) return;
      if (p.firstChild !== first && p.firstChild.textContent.trim()) return;
      var wrap = el("div", { class: "rdb-facts" }), cur = null;
      Array.prototype.slice.call(p.childNodes).forEach(function (n) {
        var key = n.nodeType === 1 && n.tagName === "STRONG" ? n.textContent.trim().toLowerCase() : null;
        if (key && key in FACT_KEYS) {
          cur = el("div", { class: ("rdb-fact " + FACT_KEYS[key]).trim() });
          wrap.appendChild(cur);
        } else if (n.nodeName === "BR") return;
        if (cur) cur.appendChild(n);
      });
      $$(".rdb-fact-tags", wrap).forEach(function (f) {
        var label = $("strong", f), text = f.textContent.replace(label.textContent, "");
        f.innerHTML = "";
        f.appendChild(label);
        text.split(",").map(function (t) { return t.trim(); }).filter(Boolean).forEach(function (t) {
          f.appendChild(el("span", { class: "rdb-tag" }, esc(t)));
        });
      });
      p.parentNode.replaceChild(wrap, p);
    });
  }

  // Allergen chart tables: colour the "Contains" and "May contain" rows.
  function markAllergenRows() {
    $$(".md-content article table tbody tr").forEach(function (tr) {
      $$("td", tr).forEach(function (td) {
        var t = td.textContent.trim().toLowerCase();
        if (t === "contains") tr.classList.add("rdb-row-yes");
        else if (t === "may contain") tr.classList.add("rdb-row-may");
      });
    });
  }

  /* ------------------------------------------------------------ servings box + costing */
  function setupScaler() {
    var article = $(".md-content article");
    if (!article) return;
    var tables = $$("table", article).filter(function (t) {
      var th = $("thead th", t);
      return th && th.textContent.trim().toLowerCase() === "qty";
    });
    if (!tables.length) return;

    var cells = [];
    tables.forEach(function (t) {
      $$("tbody tr", t).forEach(function (tr) {
        var td = $("td", tr), q = td && parseQty(td.textContent);
        if (q !== null && td) { td.dataset.base = q; td.classList.add("rdb-qty"); cells.push(td); }
      });
    });
    var servingNotes = $$("strong", article).filter(function (s) {
      return s.textContent.trim() === "Servings:" && s.nextSibling && s.nextSibling.nodeType === 3;
    }).map(function (s) { return s.nextSibling; });
    servingNotes.forEach(function (t) { t.rdbTail = t.textContent.replace(/^\s*\d+/, ""); });

    var box = el("div", { class: "rdb-scaler" },
      '<label><b>Servings:</b> <input type="number" min="1" max="500" value="' + BASE + '" aria-label="Number of servings"></label>' +
      '<span class="rdb-quick">' + [2, 4, 8, 10, 20, 50].map(function (n) { return '<button type="button" data-n="' + n + '">' + n + "</button>"; }).join(" ") + "</span>" +
      '<span class="rdb-note">Written for ' + BASE + " servings. Quantities update as you type.</span>");
    var h1 = $("h1", article), facts = $(".rdb-facts", article);
    var after = facts && (!h1 || (h1.compareDocumentPosition(facts) & Node.DOCUMENT_POSITION_FOLLOWING)) ? facts : h1;
    article.insertBefore(box, after ? after.nextSibling : article.firstChild);
    var input = $("input", box), note = $(".rdb-note", box);

    // Costing under each Ingredients table, matched to the dishes on this page in order.
    // A dish can have several ingredient tables (e.g. pastry, cream, filling): group the
    // tables by the dish heading (h1) they sit under, and put one costing box after the
    // last table of each dish.
    var dishes = pageDishes(), costBoxes = [], groups = [], lastHead = null;
    var heads = $$("h1", article);
    tables.forEach(function (t) {
      var head = null;
      heads.forEach(function (h) { if (h.compareDocumentPosition(t) & Node.DOCUMENT_POSITION_FOLLOWING) head = h; });
      if (head !== lastHead || !groups.length) { groups.push([]); lastHead = head; }
      groups[groups.length - 1].push(t);
    });
    groups.forEach(function (g, i) {
      var d = dishes[i];
      if (!d) return;
      var last = g[g.length - 1], c = el("div", { class: "rdb-cost" });
      last.parentNode.insertBefore(c, last.nextSibling);
      costBoxes.push({ box: c, dish: d });
    });
    var gp = store("rdb-gp") || 70;
    function drawCost(n) {
      costBoxes.forEach(function (cb) {
        var r = dishCost(cb.dish, n), per = r.total / n, sell = per / (1 - gp / 100);
        cb.box.innerHTML =
          '<b>Costing</b> for ' + n + " servings: <b>" + money(r.total) + "</b> &middot; per portion <b>" + money(per) + "</b>" +
          ' &middot; sell at <input type="number" class="rdb-gp" min="1" max="95" value="' + gp + '" aria-label="Target GP percent">% GP: <b>' +
          money(sell) + "</b> ex VAT (" + money(sell * 1.2) + " inc VAT)" +
          (r.estimate ? '<br><small>Uses estimated prices. <a href="' + link("costing.html") + '">Update prices</a></small>' : "") +
          (r.missing.length ? '<br><small class="rdb-warn">No price yet for: ' + esc(r.missing.join(", ")) + "</small>" : "");
        $("input", cb.box).addEventListener("change", function (e) {
          var v = parseFloat(e.target.value);
          if (v > 0 && v < 100) { gp = v; store("rdb-gp", gp); drawCost(current); }
        });
      });
    }

    var current = BASE;
    function apply(n) {
      if (!(n >= 1)) return;
      current = n;
      var f = n / BASE;
      cells.forEach(function (td) { td.textContent = fmt(+td.dataset.base * f); });
      servingNotes.forEach(function (t) { t.textContent = " " + n + (n === BASE ? "" : " (scaled from " + BASE + ")") + t.rdbTail; });
      article.classList.toggle("rdb-scaled", n !== BASE);
      note.textContent = n === BASE ? "Written for " + BASE + " servings. Quantities update as you type."
        : "Showing " + n + " servings (x" + fmt(f) + "). Taste and adjust seasoning.";
      drawCost(n);
    }
    input.addEventListener("input", function () { apply(parseInt(input.value, 10)); });
    $$("button[data-n]", box).forEach(function (b) {
      b.addEventListener("click", function () { input.value = b.dataset.n; apply(+b.dataset.n); });
    });
    drawCost(BASE);
  }

  /* ------------------------------------------------------------ kitchen mode: steps and timers */
  var TIME_RE = /(\d+)(?:\s*(?:–|-|to)\s*(\d+))?\s*(hours?|hrs?|hr|minutes?|mins?|min|seconds?|secs?|s)\b(?:\s*(\d+)\s*(?:minutes?|mins?|min)\b)?/gi;
  function toSeconds(m) {
    var n = +m[1], unit = m[3].toLowerCase(), extraMin = m[4] ? +m[4] : 0;
    if (/^h/.test(unit)) return n * 3600 + extraMin * 60;
    if (/^m/.test(unit)) return n * 60;
    return n;
  }
  function setupSteps() {
    var article = $(".md-content article");
    if (!article) return;
    $$("h2", article).forEach(function (h) {
      if (h.textContent.replace(/¶/g, "").trim().toLowerCase() !== "method") return;
      var ol = h.nextElementSibling;
      while (ol && ol.tagName !== "OL" && !/^H[12]$/.test(ol.tagName)) ol = ol.nextElementSibling;
      if (!ol || ol.tagName !== "OL") return;
      ol.classList.add("rdb-steps");
      $$("li", ol).forEach(function (li) {
        // Make each time phrase a timer button.
        $$("*", li).concat([li]).forEach(function (node) {
          Array.prototype.slice.call(node.childNodes).forEach(function (t) {
            if (t.nodeType !== 3 || !TIME_RE.test(t.textContent)) return;
            TIME_RE.lastIndex = 0;
            var span = document.createElement("span");
            span.innerHTML = esc(t.textContent).replace(TIME_RE, function () {
              var m = arguments, secs = toSeconds(m);
              return '<button type="button" class="rdb-time" data-secs="' + secs + '" title="Start a timer">&#9201; ' + m[0] + "</button>";
            });
            node.replaceChild(span, t);
          });
        });
        li.addEventListener("click", function (e) {
          if (e.target.closest(".rdb-time") || e.target.closest("a")) return;
          li.classList.toggle("rdb-done");
        });
      });
      var hint = el("p", { class: "rdb-hint" }, "Tap a step to tick it off. Tap a time to start a timer.");
      ol.parentNode.insertBefore(hint, ol);
    });
    document.addEventListener("click", function (e) {
      var b = e.target.closest(".rdb-time");
      if (!b) return;
      var li = b.closest("li"), label = (li ? li.textContent : b.textContent).replace(/\s+/g, " ").trim();
      startTimer(+b.dataset.secs, label.length > 60 ? label.slice(0, 57) + "..." : label);
    });
  }

  var timerBox = null, timers = [], ticking = null, audio = null;
  function beep() {
    try {
      audio = audio || new (window.AudioContext || window.webkitAudioContext)();
      [0, 0.35, 0.7].forEach(function (t) {
        var o = audio.createOscillator(), g = audio.createGain();
        o.frequency.value = 880; o.connect(g); g.connect(audio.destination);
        g.gain.setValueAtTime(0.25, audio.currentTime + t);
        o.start(audio.currentTime + t); o.stop(audio.currentTime + t + 0.2);
      });
    } catch (e) { /* no sound available */ }
    if (navigator.vibrate) navigator.vibrate([300, 150, 300, 150, 300]);
  }
  function startTimer(secs, label) {
    if (!timerBox) { timerBox = el("div", { class: "rdb-timers", "aria-live": "polite" }); document.body.appendChild(timerBox); }
    try { audio = audio || new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { /* ignore */ }
    timers.push({ end: Date.now() + secs * 1000, label: label, done: false });
    drawTimers();
    if (!ticking) ticking = setInterval(drawTimers, 500);
  }
  function drawTimers() {
    var now = Date.now();
    timerBox.innerHTML = "";
    timers.forEach(function (t, i) {
      var left = Math.max(0, Math.round((t.end - now) / 1000));
      if (left === 0 && !t.done) { t.done = true; beep(); }
      var mm = Math.floor(left / 60), ss = left % 60;
      var row = el("div", { class: "rdb-timer" + (t.done ? " rdb-timer-done" : "") },
        "<b>" + (t.done ? "Done!" : (mm >= 60 ? Math.floor(mm / 60) + ":" + String(mm % 60).padStart(2, "0") : mm) + ":" + String(ss).padStart(2, "0")) +
        "</b> <span>" + esc(t.label) + '</span> <button type="button" aria-label="Cancel timer">&times;</button>');
      $("button", row).addEventListener("click", function () { timers.splice(i, 1); drawTimers(); });
      timerBox.appendChild(row);
    });
    if (!timers.length) { clearInterval(ticking); ticking = null; }
  }

  /* ------------------------------------------------------------ allergen finder + matrix */
  function setupAllergens() {
    var boxes = $$(".rdb-chips input");
    if (!boxes.length) return;
    var hideMaybe = $("#rdb-hide-maybe"), rows = $$(".rdb-allergen-table tbody tr[data-contains]"), count = $("#rdb-count");
    function update() {
      var picked = boxes.filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
      var shown = 0;
      rows.forEach(function (tr) {
        var has = tr.dataset.contains ? tr.dataset.contains.split(",") : [];
        var may = tr.dataset.may ? tr.dataset.may.split(",") : [];
        var bad = picked.some(function (a) { return has.indexOf(a) >= 0 || (hideMaybe.checked && may.indexOf(a) >= 0); });
        tr.style.display = bad ? "none" : "";
        if (!bad) shown++;
      });
      count.textContent = picked.length ? shown + " of " + rows.length + " dishes are free from " + picked.join(", ") + "."
        : "Showing all " + rows.length + " dishes.";
    }
    boxes.forEach(function (b) { b.addEventListener("change", update); });
    hideMaybe.addEventListener("change", update);
    update();
  }
  function setupMatrix() {
    $$(".rdb-printdate").forEach(function (s) { s.textContent = new Date().toLocaleDateString("en-GB"); });
  }

  /* ------------------------------------------------------------ prep and shopping list */
  var GROUPS = [
    ["Meat, fish and stocks", /stock|beef|veal|chicken|pork|lamb|bacon|fish|salmon|cod|prawn|duck/i],
    ["Dairy and eggs", /butter|milk|cream|cheese|egg|yoghurt|yogurt|crème/i],
    ["Fruit, veg and herbs", /onion|carrot|celery|leek|shallot|garlic|potato|tomato(?!.*(purée|puree|tin|chopped))|lemon|lime|orange|apple|thyme|basil|bay|parsley|herb|mushroom|pepper(?!.*(white|black|cayenne))|spinach|cabbage|courgette/i],
    ["Dry store", /flour|sugar|salt|pepper|nutmeg|cayenne|spice|purée|puree|chopped tomatoes|tin|rice|pasta|oil|vinegar|mustard|honey/i]
  ];
  function groupOf(name) {
    if (/chopped tomatoes|tinned|purée|puree|cayenne|paprika|nutmeg|white pepper|black pepper|spice/i.test(name)) return "Dry store";
    for (var i = 0; i < GROUPS.length; i++) if (GROUPS[i][1].test(name)) return GROUPS[i][0];
    return "Other";
  }
  function setupPrepList() {
    var root = $("#rdb-prep");
    if (!root) return;
    var dishes = DATA.dishes.filter(function (d) { return d.ingredients.length; });
    if (!dishes.length) { root.innerHTML = "<p>No recipes with ingredients yet.</p>"; return; }
    var saved = store("rdb-prep") || {};
    root.innerHTML =
      '<table class="rdb-prep-pick"><thead><tr><th>Dish</th><th>Covers</th></tr></thead><tbody>' +
      dishes.map(function (d, i) {
        return '<tr><td><a href="' + link(d.href) + '">' + esc(d.title) + "</a><br><small>" + esc(d.category) + "</small></td>" +
          '<td><input type="number" min="0" max="2000" data-i="' + i + '" value="' + (saved[d.title] || 0) + '" aria-label="Covers for ' + esc(d.title) + '"></td></tr>';
      }).join("") + "</tbody></table>" +
      '<p><button type="button" id="rdb-prep-clear">Clear all</button></p><div id="rdb-prep-out"></div>';
    var inputs = $$("input", root), out = $("#rdb-prep-out");

    function build() {
      var totals = {}, toTaste = {}, cost = 0, missing = {}, estimate = false, picked = [];
      inputs.forEach(function (inp) {
        var covers = parseInt(inp.value, 10) || 0, d = dishes[+inp.dataset.i];
        saved[d.title] = covers;
        if (!covers) return;
        picked.push(covers + " x " + d.title);
        var f = covers / BASE;
        d.ingredients.forEach(function (ing) {
          var name = ing.n.trim(), key = name.toLowerCase();
          if (ing.q == null) { toTaste[key] = name; return; }
          var u = (ing.u || "").trim().toLowerCase(), base = u, mult = 1;
          if (u === "kg") { base = "g"; mult = 1000; } else if (u === "l") { base = "ml"; mult = 1000; }
          var k = key + "|" + base;
          totals[k] = totals[k] || { name: name, unit: base, qty: 0, dishes: {} };
          totals[k].qty += ing.q * f * mult;
          totals[k].dishes[d.title] = true;
          var c = lineCost(ing, f);
          if (c.missing) missing[name] = true; else if (!c.skip) { cost += c.cost; if (c.estimate) estimate = true; }
        });
      });
      store("rdb-prep", saved);
      if (!picked.length) { out.innerHTML = '<p class="rdb-hint">Enter covers above to build your list.</p>'; return; }
      var groups = {};
      Object.keys(totals).forEach(function (k) {
        var t = totals[k], q = t.qty, unit = t.unit;
        if (unit === "g" && q >= 1000) { q /= 1000; unit = "kg"; }
        else if (unit === "ml" && q >= 1000) { q /= 1000; unit = "L"; }
        var g = groupOf(t.name);
        (groups[g] = groups[g] || []).push({ name: t.name, q: q, unit: unit, dishes: Object.keys(t.dishes) });
      });
      var order = ["Meat, fish and stocks", "Dairy and eggs", "Fruit, veg and herbs", "Dry store", "Other"];
      var htmlOut = '<h2>Your list</h2><p class="rdb-hint">For: ' + esc(picked.join(", ")) + "</p>";
      order.forEach(function (g) {
        if (!groups[g]) return;
        groups[g].sort(function (a, b) { return a.name.localeCompare(b.name); });
        htmlOut += "<h3>" + g + '</h3><table class="rdb-prep-out"><tbody>' + groups[g].map(function (r) {
          return '<tr><td class="rdb-tick"><input type="checkbox" aria-label="Got it"></td><td><b>' + esc(r.name) + '</b><br><small>' +
            esc(r.dishes.join(", ")) + '</small></td><td class="rdb-amt">' + fmt(r.q) + " " + esc(r.unit) + "</td></tr>";
        }).join("") + "</tbody></table>";
      });
      var tt = Object.keys(toTaste).map(function (k) { return toTaste[k]; }).sort();
      if (tt.length) htmlOut += "<h3>Season to taste</h3><p>" + esc(tt.join(", ")) + "</p>";
      htmlOut += '<p class="rdb-cost">Estimated food cost: <b>' + money(cost) + "</b>" +
        (estimate ? " (some prices are estimates)" : "") +
        (Object.keys(missing).length ? '<br><small class="rdb-warn">No price yet for: ' + esc(Object.keys(missing).join(", ")) + "</small>" : "") + "</p>";
      out.innerHTML = htmlOut;
    }
    inputs.forEach(function (i) { i.addEventListener("input", build); });
    $("#rdb-prep-clear").addEventListener("click", function () { inputs.forEach(function (i) { i.value = 0; }); build(); });
    build();
  }

  /* ------------------------------------------------------------ costing page */
  function setupCostingPage() {
    var sum = $("#rdb-costing-summary"), list = $("#rdb-price-list");
    if (!sum && !list) return;
    var gp = store("rdb-gp") || 70;
    function draw() {
      var rows = DATA.dishes.filter(function (d) { return d.ingredients.length; }).map(function (d) {
        var r = dishCost(d, BASE), per = r.total / BASE, sell = per / (1 - gp / 100);
        return '<tr><td><a href="' + link(d.href) + '">' + esc(d.title) + "</a><br><small>" + esc(d.category) + "</small></td>" +
          '<td class="rdb-amt">' + money(per) + '</td><td class="rdb-amt">' + money(sell) + '</td><td class="rdb-amt">' + money(sell * 1.2) + "</td><td>" +
          (r.missing.length ? '<small class="rdb-warn">Missing: ' + esc(r.missing.join(", ")) + "</small>" : r.estimate ? "<small>Estimated prices</small>" : "<small>Supplier prices</small>") + "</td></tr>";
      });
      sum.innerHTML = '<p>Target GP: <input type="number" class="rdb-gp" min="1" max="95" value="' + gp + '" aria-label="Target GP percent">% &middot; VAT 20%</p>' +
        '<table class="rdb-cost-table"><thead><tr><th>Dish</th><th>Cost per portion</th><th>Sell ex VAT</th><th>Sell inc VAT</th><th>Prices</th></tr></thead><tbody>' +
        (rows.join("") || '<tr><td colspan="5">No recipes yet.</td></tr>') + "</tbody></table>";
      $("input", sum).addEventListener("change", function (e) {
        var v = parseFloat(e.target.value);
        if (v > 0 && v < 100) { gp = v; store("rdb-gp", gp); draw(); }
      });
    }
    if (sum) draw();
    if (list) {
      var names = Object.keys(DATA.prices).sort();
      list.innerHTML = '<table class="rdb-cost-table"><thead><tr><th>Ingredient</th><th>Price</th><th>Per</th><th>Source</th></tr></thead><tbody>' +
        names.map(function (n) {
          var p = DATA.prices[n];
          return "<tr><td>" + esc(n.charAt(0).toUpperCase() + n.slice(1)) + '</td><td class="rdb-amt">' + money(p.price) + "</td><td>" + esc(p.unit) +
            "</td><td>" + (p.estimate ? '<span class="rdb-a rdb-a-may">estimate</span>' : '<span class="rdb-a rdb-a-none">supplier</span>') + "</td></tr>";
        }).join("") + "</tbody></table>";
    }
  }

  /* ------------------------------------------------------------ tags page */
  function setupTags() {
    var root = $("#rdb-tags");
    if (!root) return;
    var dishes = DATA.dishes.slice().sort(function (a, b) { return a.title.localeCompare(b.title); });
    var tagSet = {};
    dishes.forEach(function (d) {
      d.allTags = [d.category.toLowerCase()].concat(d.tags, d.autoTags);
      d.allTags.forEach(function (t) { tagSet[t] = (tagSet[t] || 0) + 1; });
    });
    var tags = Object.keys(tagSet).sort();
    if (!tags.length) { root.innerHTML = "<p>No tags yet. Add a <code>**Tags:**</code> line to a recipe.</p>"; return; }
    root.innerHTML = '<div class="rdb-chips">' + tags.map(function (t) {
      return '<label class="rdb-chip rdb-chip-tag"><input type="checkbox" value="' + esc(t) + '"> ' + esc(t) + " <small>" + tagSet[t] + "</small></label>";
    }).join("") + '</div><p class="rdb-count" id="rdb-tag-count"></p><div class="rdb-tag-list"></div>';
    var boxes = $$("input", root), listEl = $(".rdb-tag-list", root), count = $("#rdb-tag-count");
    function draw() {
      var picked = boxes.filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
      var shown = dishes.filter(function (d) { return picked.every(function (t) { return d.allTags.indexOf(t) >= 0; }); });
      count.textContent = picked.length ? shown.length + " dish" + (shown.length === 1 ? "" : "es") + " tagged " + picked.join(" + ") + "." : "All " + dishes.length + " dishes.";
      listEl.innerHTML = shown.map(function (d) {
        return '<a class="rdb-tag-item" href="' + link(d.href) + '">' + (d.photo ? '<img src="' + link(d.photo) + '" alt="">' : "") +
          "<b>" + esc(d.title) + "</b><small>" + esc(d.category) + "</small><span>" +
          d.tags.concat(d.autoTags).map(function (t) { return '<i class="rdb-tag' + (picked.indexOf(t) >= 0 ? " rdb-tag-on" : "") + '">' + esc(t) + "</i>"; }).join("") +
          "</span></a>";
      }).join("") || "<p>No dishes match all of those tags.</p>";
    }
    boxes.forEach(function (b) { b.addEventListener("change", draw); });
    draw();
  }

  /* ------------------------------------------------------------ A+, Print, Screen on */
  function setupTools() {
    var tools = el("div", { class: "rdb-tools" },
      ("wakeLock" in navigator ? '<button type="button" id="rdb-wake" title="Stop the screen going to sleep">Screen on</button>' : "") +
      '<button type="button" id="rdb-large" title="Larger text">A+</button>' +
      '<button type="button" id="rdb-print" title="Print this page">Print</button>');
    document.body.appendChild(tools);
    function setLarge(on) {
      document.body.classList.toggle("rdb-large", on);
      $("#rdb-large").textContent = on ? "A-" : "A+";
      store("rdb-large", on);
    }
    setLarge(!!store("rdb-large"));
    $("#rdb-large").addEventListener("click", function () { setLarge(!document.body.classList.contains("rdb-large")); });
    $("#rdb-print").addEventListener("click", function () { window.print(); });

    var wake = $("#rdb-wake"), lock = null, want = false;
    if (!wake) return;
    function request() {
      navigator.wakeLock.request("screen").then(function (l) {
        lock = l; wake.classList.add("rdb-on"); wake.textContent = "Screen on ✓";
        l.addEventListener("release", function () { lock = null; if (!want) { wake.classList.remove("rdb-on"); wake.textContent = "Screen on"; } });
      }).catch(function () { want = false; wake.textContent = "Screen on (not allowed)"; });
    }
    wake.addEventListener("click", function () {
      want = !want;
      if (want) request(); else if (lock) lock.release();
    });
    document.addEventListener("visibilitychange", function () { if (want && !lock && document.visibilityState === "visible") request(); });
  }

  /* ------------------------------------------------------------ offline */
  function setupOffline() {
    if (!("serviceWorker" in navigator) || !/^https:|^http:\/\/(localhost|127\.0\.0\.1)/.test(location.href)) return;
    navigator.serviceWorker.register(new URL("sw.js", ROOT).href, { scope: ROOT.href }).catch(function () { /* not fatal */ });
  }

  document.addEventListener("DOMContentLoaded", function () {
    setupFacts();
    markAllergenRows();
    setupScaler();
    setupSteps();
    setupAllergens();
    setupMatrix();
    setupPrepList();
    setupCostingPage();
    setupTags();
    setupTools();
    $$(".rdb-hero-search").forEach(function (b) {
      b.addEventListener("click", function () {
        setTimeout(function () { var i = $(".md-search__input"); if (i) i.focus(); }, 60);
      });
    });
    setupOffline();
  });
})();

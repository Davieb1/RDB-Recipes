/* RDB Recipes: servings box, allergen finder, large text and print buttons. */
(function () {
  "use strict";
  var BASE = 4;

  function parseQty(text) {
    // '200', '1.5', '1/2' or '1 1/2' -> number; null if not a number
    text = (text || "").trim();
    if (!text) return null;
    var total = 0;
    var parts = text.split(/\s+/);
    for (var i = 0; i < parts.length; i++) {
      var p = parts[i], m = p.match(/^(\d+)\/(\d+)$/);
      if (m) { if (+m[2] === 0) return null; total += m[1] / m[2]; }
      else if (/^\d+(\.\d+)?$/.test(p)) total += parseFloat(p);
      else return null;
    }
    return total;
  }

  function formatQty(v) {
    if (Number.isInteger(v)) return String(v);
    if (v >= 10) return String(Math.round(v));
    return v.toFixed(2).replace(/0+$/, "").replace(/\.$/, "");
  }

  function setupScaler() {
    var article = document.querySelector(".md-content article");
    if (!article) return;
    var tables = Array.prototype.filter.call(article.querySelectorAll("table"), function (t) {
      var th = t.querySelector("thead th");
      return th && th.textContent.trim().toLowerCase() === "qty";
    });
    if (!tables.length) return;

    var cells = [];
    tables.forEach(function (t) {
      t.querySelectorAll("tbody tr").forEach(function (tr) {
        var td = tr.querySelector("td");
        var q = td && parseQty(td.textContent);
        if (q !== null && td) { td.dataset.base = q; td.classList.add("rdb-qty"); cells.push(td); }
      });
    });
    var servingNotes = [];
    article.querySelectorAll("strong").forEach(function (s) {
      if (s.textContent.trim() === "Servings:" && s.nextSibling && s.nextSibling.nodeType === 3) servingNotes.push(s.nextSibling);
    });

    var box = document.createElement("div");
    box.className = "rdb-scaler";
    box.innerHTML =
      '<label><b>Servings:</b> <input type="number" min="1" max="500" value="' + BASE + '" aria-label="Number of servings"></label>' +
      '<span class="rdb-quick">' + [2, 4, 8, 10, 20, 50].map(function (n) { return '<button type="button" data-n="' + n + '">' + n + "</button>"; }).join(" ") + "</span>" +
      '<span class="rdb-note">Written for ' + BASE + ' servings. Quantities update as you type.</span>';
    var h1 = article.querySelector("h1");
    (h1 && h1.nextSibling ? article.insertBefore(box, h1.nextSibling) : article.prepend(box));
    var input = box.querySelector("input"), note = box.querySelector(".rdb-note");

    function apply(n) {
      if (!(n >= 1)) return;
      var f = n / BASE;
      cells.forEach(function (td) { td.textContent = formatQty(+td.dataset.base * f); });
      servingNotes.forEach(function (t) { t.textContent = " " + n + (n === BASE ? "" : " (scaled from " + BASE + ")"); });
      article.classList.toggle("rdb-scaled", n !== BASE);
      note.textContent = n === BASE ? "Written for " + BASE + " servings. Quantities update as you type."
        : "Showing " + n + " servings (x" + formatQty(f) + "). Taste and adjust seasoning.";
    }
    input.addEventListener("input", function () { apply(parseInt(input.value, 10)); });
    box.querySelectorAll("button[data-n]").forEach(function (b) {
      b.addEventListener("click", function () { input.value = b.dataset.n; apply(+b.dataset.n); });
    });
  }

  function setupAllergens() {
    var boxes = document.querySelectorAll(".rdb-chips input");
    if (!boxes.length) return;
    var hideMaybe = document.getElementById("rdb-hide-maybe");
    var rows = document.querySelectorAll(".rdb-allergen-table tbody tr[data-contains]");
    var count = document.getElementById("rdb-count");
    function update() {
      var picked = Array.prototype.filter.call(boxes, function (b) { return b.checked; }).map(function (b) { return b.value; });
      var shown = 0;
      rows.forEach(function (tr) {
        var has = tr.dataset.contains ? tr.dataset.contains.split(",") : [];
        var may = tr.dataset.may ? tr.dataset.may.split(",") : [];
        var bad = picked.some(function (a) { return has.indexOf(a) >= 0 || (hideMaybe.checked && may.indexOf(a) >= 0); });
        tr.style.display = bad ? "none" : "";
        if (!bad) shown++;
      });
      count.textContent = picked.length
        ? shown + " of " + rows.length + " dishes are free from " + picked.join(", ") + "."
        : "Showing all " + rows.length + " dishes.";
    }
    boxes.forEach(function (b) { b.addEventListener("change", update); });
    hideMaybe.addEventListener("change", update);
    update();
  }

  function setupTools() {
    var tools = document.createElement("div");
    tools.className = "rdb-tools";
    tools.innerHTML = '<button type="button" id="rdb-large" title="Larger text">A+</button>' +
                      '<button type="button" id="rdb-print" title="Print this page">Print</button>';
    document.body.appendChild(tools);
    var large = localStorage.getItem("rdb-large") === "1";
    function setLarge(on) {
      document.body.classList.toggle("rdb-large", on);
      tools.querySelector("#rdb-large").textContent = on ? "A-" : "A+";
      localStorage.setItem("rdb-large", on ? "1" : "0");
    }
    setLarge(large);
    tools.querySelector("#rdb-large").addEventListener("click", function () { setLarge(!document.body.classList.contains("rdb-large")); });
    tools.querySelector("#rdb-print").addEventListener("click", function () { window.print(); });
  }

  document.addEventListener("DOMContentLoaded", function () {
    setupScaler();
    setupAllergens();
    setupTools();
  });
})();

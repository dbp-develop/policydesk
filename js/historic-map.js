/* Historic Vic LA 2022 seat map pilot.
   Patterns + text abbreviations only — no party colour fills.
   Data: data/historic/vic_la_2022.json + data/boundaries/vic_districts.json */
(function () {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var RESULTS_URL = "data/historic/vic_la_2022.json";
  var BOUNDARIES_URL = "data/boundaries/vic_districts.json";

  var PATTERN_IDS = {
    ALP: "pat-alp",
    LIB: "pat-lib",
    NAT: "pat-nat",
    GRN: "pat-grn"
  };

  var els = {
    svg: document.getElementById("historic-svg"),
    status: document.getElementById("historic-map-status"),
    detail: document.getElementById("historic-detail"),
    legend: document.getElementById("historic-legend"),
    filter: document.getElementById("historic-party-filter"),
    reset: document.getElementById("historic-reset-zoom"),
    list: document.getElementById("historic-seat-list"),
    credit: document.getElementById("historic-credit")
  };

  var results = null;
  var boundaries = null;
  var byDistrict = {};
  var selected = null;
  var viewBox = null;
  var fullViewBox = null;

  function el(tag, className, text) {
    var n = document.createElement(tag);
    if (className) n.className = className;
    if (text != null) n.textContent = text;
    return n;
  }

  function setStatus(msg) {
    els.status.textContent = msg || "";
  }

  function setViewBox(vb) {
    viewBox = vb.slice();
    els.svg.setAttribute("viewBox", viewBox.map(function (n) {
      return Math.round(n);
    }).join(" "));
    var ar = viewBox[2] / viewBox[3];
    els.svg.style.aspectRatio = ar + " / 1";
    var zoomed = fullViewBox && (
      viewBox[2] < fullViewBox[2] * 0.98 || viewBox[3] < fullViewBox[3] * 0.98
    );
    els.svg.classList.toggle("is-zoomed", !!zoomed);
  }

  function addPatterns(defs) {
    // Neutral navy hatch/dot patterns on off-white — not party colours.
    // Tile size is in SVG user units (viewBox ~10000 wide) so patterns stay
    // readable at whole-state zoom (~8–12 px per tile on a typical phone/desktop).
    var S = 140;
    function hatch(id, d) {
      var p = document.createElementNS(SVG_NS, "pattern");
      p.setAttribute("id", id);
      p.setAttribute("patternUnits", "userSpaceOnUse");
      p.setAttribute("width", String(S));
      p.setAttribute("height", String(S));
      var bg = document.createElementNS(SVG_NS, "rect");
      bg.setAttribute("width", String(S));
      bg.setAttribute("height", String(S));
      bg.setAttribute("class", "historic-pattern-bg");
      p.appendChild(bg);
      var path = document.createElementNS(SVG_NS, "path");
      path.setAttribute("d", d);
      path.setAttribute("class", "historic-pattern-stroke");
      p.appendChild(path);
      defs.appendChild(p);
    }
    hatch(PATTERN_IDS.ALP, "M0 35 H140 M0 105 H140"); // horizontal
    hatch(PATTERN_IDS.LIB, "M0 0 L140 140 M-40 100 L40 180 M100 -40 L180 40"); // diagonal \
    hatch(PATTERN_IDS.NAT, "M140 0 L0 140 M100 180 L180 100 M-40 40 L40 -40"); // diagonal /
    var dots = document.createElementNS(SVG_NS, "pattern");
    dots.setAttribute("id", PATTERN_IDS.GRN);
    dots.setAttribute("patternUnits", "userSpaceOnUse");
    dots.setAttribute("width", String(S));
    dots.setAttribute("height", String(S));
    var dbg = document.createElementNS(SVG_NS, "rect");
    dbg.setAttribute("width", String(S));
    dbg.setAttribute("height", String(S));
    dbg.setAttribute("class", "historic-pattern-bg");
    dots.appendChild(dbg);
    var c = document.createElementNS(SVG_NS, "circle");
    c.setAttribute("cx", String(S / 2));
    c.setAttribute("cy", String(S / 2));
    c.setAttribute("r", "22");
    c.setAttribute("class", "historic-pattern-dot");
    dots.appendChild(c);
    defs.appendChild(dots);
  }

  function renderLegend() {
    var frag = document.createDocumentFragment();
    (results.party_abbr || []).forEach(function (row) {
      var n = results.seat_counts[row.abbr] || 0;
      var li = el("li", "historic-legend-item");
      var swatch = el("span", "historic-swatch historic-swatch-" + row.abbr.toLowerCase());
      swatch.setAttribute("aria-hidden", "true");
      li.appendChild(swatch);
      li.appendChild(document.createTextNode(
        row.abbr + " — " + row.party + " (" + n + ")"
      ));
      frag.appendChild(li);
      var opt = document.createElement("option");
      opt.value = row.abbr;
      opt.textContent = row.abbr + " (" + n + ")";
      els.filter.appendChild(opt);
    });
    els.legend.replaceChildren(frag);
  }

  function renderMap() {
    var defs = document.createElementNS(SVG_NS, "defs");
    addPatterns(defs);
    var g = document.createElementNS(SVG_NS, "g");
    g.setAttribute("class", "historic-seats");
    boundaries.features.forEach(function (f) {
      var seat = byDistrict[f.name];
      var p = document.createElementNS(SVG_NS, "path");
      p.setAttribute("d", f.d);
      var partyClass = seat && PATTERN_IDS[seat.party_abbr]
        ? " party-" + seat.party_abbr.toLowerCase()
        : "";
      p.setAttribute("class", "seat historic-seat" + partyClass);
      p.dataset.name = f.name;
      p.dataset.party = seat ? seat.party_abbr : "";
      // Inline style so url(#pat-…) resolves against this document, not css/style.css.
      if (seat && PATTERN_IDS[seat.party_abbr]) {
        p.style.fill = "url(#" + PATTERN_IDS[seat.party_abbr] + ")";
      }
      var t = document.createElementNS(SVG_NS, "title");
      t.textContent = seat
        ? f.name + " — " + seat.party_abbr + " — " + seat.elected_name_as_published
        : f.name;
      p.appendChild(t);
      g.appendChild(p);
    });
    var title = els.svg.querySelector("title");
    els.svg.replaceChildren(title, defs, g);
  }

  function applyFilter() {
    var party = els.filter.value;
    els.svg.querySelectorAll("path.historic-seat").forEach(function (p) {
      var match = !party || p.dataset.party === party;
      p.classList.toggle("is-dim", !!party && !match);
      p.classList.toggle("is-match", !!party && match);
    });
  }

  function select(name, fromList) {
    selected = name;
    els.svg.querySelectorAll("path.historic-seat").forEach(function (p) {
      p.classList.toggle("is-selected", p.dataset.name === name);
    });
    var sel = els.svg.querySelector("path.historic-seat.is-selected");
    if (sel) sel.parentNode.appendChild(sel);

    var seat = byDistrict[name];
    if (!seat) {
      els.detail.hidden = true;
      return;
    }
    els.detail.hidden = false;
    els.detail.replaceChildren();
    els.detail.appendChild(el("h3", null, name + " District"));
    els.detail.appendChild(el("p", "party", seat.party_abbr + " — " + seat.party));
    els.detail.appendChild(el(
      "p",
      null,
      "Elected: " + seat.elected_name_as_published
    ));
    var meta = el("p", "historic-meta");
    meta.appendChild(document.createTextNode(
      "Election: " +
      (seat.election_event === "supplementary"
        ? "supplementary " + seat.election_date
        : "general " + seat.election_date)
    ));
    els.detail.appendChild(meta);
    if (seat.note) els.detail.appendChild(el("p", "historic-note", seat.note));
    var src = el("p", "map-credit");
    src.appendChild(document.createTextNode("Source: "));
    var a = el("a", null, seat.source);
    a.href = seat.source_url;
    a.rel = "noopener noreferrer";
    src.appendChild(a);
    src.appendChild(document.createTextNode(" (" + results.licence + "). " + results.credit));
    els.detail.appendChild(src);

    if (fromList) {
      var feat = boundaries.features.find(function (f) { return f.name === name; });
      if (feat && feat.bbox) {
        var b = feat.bbox;
        var w = b[2] - b[0], h = b[3] - b[1];
        setViewBox([b[0] - w * 0.4, b[1] - h * 0.4, w * 1.8, h * 1.8]);
      }
    }
  }

  function renderList() {
    var frag = document.createDocumentFragment();
    results.seats.forEach(function (seat) {
      var li = document.createElement("li");
      var btn = el(
        "button",
        "seat-btn",
        seat.district + " · " + seat.party_abbr
      );
      btn.type = "button";
      btn.dataset.name = seat.district;
      btn.addEventListener("click", function () {
        select(seat.district, true);
      });
      li.appendChild(btn);
      frag.appendChild(li);
    });
    els.list.replaceChildren(frag);
  }

  function renderCredit() {
    els.credit.innerHTML = "";
    els.credit.appendChild(document.createTextNode(
      "Results: " + results.credit + ", " + results.licence + ". "
    ));
    var a = el("a", null, "VEC 2022 results");
    a.href = results.source_url;
    a.rel = "noopener noreferrer";
    els.credit.appendChild(a);
    els.credit.appendChild(document.createTextNode(". "));
    els.credit.appendChild(document.createTextNode(
      (results.boundaries && results.boundaries.credit
        ? results.boundaries.credit
        : "Boundaries: Victorian Electoral Commission via DataVic, CC BY 4.0.") +
      " Data as of fetch " + results.fetched_at + "."
    ));
  }

  /* Pan / zoom — same idea as the live map, kept local to this page. */
  var pointers = {};
  var gesture = null;
  var suppressClick = false;

  function unitsPerPx() {
    var r = els.svg.getBoundingClientRect();
    return Math.max(viewBox[2] / r.width, viewBox[3] / r.height);
  }
  function toMap(clientX, clientY) {
    var r = els.svg.getBoundingClientRect(), k = unitsPerPx();
    return [
      viewBox[0] + viewBox[2] / 2 + (clientX - (r.left + r.width / 2)) * k,
      viewBox[1] + viewBox[3] / 2 + (clientY - (r.top + r.height / 2)) * k
    ];
  }
  function zoomAround(clientX, clientY, factor) {
    var pt = toMap(clientX, clientY);
    var w = viewBox[2] * factor, h = viewBox[3] * factor;
    var fx = (pt[0] - viewBox[0]) / viewBox[2], fy = (pt[1] - viewBox[1]) / viewBox[3];
    setViewBox([pt[0] - w * fx, pt[1] - h * fy, w, h]);
  }

  els.svg.addEventListener("pointerdown", function (e) {
    if (!viewBox || (e.pointerType === "mouse" && e.button !== 0)) return;
    els.svg.setPointerCapture(e.pointerId);
    pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
    var ids = Object.keys(pointers);
    if (ids.length === 1) {
      gesture = { vb: viewBox.slice(), x: e.clientX, y: e.clientY, dist: null, moved: false };
    } else if (ids.length === 2) {
      var a = pointers[ids[0]], b = pointers[ids[1]];
      var dist = Math.hypot(a.x - b.x, a.y - b.y);
      gesture = {
        vb: viewBox.slice(),
        x: (a.x + b.x) / 2,
        y: (a.y + b.y) / 2,
        dist: dist,
        moved: false
      };
    }
  });
  els.svg.addEventListener("pointermove", function (e) {
    if (!gesture || !pointers[e.pointerId]) return;
    pointers[e.pointerId] = { x: e.clientX, y: e.clientY };
    var ids = Object.keys(pointers);
    if (ids.length === 1 && gesture.dist == null) {
      var dx = e.clientX - gesture.x, dy = e.clientY - gesture.y;
      if (Math.hypot(dx, dy) > 6) gesture.moved = true;
      if (!gesture.moved) return;
      var k = Math.max(gesture.vb[2] / els.svg.getBoundingClientRect().width,
        gesture.vb[3] / els.svg.getBoundingClientRect().height);
      setViewBox([gesture.vb[0] - dx * k, gesture.vb[1] - dy * k, gesture.vb[2], gesture.vb[3]]);
      suppressClick = true;
    } else if (ids.length === 2 && gesture.dist) {
      var a = pointers[ids[0]], b = pointers[ids[1]];
      var dist = Math.hypot(a.x - b.x, a.y - b.y);
      var cx = (a.x + b.x) / 2, cy = (a.y + b.y) / 2;
      var factor = gesture.dist / dist;
      viewBox = gesture.vb.slice();
      zoomAround(cx, cy, factor);
      gesture.moved = true;
      suppressClick = true;
    }
  });
  function endPointer(e) {
    delete pointers[e.pointerId];
    if (!Object.keys(pointers).length) {
      if (gesture && !gesture.moved && !suppressClick) {
        var hit = document.elementFromPoint(e.clientX, e.clientY);
        var p = hit && hit.closest && hit.closest("path.historic-seat");
        if (p) select(p.dataset.name, false);
      }
      gesture = null;
      suppressClick = false;
    }
  }
  els.svg.addEventListener("pointerup", endPointer);
  els.svg.addEventListener("pointercancel", endPointer);
  els.svg.addEventListener("click", function (e) {
    if (suppressClick) {
      e.preventDefault();
      e.stopPropagation();
      suppressClick = false;
    }
  });
  els.svg.addEventListener("wheel", function (e) {
    if (!viewBox || !e.ctrlKey) return;
    e.preventDefault();
    zoomAround(e.clientX, e.clientY, e.deltaY > 0 ? 1.1 : 0.9);
  }, { passive: false });

  els.reset.addEventListener("click", function () {
    if (fullViewBox) setViewBox(fullViewBox);
  });
  els.filter.addEventListener("change", applyFilter);

  setStatus("Loading historic results…");
  Promise.all([
    fetch(RESULTS_URL).then(function (r) {
      if (!r.ok) throw new Error("Could not load " + RESULTS_URL);
      return r.json();
    }),
    fetch(BOUNDARIES_URL).then(function (r) {
      if (!r.ok) throw new Error("Could not load " + BOUNDARIES_URL);
      return r.json();
    })
  ]).then(function (pair) {
    results = pair[0];
    boundaries = pair[1];
    results.seats.forEach(function (s) { byDistrict[s.district] = s; });
    fullViewBox = boundaries.viewBox.slice();
    setViewBox(fullViewBox);
    renderLegend();
    renderMap();
    renderList();
    renderCredit();
    applyFilter();
    setStatus("");
  }).catch(function (err) {
    setStatus(String(err.message || err));
  });
})();

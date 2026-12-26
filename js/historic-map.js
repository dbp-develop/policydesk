/* Election history: parliament, house, and election pickers.
   List always. Map only when the election file names a boundary file.
   Hatch patterns and text labels only — no party colour fills. */
(function () {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var CATALOG_URL = "data/historic/catalog.json";
  var PARLIAMENT_LABEL = {
    vic: "Victoria",
    federal: "Federal",
    nsw: "New South Wales",
    qld: "Queensland",
    wa: "Western Australia",
    sa: "South Australia",
    tas: "Tasmania",
    act: "Australian Capital Territory",
    nt: "Northern Territory"
  };
  var PATTERN_IDS = ["pat-a", "pat-b", "pat-c", "pat-d", "pat-e", "pat-f"];

  var els = {
    parliament: document.getElementById("historic-parliament"),
    house: document.getElementById("historic-house"),
    election: document.getElementById("historic-election"),
    title: document.getElementById("historic-title"),
    lede: document.getElementById("historic-lede"),
    status: document.getElementById("historic-map-status"),
    list: document.getElementById("historic-seat-list"),
    legend: document.getElementById("historic-legend"),
    filter: document.getElementById("historic-party-filter"),
    mapSection: document.getElementById("historic-map-section"),
    svg: document.getElementById("historic-svg"),
    svgTitle: document.getElementById("historic-svg-title"),
    detail: document.getElementById("historic-detail"),
    reset: document.getElementById("historic-reset-zoom"),
    credit: document.getElementById("historic-credit"),
    gaps: document.getElementById("historic-gaps")
  };

  var catalog = null;
  var results = null;
  var boundaries = null;
  var byArea = {};
  var patternForParty = {};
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

  function labelParliament(code) {
    return PARLIAMENT_LABEL[code] || code;
  }

  function winnersOf(seat) {
    if (seat.winners && seat.winners.length) return seat.winners;
    return [{
      elected_name_as_published: seat.elected_name_as_published,
      party: seat.party,
      party_abbr: seat.party_abbr,
      order_elected: null,
      first_preference_votes: seat.first_preference_votes == null ? null : seat.first_preference_votes,
      votes_after_distribution: seat.votes_after_distribution == null ? null : seat.votes_after_distribution,
      margin: seat.margin == null ? null : seat.margin,
      source: seat.source,
      source_url: seat.source_url,
      note: seat.note || null,
      election_event: seat.election_event,
      election_date: seat.election_date
    }];
  }

  function partyKey(winner) {
    return winner.party_abbr || winner.party || "";
  }

  function partyLabel(winner) {
    if (winner.party_abbr && winner.party && winner.party_abbr !== winner.party) {
      return winner.party_abbr + " — " + winner.party;
    }
    return winner.party || winner.party_abbr || "Party not published";
  }

  function electionsFor(parliament, house) {
    return (catalog.elections || []).filter(function (row) {
      return (!parliament || row.parliament === parliament) &&
        (!house || row.chamber_id === house);
    });
  }

  function fillSelect(select, options, value) {
    select.replaceChildren();
    options.forEach(function (opt) {
      var o = document.createElement("option");
      o.value = opt.value;
      o.textContent = opt.label;
      select.appendChild(o);
    });
    if (value && options.some(function (opt) { return opt.value === value; })) {
      select.value = value;
    } else if (options.length) {
      select.value = options[0].value;
    }
  }

  function syncPickers(changed) {
    var parliaments = [];
    var seenP = {};
    catalog.elections.forEach(function (row) {
      if (!seenP[row.parliament]) {
        seenP[row.parliament] = true;
        parliaments.push({ value: row.parliament, label: labelParliament(row.parliament) });
      }
    });
    var parliament = changed === "init" ? "vic" : els.parliament.value;
    fillSelect(els.parliament, parliaments, parliament);
    parliament = els.parliament.value;

    var houses = [];
    var seenH = {};
    electionsFor(parliament, null).forEach(function (row) {
      if (!seenH[row.chamber_id]) {
        seenH[row.chamber_id] = true;
        houses.push({ value: row.chamber_id, label: row.chamber });
      }
    });
    var house = changed === "parliament" || changed === "init" ? (houses[0] && houses[0].value) : els.house.value;
    if (changed === "init") house = "la";
    fillSelect(els.house, houses, house);
    house = els.house.value;

    var elections = electionsFor(parliament, house).slice().sort(function (a, b) {
      return a.election_date < b.election_date ? 1 : -1;
    }).map(function (row) {
      return { value: row.id, label: row.election_date };
    });
    var election = changed === "election" ? els.election.value : (elections[0] && elections[0].value);
    if (changed === "init") election = catalog.default_election || election;
    fillSelect(els.election, elections, election);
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
    hatch("pat-a", "M0 35 H140 M0 105 H140");
    hatch("pat-b", "M0 0 L140 140 M-40 100 L40 180 M100 -40 L180 40");
    hatch("pat-c", "M140 0 L0 140 M100 180 L180 100 M-40 40 L40 -40");
    hatch("pat-d", "M0 0 V140 M70 0 V140");
    hatch("pat-e", "M0 35 H140 M0 105 H140 M35 0 V140 M105 0 V140");
    var dots = document.createElementNS(SVG_NS, "pattern");
    dots.setAttribute("id", "pat-f");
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

  function partiesInResults() {
    var order = [];
    var seen = {};
    (results.seats || []).forEach(function (seat) {
      winnersOf(seat).forEach(function (winner) {
        var key = partyKey(winner);
        if (!key || seen[key]) return;
        seen[key] = true;
        order.push({ key: key, label: partyLabel(winner) });
      });
    });
    return order;
  }

  function singleParty(seat) {
    var keys = {};
    winnersOf(seat).forEach(function (winner) {
      var key = partyKey(winner);
      if (key) keys[key] = true;
    });
    var list = Object.keys(keys);
    return list.length === 1 ? list[0] : "";
  }

  function renderLegend() {
    var parties = partiesInResults();
    patternForParty = {};
    parties.forEach(function (party, i) {
      patternForParty[party.key] = PATTERN_IDS[i % PATTERN_IDS.length];
    });
    var frag = document.createDocumentFragment();
    els.filter.replaceChildren();
    var all = document.createElement("option");
    all.value = "";
    all.textContent = "All parties";
    els.filter.appendChild(all);
    parties.forEach(function (party) {
      var n = 0;
      results.seats.forEach(function (seat) {
        winnersOf(seat).forEach(function (winner) {
          if (partyKey(winner) === party.key) n += 1;
        });
      });
      var li = el("li", "historic-legend-item");
      var swatch = el("span", "historic-swatch");
      swatch.setAttribute("aria-hidden", "true");
      swatch.dataset.pattern = patternForParty[party.key];
      li.appendChild(swatch);
      li.appendChild(document.createTextNode(party.label + " (" + n + ")"));
      frag.appendChild(li);
      var opt = document.createElement("option");
      opt.value = party.key;
      opt.textContent = party.label + " (" + n + ")";
      els.filter.appendChild(opt);
    });
    els.legend.replaceChildren(frag);
  }

  function seatMatches(seat, party) {
    if (!party) return true;
    return winnersOf(seat).some(function (winner) {
      return partyKey(winner) === party;
    });
  }

  function renderList() {
    if (!results || !results.seats) {
      els.list.replaceChildren();
      return;
    }
    var party = els.filter.value;
    var frag = document.createDocumentFragment();
    results.seats.forEach(function (seat) {
      if (!seatMatches(seat, party)) return;
      var li = document.createElement("li");
      var btn = el("button", "seat-btn historic-winner-btn");
      btn.type = "button";
      btn.dataset.name = seat.district;
      var lines = winnersOf(seat).filter(function (winner) {
        return !party || partyKey(winner) === party;
      }).map(function (winner) {
        var bit = winner.elected_name_as_published + " · " + partyLabel(winner);
        if (winner.first_preference_votes != null) {
          bit += " · first preferences " + winner.first_preference_votes;
        }
        if (winner.votes_after_distribution != null) {
          bit += " · votes after distribution " + winner.votes_after_distribution;
        }
        return bit;
      });
      btn.appendChild(el("strong", null, seat.district));
      btn.appendChild(document.createTextNode(" — " + lines.join("; ")));
      if (selected === seat.district) btn.setAttribute("aria-current", "true");
      btn.addEventListener("click", function () {
        select(seat.district, true);
      });
      li.appendChild(btn);
      frag.appendChild(li);
    });
    els.list.replaceChildren(frag);
  }

  function renderMap() {
    var defs = document.createElementNS(SVG_NS, "defs");
    addPatterns(defs);
    var g = document.createElementNS(SVG_NS, "g");
    g.setAttribute("class", "historic-seats");
    boundaries.features.forEach(function (f) {
      var seat = byArea[f.name];
      var p = document.createElementNS(SVG_NS, "path");
      p.setAttribute("d", f.d);
      p.setAttribute("class", "seat historic-seat");
      p.dataset.name = f.name;
      var party = seat ? singleParty(seat) : "";
      p.dataset.party = party;
      var pattern = party && patternForParty[party];
      if (pattern) p.style.fill = "url(#" + pattern + ")";
      var t = document.createElementNS(SVG_NS, "title");
      t.textContent = seat
        ? f.name + " — " + winnersOf(seat).map(function (w) {
          return w.elected_name_as_published;
        }).join(", ")
        : f.name;
      p.appendChild(t);
      g.appendChild(p);
    });
    var title = els.svg.querySelector("title");
    els.svg.replaceChildren(title, defs, g);
  }

  function applyFilter() {
    var party = els.filter.value;
    renderList();
    if (!results || !boundaries) return;
    els.svg.querySelectorAll("path.historic-seat").forEach(function (p) {
      var seat = byArea[p.dataset.name];
      var match = seatMatches(seat || { winners: [] }, party);
      p.classList.toggle("is-dim", !!party && !match);
      p.classList.toggle("is-match", !!party && match);
    });
  }

  function select(name, fromList) {
    var seat = byArea[name];
    if (!seat) {
      selected = null;
      els.detail.hidden = true;
      return;
    }
    selected = name;
    els.list.querySelectorAll("button.historic-winner-btn").forEach(function (btn) {
      if (btn.dataset.name === name) btn.setAttribute("aria-current", "true");
      else btn.removeAttribute("aria-current");
    });
    if (boundaries) {
      els.svg.querySelectorAll("path.historic-seat").forEach(function (p) {
        p.classList.toggle("is-selected", p.dataset.name === name);
      });
    }
    els.detail.hidden = false;
    els.detail.replaceChildren();
    els.detail.appendChild(el("h3", null, name));
    winnersOf(seat).forEach(function (winner) {
      var p = el("p", null, winner.elected_name_as_published + " · " + partyLabel(winner));
      els.detail.appendChild(p);
      if (winner.first_preference_votes != null || winner.votes_after_distribution != null) {
        var votes = [];
        if (winner.first_preference_votes != null) {
          votes.push("first preferences " + winner.first_preference_votes);
        }
        if (winner.votes_after_distribution != null) {
          votes.push("votes after distribution " + winner.votes_after_distribution);
        }
        els.detail.appendChild(el("p", "historic-meta", votes.join(" · ")));
      }
      if (winner.election_event) {
        els.detail.appendChild(el(
          "p",
          "historic-meta",
          "Election: " + winner.election_event + " " + (winner.election_date || "")
        ));
      }
      if (winner.note) els.detail.appendChild(el("p", "historic-note", winner.note));
      var src = el("p", "map-credit");
      src.appendChild(document.createTextNode("Source: "));
      var a = el("a", null, winner.source || results.source);
      a.href = winner.source_url || results.source_url;
      a.rel = "noopener noreferrer";
      src.appendChild(a);
      els.detail.appendChild(src);
    });

    if (fromList && boundaries) {
      var feat = boundaries.features.find(function (f) { return f.name === name; });
      if (feat && feat.bbox) {
        var b = feat.bbox;
        var w = b[2] - b[0], h = b[3] - b[1];
        setViewBox([b[0] - w * 0.4, b[1] - h * 0.4, w * 1.8, h * 1.8]);
      }
    }
    if (fromList) {
      setStatus("Showing " + name + ".");
      els.detail.scrollIntoView({ block: "nearest" });
      els.detail.focus({ preventScroll: true });
    }
  }

  function renderCredit() {
    els.credit.replaceChildren();
    els.credit.appendChild(document.createTextNode(
      "Results: " + results.credit + ", " + results.licence + ". "
    ));
    var a = el("a", null, results.source);
    a.href = results.source_url;
    a.rel = "noopener noreferrer";
    els.credit.appendChild(a);
    els.credit.appendChild(document.createTextNode(". "));
    if (results.boundaries && results.boundaries.credit) {
      els.credit.appendChild(document.createTextNode(results.boundaries.credit + " "));
    } else if (results.boundaries_note) {
      els.credit.appendChild(document.createTextNode(results.boundaries_note + " "));
    }
    els.credit.appendChild(document.createTextNode("Data as of fetch " + results.fetched_at + "."));
  }

  function renderGaps() {
    var frag = document.createDocumentFragment();
    (catalog.gaps || []).forEach(function (gap) {
      var li = document.createElement("li");
      li.textContent = labelParliament(gap.parliament) + ": " + gap.gap;
      frag.appendChild(li);
    });
    els.gaps.replaceChildren(frag);
  }

  var loadSeq = 0;

  function clearShownElection(entry) {
    results = null;
    boundaries = null;
    byArea = {};
    patternForParty = {};
    selected = null;
    els.title.textContent = (entry && entry.title) || "Choose an election";
    els.lede.textContent = "Loading historic results…";
    els.detail.hidden = true;
    els.detail.replaceChildren();
    els.list.replaceChildren();
    els.legend.replaceChildren();
    els.filter.replaceChildren();
    var all = document.createElement("option");
    all.value = "";
    all.textContent = "All parties";
    els.filter.appendChild(all);
    els.filter.disabled = true;
    els.mapSection.hidden = true;
    els.svg.replaceChildren(els.svgTitle);
    els.credit.replaceChildren();
  }

  function showElection() {
    var id = els.election.value;
    var entry = catalog.elections.find(function (row) { return row.id === id; });
    if (!entry) {
      setStatus("No stored election for that choice.");
      return;
    }
    var seq = ++loadSeq;
    setStatus("Loading historic results…");
    clearShownElection(entry);
    fetch(entry.file).then(function (r) {
      if (!r.ok) throw new Error("Could not load " + entry.file);
      return r.json();
    }).then(function (doc) {
      if (seq !== loadSeq) return null;
      results = doc;
      results.seats.forEach(function (s) { byArea[s.district] = s; });
      els.title.textContent = doc.title;
      var lede = "Election day " + doc.election_date + ".";
      if (doc.election_date_note) lede += " " + doc.election_date_note;
      if (doc.boundaries && doc.boundaries.file) {
        lede += " A map is shown because boundaries for this election are stored.";
      } else {
        lede += " " + (doc.boundaries_note || "List only. No matching boundary file is stored for this election.");
      }
      els.lede.textContent = lede;
      renderLegend();
      renderList();
      renderCredit();
      els.filter.disabled = false;
      if (!(doc.boundaries && doc.boundaries.file)) {
        els.mapSection.hidden = true;
        els.svg.replaceChildren(els.svgTitle);
        setStatus("");
        return null;
      }
      return fetch(doc.boundaries.file).then(function (r) {
        if (!r.ok) throw new Error("Could not load " + doc.boundaries.file);
        return r.json();
      }).then(function (geo) {
        if (seq !== loadSeq) return;
        boundaries = geo;
        els.mapSection.hidden = false;
        els.svgTitle.textContent = doc.title + " winners";
        fullViewBox = geo.viewBox.slice();
        setViewBox(fullViewBox);
        renderMap();
        applyFilter();
        setStatus("");
      });
    }).catch(function (err) {
      if (seq !== loadSeq) return;
      els.title.textContent = (results && results.title) || entry.title;
      if (results) {
        var lede = "Election day " + results.election_date + ".";
        if (results.election_date_note) lede += " " + results.election_date_note;
        lede += " The map could not be loaded. The winners list is shown.";
        els.lede.textContent = lede;
        els.mapSection.hidden = true;
        els.svg.replaceChildren(els.svgTitle);
      } else {
        els.lede.textContent = "These results could not be loaded. The winners list is left blank.";
      }
      setStatus(String(err.message || err));
    });
  }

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
      gesture = {
        vb: viewBox.slice(),
        x: (a.x + b.x) / 2,
        y: (a.y + b.y) / 2,
        dist: Math.hypot(a.x - b.x, a.y - b.y),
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
      viewBox = gesture.vb.slice();
      zoomAround(cx, cy, gesture.dist / dist);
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
  els.parliament.addEventListener("change", function () {
    syncPickers("parliament");
    showElection();
  });
  els.house.addEventListener("change", function () {
    syncPickers("house");
    showElection();
  });
  els.election.addEventListener("change", function () {
    showElection();
  });

  setStatus("Loading election list…");
  fetch(CATALOG_URL).then(function (r) {
    if (!r.ok) throw new Error("Could not load " + CATALOG_URL);
    return r.json();
  }).then(function (doc) {
    catalog = doc;
    syncPickers("init");
    renderGaps();
    showElection();
  }).catch(function (err) {
    setStatus(String(err.message || err));
  });
})();

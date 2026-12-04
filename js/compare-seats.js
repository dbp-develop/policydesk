/* The Policy Desk AU: Compare seats (side-by-side electorates). Vanilla JS. AGPL-3.0. */
(function () {
  "use strict";

  var MEMBERS_URL = {
    federal: "data/federal/members.json",
    vic: "data/members.json",
    nsw: "data/nsw/members.json",
    qld: "data/qld/members.json",
    wa: "data/wa/members.json",
    sa: "data/sa/members.json",
    tas: "data/tas/members.json",
    act: "data/act/members.json",
    nt: "data/nt/members.json"
  };

  var PARL = {
    vic: {
      label: "Victoria",
      unicameral: false,
      chamber: { lower: "Legislative Assembly", upper: "Legislative Council" },
      vacancyChamber: { Assembly: "lower", Council: "upper", lower: "lower", upper: "upper" }
    },
    federal: {
      label: "Federal",
      unicameral: false,
      chamber: { lower: "House of Representatives", upper: "Senate" },
      vacancyChamber: { House: "lower", Senate: "upper", lower: "lower", upper: "upper" }
    },
    nsw: {
      label: "New South Wales",
      unicameral: false,
      chamber: { lower: "Legislative Assembly", upper: "Legislative Council" },
      vacancyChamber: { Assembly: "lower", Council: "upper", lower: "lower", upper: "upper" }
    },
    qld: {
      label: "Queensland",
      unicameral: true,
      chamber: { lower: "Legislative Assembly", upper: "Legislative Assembly" },
      vacancyChamber: { Assembly: "lower", lower: "lower" }
    },
    wa: {
      label: "Western Australia",
      unicameral: false,
      chamber: { lower: "Legislative Assembly", upper: "Legislative Council" },
      vacancyChamber: { Assembly: "lower", Council: "upper", lower: "lower", upper: "upper" }
    },
    sa: {
      label: "South Australia",
      unicameral: false,
      chamber: { lower: "House of Assembly", upper: "Legislative Council" },
      vacancyChamber: { Assembly: "lower", Council: "upper", lower: "lower", upper: "upper" }
    },
    tas: {
      label: "Tasmania",
      unicameral: false,
      chamber: { lower: "House of Assembly", upper: "Legislative Council" },
      vacancyChamber: { Assembly: "lower", Council: "upper", lower: "lower", upper: "upper" }
    },
    act: {
      label: "Australian Capital Territory",
      unicameral: true,
      chamber: { lower: "Legislative Assembly", upper: "Legislative Assembly" },
      vacancyChamber: { Assembly: "lower", lower: "lower" }
    },
    nt: {
      label: "Northern Territory",
      unicameral: true,
      chamber: { lower: "Legislative Assembly", upper: "Legislative Assembly" },
      vacancyChamber: { Assembly: "lower", lower: "lower" }
    }
  };

  var collator = new Intl.Collator("en-AU", { sensitivity: "base" });
  var membersCache = {};
  var sides = { a: null, b: null };

  function fold(s) {
    return String(s || "")
      .toLowerCase()
      .replace(/[’`']/g, "'")
      .replace(/\s+/g, " ")
      .trim();
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function seatOf(m) {
    return m.chamber === "lower" ? m.electorate : m.region;
  }

  function vacancySeat(v, chamberKey) {
    return chamberKey === "lower" ? v.electorate : v.region;
  }

  function loadMembers(parliament) {
    if (membersCache[parliament]) return Promise.resolve(membersCache[parliament]);
    var url = MEMBERS_URL[parliament];
    if (!url) return Promise.reject(new Error("Unknown parliament " + parliament));
    return fetch(url, { cache: "no-cache" })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (doc) {
        membersCache[parliament] = doc;
        return doc;
      });
  }

  function seatsForChamber(doc, chamber) {
    var names = {};
    (doc.members || []).forEach(function (m) {
      if (m.chamber !== chamber) return;
      var seat = seatOf(m);
      if (seat) names[seat] = true;
    });
    var cfg = PARL[doc.parliament] || {};
    (doc.vacancies || []).forEach(function (v) {
      var ch = (cfg.vacancyChamber && cfg.vacancyChamber[v.chamber]) || v.chamber;
      if (ch !== chamber) return;
      var seat = vacancySeat(v, chamber);
      if (seat) names[seat] = true;
    });
    return Object.keys(names).sort(collator.compare);
  }

  function membersForSeat(doc, chamber, seatName) {
    var want = fold(seatName);
    var cfg = PARL[doc.parliament] || {};
    var people = (doc.members || []).filter(function (m) {
      return m.chamber === chamber && fold(seatOf(m)) === want;
    }).sort(function (a, b) {
      return collator.compare(a.name || "", b.name || "");
    });
    var vacant = (doc.vacancies || []).filter(function (v) {
      var ch = (cfg.vacancyChamber && cfg.vacancyChamber[v.chamber]) || v.chamber;
      return ch === chamber && fold(vacancySeat(v, chamber)) === want;
    });
    return { members: people, vacancies: vacant };
  }

  function bindSide(letter) {
    var parliamentEl = document.getElementById("compare-parliament-" + letter);
    var chamberEl = document.getElementById("compare-chamber-" + letter);
    var seatEl = document.getElementById("compare-seat-" + letter);
    if (!parliamentEl || !chamberEl || !seatEl) return null;
    return {
      letter: letter,
      parliamentEl: parliamentEl,
      chamberEl: chamberEl,
      seatEl: seatEl,
      loadToken: 0,
      loading: false
    };
  }

  sides.a = bindSide("a");
  sides.b = bindSide("b");
  var statusEl = document.getElementById("compare-seats-status");
  var resultsEl = document.getElementById("compare-seats-results");
  if (!sides.a || !sides.b || !statusEl || !resultsEl) return;

  function setStatus(msg, isError) {
    statusEl.textContent = msg || "";
    statusEl.classList.toggle("is-error", !!isError);
  }

  function syncChamberOptions(side) {
    var key = side.parliamentEl.value;
    var cfg = PARL[key];
    var unicameral = !!(cfg && cfg.unicameral);
    var lowerLabel = (cfg && cfg.chamber.lower) || "Lower house";
    var upperLabel = (cfg && cfg.chamber.upper) || "Upper house";

    side.chamberEl.replaceChildren();
    var lowerOpt = el("option", null, lowerLabel);
    lowerOpt.value = "lower";
    side.chamberEl.appendChild(lowerOpt);

    if (!unicameral) {
      var upperOpt = el("option", null, upperLabel);
      upperOpt.value = "upper";
      side.chamberEl.appendChild(upperOpt);
    }

    side.chamberEl.value = "lower";
    side.chamberEl.disabled = unicameral;
  }

  function placeholderOption(text) {
    var opt = el("option", null, text || "Choose a seat");
    // Browsers default option value to the label text; keep the placeholder empty.
    opt.value = "";
    return opt;
  }

  function firstSeatValue(seatEl) {
    for (var i = 0; i < seatEl.options.length; i++) {
      if (seatEl.options[i].value) return seatEl.options[i].value;
    }
    return "";
  }

  function resetSeatSelect(side, placeholder) {
    side.seatEl.replaceChildren(placeholderOption(placeholder || "Choose a seat"));
    side.seatEl.value = "";
    side.seatEl.disabled = true;
  }

  function fillSeatSelect(side, seats) {
    side.seatEl.replaceChildren(placeholderOption("Choose a seat"));
    seats.forEach(function (name) {
      var opt = el("option", null, name);
      opt.value = name;
      side.seatEl.appendChild(opt);
    });
    side.seatEl.disabled = !seats.length;
    side.seatEl.value = "";
  }

  function anySideLoading() {
    return !!(sides.a.loading || sides.b.loading);
  }

  function refreshSeatList(side) {
    var parliament = side.parliamentEl.value;
    var chamber = side.chamberEl.value || "lower";
    var token = ++side.loadToken;
    side.loading = true;
    resetSeatSelect(side, "Loading seats…");
    setStatus("Loading seats…");
    // Keep the loading/error status; do not let the other side overwrite it.
    renderCompare({ preserveStatus: true });

    return loadMembers(parliament)
      .then(function (doc) {
        if (token !== side.loadToken) return token;
        side.loading = false;
        var seats = seatsForChamber(doc, chamber);
        fillSeatSelect(side, seats);
        if (!seats.length) {
          setStatus("No seats found for that chamber.", true);
          renderCompare({ preserveStatus: true });
        } else if (anySideLoading()) {
          // Other side still loading — keep the loading line.
          setStatus("Loading seats…");
          renderCompare({ preserveStatus: true });
        } else {
          // Menus filled; clear leftover "Loading seats…" even if both selects are empty.
          setStatus("");
          renderCompare();
        }
        return token;
      })
      .catch(function () {
        if (token !== side.loadToken) return token;
        side.loading = false;
        resetSeatSelect(side, "Choose a seat");
        setStatus("Sorry, member data could not be loaded.", true);
        renderCompare({ preserveStatus: true });
        return token;
      });
  }

  function renderPanel(side, title) {
    var panel = el("article", "compare-seat-panel");
    panel.appendChild(el("h3", null, title));

    var parliament = side.parliamentEl.value;
    var chamber = side.chamberEl.value || "lower";
    var seatName = side.seatEl.value;
    var cfg = PARL[parliament];
    var chamberName = (cfg && cfg.chamber[chamber]) || chamber;

    if (!seatName) {
      panel.appendChild(el("p", "compare-seat-empty", "Choose a seat to compare."));
      return panel;
    }

    var doc = membersCache[parliament];
    if (!doc) {
      panel.appendChild(el("p", "compare-seat-empty", "Loading…"));
      return panel;
    }

    panel.appendChild(el("p", "compare-seat-meta", (cfg && cfg.label) || parliament));
    panel.appendChild(el("p", "compare-seat-name", seatName));
    panel.appendChild(el("p", "compare-seat-chamber", chamberName));

    var found = membersForSeat(doc, chamber, seatName);
    if (found.vacancies.length && !found.members.length) {
      found.vacancies.forEach(function (v) {
        var p = el("p", "compare-seat-member");
        p.appendChild(el("strong", null, "Vacant seat"));
        if (v.reason) {
          p.appendChild(document.createTextNode(" — " + v.reason));
        }
        panel.appendChild(p);
      });
    } else if (!found.members.length) {
      panel.appendChild(el("p", "compare-seat-empty", "Sitting member not found in our directory."));
    } else {
      found.members.forEach(function (m) {
        var block = el("div", "compare-seat-person");
        var p = el("p", "compare-seat-member");
        p.appendChild(el("strong", null, m.name));
        block.appendChild(p);
        if (m.party) {
          block.appendChild(el("p", "compare-seat-party", m.party));
        }
        block.appendChild(el("p", "compare-seat-role", chamberName));
        if (m.official_url && /^https:\/\//.test(m.official_url)) {
          var a = el("a", "compare-seat-profile", "Official website");
          a.href = m.official_url;
          a.rel = "noopener noreferrer";
          a.appendChild(el("span", "visually-hidden", " for " + m.name));
          block.appendChild(a);
        }
        panel.appendChild(block);
      });
      if (found.vacancies.length) {
        found.vacancies.forEach(function (v) {
          var p = el("p", "compare-seat-member");
          p.appendChild(el("strong", null, "Also vacant"));
          if (v.reason) {
            p.appendChild(document.createTextNode(" — " + v.reason));
          }
          panel.appendChild(p);
        });
      }
    }

    var openBtn = el("button", "btn btn-small compare-seat-open", "Show in directory");
    openBtn.type = "button";
    openBtn.addEventListener("click", function () {
      if (window.PolicyDeskAU && typeof window.PolicyDeskAU.focusSeat === "function") {
        window.PolicyDeskAU.focusSeat(parliament, seatName, chamber);
      }
    });
    panel.appendChild(openBtn);
    return panel;
  }

  function renderCompare(opts) {
    opts = opts || {};
    var aSeat = sides.a.seatEl.value;
    var bSeat = sides.b.seatEl.value;
    if (!aSeat && !bSeat) {
      resultsEl.hidden = true;
      resultsEl.replaceChildren();
      // Successful fills call here without preserveStatus — drop leftover loading text.
      if (!opts.preserveStatus) setStatus("");
      return;
    }
    resultsEl.replaceChildren();
    var row = el("div", "compare-seats-panels");
    row.appendChild(renderPanel(sides.a, "Seat A"));
    row.appendChild(renderPanel(sides.b, "Seat B"));
    resultsEl.appendChild(row);
    resultsEl.hidden = false;

    if (opts.preserveStatus) return;

    if (aSeat && bSeat) {
      setStatus("Comparing " + aSeat + " and " + bSeat + ".");
    } else {
      setStatus("Choose a seat on the other side to finish the comparison.");
    }
  }

  function onParliamentChange(side) {
    syncChamberOptions(side);
    refreshSeatList(side);
  }

  function onChamberChange(side) {
    refreshSeatList(side);
  }

  ["a", "b"].forEach(function (letter) {
    var side = sides[letter];
    side.parliamentEl.addEventListener("change", function () {
      onParliamentChange(side);
    });
    side.chamberEl.addEventListener("change", function () {
      onChamberChange(side);
    });
    side.seatEl.addEventListener("change", function () {
      renderCompare();
    });
  });

  // Default: Vic lower on both sides, different starter seats once lists load.
  syncChamberOptions(sides.a);
  syncChamberOptions(sides.b);
  sides.b.parliamentEl.value = "federal";
  syncChamberOptions(sides.b);

  Promise.all([refreshSeatList(sides.a), refreshSeatList(sides.b)]).then(function (tokens) {
    // Only apply starter seats if neither side has been superseded by a newer load.
    if (tokens[0] !== sides.a.loadToken || tokens[1] !== sides.b.loadToken) {
      // Starters aborted; clear a stuck loading line once no side is still in flight.
      if (!anySideLoading() && statusEl.textContent === "Loading seats…") {
        setStatus("");
        renderCompare();
      }
      return;
    }

    // Suggest a useful first pair once both lists are ready (owner can change).
    if (!sides.a.seatEl.value) {
      var aFirst = firstSeatValue(sides.a.seatEl);
      if (aFirst) sides.a.seatEl.value = aFirst;
    }
    if (!sides.b.seatEl.value) {
      // Prefer a recognisable federal division if present.
      var prefer = "Melbourne";
      var seatOpts = Array.prototype.slice.call(sides.b.seatEl.options);
      var match = seatOpts.find(function (o) {
        return o.value && fold(o.value) === fold(prefer);
      });
      sides.b.seatEl.value = match ? match.value : firstSeatValue(sides.b.seatEl);
    }
    renderCompare();
  });
})();



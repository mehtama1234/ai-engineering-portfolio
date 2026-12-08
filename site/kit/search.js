/* Zero-CDN, Zero-Dependency Accessible Cmd+K Search Modal for AI Jobs Portfolio.
 * Uses only site/kit/tokens.css custom properties for automatic light/dark mode parity.
 * Triggers: Cmd+K, Ctrl+K, '/', #cmdk-trigger, [data-search-trigger].
 * Public API: window.AIPortfolioSearch = { open, close, toggle, search }.
 */
(function (global) {
  "use strict";

  var INDEX_URL = "assets/search-index.json";
  var MAX_RESULTS = 15;

  var CATEGORIES = [
    { key: "all", label: "All" },
    { key: "page", label: "Pages" },
    { key: "package", label: "Packages" },
    { key: "chapter", label: "Chapters" },
    { key: "lab", label: "Labs" },
    { key: "product", label: "Products" },
    { key: "war_room", label: "War Room" },
    { key: "design_studio", label: "Design Studio" },
    { key: "agent_dag", label: "Agent DAGs" }
  ];

  var DEFAULT_PAGE_IDS = [
    "page:quickstart",
    "page:roofline",
    "page:rollout-lab",
    "page:control-plane",
    "page:redteam",
    "page:agent-debugger",
    "page:arena",
    "page:design-studio",
    "page:war-room",
    "page:compliance",
    "page:briefings",
    "page:lab-studio",
    "page:products",
    "page:packages",
    "page:passport"
  ];

  var cachedIndex = null;
  var loadPromise = null;
  var loadFailed = false;
  var isOpen = false;
  var activeCategory = "all";
  var activeIdx = 0;
  var currentResults = [];
  var lastFocused = null;
  var els = null;

  function norm(str) {
    return String(str || "").toLowerCase().trim();
  }

  function isSubsequence(needle, haystack) {
    if (!needle || !haystack) return false;
    var i = 0;
    var j = 0;
    while (i < needle.length && j < haystack.length) {
      if (needle.charCodeAt(i) === haystack.charCodeAt(j)) {
        i += 1;
      }
      j += 1;
    }
    return i === needle.length;
  }

  function fuzzyScore(needle, haystack) {
    if (!needle || !haystack) return 0;
    var i = 0;
    var j = 0;
    var consecutive = 0;
    var bonus = 0;
    while (i < needle.length && j < haystack.length) {
      if (needle.charCodeAt(i) === haystack.charCodeAt(j)) {
        consecutive += 1;
        bonus += consecutive * 3;
        if (j === 0 || haystack.charAt(j - 1) === " " || haystack.charAt(j - 1) === "-" || haystack.charAt(j - 1) === "_") {
          bonus += 6;
        }
        i += 1;
      } else {
        consecutive = 0;
      }
      j += 1;
    }
    if (i !== needle.length) return 0;
    var compactness = Math.max(0, 30 - Math.floor((haystack.length - needle.length) / 3));
    return 15 + bonus + compactness;
  }

  function scoreItem(item, rawQuery) {
    if (!item || typeof item !== "object") return 0;
    var q = norm(rawQuery);
    if (!q) return 1;
    if (!q.replace(/[\s\-_]+/g, "")) return 0;

    var title = norm(item.title);
    var id = norm(item.id);
    var idShort = id.indexOf(":") >= 0 ? id.slice(id.indexOf(":") + 1) : id;
    var subtitle = norm(item.subtitle);
    var summary = norm(item.summary);
    var href = norm(item.href);
    var tags = Array.isArray(item.tags) ? item.tags.map(norm) : [];
    var keywords = norm(item.keywords);

    var score = 0;

    if (title === q || id === q || idShort === q || href === q || href === q + ".html") {
      score += 1000;
    } else if (title.indexOf(q) === 0 || idShort.indexOf(q) === 0) {
      score += 700;
    } else if (title.indexOf(q) >= 0) {
      score += 500 - Math.min(80, title.indexOf(q));
    }

    for (var t = 0; t < tags.length; t += 1) {
      var tag = tags[t];
      if (tag === q) {
        score += 450;
        break;
      } else if (tag.indexOf(q) === 0) {
        score += 320;
        break;
      } else if (tag.indexOf(q) >= 0) {
        score += 220;
        break;
      }
    }

    if (subtitle.indexOf(q) >= 0) {
      score += 180;
    }
    if (summary.indexOf(q) >= 0) {
      score += 120;
    }
    if (keywords.indexOf(q) >= 0) {
      score += 90;
    }

    // Multi-token AND match boost
    var tokens = q.split(/\s+/).filter(Boolean);
    if (tokens.length > 1) {
      var combined = title + " " + subtitle + " " + summary + " " + tags.join(" ") + " " + keywords;
      var matchedTokens = 0;
      for (var k = 0; k < tokens.length; k += 1) {
        if (combined.indexOf(tokens[k]) >= 0) {
          matchedTokens += 1;
        }
      }
      if (matchedTokens === tokens.length) {
        score += 360 + matchedTokens * 25;
      } else if (matchedTokens > 0) {
        score += matchedTokens * 40;
      }
    }

    // Compact alphanumeric fuzzy subsequence fallback (e.g. "kvcache" -> "kv-cache")
    if (score === 0) {
      var compactQ = q.replace(/[\s\-_]+/g, "");
      if (compactQ.length > 0) {
        var compactTitle = title.replace(/[\s\-_]+/g, "");
        var compactTags = tags.join(" ").replace(/[\s\-_]+/g, "");
        if (compactTitle.indexOf(compactQ) >= 0) {
          score += 260;
        } else if (compactTags.indexOf(compactQ) >= 0) {
          score += 200;
        } else if (isSubsequence(compactQ, compactTitle)) {
          score += fuzzyScore(compactQ, compactTitle);
        } else if (isSubsequence(compactQ, compactTags)) {
          score += Math.floor(fuzzyScore(compactQ, compactTags) * 0.8);
        }
      }
    }

    // Small preference for hub pages on ties
    if (score > 0 && item.category === "page") {
      score += 5;
    }
    return score;
  }

  function searchItems(query, category, itemsOverride) {
    var cat = category || "all";
    var sourceItems = Array.isArray(itemsOverride)
      ? itemsOverride
      : (cachedIndex && Array.isArray(cachedIndex.items) ? cachedIndex.items : []);

    var filtered = cat === "all"
      ? sourceItems
      : sourceItems.filter(function (it) { return it && it.category === cat; });

    var q = norm(query);
    if (!q) {
      if (cat === "all") {
        var byId = {};
        for (var i = 0; i < filtered.length; i += 1) {
          byId[filtered[i].id] = filtered[i];
        }
        var curated = [];
        for (var d = 0; d < DEFAULT_PAGE_IDS.length; d += 1) {
          if (byId[DEFAULT_PAGE_IDS[d]]) {
            curated.push(byId[DEFAULT_PAGE_IDS[d]]);
          }
        }
        if (curated.length > 0) {
          return curated.slice(0, MAX_RESULTS);
        }
      }
      return filtered.slice(0, MAX_RESULTS);
    }

    var scored = [];
    for (var s = 0; s < filtered.length; s += 1) {
      var item = filtered[s];
      var sc = scoreItem(item, q);
      if (sc > 0) {
        scored.push({ item: item, score: sc, idx: s });
      }
    }

    scored.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      return a.idx - b.idx;
    });

    return scored.slice(0, MAX_RESULTS).map(function (entry) { return entry.item; });
  }

  function injectStyles() {
    if (typeof document === "undefined" || document.getElementById("sd-cmdk-style")) return;
    var style = document.createElement("style");
    style.id = "sd-cmdk-style";
    style.textContent = [
      ".sd-cmdk-backdrop{position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,0.52);display:none;align-items:flex-start;justify-content:center;padding:48px 12px 24px;box-sizing:border-box;overflow-x:hidden;}",
      ".sd-cmdk-backdrop.is-open{display:flex;}",
      ".sd-cmdk-dialog{width:min(680px,calc(100vw - 24px));max-width:calc(100vw - 24px);max-height:calc(100vh - 48px);background:var(--paper);color:var(--ink);border:1px solid var(--line-strong);border-radius:var(--radius-research);box-shadow:0 20px 50px rgba(0,0,0,0.34);display:flex;flex-direction:column;overflow:hidden;box-sizing:border-box;font-family:var(--font-body);}",
      ".sd-cmdk-dialog *{box-sizing:border-box;}",
      ".sd-cmdk-head{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid var(--line);background:var(--paper);}",
      ".sd-cmdk-input{flex:1 1 auto;min-width:0;width:100%;border:1px solid var(--line-strong);border-radius:var(--radius-mark);background:var(--page);color:var(--ink);font:400 15px/1.3 var(--font-body);padding:9px 12px;outline:none;}",
      ".sd-cmdk-input:focus{border-color:var(--rust);box-shadow:0 0 0 2px var(--peach-soft);}",
      ".sd-cmdk-input::placeholder{color:var(--muted);opacity:0.9;}",
      ".sd-cmdk-close{flex:0 0 auto;border:1px solid var(--line-strong);background:var(--sand);color:var(--ink);border-radius:var(--radius-mark);padding:7px 10px;font:600 12px/1 var(--font-label);letter-spacing:0.05em;text-transform:uppercase;cursor:pointer;}",
      ".sd-cmdk-close:hover,.sd-cmdk-close:focus-visible{border-color:var(--rust);outline:2px solid var(--focus);outline-offset:1px;}",
      ".sd-cmdk-pills{display:flex;flex-wrap:wrap;gap:6px;padding:10px 14px;border-bottom:1px solid var(--line);background:var(--sand);}",
      ".sd-cmdk-pill{border:1px solid var(--line-strong);background:var(--paper);color:var(--ink);border-radius:var(--radius-pill);padding:4px 10px;font:600 11.5px/1.2 var(--font-label);letter-spacing:0.04em;text-transform:uppercase;cursor:pointer;}",
      ".sd-cmdk-pill:hover{border-color:var(--rust);}",
      ".sd-cmdk-pill.is-active{background:var(--rust);color:var(--on-rust);border-color:var(--rust);}",
      ".sd-cmdk-pill:focus-visible{outline:2px solid var(--focus);outline-offset:1px;}",
      ".sd-cmdk-list{list-style:none;margin:0;padding:8px;overflow-y:auto;overflow-x:hidden;flex:1 1 auto;min-height:120px;max-height:calc(100vh - 240px);background:var(--paper);}",
      ".sd-cmdk-item{display:flex;flex-direction:column;gap:3px;padding:10px 12px;border-radius:var(--radius-mark);border:1px solid transparent;cursor:pointer;text-decoration:none;color:var(--ink);}",
      ".sd-cmdk-item[aria-selected='true'],.sd-cmdk-item:hover{background:var(--sand);border-color:var(--rust);}",
      ".sd-cmdk-item__top{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0;}",
      ".sd-cmdk-item__title{font:600 15px/1.25 var(--font-display);color:var(--ink);overflow-wrap:anywhere;}",
      ".sd-cmdk-item__badge{flex:0 0 auto;background:var(--rust);color:var(--on-rust);border-radius:var(--radius-mark);padding:2px 7px;font:600 10.5px/1.2 var(--font-label);letter-spacing:0.05em;text-transform:uppercase;}",
      ".sd-cmdk-item__sub{font:500 12.5px/1.3 var(--font-label);color:var(--muted);overflow-wrap:anywhere;}",
      ".sd-cmdk-item__sum{font:400 13.5px/1.4 var(--font-body);color:var(--ink);opacity:0.9;overflow-wrap:anywhere;}",
      ".sd-cmdk-status{padding:20px 14px;text-align:center;color:var(--muted);font:400 14px/1.5 var(--font-body);}",
      ".sd-cmdk-foot{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;padding:8px 14px;border-top:1px solid var(--line);background:var(--sand);font:500 11.5px/1.3 var(--font-label);color:var(--muted);}",
      ".sd-cmdk-kbd{display:inline-block;padding:1px 5px;border:1px solid var(--line-strong);border-radius:var(--radius-mark);background:var(--paper);color:var(--ink);font:600 11px/1.2 var(--font-label);}",
      "@media (max-width:640px){.sd-cmdk-backdrop{padding:16px 12px;}.sd-cmdk-dialog{max-height:calc(100vh - 32px);}.sd-cmdk-list{max-height:calc(100vh - 250px);}}"
    ].join("");
    document.head.appendChild(style);
  }

  function ensureModal() {
    if (els || typeof document === "undefined") return els;
    injectStyles();

    var backdrop = document.createElement("div");
    backdrop.id = "sd-cmdk-backdrop";
    backdrop.className = "sd-cmdk-backdrop";

    var dialog = document.createElement("div");
    dialog.className = "sd-cmdk-dialog";
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", "Search AI Engineering Portfolio");

    var head = document.createElement("div");
    head.className = "sd-cmdk-head";

    var input = document.createElement("input");
    input.type = "search";
    input.id = "sd-cmdk-input";
    input.className = "sd-cmdk-input";
    input.placeholder = "Search 50 packages, 10 chapters, 10 labs, 9 products, drills, pages...";
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-expanded", "true");
    input.setAttribute("aria-controls", "sd-cmdk-list");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("autocomplete", "off");
    input.setAttribute("spellcheck", "false");

    var closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "sd-cmdk-close";
    closeBtn.textContent = "Esc";
    closeBtn.setAttribute("aria-label", "Close search");

    head.appendChild(input);
    head.appendChild(closeBtn);

    var pillsWrap = document.createElement("div");
    pillsWrap.className = "sd-cmdk-pills";
    pillsWrap.setAttribute("role", "group");
    pillsWrap.setAttribute("aria-label", "Filter search by category");

    var pillButtons = [];
    for (var i = 0; i < CATEGORIES.length; i += 1) {
      (function (cat) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sd-cmdk-pill" + (cat.key === activeCategory ? " is-active" : "");
        btn.textContent = cat.label;
        btn.setAttribute("data-cat", cat.key);
        btn.setAttribute("aria-pressed", cat.key === activeCategory ? "true" : "false");
        btn.addEventListener("click", function () {
          activeCategory = cat.key;
          activeIdx = 0;
          updatePills();
          renderResults();
          input.focus();
        });
        pillsWrap.appendChild(btn);
        pillButtons.push(btn);
      })(CATEGORIES[i]);
    }

    var list = document.createElement("ul");
    list.id = "sd-cmdk-list";
    list.className = "sd-cmdk-list";
    list.setAttribute("role", "listbox");
    list.setAttribute("aria-label", "Search results");

    var foot = document.createElement("div");
    foot.className = "sd-cmdk-foot";
    var footLeft = document.createElement("span");
    footLeft.id = "sd-cmdk-count";
    footLeft.textContent = "130 indexed items";
    var footRight = document.createElement("span");
    footRight.innerHTML = '<span class="sd-cmdk-kbd">↑</span> <span class="sd-cmdk-kbd">↓</span> navigate · <span class="sd-cmdk-kbd">Enter</span> open · <span class="sd-cmdk-kbd">Esc</span> close';
    foot.appendChild(footLeft);
    foot.appendChild(footRight);

    dialog.appendChild(head);
    dialog.appendChild(pillsWrap);
    dialog.appendChild(list);
    dialog.appendChild(foot);
    backdrop.appendChild(dialog);
    document.body.appendChild(backdrop);

    backdrop.addEventListener("click", function (e) {
      if (e.target === backdrop) {
        closeModal();
      }
    });

    closeBtn.addEventListener("click", function () {
      closeModal();
    });

    input.addEventListener("input", function () {
      activeIdx = 0;
      renderResults();
    });

    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        if (currentResults.length > 0) {
          activeIdx = (activeIdx + 1) % currentResults.length;
          updateActiveOption();
        }
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        if (currentResults.length > 0) {
          activeIdx = (activeIdx - 1 + currentResults.length) % currentResults.length;
          updateActiveOption();
        }
      } else if (e.key === "Enter") {
        if (currentResults.length > 0 && currentResults[activeIdx]) {
          e.preventDefault();
          navigateTo(currentResults[activeIdx]);
        }
      } else if (e.key === "Escape") {
        e.preventDefault();
        closeModal();
      }
    });

    els = {
      backdrop: backdrop,
      dialog: dialog,
      input: input,
      closeBtn: closeBtn,
      pills: pillButtons,
      list: list,
      count: footLeft
    };
    return els;
  }

  function updatePills() {
    if (!els) return;
    for (var i = 0; i < els.pills.length; i += 1) {
      var btn = els.pills[i];
      var isAct = btn.getAttribute("data-cat") === activeCategory;
      if (isAct) {
        btn.classList.add("is-active");
        btn.setAttribute("aria-pressed", "true");
      } else {
        btn.classList.remove("is-active");
        btn.setAttribute("aria-pressed", "false");
      }
    }
  }

  function navigateTo(item) {
    if (!item || typeof item.href !== "string") return;
    if (!/^(?:[A-Za-z0-9_-]+\/)?[A-Za-z0-9._-]+\.html$/.test(item.href) || item.href.indexOf("..") >= 0) return;
    closeModal();
    if (typeof window !== "undefined" && window.location) {
      window.location.href = item.href;
    }
  }

  function updateActiveOption() {
    if (!els) return;
    var nodes = els.list.querySelectorAll("[role='option']");
    var activeId = "";
    for (var i = 0; i < nodes.length; i += 1) {
      var selected = i === activeIdx;
      nodes[i].setAttribute("aria-selected", selected ? "true" : "false");
      if (selected) {
        activeId = nodes[i].id;
        if (typeof nodes[i].scrollIntoView === "function") {
          nodes[i].scrollIntoView({ block: "nearest" });
        }
      }
    }
    if (activeId) {
      els.input.setAttribute("aria-activedescendant", activeId);
    } else {
      els.input.removeAttribute("aria-activedescendant");
    }
  }

  function renderStatus(message) {
    if (!els) return;
    els.list.innerHTML = "";
    var li = document.createElement("li");
    li.className = "sd-cmdk-status";
    li.textContent = message;
    els.list.appendChild(li);
    els.input.removeAttribute("aria-activedescendant");
  }

  function renderResults() {
    if (!els) return;
    if (!cachedIndex) {
      if (loadFailed) {
        renderStatus("Search index unavailable in offline mode. Serve via workbench_server or GitHub Pages.");
        els.count.textContent = "Offline fallback";
      } else {
        renderStatus("Loading search index...");
        els.count.textContent = "Loading...";
      }
      return;
    }

    var q = els.input.value || "";
    currentResults = searchItems(q, activeCategory);
    if (activeIdx >= currentResults.length) {
      activeIdx = 0;
    }

    els.list.innerHTML = "";
    if (currentResults.length === 0) {
      renderStatus('No matching entries for "' + q.trim() + '". Try another term or category.');
      els.count.textContent = "0 results";
      return;
    }

    var totalIndexed = (cachedIndex.counts && cachedIndex.counts.total) || (cachedIndex.items ? cachedIndex.items.length : 0);
    els.count.textContent = currentResults.length + " shown · " + totalIndexed + " indexed";

    for (var i = 0; i < currentResults.length; i += 1) {
      (function (item, index) {
        var li = document.createElement("li");
        li.id = "sd-cmdk-opt-" + index;
        li.className = "sd-cmdk-item";
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", index === activeIdx ? "true" : "false");

        var top = document.createElement("div");
        top.className = "sd-cmdk-item__top";

        var titleEl = document.createElement("span");
        titleEl.className = "sd-cmdk-item__title";
        titleEl.textContent = item.title || item.id;

        var badge = document.createElement("span");
        badge.className = "sd-cmdk-item__badge";
        badge.textContent = item.category_label || item.category || "Item";

        top.appendChild(titleEl);
        top.appendChild(badge);
        li.appendChild(top);

        if (item.subtitle) {
          var sub = document.createElement("div");
          sub.className = "sd-cmdk-item__sub";
          sub.textContent = item.subtitle;
          li.appendChild(sub);
        }

        if (item.summary) {
          var sum = document.createElement("div");
          sum.className = "sd-cmdk-item__sum";
          sum.textContent = item.summary;
          li.appendChild(sum);
        }

        li.addEventListener("mouseenter", function () {
          activeIdx = index;
          updateActiveOption();
        });
        li.addEventListener("click", function () {
          navigateTo(item);
        });

        els.list.appendChild(li);
      })(currentResults[i], i);
    }

    updateActiveOption();
  }

  function loadIndex() {
    if (cachedIndex) {
      return Promise.resolve(cachedIndex);
    }
    if (global.__SEARCH_INDEX__ && Array.isArray(global.__SEARCH_INDEX__.items)) {
      cachedIndex = global.__SEARCH_INDEX__;
      return Promise.resolve(cachedIndex);
    }
    if (loadPromise) {
      return loadPromise;
    }
    if (typeof fetch !== "function") {
      loadFailed = true;
      return Promise.resolve(null);
    }
    loadPromise = fetch(INDEX_URL, { credentials: "same-origin" })
      .then(function (resp) {
        if (!resp || !resp.ok) {
          loadFailed = true;
          return null;
        }
        return resp.json();
      })
      .then(function (data) {
        if (data && Array.isArray(data.items)) {
          cachedIndex = data;
          loadFailed = false;
        } else {
          loadFailed = true;
        }
        return cachedIndex;
      })
      .catch(function () {
        loadFailed = true;
        return null;
      });
    return loadPromise;
  }

  function openModal(initialQuery) {
    if (typeof document === "undefined") return;
    ensureModal();
    if (!isOpen) {
      lastFocused = document.activeElement;
    }
    isOpen = true;
    els.backdrop.classList.add("is-open");
    if (typeof initialQuery === "string") {
      els.input.value = initialQuery;
    }
    activeIdx = 0;
    renderResults();
    els.input.focus();
    loadIndex().then(function () {
      if (isOpen) {
        renderResults();
      }
    });
  }

  function closeModal() {
    if (typeof document === "undefined" || !els) return;
    isOpen = false;
    els.backdrop.classList.remove("is-open");
    if (lastFocused && typeof lastFocused.focus === "function") {
      try {
        lastFocused.focus();
      } catch (_err) {
        // Ignore focus restore errors if element was removed.
      }
    }
    lastFocused = null;
  }

  function toggleModal() {
    if (isOpen) {
      closeModal();
    } else {
      openModal();
    }
  }

  function isEditableTarget(el) {
    if (!el) return false;
    var tag = (el.tagName || "").toUpperCase();
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
    if (el.isContentEditable) return true;
    return false;
  }

  function bindGlobalListeners() {
    if (typeof document === "undefined") return;

    document.addEventListener("keydown", function (e) {
      var key = (e.key || "").toLowerCase();
      if ((e.metaKey || e.ctrlKey) && key === "k") {
        e.preventDefault();
        toggleModal();
        return;
      }
      if (!isOpen && e.key === "/" && !e.metaKey && !e.ctrlKey && !e.altKey) {
        if (!isEditableTarget(document.activeElement)) {
          e.preventDefault();
          openModal();
        }
        return;
      }
      if (isOpen && e.key === "Escape") {
        e.preventDefault();
        closeModal();
      }
    });

    document.addEventListener("click", function (e) {
      var target = e.target;
      if (!target || typeof target.closest !== "function") return;
      var trigger = target.closest("#cmdk-trigger, [data-search-trigger]");
      if (trigger) {
        e.preventDefault();
        openModal();
      }
    });
  }

  bindGlobalListeners();

  global.AIPortfolioSearch = {
    open: openModal,
    close: closeModal,
    toggle: toggleModal,
    search: searchItems,
    scoreItem: scoreItem,
    getIndex: function () { return cachedIndex; }
  };
})(typeof window !== "undefined" ? window : globalThis);

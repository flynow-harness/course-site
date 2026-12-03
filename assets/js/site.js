/* Course site behaviour: nav, progress, TOC spy, quiz, glossary filter, search. */
(function () {
  "use strict";

  var doc = document;
  var STORE_KEY = "aidl-course-progress-v1";
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  doc.documentElement.classList.add("js");

  /* ---------------------------------------------------------------- storage */
  function readProgress() {
    try {
      var raw = localStorage.getItem(STORE_KEY);
      var list = raw ? JSON.parse(raw) : [];
      return Array.isArray(list) ? list : [];
    } catch (err) {
      return [];
    }
  }

  function writeProgress(list) {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify(list));
    } catch (err) {
      /* private mode: keep the UI honest but do not break */
    }
  }

  function syncProgressUI() {
    var done = readProgress();
    var pill = doc.querySelector("[data-progress]");
    if (pill) {
      pill.hidden = false;
      var num = pill.querySelector("[data-progress-num]");
      if (num) num.textContent = String(done.length);
    }
    doc.querySelectorAll("[data-complete]").forEach(function (btn) {
      var id = Number(btn.getAttribute("data-complete"));
      var isDone = done.indexOf(id) !== -1;
      btn.setAttribute("data-done", isDone ? "1" : "0");
      btn.textContent = isDone ? "✓ 已标记学完" : "标记已学完";
      btn.setAttribute("aria-pressed", isDone ? "true" : "false");
    });
  }

  doc.addEventListener("click", function (ev) {
    var btn = ev.target.closest ? ev.target.closest("[data-complete]") : null;
    if (!btn) return;
    var id = Number(btn.getAttribute("data-complete"));
    var done = readProgress();
    var idx = done.indexOf(id);
    if (idx === -1) done.push(id);
    else done.splice(idx, 1);
    writeProgress(done);
    syncProgressUI();
  });

  /* ---------------------------------------------------------------- nav */
  var toggle = doc.querySelector(".nav-toggle");
  if (toggle) {
    toggle.addEventListener("click", function () {
      var open = doc.body.classList.toggle("nav-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.setAttribute("aria-label", open ? "关闭导航" : "打开导航");
    });
  }

  doc.querySelectorAll("[data-drop]").forEach(function (drop) {
    var btn = drop.querySelector(".nav-drop-btn");
    if (!btn) return;
    btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = drop.hasAttribute("data-open");
      doc.querySelectorAll("[data-drop][data-open]").forEach(function (other) {
        other.removeAttribute("data-open");
        var b = other.querySelector(".nav-drop-btn");
        if (b) b.setAttribute("aria-expanded", "false");
      });
      if (!open) {
        drop.setAttribute("data-open", "");
        btn.setAttribute("aria-expanded", "true");
      }
    });
  });

  doc.addEventListener("click", function (ev) {
    if (ev.target.closest && ev.target.closest("[data-drop]")) return;
    doc.querySelectorAll("[data-drop][data-open]").forEach(function (drop) {
      drop.removeAttribute("data-open");
      var b = drop.querySelector(".nav-drop-btn");
      if (b) b.setAttribute("aria-expanded", "false");
    });
  });

  doc.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    doc.querySelectorAll("[data-drop][data-open]").forEach(function (drop) {
      drop.removeAttribute("data-open");
      var b = drop.querySelector(".nav-drop-btn");
      if (b) {
        b.setAttribute("aria-expanded", "false");
        b.focus();
      }
    });
    if (doc.body.classList.contains("nav-open")) {
      doc.body.classList.remove("nav-open");
      if (toggle) toggle.setAttribute("aria-expanded", "false");
    }
  });

  /* ---------------------------------------------------------------- to top */
  var toTop = doc.querySelector("[data-to-top]");
  if (toTop) {
    toTop.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    });
    var onScroll = function () {
      toTop.classList.toggle("is-on", window.scrollY > 900);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  /* ---------------------------------------------------------------- toc spy */
  var sideDetails = doc.querySelector(".side-details");
  if (sideDetails && window.innerWidth <= 1080) sideDetails.removeAttribute("open");

  var tocLinks = Array.prototype.slice.call(doc.querySelectorAll(".side-toc a[href^='#']"));
  if (tocLinks.length && "IntersectionObserver" in window) {
    var map = {};
    var targets = [];
    tocLinks.forEach(function (link) {
      var id = link.getAttribute("href").slice(1);
      var el = doc.getElementById(id);
      if (el) {
        map[id] = link;
        targets.push(el);
      }
    });
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        tocLinks.forEach(function (l) { l.classList.remove("is-current"); });
        var link = map[entry.target.id];
        if (link) link.classList.add("is-current");
      });
    }, { rootMargin: "-88px 0px -62% 0px", threshold: 0 });
    targets.forEach(function (t) { spy.observe(t); });
  }

  /* ---------------------------------------------------------------- lab switcher */
  var chips = Array.prototype.slice.call(doc.querySelectorAll("[data-chip]"));
  var labSections = Array.prototype.slice.call(doc.querySelectorAll(".lab-play"));
  if (chips.length && labSections.length) {
    var chipMap = {};
    chips.forEach(function (a) { chipMap[a.getAttribute("data-chip")] = a; });

    var setActiveChip = function (id) {
      chips.forEach(function (a) { a.classList.remove("is-active"); });
      var chip = chipMap[id];
      if (!chip) return;
      chip.classList.add("is-active");
      var bar = chip.parentElement;
      if (bar && bar.scrollWidth > bar.clientWidth + 8) {
        var left = chip.offsetLeft - bar.clientWidth / 2 + chip.offsetWidth / 2;
        bar.scrollTo({ left: Math.max(0, left), behavior: reduceMotion ? "auto" : "smooth" });
      }
    };

    var headerH = parseInt(window.getComputedStyle(doc.documentElement)
      .getPropertyValue("--header-h"), 10) || 66;
    var syncChip = function () {
      var line = headerH + 118;
      var current = null;
      labSections.forEach(function (sec) {
        if (sec.getBoundingClientRect().top <= line) current = sec;
      });
      setActiveChip(current ? current.getAttribute("data-lab") : null);
    };

    var lastSync = 0;
    var onLabScroll = function () {
      var now = Date.now();
      if (now - lastSync < 50) return;
      lastSync = now;
      syncChip();
    };
    window.addEventListener("scroll", onLabScroll, { passive: true });
    window.addEventListener("resize", syncChip);
    window.addEventListener("hashchange", syncChip);
    syncChip();
  }

  /* ---------------------------------------------------------------- reveal */
  if (!reduceMotion && "IntersectionObserver" in window) {
    var revealables = doc.querySelectorAll(".lesson, .band-head, .module-card, .syl-mod");
    var ro = new IntersectionObserver(function (entries, obs) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-in");
          obs.unobserve(entry.target);
        }
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    revealables.forEach(function (el) {
      el.classList.add("reveal");
      ro.observe(el);
    });
  }

  /* ---------------------------------------------------------------- glossary */
  var glossInput = doc.getElementById("gloss-q");
  if (glossInput) {
    var terms = Array.prototype.slice.call(doc.querySelectorAll(".term"));
    var countEl = doc.querySelector("[data-gloss-count]");
    var emptyEl = doc.querySelector("[data-empty]");
    var groups = Array.prototype.slice.call(doc.querySelectorAll(".gloss-group"));
    var filter = function () {
      var q = glossInput.value.trim().toLowerCase();
      var shown = 0;
      terms.forEach(function (term) {
        var text = term.textContent.toLowerCase();
        var hit = !q || text.indexOf(q) !== -1;
        term.hidden = !hit;
        if (hit) shown++;
      });
      groups.forEach(function (group) {
        var visible = group.querySelectorAll(".term:not([hidden])").length;
        group.hidden = visible === 0;
      });
      if (countEl) countEl.textContent = q ? "命中 " + shown + " / " + terms.length : "共 " + terms.length + " 个术语";
      if (emptyEl) emptyEl.hidden = shown !== 0;
    };
    glossInput.addEventListener("input", filter);
    filter();
  }

  /* ---------------------------------------------------------------- quiz */
  var quizWrap = doc.querySelector(".quiz-wrap");
  if (quizWrap) {
    var scoreEl = doc.querySelector("[data-score]");
    var answered = new Set();
    var correct = 0;
    var updateScore = function () {
      if (scoreEl) scoreEl.textContent = String(correct);
    };
    var answer = function (item, btn) {
      if (item.dataset.answered) return;
      item.dataset.answered = "1";
      var ok = btn.getAttribute("data-ok") === "1";
      item.querySelectorAll(".q-opt").forEach(function (opt) {
        opt.disabled = true;
        if (opt.getAttribute("data-ok") === "1") opt.classList.add("is-ok");
      });
      if (!ok) btn.classList.add("is-bad");
      var exp = item.querySelector(".q-exp");
      if (exp) exp.hidden = false;
      if (ok) correct++;
      answered.add(item);
      updateScore();
    };
    quizWrap.addEventListener("click", function (ev) {
      var btn = ev.target.closest ? ev.target.closest(".q-opt") : null;
      if (!btn) return;
      var item = btn.closest(".q-item");
      if (item) answer(item, btn);
    });

    var reset = doc.querySelector("[data-quiz-reset]");
    if (reset) {
      reset.addEventListener("click", function () {
        quizWrap.querySelectorAll(".q-item").forEach(function (item) {
          delete item.dataset.answered;
          item.querySelectorAll(".q-opt").forEach(function (opt) {
            opt.disabled = false;
            opt.classList.remove("is-ok", "is-bad");
          });
          var exp = item.querySelector(".q-exp");
          if (exp) exp.hidden = true;
        });
        answered.clear();
        correct = 0;
        updateScore();
        window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
      });
    }

    var params = new URLSearchParams(window.location.search);
    var modParam = params.get("m");
    if (modParam) {
      var group = quizWrap.querySelector('[data-group="' + modParam + '"]');
      if (group) {
        group.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
        group.querySelectorAll(".q-item").forEach(function (item) {
          item.style.borderColor = "var(--green-line)";
        });
      }
    }
  }

  /* ---------------------------------------------------------------- search */
  var searchInput = doc.getElementById("q");
  var resultWrap = doc.querySelector("[data-results]");
  if (searchInput && resultWrap && window.SEARCH_INDEX) {
    var index = window.SEARCH_INDEX;
    var hint = doc.querySelector("[data-search-hint]");
    var PAGE_NAMES = {
      1: "模块一", 2: "模块二", 3: "模块三", 4: "模块四",
      5: "模块五", 6: "模块六", 7: "模块七", 8: "模块八"
    };
    var escapeHtml = function (s) {
      return String(s).replace(/[&<>"']/g, function (c) {
        return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
      });
    };
    var escapeReg = function (s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); };
    var highlight = function (text, terms) {
      var out = escapeHtml(text);
      terms.forEach(function (t) {
        if (!t) return;
        out = out.replace(new RegExp(escapeReg(escapeHtml(t)), "gi"), function (m) {
          return "<mark>" + m + "</mark>";
        });
      });
      return out;
    };
    var render = function (q) {
      var query = q.trim();
      resultWrap.innerHTML = "";
      if (hint) hint.textContent = "共 " + index.length + " 条内容";
      if (!query) {
        resultWrap.innerHTML = '<p class="sr-empty">输入关键词开始检索：知识点、清单、术语与模板都在索引内。</p>';
        return;
      }
      var terms = query.toLowerCase().split(/\s+/).filter(Boolean);
      var scored = [];
      index.forEach(function (entry) {
        var hay = (entry.t + " " + entry.k + " " + entry.l + " " + entry.x).toLowerCase();
        var score = 0;
        var all = true;
        terms.forEach(function (t) {
          var n = hay.split(t).length - 1;
          if (!n) { all = false; return; }
          score += n;
        });
        if (!all) return;
        if (entry.t.toLowerCase().indexOf(query.toLowerCase()) !== -1) score += 12;
        if (entry.k.toLowerCase().indexOf(query.toLowerCase()) !== -1) score += 4;
        scored.push({ entry: entry, score: score });
      });
      scored.sort(function (a, b) { return b.score - a.score; });
      if (hint) hint.textContent = "命中 " + scored.length + " 条";
      if (!scored.length) {
        resultWrap.innerHTML = '<p class="sr-empty">没有找到相关内容。试试更短的关键词，例如“护栏”“脱敏”“评测”。</p>';
        return;
      }
      var frag = doc.createDocumentFragment();
      scored.slice(0, 60).forEach(function (row) {
        var e = row.entry;
        var a = doc.createElement("a");
        a.className = "sr-item";
        a.href = e.a;
        var prefix = e.p ? PAGE_NAMES[e.p] + " · " : "";
        a.innerHTML =
          '<div class="sr-kicker">' + escapeHtml(prefix + e.k) + "</div>" +
          "<h3>" + highlight(e.t, terms) + "</h3>" +
          "<p>" + highlight(e.l || e.x || "", terms) + "</p>";
        frag.appendChild(a);
      });
      resultWrap.appendChild(frag);
    };
    var initial = new URLSearchParams(window.location.search).get("q") || "";
    if (initial) searchInput.value = initial;
    render(initial);
    var timer = null;
    searchInput.addEventListener("input", function () {
      clearTimeout(timer);
      var val = searchInput.value;
      timer = setTimeout(function () { render(val); }, 90);
    });
    doc.querySelectorAll("[data-suggest]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        searchInput.value = btn.getAttribute("data-suggest");
        render(searchInput.value);
        searchInput.focus();
      });
    });
  }

  /* ---------------------------------------------------------------- copy prompt */
  doc.addEventListener("click", function (ev) {
    var btn = ev.target.closest ? ev.target.closest("[data-copy]") : null;
    if (!btn) return;
    var card = btn.closest(".prompt");
    var pre = card ? card.querySelector(".prompt-body") : null;
    if (!pre) return;
    var text = pre.innerText || pre.textContent || "";
    var markDone = function () {
      btn.textContent = "已复制";
      btn.classList.add("is-copied");
      setTimeout(function () {
        btn.textContent = "复制";
        btn.classList.remove("is-copied");
      }, 1600);
    };
    var selectPrompt = function () {
      try {
        var range = doc.createRange();
        range.selectNodeContents(pre);
        var sel = window.getSelection ? window.getSelection() : null;
        if (!sel) return false;
        sel.removeAllRanges();
        sel.addRange(range);
        btn.textContent = "已选中 · 按 Ctrl+C";
        setTimeout(function () { btn.textContent = "复制"; }, 2600);
        return true;
      } catch (err) {
        return false;
      }
    };
    var fallback = function () {
      var ta = doc.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-1000px";
      doc.body.appendChild(ta);
      ta.select();
      try {
        var ok = doc.execCommand("copy");
        if (ok) markDone(); else selectPrompt();
      } catch (err) {
        selectPrompt();
      }
      doc.body.removeChild(ta);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(markDone, fallback);
    } else {
      fallback();
    }
  });

  syncProgressUI();
})();

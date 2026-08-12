// guide.js -- all interactivity for the standalone Interactive User Guide
// (guide.html). Kept as an external file (not inline <script>) because the
// app's own CSP is `script-src 'self'` with no 'unsafe-inline' -- an
// external same-origin file is allowed, an inline block would be blocked.
// No network calls anywhere in this file; everything is local DOM/CSS work.

(function () {
  'use strict';

  var STORAGE_KEY = 'tp_guide_visited_sections_v1';

  function readVisited() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
    } catch (e) {
      return {};
    }
  }

  function writeVisited(obj) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(obj));
    } catch (e) {
      /* localStorage unavailable (private browsing etc.) -- progress just won't persist */
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    var chapters = Array.prototype.slice.call(document.querySelectorAll('section.chapter[id]'));
    var tocLinks = Array.prototype.slice.call(document.querySelectorAll('.toc a[data-section]'));
    var totalChapters = chapters.length;
    var visited = readVisited();

    // ---- progress bar + visited-section tracking (IntersectionObserver) ----
    var progressFill = document.getElementById('progressFill');
    var progressLabel = document.getElementById('progressLabel');

    function updateProgressLabel() {
      var count = Object.keys(visited).filter(function (k) {
        return visited[k];
      }).length;
      var pct = totalChapters ? Math.round((count / totalChapters) * 100) : 0;
      if (progressFill) progressFill.style.width = pct + '%';
      if (progressLabel) progressLabel.textContent = pct + '% read (' + count + '/' + totalChapters + ' sections)';
    }
    updateProgressLabel();

    if ('IntersectionObserver' in window) {
      var sectionObserver = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            var id = entry.target.id;
            var link = tocLinks.filter(function (a) {
              return a.getAttribute('data-section') === id;
            })[0];

            if (entry.isIntersecting) {
              tocLinks.forEach(function (a) {
                a.classList.remove('active');
              });
              if (link) link.classList.add('active');
            }

            // Mark visited once a section has been scrolled substantially into view.
            if (entry.intersectionRatio > 0.35 && !visited[id]) {
              visited[id] = true;
              writeVisited(visited);
              updateProgressLabel();
            }
          });
        },
        { threshold: [0, 0.35, 0.6], rootMargin: '-10% 0px -60% 0px' }
      );
      chapters.forEach(function (c) {
        sectionObserver.observe(c);
      });

      // Gentle fade-up reveal the first time each chapter scrolls into view.
      var revealObserver = new IntersectionObserver(
        function (entries, obs) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              entry.target.style.transition = 'opacity .5s ease, transform .5s ease';
              entry.target.style.opacity = '1';
              entry.target.style.transform = 'translateY(0)';
              obs.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.05 }
      );
      chapters.forEach(function (c) {
        c.style.opacity = '0';
        c.style.transform = 'translateY(14px)';
        revealObserver.observe(c);
      });
    }

    // ---- sidebar + content search --------------------------------------------
    var tocSearch = document.getElementById('tocSearch');
    var searchables = Array.prototype.slice.call(document.querySelectorAll('[data-searchable]'));

    function clearHighlights(root) {
      var marks = root.querySelectorAll('mark[data-guide-mark]');
      marks.forEach(function (m) {
        var parent = m.parentNode;
        parent.replaceChild(document.createTextNode(m.textContent), m);
        parent.normalize();
      });
    }

    function runSearch(query) {
      query = (query || '').trim().toLowerCase();

      if (!query) {
        tocLinks.forEach(function (a) {
          a.removeAttribute('data-hidden');
        });
        searchables.forEach(function (s) {
          s.removeAttribute('data-hidden');
          clearHighlights(s);
        });
        return;
      }

      searchables.forEach(function (section) {
        var text = section.textContent.toLowerCase();
        var matches = text.indexOf(query) !== -1;
        section.setAttribute('data-hidden', matches ? '0' : '1');

        var link = tocLinks.filter(function (a) {
          return a.getAttribute('data-section') === section.id;
        })[0];
        if (link) link.setAttribute('data-hidden', matches ? '0' : '1');
      });

      // Any TOC link whose own section didn't match the free-text search,
      // but whose label itself matches, should stay visible too.
      tocLinks.forEach(function (a) {
        var label = a.textContent.toLowerCase();
        if (label.indexOf(query) !== -1) a.setAttribute('data-hidden', '0');
      });
    }

    if (tocSearch) {
      tocSearch.addEventListener('input', function () {
        runSearch(tocSearch.value);
      });
    }

    // "/" focuses the search box, like most docs sites.
    document.addEventListener('keydown', function (e) {
      if (e.key === '/' && document.activeElement !== tocSearch && document.activeElement.tagName !== 'INPUT') {
        e.preventDefault();
        if (tocSearch) tocSearch.focus();
      }
    });

    // ---- glossary-only filter --------------------------------------------
    var glossarySearch = document.getElementById('glossarySearch');
    var glossaryTerms = Array.prototype.slice.call(document.querySelectorAll('.gterm'));

    if (glossarySearch) {
      glossarySearch.addEventListener('input', function () {
        var q = glossarySearch.value.trim().toLowerCase();
        glossaryTerms.forEach(function (term) {
          var match = !q || term.textContent.toLowerCase().indexOf(q) !== -1;
          term.style.display = match ? '' : 'none';
        });
      });
    }

    // ---- smooth-scroll for in-page anchor clicks (mockup callouts use location.hash) ----
    // Direct scrollTop assignment on #main rather than target.scrollIntoView(): the
    // page's scrolling region is the nested #main container (not the document), and
    // scrollIntoView's behavior for nested overflow containers is inconsistent across
    // browsers/embeddings -- a plain offsetTop-based scrollTop assignment is more
    // reliable and still animates smoothly via the .main{scroll-behavior:smooth} rule.
    var mainScroller = document.getElementById('main');
    function scrollToHash() {
      var target = document.getElementById(location.hash.slice(1));
      if (!target || !mainScroller) return;
      mainScroller.scrollTop = Math.max(0, target.offsetTop - 24);
    }
    window.addEventListener('hashchange', scrollToHash);
    if (location.hash) scrollToHash();
  });
})();

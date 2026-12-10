/* Pull Up website: the home page's film, top bar and motion.
   Motion runs only when the page head added html.motion (Reduce Motion off);
   the film button and the top bar work either way. */
(function () {
  'use strict';

  window.pullUpHome = true;

  var root = document.documentElement;
  var motion = root.classList.contains('motion');

  function all(selector) {
    return Array.prototype.slice.call(document.querySelectorAll(selector));
  }

  function clamp(value) {
    return value < 0 ? 0 : value > 1 ? 1 : value;
  }

  function onMediaChange(query, handler) {
    if (query.addEventListener) query.addEventListener('change', handler);
    else query.addListener(handler);
  }

  /* ---------- Film: plays muted on a loop while in view; the button pauses it ---------- */

  var film = document.querySelector('[data-film]');
  var filmTop = 0;

  function setupFilm() {
    var video = film.querySelector('video');
    var button = film.querySelector('.film-control');
    var tall = window.matchMedia('(max-width: 734px) and (orientation: portrait)');
    var wantPlay = motion; // With Reduce Motion the film waits for the button
    var inView = false;
    var pageLoaded = document.readyState === 'complete';
    var source = '';

    function load() {
      var next = tall.matches ? 'media/film-tall.mp4' : 'media/film-wide.mp4';
      if (next === source) return;
      source = next;
      film.classList.remove('playing');
      // Start on the frame the still shows, so the switch is seamless
      video.src = next + '#t=6.8';
    }

    function render() {
      button.classList.toggle('is-paused', !wantPlay);
      button.setAttribute('aria-label', wantPlay ? 'Pause the film' : 'Play the film');
    }

    function update() {
      if (wantPlay && inView && pageLoaded) {
        load();
        var playing = video.play();
        if (playing && playing.catch) {
          playing.catch(function (error) {
            // A start cut short by a pause or a new source is normal; only a refusal
            // (Low Power Mode, autoplay turned off) switches to the still and the play button
            if (error && error.name === 'AbortError') return;
            wantPlay = false;
            render();
          });
        }
      } else if (!video.paused) {
        video.pause();
      }
      render();
    }

    video.addEventListener('loadedmetadata', function () {
      if (video.currentTime < 6) video.currentTime = 6.8;
    });

    video.addEventListener('playing', function () {
      film.classList.add('playing');
    });

    button.addEventListener('click', function () {
      wantPlay = !wantPlay;
      pageLoaded = true;
      update();
    });

    if (!pageLoaded) {
      window.addEventListener('load', function () {
        pageLoaded = true;
        update();
      });
    }

    onMediaChange(tall, function () {
      if (!source) return;
      source = '';
      film.classList.remove('playing');
      video.removeAttribute('src');
      video.load();
      update();
    });

    new IntersectionObserver(function (entries) {
      inView = entries[entries.length - 1].isIntersecting;
      update();
    }, { threshold: 0.2 }).observe(film);

    button.hidden = false;
    render();
  }

  if (film && 'IntersectionObserver' in window) setupFilm();

  /* ---------- Top bar: dark over the dark sections ---------- */

  var nav = document.querySelector('.nav');
  var navSections = all('[data-nav]');
  var themeColor = document.querySelector('meta[name="theme-color"]');
  var navTheme = nav ? nav.getAttribute('data-theme') : 'light';

  function updateNav() {
    if (!nav) return;
    var probe = nav.offsetHeight / 2;
    var theme = 'light';
    for (var i = 0; i < navSections.length; i++) {
      var box = navSections[i].getBoundingClientRect();
      if (box.top <= probe && box.bottom > probe) {
        theme = navSections[i].getAttribute('data-nav');
        break;
      }
    }
    if (theme === navTheme) return;
    navTheme = theme;
    nav.setAttribute('data-theme', theme);
    if (themeColor) themeColor.setAttribute('content', theme === 'dark' ? '#000000' : '#ffffff');
  }

  /* ---------- Scroll scenes ---------- */

  var scenes = motion ? all('[data-scene]') : [];
  // Act 1: where in its hold each moment happens (0 = start, 1 = end)
  var ACT1_STEPS = [0.08, 0.28, 0.46, 0.58, 0.7];

  function measure() {
    if (film) filmTop = film.getBoundingClientRect().top + window.pageYOffset;
  }

  function act1(section, box, viewport, enter) {
    // The phone rises as the section comes in
    var rise = clamp((enter - 0.25) / 0.75);
    section.style.setProperty('--rise', (1 - Math.pow(1 - rise, 3)).toFixed(4));

    // Then, while it holds: reminder, lock screen, TikTok, Instagram, YouTube
    var span = box.height - viewport;
    var progress = span > 0 ? clamp(-box.top / span) : 1;
    for (var i = 0; i < ACT1_STEPS.length; i++) {
      section.classList.toggle('s' + (i + 1), progress >= ACT1_STEPS[i]);
    }
  }

  var queued = false;

  function frame() {
    queued = false;
    updateNav();
    if (!motion) return;

    var viewport = window.innerHeight;

    if (film) {
      var range = Math.max(1, filmTop - viewport * 0.1);
      var grow = clamp(window.pageYOffset / range);
      film.style.setProperty('--grow', (1 - (1 - grow) * (1 - grow)).toFixed(4));
    }

    for (var i = 0; i < scenes.length; i++) {
      var section = scenes[i];
      var box = section.getBoundingClientRect();
      if (box.bottom < -viewport || box.top > viewport * 2) continue;
      var enter = clamp((viewport - box.top) / viewport);
      var through = clamp((viewport - box.top) / (viewport + box.height));
      section.style.setProperty('--e', enter.toFixed(4));
      section.style.setProperty('--t', through.toFixed(4));
      if (section.getAttribute('data-scene') === 'act1') act1(section, box, viewport, enter);
    }
  }

  function queue() {
    if (queued) return;
    queued = true;
    window.requestAnimationFrame(frame);
  }

  /* ---------- Things that happen once, as they come into view ---------- */

  function countUp(element) {
    var target = Number(element.getAttribute('data-count'));
    var start = performance.now() + 350;
    var duration = 1400;
    function step(now) {
      var p = clamp((now - start) / duration);
      element.textContent = String(Math.round(target * (1 - Math.pow(1 - p, 3))));
      if (p < 1) window.requestAnimationFrame(step);
    }
    window.requestAnimationFrame(step);
  }

  function buildMonth(month) {
    // Green days of the month widget (row, column), filled in order, faster and faster.
    // Measured on the 1092 x 1146 widget picture: cells 118 px, 142.3 px apart.
    var W = 1092, H = 1146, S = 124;
    var cells = [[1, 0], [1, 1], [1, 2], [1, 4], [1, 5], [2, 0], [2, 1], [2, 2], [2, 4], [2, 5],
      [3, 0], [3, 1], [3, 2], [3, 4], [3, 5], [4, 0], [4, 1], [4, 2], [4, 4]];
    var delay = 500;
    var gap = 240;
    cells.forEach(function (cell) {
      var x = 60 + cell[1] * 142.33 - 3;
      var y = 269 + cell[0] * 142.25 - 3;
      var day = document.createElement('span');
      day.className = 'month-day';
      day.style.left = (x / W * 100) + '%';
      day.style.top = (y / H * 100) + '%';
      day.style.width = (S / W * 100) + '%';
      day.style.height = (S / H * 100) + '%';
      day.style.backgroundPosition = (x / (W - S) * 100) + '% ' + (y / (H - S) * 100) + '%';
      day.style.transitionDelay = Math.round(delay) + 'ms';
      delay += gap;
      gap *= 0.86;
      month.appendChild(day);
    });
  }

  function revealed(element) {
    if (element.classList.contains('card')) {
      window.setTimeout(function () { element.classList.add('done'); }, 1300);
    }
    if (element.classList.contains('box-streak')) {
      var count = element.querySelector('[data-count]');
      if (count) countUp(count);
    }
  }

  if (motion && 'IntersectionObserver' in window) {
    all('[data-count]').forEach(function (element) { element.textContent = '0'; });
    all('[data-month]').forEach(buildMonth);

    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        observer.unobserve(entry.target);
        entry.target.classList.add('in');
        revealed(entry.target);
      });
    }, { rootMargin: '0px 0px -12% 0px' });

    all('[data-reveal]').forEach(function (element) { observer.observe(element); });
  } else if (motion) {
    root.classList.remove('motion');
    motion = false;
  }

  window.addEventListener('scroll', queue, { passive: true });
  window.addEventListener('resize', function () { measure(); queue(); });
  window.addEventListener('load', function () { measure(); queue(); });
  measure();
  frame();
})();

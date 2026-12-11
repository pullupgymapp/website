/* Pull Up website: the home page's steps, film, top bar and motion.
   Motion runs only when the page head added html.motion (Reduce Motion off);
   the film button, the top bar and the cards' edge light work either way. */
(function () {
  'use strict';

  window.pullUpHome = true;

  var root = document.documentElement;
  var motion = root.classList.contains('motion');

  if (motion && !('IntersectionObserver' in window)) {
    root.classList.remove('motion');
    motion = false;
  }

  function all(selector, scope) {
    return Array.prototype.slice.call((scope || document).querySelectorAll(selector));
  }

  function clamp(value) {
    return value < 0 ? 0 : value > 1 ? 1 : value;
  }

  function onMediaChange(query, handler) {
    if (query.addEventListener) query.addEventListener('change', handler);
    else query.addListener(handler);
  }

  /* ---------- The story: the hero's phone rises into the stage as you scroll
     and stays put there, while each step's words and apps (a beat; steps 2
     and 3 share one) scroll up past it, fading in as they come up and out as
     they leave. The phone's screen changes as a step's words reach the
     middle, and each step's bar in the pill fills as you scroll through it ---------- */

  var story = motion ? document.querySelector('[data-story]') : null;
  var stage = story && story.querySelector('.stage');
  var handTrack = story && story.querySelector('.hand-track');
  var tail = story && story.querySelector('.story-tail');
  // What moves: each beat (data-beat is its number), and each reminder with
  // its beat on computers; on phones the reminders sit on the phone's screen,
  // so they stay put with it
  var movers = stage ? all('[data-beat]', stage).map(function (element) {
    return {
      element: element,
      beat: +element.getAttribute('data-beat') - 1,
      staysOnPhones: element.classList.contains('notif-layer')
    };
  }) : [];
  var pill = stage && stage.querySelector('.step-pill');
  var stepLinks = pill ? all('a', pill) : [];
  var bars = pill ? all('.seg-bars i', pill) : []; // one per step, in order
  var phone = window.matchMedia('(max-width: 734px)');
  var LINK_FOR_STEP = [-1, 0, 0, 0, 1, 2]; // the pill part each step lights up
  // In beats of scrolling (--beat in home.css) from where the story starts:
  // where each beat's words sit as in Figma (at the last one the stage lets
  // go, so the story-tail is that many beats and a screen tall), where each
  // step starts and ends, and where the pill's parts take you
  var BEAT_AT = [0.75, 1.75, 2.95, 3.95];
  var STEP_AT = [0, 1.25, 1.85, 2.45, 3.45, 3.95];
  var LINK_AT = [0.75, 2.95, 3.95];
  // How the words move: the share of the scrolling they move with (on phones
  // the hand fills most of the screen, so they only rise a little in the room
  // above it), and in beats from where they sit, where they start coming in,
  // are fully in, start leaving and are gone
  var MOVES = {
    wide: { travel: 1, inStart: 1, inFull: 0.55, outStart: 0.05, outEnd: 0.35 },
    phone: { travel: 0.22, inStart: 0.7, inFull: 0.35, outStart: 0.1, outEnd: 0.35 }
  };
  var start = 0;   // where the story starts: the hero's phone is in place
  var beat = 1;    // one beat of scrolling, in px
  var current = 0; // the step on show; 0 is the hero
  var moverValues = [];
  var barValues = [];

  function measureStory() {
    start = tail.getBoundingClientRect().top + window.pageYOffset;
    beat = Math.max(1, (tail.offsetHeight - stage.offsetHeight) / BEAT_AT[BEAT_AT.length - 1]);
    moverValues = [];
  }

  function setStep(n) {
    if (n === current) return;
    current = n;
    [stage, handTrack].forEach(function (element) {
      element.className = element.className.replace(/\bis-s\d\b/, 'is-s' + n);
    });
    story.classList.toggle('is-on', n > 0);
    story.classList.toggle('is-dark', n >= 1 && n <= 4);
    stepLinks.forEach(function (link, i) {
      if (i === LINK_FOR_STEP[n]) link.setAttribute('aria-current', 'step');
      else link.removeAttribute('aria-current');
    });
    updateFeed();
  }

  function ease(t) {
    return t * t * (3 - 2 * t);
  }

  function updateStory() {
    var y = window.pageYOffset;
    var at = (y - start) / beat; // beats into the story
    var n = 0;
    if (y >= start - 1) {
      n = 1;
      while (n < 5 && at >= STEP_AT[n]) n++;
    }
    setStep(n);
    moveBeats(at);
    fillBars(at);
  }

  // Each beat's words and apps scroll past the phone; the last beat stays where
  // it sits once it's there, and leaves with the stage
  function moveBeats(at) {
    var onPhone = phone.matches;
    var m = onPhone ? MOVES.phone : MOVES.wide;
    var places = BEAT_AT.map(function (spot, i) {
      var d = spot - at; // beats to go until it sits as in Figma
      var last = i === BEAT_AT.length - 1;
      var shown = d >= 0 ? clamp((m.inStart - d) / (m.inStart - m.inFull))
        : last ? 1 : clamp((m.outEnd + d) / (m.outEnd - m.outStart));
      return {
        shift: (d < 0 && last ? 0 : d * beat * m.travel).toFixed(1),
        opacity: ease(shown).toFixed(3)
      };
    });
    movers.forEach(function (mover, k) {
      var place = mover.staysOnPhones && onPhone ? null : places[mover.beat];
      var value = place ? place.shift + ' ' + place.opacity : 'stays';
      if (value === moverValues[k]) return;
      moverValues[k] = value;
      mover.element.style.opacity = place ? place.opacity : '';
      mover.element.style.transform = place ? 'translate3d(0, ' + place.shift + 'px, 0)' : '';
    });
  }

  // Each step's bar in the pill fills as you scroll through the step
  function fillBars(at) {
    bars.forEach(function (bar, i) {
      var value = clamp((at - STEP_AT[i]) / (STEP_AT[i + 1] - STEP_AT[i])).toFixed(3);
      if (value === barValues[i]) return;
      barValues[i] = value;
      bar.style.setProperty('--p', value);
    });
  }

  if (pill) {
    // The pill's parts take you to their part of the story, with its words in place
    pill.addEventListener('click', function (event) {
      var i = stepLinks.indexOf(event.target.closest ? event.target.closest('a') : null);
      if (i < 0) return;
      event.preventDefault();
      window.scrollTo({ top: Math.round(start + LINK_AT[i] * beat), behavior: 'smooth' });
    });
  }

  /* ---------- The feed in the phone: a short loop that plays only at step 1 ---------- */

  var feed = handTrack && handTrack.querySelector('.hs-feed');
  var feedVideo = feed && feed.querySelector('video');
  var feedPause = 0;

  function loadFeed() {
    if (feedVideo.getAttribute('src')) return;
    feedVideo.preload = 'auto';
    feedVideo.src = feedVideo.getAttribute('data-src');
  }

  function updateFeed() {
    if (!feedVideo) return;
    clearTimeout(feedPause);
    if (current === 1) {
      loadFeed();
      var playing = feedVideo.play();
      // Refused (Low Power Mode, autoplay turned off): the still stays
      if (playing && playing.catch) playing.catch(function () {});
    } else if (!feedVideo.paused) {
      // Pause once the next screen has faded in over it
      feedPause = setTimeout(function () { feedVideo.pause(); }, 600);
    }
  }

  if (feedVideo) {
    feedVideo.addEventListener('playing', function () {
      feed.classList.add('playing');
    });
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) updateFeed();
    });
    // Load it once the page is in, so it's ready by step 1
    if (document.readyState === 'complete') loadFeed();
    else window.addEventListener('load', loadFeed);
  }

  /* ---------- Film: plays muted on a loop while in view; the button pauses it ---------- */

  var film = document.querySelector('[data-film]');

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
      video.src = next + '#t=15';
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
      if (video.currentTime < 14) video.currentTime = 15;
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

  /* ---------- Top bar: dark over the dark parts ---------- */

  var nav = document.querySelector('.nav');
  var themeColor = document.querySelector('meta[name="theme-color"]');
  var navTheme = nav ? nav.getAttribute('data-theme') : 'light';
  // With motion the steps' colours come from the stage, not from their blocks
  var navSections = all('[data-nav]').filter(function (element) {
    return !(story && story.contains(element));
  });

  function setNav(theme) {
    if (theme === navTheme) return;
    navTheme = theme;
    nav.setAttribute('data-theme', theme);
    if (themeColor) themeColor.setAttribute('content', theme === 'dark' ? '#000000' : '#ffffff');
  }

  function updateNav() {
    if (!nav) return;
    var bar = nav.getBoundingClientRect();
    var probe = bar.top + bar.height / 2;
    var box;
    if (story) {
      box = story.getBoundingClientRect();
      if (box.top <= probe && box.bottom > probe) {
        setNav(current >= 1 && current <= 4 ? 'dark' : 'light');
        return;
      }
    }
    for (var i = 0; i < navSections.length; i++) {
      box = navSections[i].getBoundingClientRect();
      if (box.top <= probe && box.bottom > probe) {
        setNav(navSections[i].getAttribute('data-nav'));
        return;
      }
    }
    setNav('light');
  }

  /* ---------- Every scroll frame ---------- */

  var scenes = motion ? all('[data-scene]') : [];
  var queued = false;

  function frame() {
    queued = false;
    if (story) updateStory();
    updateNav();
    if (!motion) return;

    var viewport = window.innerHeight;

    if (film) {
      var top = film.getBoundingClientRect().top;
      var grow = clamp((viewport - top) / (viewport * 0.75));
      film.style.setProperty('--grow', (1 - (1 - grow) * (1 - grow)).toFixed(4));
    }

    scenes.forEach(function (scene) {
      var box = scene.getBoundingClientRect();
      if (box.bottom < 0 || box.top > viewport) return;
      scene.style.setProperty('--t', clamp((viewport - box.top) / (viewport + box.height)).toFixed(4));
    });
  }

  function queue() {
    if (queued) return;
    queued = true;
    window.requestAnimationFrame(frame);
  }

  function measure() {
    if (story) measureStory();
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

  if (motion) {
    all('[data-count]').forEach(function (element) { element.textContent = '0'; });
    all('[data-month]').forEach(buildMonth);

    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        observer.unobserve(entry.target);
        entry.target.classList.add('in');
        var count = entry.target.querySelector('[data-count]');
        if (count) countUp(count);
      });
    }, { rootMargin: '0px 0px -12% 0px' });

    all('[data-reveal]').forEach(function (element) { observer.observe(element); });
  }

  /* ---------- Cards: with a mouse, their edge lights up near the pointer ---------- */

  if (window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
    all('.box').forEach(function (box) {
      box.addEventListener('pointermove', function (event) {
        var r = box.getBoundingClientRect();
        box.style.setProperty('--mx', (event.clientX - r.left).toFixed(1) + 'px');
        box.style.setProperty('--my', (event.clientY - r.top).toFixed(1) + 'px');
      });
    });
  }

  window.addEventListener('scroll', queue, { passive: true });
  window.addEventListener('resize', function () { measure(); queue(); });
  window.addEventListener('load', function () { measure(); queue(); });
  measure();
  frame();
})();

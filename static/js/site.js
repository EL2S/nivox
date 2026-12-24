(() => {
  const toggle = document.querySelector('.nav-toggle');
  const navigation = document.querySelector('#navigation');
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const closeMenu = () => {
    if (!toggle || !navigation) return;
    toggle.setAttribute('aria-expanded', 'false');
    toggle.setAttribute('aria-label', 'Ouvrir le menu');
    navigation.classList.remove('is-open');
  };

  const header = document.querySelector('.site-header');
  let headerFrameRequested = false;
  const syncHeader = () => {
    if (header) header.classList.toggle('is-scrolled', window.scrollY > 24);
    headerFrameRequested = false;
  };
  syncHeader();
  window.addEventListener('scroll', () => {
    if (headerFrameRequested) return;
    headerFrameRequested = true;
    window.requestAnimationFrame(syncHeader);
  }, { passive: true });

  if (toggle && navigation) {
    toggle.addEventListener('click', () => {
      const isOpen = toggle.getAttribute('aria-expanded') === 'true';
      toggle.setAttribute('aria-expanded', String(!isOpen));
      toggle.setAttribute('aria-label', isOpen ? 'Ouvrir le menu' : 'Fermer le menu');
      navigation.classList.toggle('is-open', !isOpen);
    });

    navigation.addEventListener('click', (event) => {
      if (event.target.closest('a')) closeMenu();
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
        closeMenu();
        toggle.focus();
      }
    });
  }

  if (window.lucide) {
    window.lucide.createIcons({ attrs: { 'stroke-width': 1.75 } });
  }

  const showcase = document.querySelector('[data-project-gallery]');
  if (showcase) {
    const filterButtons = document.querySelectorAll('[data-project-filter]');
    const showcaseCards = showcase.querySelectorAll('[data-showcase-card]');
    const noResults = showcase.querySelector('[data-showcase-no-results]');
    filterButtons.forEach((button) => {
      button.addEventListener('click', () => {
        const selectedType = button.dataset.projectFilter;
        filterButtons.forEach((item) => {
          const active = item === button;
          item.classList.toggle('is-active', active);
          item.setAttribute('aria-pressed', String(active));
        });
        showcaseCards.forEach((card) => {
          card.hidden = selectedType !== 'all' && card.dataset.projectType !== selectedType;
        });
        if (noResults) noResults.hidden = Array.from(showcaseCards).some((card) => !card.hidden);
        showcase.scrollTop = 0;
      });
    });
  }

  const particleCanvas = document.querySelector('.footer-particles');
  if (particleCanvas) {
    const context = particleCanvas.getContext('2d', { alpha: true });
    const footer = particleCanvas.closest('.site-footer');
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    let particles = [];
    let width = 0;
    let height = 0;
    let ratio = 1;
    let frame = 0;
    let elapsed = 0;
    let lastTime = 0;
    let inView = false;

    const draw = (time = 0) => {
      context.clearRect(0, 0, width, height);
      const seconds = reducedMotion.matches ? 0 : time / 1000;
      const travelWidth = width + 36;
      particles.forEach((particle) => {
        const x = ((particle.origin - seconds * particle.speed) % travelWidth + travelWidth) % travelWidth - 18;
        const wave = Math.sin(x * 0.004 + particle.phase + seconds * 0.42) * particle.amplitude;
        const y = particle.y + wave;
        const alpha = particle.opacity * (0.78 + Math.sin(seconds * 0.55 + particle.phase) * 0.22);
        context.beginPath();
        context.arc(x, y, particle.radius, 0, Math.PI * 2);
        context.globalAlpha = alpha;
        context.fillStyle = '#8fa9c5';
        context.strokeStyle = '#8fa9c5';
        context.lineWidth = 1;
        if (particle.solid) context.fill();
        else context.stroke();
      });
      context.globalAlpha = 1;
    };

    const resize = () => {
      const rect = footer.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      ratio = Math.min(window.devicePixelRatio || 1, 1.5);
      particleCanvas.width = Math.round(width * ratio);
      particleCanvas.height = Math.round(height * ratio);
      particleCanvas.style.width = `${width}px`;
      particleCanvas.style.height = `${height}px`;
      context.setTransform(ratio, 0, 0, ratio, 0, 0);

      const columns = Math.ceil(width / 38);
      const rows = Math.ceil(height / 34);
      particles = [];
      for (let row = 0; row < rows; row += 1) {
        for (let column = 0; column < columns; column += 1) {
          const seed = Math.random();
          particles.push({
            origin: (column / columns) * (width + 38) + Math.random() * 30,
            y: row * 34 + Math.random() * 12,
            phase: Math.random() * Math.PI * 2,
            speed: 18 + Math.random() * 28,
            amplitude: 3 + Math.random() * 17,
            radius: seed > 0.93 ? 3.1 : 1.25 + Math.random() * 1.2,
            opacity: 0.2 + Math.random() * 0.45,
            solid: seed > 0.91,
          });
        }
      }
      draw(elapsed);
    };

    const stop = () => {
      if (!frame) return;
      cancelAnimationFrame(frame);
      frame = 0;
    };
    const animate = (time) => {
      if (!inView || document.hidden || reducedMotion.matches) {
        stop();
        return;
      }
      if (lastTime) elapsed += Math.min(time - lastTime, 50);
      lastTime = time;
      draw(elapsed);
      frame = requestAnimationFrame(animate);
    };
    const start = () => {
      if (frame || !inView || document.hidden || reducedMotion.matches) return;
      lastTime = 0;
      frame = requestAnimationFrame(animate);
    };

    const observer = new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      if (inView) start();
      else stop();
    }, { rootMargin: '120px 0px' });
    observer.observe(footer);
    window.addEventListener('resize', resize, { passive: true });
    document.addEventListener('visibilitychange', () => document.hidden ? stop() : start());
    reducedMotion.addEventListener('change', () => reducedMotion.matches ? stop() : start());
    resize();
  }

  // Progressive enhancement: without GSAP or with reduced motion, the full
  // page remains visible and native anchor scrolling stays in control.
  if (!window.gsap || reduceMotion) return;

  const { gsap } = window;
  const { ScrollTrigger } = window;
  if (!ScrollTrigger) return;
  gsap.registerPlugin(ScrollTrigger);
  document.documentElement.classList.add('has-motion');

  if (window.Lenis) {
    const lenis = new window.Lenis({
      duration: 1.05,
      smoothWheel: true,
      syncTouch: false,
      anchors: true,
    });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add((time) => lenis.raf(time * 1000));
    gsap.ticker.lagSmoothing(0);
  }

  const motion = gsap.matchMedia();
  motion.add('(prefers-reduced-motion: no-preference)', () => {
    const heroImage = document.querySelector('.hero-image');
    const heroImageReady = heroImage && typeof heroImage.decode === 'function'
      ? heroImage.decode().catch(() => undefined)
      : Promise.resolve();

    // Start the text entrance only once the hero image is decoded and ready
    // to paint, so the background does not arrive after the title animation.
    heroImageReady.then(() => {
      const intro = gsap.timeline({ defaults: { ease: 'power3.out' } });
      intro
        .from('.hero-image', { scale: 1.2, clipPath: 'inset(0 0 0 22%)', duration: 2.1, ease: 'power2.inOut' }, 0)
        .from('.hero [data-reveal="fade"]', { y: 32, autoAlpha: 0, duration: 1, stagger: 0.16 }, 0.2)
        .from('.hero-title-inner', { yPercent: 120, rotation: 2, duration: 1.25, stagger: 0.18, ease: 'power4.out' }, 0.34)
        .from('.hero-copy', { y: 36, autoAlpha: 0, duration: 0.95 }, 0.82)
        .from('.hero-note', { y: 20, autoAlpha: 0, duration: 0.8 }, 1.08)
        .from('.hero-showcase', { x: 36, autoAlpha: 0, duration: 1.1, ease: 'power3.out' }, 0.45)
        .from('.scroll-cue', { autoAlpha: 0, y: -20, duration: 0.7 }, 1.15);
    });

    gsap.utils.toArray('[data-reveal="words"]').forEach((heading) => {
      gsap.from(heading, {
        y: 58,
        clipPath: 'inset(0 0 70% 0)',
        autoAlpha: 0,
        duration: 1.05,
        ease: 'power4.out',
        scrollTrigger: { trigger: heading, start: 'top 84%', once: true },
      });
    });

    gsap.utils.toArray('[data-reveal="fade"]').filter((element) => !element.closest('.hero')).forEach((element) => {
      gsap.from(element, {
        y: 34,
        autoAlpha: 0,
        filter: 'blur(7px)',
        duration: 0.9,
        ease: 'power3.out',
        scrollTrigger: { trigger: element, start: 'top 88%', once: true },
      });
    });

    gsap.utils.toArray('[data-stagger]').forEach((group) => {
      const cards = Array.from(group.children);
      gsap.from(cards, {
        y: 72,
        rotationX: 9,
        z: -80,
        autoAlpha: 0,
        duration: 1.05,
        stagger: 0.16,
        ease: 'power4.out',
        transformPerspective: 1000,
        scrollTrigger: { trigger: group, start: 'top 82%', once: true },
      });
    });

    const serviceCards = gsap.utils.toArray('[data-service-step]');
    serviceCards.forEach((card, index) => {
      gsap.from(card, {
        y: 92,
        rotateY: index % 2 ? 7 : -7,
        scale: 0.94,
        autoAlpha: 0,
        duration: 1.15,
        ease: 'power4.out',
        scrollTrigger: { trigger: card, start: 'top 88%', once: true },
      });
      const focusCard = () => {
        serviceCards.forEach((item) => item.classList.toggle('is-in-focus', item === card));
      };
      card.addEventListener('pointerenter', focusCard);
      card.addEventListener('focusin', focusCard);
      card.addEventListener('pointerleave', () => card.classList.remove('is-in-focus'));
    });

    gsap.to('.hero-constellation', {
      yPercent: 12,
      ease: 'none',
      scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: 1.5 },
    });

    gsap.from('.intro-copy', {
      y: 48,
      autoAlpha: 0,
      duration: 1,
      ease: 'power4.out',
      scrollTrigger: { trigger: '.intro-copy', start: 'top 84%', once: true },
    });

    gsap.from('.section-aside', {
      x: 48,
      filter: 'blur(8px)',
      autoAlpha: 0,
      duration: 0.9,
      ease: 'power4.out',
      scrollTrigger: { trigger: '.section-aside', start: 'top 86%', once: true },
    });

    const portfolio = document.querySelector('[data-portfolio-feature]');
    if (portfolio) {
      gsap.from('[data-portfolio-visual]', {
        y: 36,
        scale: 0.975,
        autoAlpha: 0,
        duration: 1.2,
        ease: 'power3.out',
        scrollTrigger: { trigger: portfolio, start: 'top 82%', once: true },
      });
      gsap.from('[data-portfolio-copy]', {
        x: 34,
        autoAlpha: 0,
        duration: 0.95,
        delay: 0.12,
        ease: 'power3.out',
        scrollTrigger: { trigger: portfolio, start: 'top 82%', once: true },
      });
    }

    if (window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
      gsap.utils.toArray('.service-card').forEach((card) => {
        const bounds = () => card.getBoundingClientRect();
        card.addEventListener('pointermove', (event) => {
          const rect = bounds();
          const x = (event.clientX - rect.left) / rect.width - 0.5;
          const y = (event.clientY - rect.top) / rect.height - 0.5;
          gsap.to(card, { rotateY: x * 10, rotateX: y * -8, y: -5, duration: 0.45, ease: 'power2.out', overwrite: true });
        });
        card.addEventListener('pointerleave', () => {
          gsap.to(card, { rotateY: 0, rotateX: 0, y: 0, duration: 0.8, ease: 'elastic.out(1, 0.7)', overwrite: true });
        });
      });

      const hero = document.querySelector('.hero');
      const heroImage = document.querySelector('.hero-image');
      if (hero && heroImage) {
        const moveImageX = gsap.quickTo(heroImage, 'x', { duration: 1.1, ease: 'power3.out' });
        const moveImageY = gsap.quickTo(heroImage, 'y', { duration: 1.1, ease: 'power3.out' });
        hero.addEventListener('pointermove', (event) => {
          const rect = hero.getBoundingClientRect();
          moveImageX(((event.clientX - rect.left) / rect.width - 0.5) * -18);
          moveImageY(((event.clientY - rect.top) / rect.height - 0.5) * -12);
        });
        hero.addEventListener('pointerleave', () => { moveImageX(0); moveImageY(0); });
      }
    }
  });
})();

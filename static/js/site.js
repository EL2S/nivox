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

  const projectLightbox = document.querySelector('[data-project-lightbox]');
  const projectLightboxOpen = document.querySelector('[data-project-lightbox-open]');
  const projectLightboxClose = projectLightbox?.querySelector('[data-project-lightbox-close]');
  let lightboxReturnFocus = null;
  if (projectLightbox && projectLightboxOpen && projectLightboxClose) {
    projectLightboxOpen.addEventListener('click', () => {
      lightboxReturnFocus = document.activeElement;
      projectLightbox.showModal();
      projectLightboxClose.focus();
    });
    projectLightboxClose.addEventListener('click', () => projectLightbox.close());
    projectLightbox.addEventListener('click', (event) => {
      if (event.target === projectLightbox) projectLightbox.close();
    });
    projectLightbox.addEventListener('close', () => lightboxReturnFocus?.focus());
  }

  document.querySelectorAll('[data-project-embed-player]').forEach((player) => {
    const playButton = player.querySelector('[data-project-embed-play]');
    if (!playButton) return;
    playButton.addEventListener('click', () => {
      if (player.dataset.started === 'true') return;
      let embedUrl;
      try {
        embedUrl = new URL(player.dataset.videoEmbed, window.location.href);
      } catch (error) {
        return;
      }
      embedUrl.searchParams.set('autoplay', '1');
      embedUrl.searchParams.set('controls', '1');
      embedUrl.searchParams.set('playsinline', '1');
      const frame = document.createElement('iframe');
      frame.src = embedUrl.toString();
      frame.title = player.dataset.videoTitle || 'Vidéo du projet NIVOX';
      frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
      frame.allowFullscreen = true;
      frame.loading = 'eager';
      frame.setAttribute('allowfullscreen', '');
      player.dataset.started = 'true';
      player.replaceChildren(frame);
      frame.focus();
    });
  });

  const showcase = document.querySelector('[data-project-gallery]');
  if (showcase) {
    const screen = showcase.closest('[data-showcase-screen]');
    const slides = Array.from(showcase.querySelectorAll('[data-showcase-slide]'));
    const currentLabel = screen.querySelector('[data-showcase-current]');
    const totalLabel = screen.querySelector('[data-showcase-total]');
    const segments = Array.from(screen.querySelectorAll('[data-showcase-segment]'));
    const videoProgress = screen.querySelector('[data-video-progress]');
    const videoProgressFill = screen.querySelector('[data-video-progress-fill]');
    const toggle = screen.querySelector('[data-showcase-toggle]');
    const previous = screen.querySelector('[data-showcase-previous]');
    const next = screen.querySelector('[data-showcase-next]');
    const youtubePlayers = new WeakMap();
    const vimeoPlayers = new WeakMap();
    const STILL_DURATION = 7000;
    const TRANSITIONS = ['cinematic', 'slide', 'zoom', 'mask', 'blur'];
    const transitionOptions = window.matchMedia?.('(max-width: 600px)').matches
      ? ['cinematic', 'slide', 'zoom']
      : TRANSITIONS;
    const transitionClasses = TRANSITIONS.flatMap((name) => [`enter-${name}-forward`, `enter-${name}-backward`, `leave-${name}-forward`, `leave-${name}-backward`]);
    const shuffledOrder = (avoidFirst = null) => {
      const result = slides.map((_, index) => index);
      for (let index = result.length - 1; index > 0; index -= 1) {
        const randomIndex = Math.floor(Math.random() * (index + 1));
        [result[index], result[randomIndex]] = [result[randomIndex], result[index]];
      }
      if (result.length > 1 && result[0] === avoidFirst) {
        const swapIndex = 1 + Math.floor(Math.random() * (result.length - 1));
        [result[0], result[swapIndex]] = [result[swapIndex], result[0]];
      }
      return result;
    };
    let order = shuffledOrder();
    let cursor = 0;
    let currentIndex = order[0] ?? 0;
    let hasDisplayedSlide = false;
    let paused = false;
    let timer = null;
    let timerStartedAt = 0;
    let remaining = STILL_DURATION;
    let progressFrame = null;
    let activationToken = 0;
    let lastTransition = null;
    let youtubeApiPromise;
    let vimeoApiPromise;
    let videoPoll = null;

    if (totalLabel) totalLabel.textContent = String(slides.length).padStart(2, '0');

    const loadScript = (src, ready) => {
      if (ready()) return Promise.resolve();
      return new Promise((resolve, reject) => {
        const existing = document.querySelector(`script[src="${src}"]`);
        const script = existing || document.createElement('script');
        const onReady = () => ready() ? resolve() : window.setTimeout(onReady, 50);
        script.addEventListener('load', onReady, { once: true });
        script.addEventListener('error', reject, { once: true });
        if (!existing) {
          script.src = src;
          script.async = true;
          document.head.appendChild(script);
        }
      });
    };

    const loadYoutubeApi = () => {
      if (!youtubeApiPromise) {
        youtubeApiPromise = new Promise((resolve, reject) => {
          if (window.YT?.Player) return resolve();
          const previousReady = window.onYouTubeIframeAPIReady;
          window.onYouTubeIframeAPIReady = () => {
            if (typeof previousReady === 'function') previousReady();
            resolve();
          };
          loadScript('https://www.youtube.com/iframe_api', () => Boolean(window.YT?.Player)).catch(reject);
        });
      }
      return youtubeApiPromise;
    };

    const loadVimeoApi = () => {
      if (!vimeoApiPromise) {
        vimeoApiPromise = loadScript('https://player.vimeo.com/api/player.js', () => Boolean(window.Vimeo?.Player));
      }
      return vimeoApiPromise;
    };

    const stopVideoProgressPoll = () => {
      if (videoPoll) window.clearInterval(videoPoll);
      videoPoll = null;
    };

    const isCurrentSlide = (slide) => slides[currentIndex] === slide;

    const clearProgressFrame = () => {
      if (progressFrame !== null) window.cancelAnimationFrame(progressFrame);
      progressFrame = null;
    };

    const setSegmentProgress = (index, progress) => {
      const fill = segments[index]?.querySelector('span');
      if (fill) fill.style.transform = `scaleX(${Math.min(1, Math.max(0, progress))})`;
    };

    const clearSegmentProgress = () => segments.forEach((_, index) => setSegmentProgress(index, 0));

    const setVideoProgress = (currentTime, duration) => {
      if (!videoProgress || !videoProgressFill) return;
      const percent = Number.isFinite(duration) && duration > 0
        ? Math.min(100, Math.max(0, (currentTime / duration) * 100))
        : 0;
      videoProgress.hidden = !(duration > 0);
      videoProgressFill.style.width = `${percent}%`;
      videoProgress.setAttribute('aria-valuenow', String(Math.round(percent)));
    };

    const pollYoutubeProgress = (player) => {
      stopVideoProgressPoll();
      videoPoll = window.setInterval(() => {
        if (paused || document.hidden) return;
        setVideoProgress(player.getCurrentTime(), player.getDuration());
      }, 250);
    };

    const updateSlideSelection = () => {
      if (currentLabel) currentLabel.textContent = String(cursor + 1).padStart(2, '0');
      segments.forEach((segment, segmentIndex) => {
        if (segmentIndex === currentIndex) segment.setAttribute('aria-current', 'step');
        else segment.removeAttribute('aria-current');
      });
    };

    const chooseTransition = () => {
      const available = transitionOptions.filter((transition) => transition !== lastTransition);
      const picked = available[Math.floor(Math.random() * available.length)] || transitionOptions[0];
      lastTransition = picked;
      return picked;
    };

    const clearTransitionClasses = (slide) => {
      if (!slide) return;
      slide.classList.remove('is-leaving', ...transitionClasses);
    };

    const animateTransition = (outgoing, incoming, direction) => {
      if (!outgoing || outgoing === incoming) return;
      const transition = reduceMotion ? 'cinematic' : chooseTransition();
      clearTransitionClasses(outgoing);
      clearTransitionClasses(incoming);
      outgoing.classList.add('is-leaving', `leave-${transition}-${direction}`);
      incoming.classList.add(`enter-${transition}-${direction}`);
      window.setTimeout(() => {
        clearTransitionClasses(outgoing);
        clearTransitionClasses(incoming);
      }, reduceMotion ? 180 : 760);
    };

    const clearTimer = () => {
      clearProgressFrame();
      if (timer !== null) {
        remaining = Math.max(0, remaining - (performance.now() - timerStartedAt));
        window.clearTimeout(timer);
        timer = null;
      }
      setSegmentProgress(currentIndex, (STILL_DURATION - remaining) / STILL_DURATION);
    };

    const scheduleStill = (duration = remaining) => {
      clearTimer();
      if (paused || document.hidden || !slides.length) return;
      remaining = Math.max(0, duration);
      timerStartedAt = performance.now();
      timer = window.setTimeout(advance, remaining);
      const elapsedBeforeResume = STILL_DURATION - remaining;
      const paintProgress = (now) => {
        if (timer === null || paused || document.hidden) {
          progressFrame = null;
          return;
        }
        const elapsed = elapsedBeforeResume + now - timerStartedAt;
        setSegmentProgress(currentIndex, elapsed / STILL_DURATION);
        progressFrame = window.requestAnimationFrame(paintProgress);
      };
      progressFrame = window.requestAnimationFrame(paintProgress);
    };

    const activateEmbed = (slide, restart = false) => {
      const frame = slide.querySelector('[data-showcase-embed]');
      if (!frame) return;
      const provider = frame.dataset.provider;
      const playerMap = provider === 'vimeo' ? vimeoPlayers : youtubePlayers;
      const existingPlayer = playerMap.get(frame);
      if (existingPlayer) {
        if (provider === 'vimeo') {
          const resume = restart ? existingPlayer.setCurrentTime(0) : Promise.resolve();
          resume.then(() => {
            if (!paused && !document.hidden && isCurrentSlide(slide)) return existingPlayer.play();
            return undefined;
          }).catch(() => {});
        } else {
          if (restart) existingPlayer.seekTo(0, true);
          if (!paused && !document.hidden && isCurrentSlide(slide)) {
            existingPlayer.playVideo();
            pollYoutubeProgress(existingPlayer);
          }
        }
        return;
      }

      const url = new URL(frame.dataset.embedBase);
      if (provider === 'vimeo') {
        url.searchParams.set('autoplay', '0');
        url.searchParams.set('muted', '1');
        url.searchParams.set('controls', '0');
        url.searchParams.set('playsinline', '1');
        url.searchParams.set('api', '1');
        frame.src = url.toString();
        loadVimeoApi().then(() => {
          const player = new window.Vimeo.Player(frame);
          vimeoPlayers.set(frame, player);
          player.on('ended', () => { if (isCurrentSlide(slide)) advance(); });
          player.on('timeupdate', (event) => setVideoProgress(event.seconds, event.duration));
          player.ready().then(() => {
            if (!isCurrentSlide(slide)) return;
            slide.classList.add('is-video-ready');
            if (!paused && !document.hidden) player.play().catch(() => {});
          }).catch(() => {});
        }).catch(() => {});
        return;
      }

      url.searchParams.set('autoplay', '0');
      url.searchParams.set('mute', '1');
      url.searchParams.set('controls', '0');
      url.searchParams.set('playsinline', '1');
      url.searchParams.set('enablejsapi', '1');
      frame.src = url.toString();
      loadYoutubeApi().then(() => {
        const player = new window.YT.Player(frame, {
          events: {
            onReady: (event) => {
              if (!isCurrentSlide(slide)) {
                event.target.pauseVideo();
                return;
              }
              slide.classList.add('is-video-ready');
              if (!paused && !document.hidden) {
                event.target.playVideo();
                pollYoutubeProgress(event.target);
              } else {
                event.target.pauseVideo();
              }
            },
            onStateChange: (event) => {
              if (event.data === window.YT.PlayerState.ENDED && isCurrentSlide(slide)) advance();
            },
          },
        });
        youtubePlayers.set(frame, player);
      }).catch(() => {});
    };

    const pauseActiveMedia = () => {
      const slide = slides[currentIndex];
      if (!slide) return;
      stopVideoProgressPoll();
      slide.querySelector('[data-showcase-video]')?.pause();
      const frame = slide.querySelector('[data-showcase-embed]');
      if (!frame) return;
      const vimeoPlayer = vimeoPlayers.get(frame);
      if (vimeoPlayer) vimeoPlayer.pause().catch(() => {});
      const youtubePlayer = youtubePlayers.get(frame);
      if (youtubePlayer) youtubePlayer.pauseVideo();
    };

    const preloadNextImage = (index) => {
      const next = slides[index];
      const image = next?.querySelector('[data-showcase-image], [data-showcase-poster]');
      const source = image?.dataset.mediaSrc;
      if (source) {
        const preloader = new Image();
        preloader.decoding = 'async';
        preloader.src = source;
      }
    };

    const activateCurrentSlide = (restart = false) => {
      const slide = slides[currentIndex];
      if (!slide) return;
      const token = ++activationToken;
      const background = slide.dataset.showcaseBackground;
      if (background && !slide.style.getPropertyValue('--showcase-bg')) {
        slide.style.setProperty('--showcase-bg', `url("${background}")`);
      }
      const image = slide.querySelector('[data-showcase-image], [data-showcase-poster]');
      if (image && !image.hasAttribute('src')) image.src = image.dataset.mediaSrc;
      preloadNextImage(order[(cursor + 1) % order.length]);
      if (paused || document.hidden) return;
      const video = slide.querySelector('[data-showcase-video]');
      if (video) {
        video.poster = video.dataset.poster;
        if (restart && video.readyState > 0) video.currentTime = 0;
        if (restart) setVideoProgress(0, video.duration);
        video.onended = () => { if (isCurrentSlide(slide)) advance(); };
        video.onerror = () => { if (isCurrentSlide(slide)) advance(); };
        video.ontimeupdate = () => setVideoProgress(video.currentTime, video.duration);
        video.onloadedmetadata = () => setVideoProgress(video.currentTime, video.duration);
        video.play().then(() => {
          if (!isCurrentSlide(slide) || paused || document.hidden) video.pause();
        }).catch(() => {});
      } else if (slide.querySelector('[data-showcase-embed]')) {
        activateEmbed(slide, restart);
      } else {
        const image = slide.querySelector('[data-showcase-image], [data-showcase-poster]');
        const startClock = () => {
          if (token !== activationToken || !isCurrentSlide(slide) || paused || document.hidden) return;
          scheduleStill(remaining || STILL_DURATION);
        };
        if (image && !image.complete) {
          image.addEventListener('load', startClock, { once: true });
          image.addEventListener('error', startClock, { once: true });
        } else if (image?.decode && image.naturalWidth > 0) {
          image.decode().catch(() => {}).finally(startClock);
        } else {
          startClock();
        }
      }
    };

    const showCurrentSlide = (previousIndex = null, direction = 'forward') => {
      if (hasDisplayedSlide) pauseActiveMedia();
      clearTimer();
      currentIndex = order[cursor];
      const slide = slides[currentIndex];
      const outgoing = previousIndex === null ? null : slides[previousIndex];
      slides.forEach((slide, slideIndex) => {
        const active = slideIndex === currentIndex;
        slide.classList.toggle('is-active', active);
        slide.setAttribute('aria-hidden', String(!active));
        slide.inert = !active;
        if (!active) slide.classList.remove('is-video-ready');
      });
      animateTransition(outgoing, slide, direction);
      updateSlideSelection();
      setVideoProgress(0, 0);
      clearSegmentProgress();
      remaining = STILL_DURATION;
      activateCurrentSlide(true);
      hasDisplayedSlide = true;
      screen.dispatchEvent(new CustomEvent('showcase:slidechange', { detail: { slide } }));
    };

    const nextSlide = () => {
      if (!slides.length) return;
      const previousIndex = currentIndex;
      if (cursor === order.length - 1) {
        order = shuffledOrder(previousIndex);
        cursor = 0;
      } else {
        cursor += 1;
      }
      showCurrentSlide(previousIndex, 'forward');
    }

    function advance() {
      if (paused || document.hidden) return;
      nextSlide();
    }

    const movePrevious = () => {
      if (!slides.length) return;
      const previousIndex = currentIndex;
      cursor = (cursor - 1 + order.length) % order.length;
      showCurrentSlide(previousIndex, 'backward');
    };

    const selectSlide = (index) => {
      const position = order.indexOf(index);
      if (position < 0) return;
      const previousIndex = hasDisplayedSlide ? currentIndex : null;
      cursor = position;
      showCurrentSlide(previousIndex, 'forward');
    }

    const updateToggle = () => {
      if (!toggle) return;
      const playIcon = toggle.querySelector('[data-showcase-play-icon]');
      const pauseIcon = toggle.querySelector('[data-showcase-pause-icon]');
      if (playIcon) playIcon.hidden = !paused;
      if (pauseIcon) pauseIcon.hidden = paused;
      toggle.setAttribute('aria-label', paused ? 'Lancer la vitrine automatique' : 'Mettre la vitrine en pause');
      toggle.setAttribute('aria-pressed', String(paused));
    };

    if (toggle) {
      updateToggle();
      toggle.addEventListener('click', () => {
        paused = !paused;
        updateToggle();
        if (paused) {
          clearTimer();
          pauseActiveMedia();
        } else {
          activateCurrentSlide();
        }
      });
    }

    previous?.addEventListener('click', movePrevious);
    next?.addEventListener('click', nextSlide);
    segments.forEach((segment, index) => segment.addEventListener('click', () => selectSlide(index)));

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) {
        clearTimer();
        pauseActiveMedia();
      } else if (!paused) {
        activateCurrentSlide();
      }
    });

    showCurrentSlide();
  }

  const likeForms = Array.from(document.querySelectorAll('[data-project-like]'));
  const setLikeFormState = (form, liked, count, animate = true) => {
    form.dataset.liked = String(liked);
    const button = form.querySelector('[data-like-button]');
    const countLabel = form.querySelector('[data-like-count]');
    const title = form.dataset.projectTitle || 'cette réalisation';
    if (button) {
      const wasLiked = button.getAttribute('aria-pressed') === 'true';
      button.setAttribute('aria-pressed', String(liked));
      button.setAttribute('aria-label', `${liked ? 'Retirer votre like de' : 'Aimer'} ${title}`);
      button.classList.toggle('is-liked', liked);
      if (animate && liked && !wasLiked) {
        button.classList.remove('like-pop');
        void button.offsetWidth;
        button.classList.add('like-pop');
      }
    }
    if (countLabel) countLabel.textContent = String(count);
  };

  likeForms.forEach((form) => {
    const button = form.querySelector('[data-like-button]');
    const feedback = form.querySelector('[data-like-feedback]');
    if (!button) return;

    button.addEventListener('click', async () => {
      if (button.disabled) return;
      const projectSlug = form.dataset.projectSlug;
      const projectForms = likeForms.filter((item) => item.dataset.projectSlug === projectSlug);
      if (!projectSlug || projectForms.some((item) => item.querySelector('[data-like-button]')?.disabled)) return;

      const desiredState = form.dataset.liked !== 'true';
      projectForms.forEach((item) => {
        const itemButton = item.querySelector('[data-like-button]');
        if (itemButton) itemButton.disabled = true;
        item.classList.add('is-pending');
        const itemFeedback = item.querySelector('[data-like-feedback]');
        if (itemFeedback) itemFeedback.textContent = '';
      });

      try {
        const csrfToken = form.querySelector('[name="csrfmiddlewaretoken"]')?.value;
        if (!csrfToken || !form.dataset.likeUrl) throw new Error('Configuration du like indisponible.');
        const response = await fetch(form.dataset.likeUrl, {
          method: 'POST',
          credentials: 'same-origin',
          headers: {
            'Accept': 'application/json',
            'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
            'X-CSRFToken': csrfToken,
          },
          body: new URLSearchParams({ liked: String(desiredState) }),
        });
        const result = await response.json().catch(() => ({}));
        if (!response.ok || typeof result.liked !== 'boolean' || !Number.isInteger(result.count)) {
          throw new Error('La demande n’a pas pu être enregistrée.');
        }

        likeForms
          .filter((item) => item.dataset.projectSlug === projectSlug)
          .forEach((item) => setLikeFormState(item, result.liked, result.count));
        document.querySelectorAll('[data-showcase-slide]').forEach((slide) => {
          if (slide.dataset.projectSlug === projectSlug) {
            slide.dataset.viewerLiked = String(result.liked);
            slide.dataset.likesCount = String(result.count);
          }
        });
      } catch (error) {
        projectForms.forEach((item) => {
          const itemFeedback = item.querySelector('[data-like-feedback]');
          if (itemFeedback) itemFeedback.textContent = 'Connexion impossible. Réessaie.';
        });
      } finally {
        projectForms.forEach((item) => {
          const itemButton = item.querySelector('[data-like-button]');
          if (itemButton) itemButton.disabled = false;
          item.classList.remove('is-pending');
        });
      }
    });
  });

  const showcaseScreen = document.querySelector('[data-showcase-screen]');
  if (showcaseScreen) {
    const likeForm = showcaseScreen.querySelector('[data-showcase-like]');
    const slides = Array.from(showcaseScreen.querySelectorAll('[data-showcase-slide]'));
    const updateShowcaseLike = (slide) => {
      if (!likeForm || !slide) return;
      likeForm.dataset.projectSlug = slide.dataset.projectSlug;
      likeForm.dataset.likeUrl = slide.dataset.likeUrl;
      likeForm.dataset.projectTitle = slide.dataset.projectTitle;
      setLikeFormState(
        likeForm,
        slide.dataset.viewerLiked === 'true',
        Number(slide.dataset.likesCount || 0),
        false,
      );
      const feedback = likeForm.querySelector('[data-like-feedback]');
      if (feedback) feedback.textContent = '';
    };
    showcaseScreen.addEventListener('showcase:slidechange', (event) => {
      updateShowcaseLike(event.detail.slide);
    });
    updateShowcaseLike(slides.find((slide) => slide.classList.contains('is-active')));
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

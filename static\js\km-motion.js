/* ==========================================================================
   KrishiMitra AI — Interactive Motion Engine
   ========================================================================== */

(function () {
    "use strict";

    const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const isTouchDevice = "ontouchstart" in window || navigator.maxTouchPoints > 0;

    // 0. Global CSRF Header Injection for Same-Origin Fetch Requests
    (function setupFetchCsrf() {
        if (!window.fetch) return;
        const origFetch = window.fetch.bind(window);
        window.fetch = function (input, init) {
            const opts = init ? Object.assign({}, init) : {};
            const method = (opts.method || "GET").toUpperCase();
            if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
                const meta = document.querySelector('meta[name="csrf-token"]');
                if (meta && meta.content) {
                    const headers = new Headers(opts.headers || {});
                    if (!headers.has("X-CSRFToken")) {
                        headers.set("X-CSRFToken", meta.content);
                    }
                    opts.headers = headers;
                }
            }
            return origFetch(input, opts);
        };
    })();

    // 1. Scroll Progress Bar
    function initScrollProgress() {
        const bar = document.getElementById("kmScrollProgress");
        if (!bar) return;

        const update = () => {
            const scrollTop = window.scrollY || document.documentElement.scrollTop;
            const docHeight = document.documentElement.scrollHeight - window.innerHeight;
            const pct = docHeight > 0 ? Math.min(100, Math.max(0, (scrollTop / docHeight) * 100)) : 0;
            bar.style.width = pct.toFixed(2) + "%";
        };

        window.addEventListener("scroll", update, { passive: true });
        update();
    }

    // 2. Scroll Reveal with Stagger
    function initScrollReveal() {
        const targets = document.querySelectorAll(
            ".km-reveal, .km-stat-card, .km-card, .feature-card, .km-bento-card"
        );
        if (!targets.length) return;

        if (prefersReducedMotion || !("IntersectionObserver" in window)) {
            targets.forEach((el) => el.classList.add("km-visible"));
            return;
        }

        targets.forEach((el) => {
            if (!el.classList.contains("km-reveal")) {
                el.classList.add("km-reveal");
            }
        });

        const observer = new IntersectionObserver(
            (entries) => {
                let batchIndex = 0;
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        const delay = Math.min(batchIndex * 65, 320);
                        batchIndex++;
                        setTimeout(() => {
                            entry.target.classList.add("km-visible");
                        }, delay);
                        observer.unobserve(entry.target);
                    }
                });
            },
            { threshold: 0.08, rootMargin: "0px 0px -30px 0px" }
        );

        targets.forEach((el) => observer.observe(el));
    }

    // 3. Cursor Spotlight & 3D Tilt Cards
    function initInteractiveCards() {
        if (prefersReducedMotion || isTouchDevice) return;

        const cards = document.querySelectorAll(
            ".km-card, .km-stat-card, .feature-card, .km-bento-card, [data-tilt]"
        );

        cards.forEach((card) => {
            const hasInteractiveEmbed = () =>
                card.classList.contains("no-tilt") ||
                card.querySelector("canvas, #map, .leaflet-container, input, textarea, select");

            card.addEventListener("mousemove", (e) => {
                const rect = card.getBoundingClientRect();
                const x = e.clientX - rect.left;
                const y = e.clientY - rect.top;

                card.style.setProperty("--mx", `${x}px`);
                card.style.setProperty("--my", `${y}px`);

                // Apply subtle 3D tilt only when safe (avoid distorting charts/maps/inputs)
                if (!hasInteractiveEmbed()) {
                    const rx = ((y / rect.height) - 0.5) * -5.5;
                    const ry = ((x / rect.width) - 0.5) * 5.5;
                    card.style.transform = `perspective(900px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translateY(-3px)`;
                }
            });

            card.addEventListener("mouseleave", () => {
                if (!hasInteractiveEmbed()) {
                    card.style.transform = "";
                }
            });
        });
    }

    // 4. Button Ripple Effect
    function initRipples() {
        if (prefersReducedMotion) return;

        document.addEventListener("click", (e) => {
            const target = e.target.closest(".btn, .btn-km-primary, .btn-km-outline, .km-sidebar-nav a");
            if (!target) return;

            const rect = target.getBoundingClientRect();
            const size = Math.max(rect.width, rect.height);
            const ripple = document.createElement("span");
            ripple.className = "km-ripple-wave";
            ripple.style.width = ripple.style.height = `${size}px`;
            ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
            ripple.style.top = `${e.clientY - rect.top - size / 2}px`;

            target.appendChild(ripple);
            ripple.addEventListener("animationend", () => ripple.remove());
        });
    }

    // 5. Animated Number Counters
    function initCounters() {
        const counters = document.querySelectorAll("[data-count]");
        if (!counters.length) return;

        const animateCounter = (el) => {
            const target = parseFloat(el.dataset.count);
            const decimals = parseInt(el.dataset.decimals || "0", 10);
            const prefix = el.dataset.prefix || "";
            const suffix = el.dataset.suffix || "";
            const duration = 1300;
            const start = performance.now();

            const step = (now) => {
                const progress = Math.min(1, (now - start) / duration);
                const eased = 1 - Math.pow(1 - progress, 3);
                const current = target * eased;
                el.textContent = `${prefix}${current.toFixed(decimals)}${suffix}`;
                if (progress < 1) {
                    requestAnimationFrame(step);
                } else {
                    el.textContent = `${prefix}${target.toFixed(decimals)}${suffix}`;
                }
            };
            requestAnimationFrame(step);
        };

        if (prefersReducedMotion || !("IntersectionObserver" in window)) {
            counters.forEach((el) => {
                el.textContent = `${el.dataset.prefix || ""}${el.dataset.count}${el.dataset.suffix || ""}`;
            });
            return;
        }

        const obs = new IntersectionObserver(
            (entries) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        animateCounter(entry.target);
                        obs.unobserve(entry.target);
                    }
                });
            },
            { threshold: 0.25 }
        );
        counters.forEach((el) => obs.observe(el));
    }

    // 6. Hero Particle Constellation Canvas (Index / Auth)
    function initHeroCanvas() {
        const canvas = document.getElementById("kmHeroCanvas");
        if (!canvas || prefersReducedMotion) return;

        const ctx = canvas.getContext("2d");
        let width = (canvas.width = canvas.offsetWidth);
        let height = (canvas.height = canvas.offsetHeight);
        const mouse = { x: -9999, y: -9999 };

        const count = Math.min(55, Math.max(24, Math.floor((width * height) / 18000)));
        const particles = Array.from({ length: count }, () => ({
            x: Math.random() * width,
            y: Math.random() * height,
            vx: (Math.random() - 0.5) * 0.55,
            vy: (Math.random() - 0.5) * 0.55,
            r: Math.random() * 2.2 + 1.2,
        }));

        const resize = () => {
            width = canvas.width = canvas.offsetWidth;
            height = canvas.height = canvas.offsetHeight;
        };
        window.addEventListener("resize", resize);

        canvas.parentElement?.addEventListener("mousemove", (e) => {
            const rect = canvas.getBoundingClientRect();
            mouse.x = e.clientX - rect.left;
            mouse.y = e.clientY - rect.top;
        });

        canvas.parentElement?.addEventListener("mouseleave", () => {
            mouse.x = -9999;
            mouse.y = -9999;
        });

        function draw() {
            ctx.clearRect(0, 0, width, height);

            for (let i = 0; i < particles.length; i++) {
                const p = particles[i];
                p.x += p.vx;
                p.y += p.vy;

                if (p.x < 0 || p.x > width) p.vx *= -1;
                if (p.y < 0 || p.y > height) p.vy *= -1;

                // Subtle mouse attraction
                const dxM = mouse.x - p.x;
                const dyM = mouse.y - p.y;
                const distM = Math.hypot(dxM, dyM);
                if (distM < 140 && distM > 1) {
                    p.x += (dxM / distM) * 0.35;
                    p.y += (dyM / distM) * 0.35;
                }

                ctx.beginPath();
                ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
                ctx.fillStyle = "rgba(110, 231, 183, 0.55)";
                ctx.fill();

                for (let j = i + 1; j < particles.length; j++) {
                    const q = particles[j];
                    const dist = Math.hypot(p.x - q.x, p.y - q.y);
                    if (dist < 125) {
                        ctx.beginPath();
                        ctx.moveTo(p.x, p.y);
                        ctx.lineTo(q.x, q.y);
                        ctx.strokeStyle = `rgba(52, 211, 153, ${(1 - dist / 125) * 0.22})`;
                        ctx.lineWidth = 1;
                        ctx.stroke();
                    }
                }
            }
            requestAnimationFrame(draw);
        }
        draw();
    }

    // 7. Live Sidebar Module Filter
    function initSidebarSearch() {
        const input = document.getElementById("kmSidebarSearch");
        const nav = document.getElementById("kmSidebarNav");
        if (!input || !nav) return;

        input.addEventListener("input", () => {
            const q = input.value.trim().toLowerCase();
            const items = nav.querySelectorAll("li");
            items.forEach((li) => {
                if (li.classList.contains("km-nav-label")) {
                    li.style.display = q ? "none" : "";
                    return;
                }
                const text = li.textContent.toLowerCase();
                li.style.display = !q || text.includes(q) ? "" : "none";
            });
        });
    }

    // Initialize everything on DOMContentLoaded
    document.addEventListener("DOMContentLoaded", () => {
        initScrollProgress();
        initScrollReveal();
        initInteractiveCards();
        initRipples();
        initCounters();
        initHeroCanvas();
        initSidebarSearch();
    });
})();

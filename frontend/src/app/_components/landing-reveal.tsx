"use client";

import { useEffect } from "react";

/**
 * 首发页的全部客户端行为。不渲染任何 DOM。
 *
 * 页面主体保持 Server Component（HTML 首屏直出），客户端边界精确画在这里。
 *
 * 渐进增强是硬约束：CSS 默认让内容可见，只有本组件确认浏览器支持
 * IntersectionObserver 且用户未开启减弱动效后，才给 <html> 加 lp-js-reveal
 * 开始隐藏。JS 失败、被拦、或爬虫读取时页面内容照常完整。
 *
 * 承担五件事：
 *   1 滚动揭示（含阶梯延迟封顶与 2.5s 兜底）
 *   2 示意图入场（发丝线绘制、节点分步点亮、阶梯条、校准条）
 *   3 12 栏导轨渐显
 *   4 导航随滚动方向收起／出现
 *   5 导航锚点激活态
 */
export function LandingReveal() {
  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const root = document.documentElement;

    // ── 导航收起与锚点激活态：这两项与动效偏好无关，始终启用 ──────────
    const navWrap = document.querySelector<HTMLElement>(".lp-nav-wrap");
    const navLinks = [...document.querySelectorAll<HTMLAnchorElement>('.lp-nav__link[href^="#"]')];
    const sections = navLinks
      .map((a) => document.getElementById(a.getAttribute("href")!.slice(1)))
      .filter((el): el is HTMLElement => !!el);

    let lastY = window.scrollY;
    let ticking = false;
    // 锚点跳转期间锁定导航为可见。否则点击导航触发向下滚动，
    // 自动收起逻辑会立刻把导航藏掉——用户刚用完导航就失去它，
    // 且锚点落点会被判为「被导航遮挡」。
    let navLock = 0;

    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        const y = window.scrollY;

        // 向下滚动收起导航，向上滚动放回来。
        // 顶部 120px 内始终显示，避免刚进页面就把品牌名藏掉。
        if (navWrap) {
          const locked = Date.now() < navLock;
          const goingDown = !locked && y > lastY && y > 120;
          navWrap.dataset.hidden = String(goingDown);
        }

        // 锚点激活态：取视口上三分之一处命中的区块
        if (sections.length) {
          const line = y + window.innerHeight / 3;
          let activeId = "";
          for (const sec of sections) {
            const top = sec.offsetTop;
            if (line >= top && line < top + sec.offsetHeight) activeId = sec.id;
          }
          navLinks.forEach((a) => {
            a.dataset.active = String(a.getAttribute("href") === `#${activeId}`);
          });
        }

        lastY = y;
        ticking = false;
      });
    };

    // 页内锚点（导航两项 + S1 四条链路行）点击后短暂锁定导航可见
    const anchorLinks = [...document.querySelectorAll<HTMLAnchorElement>('a[href^="#"]')];
    const onAnchorClick = () => {
      navLock = Date.now() + 1200;
      if (navWrap) navWrap.dataset.hidden = "false";
    };
    anchorLinks.forEach((a) => a.addEventListener("click", onAnchorClick));

    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();

    // ── 揭示与示意图入场：仅在支持且未开减弱动效时启用 ────────────────
    const detachNav = () => {
      window.removeEventListener("scroll", onScroll);
      anchorLinks.forEach((a) => a.removeEventListener("click", onAnchorClick));
    };

    if (!("IntersectionObserver" in window) || reduced.matches) {
      return detachNav;
    }

    root.classList.add("lp-js-reveal");

    const reveals = [...document.querySelectorAll<HTMLElement>(".lp-reveal")];
    const figures = [...document.querySelectorAll<HTMLElement>(".lp-vig, .lp-ladder, .lp-calib, .lp-rails")];
    const numerals = [...document.querySelectorAll<HTMLElement>(".lp-numeral")];

    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry, i) => {
          if (!entry.isIntersecting) return;
          const el = entry.target as HTMLElement;

          // 阶梯延迟封顶 180ms：一屏内可能同时进入 20+ 个元素，
          // 不封顶时末位延迟接近一秒，用户已经滚过去了内容才出来。
          el.style.transitionDelay = `${Math.min(i * 45, 180)}ms`;
          el.dataset.in = "true";

          // 示意图内的节点按链路顺序依次点亮
          if (el.classList.contains("lp-vig")) {
            el.querySelectorAll<HTMLElement>(".lp-vig__node").forEach((node, n) => {
              node.style.transitionDelay = `${240 + n * 90}ms`;
            });
          }
          if (el.classList.contains("lp-ladder")) {
            el.querySelectorAll<HTMLElement>(".lp-ladder__bar").forEach((bar, n) => {
              bar.style.transitionDelay = `${120 + n * 110}ms`;
            });
          }
          if (el.classList.contains("lp-calib")) {
            el.querySelectorAll<HTMLElement>(".lp-calib__fill").forEach((fill, n) => {
              fill.style.transitionDelay = `${140 + n * 130}ms`;
            });
          }

          io.unobserve(el);
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.06 },
    );

    [...reveals, ...figures].forEach((el) => io.observe(el));

    // 编号计数：00 → 01。仅数字滚动，不改变布局。
    const numeralIo = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const el = entry.target as HTMLElement;
          const target = Number(el.dataset.value ?? el.textContent ?? "0");
          if (!Number.isFinite(target) || target <= 0) return;
          const started = performance.now();
          const dur = 620;
          const tick = (now: number) => {
            const p = Math.min((now - started) / dur, 1);
            // easeOutCubic：末段减速，读起来像停在目标值而不是撞上去
            const eased = 1 - Math.pow(1 - p, 3);
            el.textContent = String(Math.round(target * eased)).padStart(2, "0");
            if (p < 1) requestAnimationFrame(tick);
          };
          requestAnimationFrame(tick);
          numeralIo.unobserve(el);
        });
      },
      { threshold: 0.3 },
    );
    numerals.forEach((el) => numeralIo.observe(el));

    // 兜底：2.5s 后无条件揭示全部。IntersectionObserver 在某些嵌套滚动容器
    // 或程序化滚动下可能不触发，这一行保证任何情况下都不留白。
    const fallback = setTimeout(() => {
      [...reveals, ...figures].forEach((el) => {
        el.dataset.in = "true";
      });
    }, 2500);

    // 运行中切换系统偏好时立即恢复静态
    const onPrefChange = () => {
      if (!reduced.matches) return;
      root.classList.remove("lp-js-reveal");
      [...reveals, ...figures].forEach((el) => {
        el.dataset.in = "true";
      });
    };
    reduced.addEventListener("change", onPrefChange);

    // React 严格模式会二次挂载 effect，不清理会重复注册 observer 与 timer
    return () => {
      detachNav();
      reduced.removeEventListener("change", onPrefChange);
      io.disconnect();
      numeralIo.disconnect();
      clearTimeout(fallback);
      root.classList.remove("lp-js-reveal");
    };
  }, []);

  return null;
}

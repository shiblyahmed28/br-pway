import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

export interface View {
  scale: number;
  x: number;
  y: number;
}

const MIN = 0.15;
const MAX = 2.5;
const clamp = (s: number) => Math.min(MAX, Math.max(MIN, s));

/** Zooms around a point (wheel at the cursor, buttons at the centre) and keeps that point still. */
export function zoomAt(view: View, factor: number, px: number, py: number): View {
  const scale = clamp(view.scale * factor);
  const f = scale / view.scale;
  return { scale, x: px - (px - view.x) * f, y: py - (py - view.y) * f };
}

/** The printed chart is always the whole one, whatever part the screen shows: an A3 sheet lying down, 10 mm margins. */
export function printScale(content: { w: number; h: number }): number {
  if (content.w <= 0 || content.h <= 0) return 1;
  return Math.min(1, 1500 / content.w, 1030 / content.h);
}

/** Whole chart visible and centred. */
export function fitView(box: { w: number; h: number }, content: { w: number; h: number }): View {
  if (content.w <= 0 || content.h <= 0) return { scale: 1, x: 0, y: 0 };
  const scale = clamp(Math.min(box.w / content.w, box.h / content.h));
  return { scale, x: (box.w - content.w * scale) / 2, y: 0 };
}

/** The opening view: the chart's full height, centred on `centreX` (the top office), or centred when it is narrow. */
export function startView(
  box: { w: number; h: number },
  content: { w: number; h: number },
  centreX: number,
): View {
  if (content.h <= 0) return { scale: 1, x: 0, y: 0 };
  const scale = clamp(Math.min(1, (box.h - 10) / content.h));
  const spare = box.w - content.w * scale;
  // no empty strip beside a chart that is wider than the page
  const x = spare > 0 ? spare / 2 : Math.min(0, Math.max(spare, box.w / 2 - centreX * scale));
  return { scale, x, y: 0 };
}

export function useViewport(content: { w: number; h: number }, centreX: number) {
  const [el, setEl] = useState<HTMLDivElement | null>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  // A view the person set by zooming or dragging. It belongs to one chart: a new chart starts fresh.
  const [manual, setManual] = useState<{ content: object; view: View } | null>(null);
  const drag = useRef<{ x: number; y: number; ox: number; oy: number } | null>(null);

  const auto = useMemo(() => startView(size, content, centreX), [size, content, centreX]);
  const view = manual && manual.content === content ? manual.view : auto;
  const change = useCallback(
    (fn: (v: View) => View) =>
      setManual((prev) => ({
        content,
        view: fn(prev && prev.content === content ? prev.view : auto),
      })),
    [content, auto],
  );

  useEffect(() => {
    if (!el) return undefined;
    const observer = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    observer.observe(el);
    return () => observer.disconnect();
  }, [el]);

  // The wheel listener is not passive so the page does not scroll while zooming.
  useEffect(() => {
    if (!el) return undefined;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const r = el.getBoundingClientRect();
      const factor = e.deltaY > 0 ? 1 / 1.12 : 1.12;
      change((v) => zoomAt(v, factor, e.clientX - r.left, e.clientY - r.top));
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, [el, change]);

  const onPointerDown = (e: React.PointerEvent) => {
    if ((e.target as HTMLElement).closest('[data-no-pan]')) return;
    drag.current = { x: e.clientX, y: e.clientY, ox: view.x, oy: view.y };
  };
  const onPointerMove = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    change((v) => ({ ...v, x: d.ox + e.clientX - d.x, y: d.oy + e.clientY - d.y }));
  };
  const onPointerUp = () => {
    drag.current = null;
  };
  const zoomBy = (factor: number) => change((v) => zoomAt(v, factor, size.w / 2, size.h / 2));
  const fit = () => setManual({ content, view: fitView(size, content) });

  return {
    setWrap: setEl,
    view,
    fit,
    zoomBy,
    handlers: { onPointerDown, onPointerMove, onPointerUp, onPointerLeave: onPointerUp },
  };
}

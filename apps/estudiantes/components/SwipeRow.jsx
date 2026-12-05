'use client';

import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { animate, motion, useMotionValue, useReducedMotion, useTransform } from 'motion/react';
import Delete02Icon from '@hugeicons/core-free-icons/Delete02Icon';
import { HugeiconsIcon } from '@hugeicons/react';
import './SwipeRow.css';

// Adapted from the React Bits SwipeRow supplied for this integration.
const HYST = 10;
const FLICK = 110;
const DECEL = 0.998;
const VMAX = 1500;
const EASE_OUT = [0.23, 1, 0.32, 1];
const SPRING_UI = { type: 'spring', duration: 0.3, bounce: 0 };
const DEFAULT_ACTIONS = [{ id: 'delete', label: 'Eliminar' }];

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const rubber = (offset, width, resistance) => (offset * width * resistance) / (width + resistance * Math.abs(offset));
const unrubber = (offset, width, resistance) => (offset * width) / (resistance * Math.max(1, width - Math.abs(offset)));
const project = (velocity) => ((velocity / 1000) * DECEL) / (1 - DECEL);

function velocityOf(history) {
  if (history.length < 2) return 0;
  const [start, startOffset] = history[0];
  const [end, endOffset] = history[history.length - 1];
  return ((endOffset - startOffset) / Math.max(1, end - start)) * 1000;
}

function onColor(color, fallback) {
  const match = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(color.trim());
  if (!match) return fallback;
  const hex = match[1].length === 3 ? [...match[1]].map((digit) => digit.repeat(2)).join('') : match[1];
  const rgb = hex.match(/../g).map((channel) => Number.parseInt(channel, 16));
  return (rgb[0] * 299 + rgb[1] * 587 + rgb[2] * 114) / 1000 >= 150 ? '#111111' : '#ffffff';
}

export default function SwipeRow({
  children,
  actions = DEFAULT_ACTIONS,
  actionColor = '#e5484d',
  drawerColor = '#3f3f46',
  rowColor = '#27272a',
  textColor = '#f5f5f5',
  height = 64,
  radius = 16,
  actionWidth = 80,
  direction = 'left',
  snapBounce = 0.2,
  resistance = 0.55,
  collapseMs = 200,
  commitAt = 0.6,
  fullSwipe = true,
  disabled = false,
  open: openProp,
  onOpenChange,
  onAction,
  onCommit,
  closeOnAction = true,
  haptic = true,
  label = 'Conversación',
  className = '',
  style,
}) {
  const railId = useId();
  const reduce = useReducedMotion();
  const sign = direction === 'left' ? -1 : 1;
  const drawerWidth = actions.length * actionWidth;
  const damping = clamp(resistance, 0.05, 1);
  const primary = actions[0];
  const [openState, setOpenState] = useState(false);
  const [phase, setPhase] = useState('idle');
  const [announcement, setAnnouncement] = useState('');
  const open = openProp ?? openState;

  const root = useRef(null);
  const surface = useRef(null);
  const rail = useRef(null);
  const toggle = useRef(null);
  const width = useRef(360);
  const grip = useRef(null);
  const unwatch = useRef(null);
  const live = useRef(null);
  const foldTimer = useRef(undefined);
  const targetRef = useRef(null);
  const skipClick = useRef(false);
  const focusDrawer = useRef(false);
  const liveMounted = useRef(false);
  const spreadOn = useRef(false);

  const x = useMotionValue(0);
  const spread = useMotionValue(0);
  const landed = useMotionValue(0);
  const commitPoint = () => Math.max(commitAt * width.current, drawerWidth + actionWidth / 2);
  const canCommit = () => fullSwipe && Boolean(primary) && commitPoint() <= width.current;
  const exposed = useTransform(x, (value) => sign * value);
  const railX = useTransform(exposed, (value) => -sign * Math.max(0, drawerWidth - value));
  const shift = useTransform([exposed, spread], ([value, amount]) => amount * Math.max(0, value - actionWidth));
  const blockX = useTransform(shift, (value) => sign * value);
  const glyphX = useTransform([shift, landed], ([value, amount]) => -sign * amount * (value - (width.current - actionWidth) / 2));

  function map(raw) {
    const rowWidth = width.current;
    if (raw < 0) return rubber(raw, rowWidth, damping);
    if (raw <= drawerWidth) return raw;
    if (!canCommit()) return drawerWidth + rubber(raw - drawerWidth, rowWidth, damping) / 5;
    const point = commitPoint();
    const knee = drawerWidth + (point - drawerWidth) / damping;
    return raw <= knee ? drawerWidth + damping * (raw - drawerWidth) : point + rubber(raw - knee, rowWidth, damping);
  }

  function inverse(value) {
    const rowWidth = width.current;
    if (value < 0) return unrubber(value, rowWidth, damping);
    if (value <= drawerWidth) return value;
    if (!canCommit()) return drawerWidth + unrubber((value - drawerWidth) * 5, rowWidth, damping);
    const point = commitPoint();
    const knee = drawerWidth + (point - drawerWidth) / damping;
    return value <= point
      ? drawerWidth + (value - drawerWidth) / damping
      : knee + unrubber(value - point, rowWidth, damping);
  }

  useLayoutEffect(() => {
    const element = root.current;
    const observer = new ResizeObserver(([entry]) => {
      if (entry?.contentRect.width) width.current = entry.contentRect.width;
    });
    width.current = element.offsetWidth || width.current;
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    liveMounted.current = true;
    return () => {
      liveMounted.current = false;
      clearTimeout(foldTimer.current);
      unwatch.current?.();
      x.stop();
      spread.stop();
      landed.stop();
    };
  }, [landed, spread, x]);

  function setOpen(next) {
    if (next === open) return;
    setOpenState(next);
    onOpenChange?.(next);
  }

  function settle(target, velocity = 0) {
    targetRef.current = target;
    if (reduce) {
      x.jump(sign * target);
      return;
    }
    animate(x, sign * target, Math.abs(velocity) >= FLICK
      ? { type: 'spring', duration: 0.4, bounce: snapBounce, velocity: sign * clamp(velocity, -VMAX, VMAX) }
      : { ...SPRING_UI, velocity: sign * velocity });
  }

  function setSpread(next) {
    if (spreadOn.current === next) return;
    spreadOn.current = next;
    if (reduce) spread.jump(next ? 1 : 0);
    else animate(spread, next ? 1 : 0, SPRING_UI);
    if (next && primary) {
      setAnnouncement(`Suelta para ${primary.label.toLocaleLowerCase('es')}`);
      if (haptic && grip.current?.touch) navigator.vibrate?.(8);
    }
  }

  function commit(action, viaKey, velocity = 0) {
    setPhase('committing');
    setOpen(false);
    setAnnouncement(action.label);
    const fold = () => {
      if (!liveMounted.current) return;
      setPhase('collapsing');
      foldTimer.current = setTimeout(() => {
        onCommit?.(action);
        action.onSelect?.();
      }, collapseMs);
    };
    if (action === primary) {
      if (viaKey || reduce) {
        spread.jump(1);
        landed.jump(1);
      } else {
        animate(spread, 1, SPRING_UI);
        animate(landed, 1, SPRING_UI);
      }
    }
    if (viaKey || reduce) {
      x.jump(sign * width.current);
      fold();
    } else animate(x, sign * width.current, { ...SPRING_UI, velocity: sign * velocity }).then(fold);
  }

  useEffect(() => {
    if (grip.current || phase !== 'idle') return;
    const target = open ? drawerWidth : 0;
    if (targetRef.current !== target && Math.abs(sign * x.get() - target) > 0.5) settle(target);
    if (open && focusDrawer.current) {
      focusDrawer.current = false;
      rail.current?.querySelector('button')?.focus();
    }
    // settle uses the current gesture configuration when the controlled state changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [drawerWidth, open, phase, sign, x]);

  function down(event) {
    skipClick.current = false;
    if (disabled || !primary || phase !== 'idle' || grip.current || event.button !== 0) return;
    const current = { id: event.pointerId, x: event.clientX, y: event.clientY, offset: null, history: [], touch: event.pointerType === 'touch' };
    grip.current = current;
    const onMove = (pointerEvent) => live.current.move(pointerEvent);
    const onUp = (pointerEvent) => live.current.up(pointerEvent);
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    unwatch.current = () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
    };
  }

  function move(event) {
    const current = grip.current;
    if (current?.id !== event.pointerId) return;
    if (current.offset === null) {
      const dx = event.clientX - current.x;
      const dy = event.clientY - current.y;
      if (Math.abs(dy) >= HYST && Math.abs(dy) > Math.abs(dx)) {
        up({ pointerId: event.pointerId, type: 'pointercancel' });
        return;
      }
      if (Math.abs(dx) < HYST) return;
      if (!open && sign * dx < 0) return;
      x.stop();
      targetRef.current = null;
      current.offset = sign * (current.x + Math.sign(dx) * HYST) - inverse(sign * x.get());
      current.history.push([performance.now(), sign * x.get()]);
      root.current?.setAttribute('data-dragging', '');
      try {
        surface.current?.setPointerCapture(event.pointerId);
      } catch {
        // Window listeners still complete the gesture if capture is unavailable.
      }
    }
    const next = map(sign * event.clientX - current.offset);
    x.set(sign * next);
    current.history.push([performance.now(), next]);
    if (current.history.length > 4) current.history.shift();
    setSpread(canCommit() && next >= commitPoint());
  }

  function up(event) {
    const current = grip.current;
    if (current?.id !== event.pointerId) return;
    grip.current = null;
    unwatch.current?.();
    unwatch.current = null;
    root.current?.removeAttribute('data-dragging');
    if (current.offset === null) return;
    skipClick.current = true;
    const now = performance.now();
    const offset = sign * x.get();
    const velocity = velocityOf(current.history.filter(([time]) => now - time < 100));
    if (event.type !== 'pointercancel' && primary && canCommit() && offset >= commitPoint()) {
      commit(primary, false, velocity);
      return;
    }
    const next = event.type === 'pointercancel' ? open
      : Math.abs(velocity) >= FLICK ? velocity > 0 : offset + project(velocity) > drawerWidth / 2;
    setSpread(false);
    setOpen(next);
    settle(next ? drawerWidth : 0, velocity);
  }
  live.current = { move, up };

  function revealWithKeyboard() {
    if (disabled || !primary || phase !== 'idle') return;
    if (open) {
      rail.current?.querySelector('button')?.focus();
      return;
    }
    focusDrawer.current = true;
    settle(drawerWidth);
    setOpen(true);
    setAnnouncement(actions.length === 1 ? 'Una acción disponible' : `${actions.length} acciones disponibles`);
  }

  function closeWithKeyboard() {
    toggle.current?.focus();
    settle(0);
    setOpen(false);
  }

  function act(action, event) {
    if (disabled || phase !== 'idle') return;
    onAction?.(action);
    if ((fullSwipe && action === primary) || action.dismiss) {
      commit(action, event.detail === 0);
      return;
    }
    action.onSelect?.();
    if (!closeOnAction) return;
    if (event.detail === 0) closeWithKeyboard();
    else {
      setOpen(false);
      settle(0);
    }
  }

  const openKey = sign < 0 ? 'ArrowLeft' : 'ArrowRight';
  const closeKey = sign < 0 ? 'ArrowRight' : 'ArrowLeft';
  const orderedActions = sign < 0 ? [...actions].reverse() : actions;

  return (
    <div
      ref={root}
      role="group"
      aria-label={label}
      className={`swipe-row ${className}`}
      data-direction={direction}
      data-open={open ? '' : undefined}
      data-phase={phase}
      data-disabled={disabled ? '' : undefined}
      onClickCapture={(event) => {
        if (!skipClick.current || event.detail === 0) return;
        skipClick.current = false;
        if (!surface.current?.contains(event.target)) return;
        event.preventDefault();
        event.stopPropagation();
      }}
      onKeyDown={(event) => {
        if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || disabled) return;
        if (event.key === openKey && surface.current?.contains(event.target)) {
          event.preventDefault();
          revealWithKeyboard();
        } else if (open && (event.key === 'Escape' || event.key === closeKey)) {
          event.preventDefault();
          event.stopPropagation();
          closeWithKeyboard();
        }
      }}
      style={{
        '--sr-h': `${height}px`,
        '--sr-r': `${radius}px`,
        '--sr-a': `${actionWidth}px`,
        '--sr-row': rowColor,
        '--sr-text': textColor,
        '--sr-drawer': drawerColor,
        '--sr-action': primary?.color ?? actionColor,
        '--sr-collapse': `${reduce ? 0 : collapseMs}ms`,
        ...style,
      }}
    >
      <div className="swipe-row__clip">
        <motion.div id={railId} ref={rail} className="swipe-row__rail" style={{ x: railX }} inert={!open} aria-hidden={!open}>
          {orderedActions.map((action) => {
            const index = actions.indexOf(action);
            const placement = { [sign < 0 ? 'right' : 'left']: index * actionWidth };
            const color = action.color ?? (index === 0 ? actionColor : drawerColor);
            const button = (
              <motion.button
                key={action.id}
                type="button"
                className="swipe-row__action"
                onClick={(event) => act(action, event)}
                style={{
                  ...(index === 0 ? { [sign < 0 ? 'left' : 'right']: 0, x: glyphX } : placement),
                  background: color,
                  color: action.textColor ?? onColor(color, textColor),
                }}
                disabled={disabled || phase !== 'idle'}
                title={action.label}
              >
                <span className="swipe-row__glyph">
                  {action.icon ?? (action.id === 'delete' ? <HugeiconsIcon icon={Delete02Icon} size={20} /> : null)}
                  <span>{action.label}</span>
                </span>
              </motion.button>
            );
            return index === 0 ? (
              <motion.div key={action.id} className="swipe-row__block" style={{ x: blockX }}>{button}</motion.div>
            ) : button;
          })}
        </motion.div>
        <motion.div ref={surface} className="swipe-row__surface" style={{ x }} onPointerDown={down}>
          {children}
          <button
            ref={toggle}
            type="button"
            className="swipe-row__toggle"
            disabled={disabled || !primary}
            aria-expanded={open}
            aria-controls={railId}
            aria-keyshortcuts={openKey}
            aria-label={`Acciones de ${label}`}
            onClick={open ? closeWithKeyboard : revealWithKeyboard}
          >Acciones</button>
        </motion.div>
      </div>
      <span className="swipe-row__sr" aria-live="polite">{announcement}</span>
    </div>
  );
}

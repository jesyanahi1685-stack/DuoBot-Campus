"use client";

import { useEffect, useState, type CSSProperties } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import "./SwipeToast.css";

const easeOut = [0.23, 1, 0.32, 1] as const;

export default function SwipeToast({ title, duration }: { title: string; duration: number }) {
  const [open, setOpen] = useState(true);
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    const timeout = window.setTimeout(() => setOpen(false), duration);
    return () => window.clearTimeout(timeout);
  }, [duration]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="swipe-toast"
          initial={{ opacity: 0, y: reducedMotion ? 0 : "100%" }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: reducedMotion ? 0 : "100%", transition: { duration: 0.28, ease: easeOut } }}
          transition={{ duration: reducedMotion ? 0.2 : 0.4, ease: easeOut }}
        >
          <motion.div
            className="swipe-toast__card"
            role="status"
            aria-atomic="true"
            tabIndex={0}
            drag={reducedMotion ? false : "y"}
            dragConstraints={{ top: 0, bottom: 0 }}
            dragElastic={{ top: 0.15, bottom: 0.65 }}
            dragTransition={{ bounceStiffness: 420, bounceDamping: 26 }}
            onDragEnd={(_, { offset, velocity }) => {
              if (offset.y > 0 && (offset.y >= 40 || velocity.y > 110)) setOpen(false);
            }}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.stopPropagation();
                setOpen(false);
              }
            }}
          >
            {title}
            <span
              className="swipe-toast__fuse"
              aria-hidden="true"
              style={{ "--toast-duration": `${duration}ms` } as CSSProperties}
            />
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

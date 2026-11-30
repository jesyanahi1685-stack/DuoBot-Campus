"use client";

import { useRef } from "react";
import { gsap } from "gsap";
import { SplitText as GSAPSplitText } from "gsap/SplitText";
import { useGSAP } from "@gsap/react";

gsap.registerPlugin(GSAPSplitText, useGSAP);

// Adapted from React Bits SplitText for the chat greeting.
type Props = {
  id: string;
  text: string;
  delay?: number;
  duration?: number;
  threshold?: number;
};

export default function SplitText({ id, text, delay = 50, duration = 1.25, threshold = 0.1 }: Props) {
  const heading = useRef<HTMLHeadingElement>(null);

  useGSAP(() => {
    const element = heading.current;
    if (!element) return;
    const media = gsap.matchMedia();

    media.add("(prefers-reduced-motion: no-preference)", () => {
      const split = GSAPSplitText.create(element, { type: "chars", smartWrap: true });
      let revealed = false;
      let centers: { x: number; y: number }[] = [];
      const rise = gsap.fromTo(split.chars, { opacity: 0, y: 40 }, {
        opacity: 1,
        y: 0,
        duration,
        ease: "power3.out",
        stagger: delay / 1000,
        paused: true,
        onComplete: () => { revealed = true; },
      });
      const observer = new IntersectionObserver(([entry]) => {
        if (entry.intersectionRatio < threshold || !entry.isIntersecting) return;
        observer.disconnect();
        rise.play();
      }, { threshold });
      observer.observe(element);

      const lift = split.chars.map((char) => gsap.quickTo(char, "y", {
        duration: 0.35,
        ease: "power3.out",
      }));
      const move = (event: PointerEvent) => {
        if (!revealed || event.pointerType === "touch") return;
        if (!centers.length) {
          centers = split.chars.map((char) => {
            const rect = char.getBoundingClientRect();
            return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
          });
        }
        const size = parseFloat(getComputedStyle(element).fontSize);
        centers.forEach((center, index) => {
          const distance = Math.hypot(center.x - event.clientX, (center.y - event.clientY) / 1.4);
          lift[index](-size * 0.2 * Math.exp(-0.5 * (distance / (size * 1.15)) ** 2));
        });
      };
      const reset = () => {
        centers = [];
        if (revealed) lift.forEach((animate) => animate(0));
      };
      const resize = new ResizeObserver(reset);
      resize.observe(element);
      element.addEventListener("pointermove", move);
      element.addEventListener("pointerleave", reset);

      return () => {
        observer.disconnect();
        resize.disconnect();
        element.removeEventListener("pointermove", move);
        element.removeEventListener("pointerleave", reset);
        split.revert();
      };
    });

    return () => media.revert();
  }, { scope: heading, dependencies: [text, delay, duration, threshold], revertOnUpdate: true });

  return <h1 id={id} ref={heading} className="text-2xl font-semibold text-center">{text}</h1>;
}

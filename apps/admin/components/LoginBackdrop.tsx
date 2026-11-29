"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";

// WebGL solo en el navegador y solo en la pantalla de acceso: el chat no carga este código.
const GhostFibers = dynamic(() => import("./GhostFibers"), { ssr: false });

const PALETTE = {
  dark: { glowColor: "#38E0BC", secondaryColor: "#2DD4BF" },
  light: { glowColor: "#087568", secondaryColor: "#08776E" },
};

export default function LoginBackdrop() {
  const [light, setLight] = useState(false);

  useEffect(() => {
    const query = window.matchMedia("(prefers-color-scheme: light)");
    const sync = () => setLight(query.matches);
    sync();
    query.addEventListener("change", sync);
    return () => query.removeEventListener("change", sync);
  }, []);

  return (
    <div className="campus-backdrop" aria-hidden="true">
      <GhostFibers
        {...(light ? PALETTE.light : PALETTE.dark)}
        lightMode={light}
        layers={3}
        threads={56}
        fiberStyle="dots"
        twist={1.2}
        depthOfField={0.7}
        particles={0.3}
        glow={0.7}
        brightness={light ? 1 : 0.85}
        vignette={0.4}
        grain={0.04}
        hoverEffect="focus"
        mouseInteraction
        pulseOnClick
        intro
        dpr={1.5}
      />
    </div>
  );
}

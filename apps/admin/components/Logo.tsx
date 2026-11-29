import { useId, type SVGProps } from "react";

export interface LogoProps extends SVGProps<SVGSVGElement> {
  /** Tamaño en px (ancho y alto). Por defecto 64. */
  size?: number | string;
}

export default function Logo({ size = 64, ...props }: LogoProps) {
  const uid = useId().replace(/:/g, "");
  const a = `${uid}-a`;
  const b = `${uid}-b`;
  const c = `${uid}-c`;

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="395 120 746 725"
      width={size}
      height={size}
      role="img"
      aria-label="Logo"
      {...props}
    >
      <defs>
        <linearGradient id={a} x1="440" y1="600" x2="880" y2="400" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#5CFBE8" />
          <stop offset="0.5" stopColor="#52FAE4" />
          <stop offset="1" stopColor="#17E8CF" />
        </linearGradient>
        <linearGradient id={b} x1="1120" y1="560" x2="690" y2="800" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#05C1AF" />
          <stop offset="0.5" stopColor="#039F95" />
          <stop offset="1" stopColor="#065B55" />
        </linearGradient>
        <linearGradient id={c} x1="740" y1="440" x2="770" y2="750" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#043F3B" />
          <stop offset="0.55" stopColor="#04665E" />
          <stop offset="1" stopColor="#08C6B1" />
        </linearGradient>
      </defs>
      <path fill={`url(#${b})`} d="M658 522 L1075 322 C1100 312 1131 335 1131 362 L1131 590 C1131 612 1118 628 1098 640 L703 829 C682 838 658 825 658 800 Z" />
      <path fill={`url(#${c})`} d="M658 522 L890 412 L890 605 C890 630 878 650 860 658 L658 752 Z" />
      <path fill={`url(#${a})`} d="M852 133 C872 124 890 140 890 158 L890 412 L450 622 C425 633 405 615 405 595 L405 382 C405 360 420 340 437 331 Z" />
    </svg>
  );
}

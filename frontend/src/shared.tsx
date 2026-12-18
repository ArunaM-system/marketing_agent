import { useEffect, useRef, ReactNode } from 'react';
import {
  X,
  Check,
  Clock3,
  RotateCcw,
  Linkedin,
  Mail,
  Instagram,
  Youtube,
  MessageCircle,
  Search,
  Globe2,
  LucideIcon,
} from 'lucide-react';
import { Review, statuses } from './core';

const icons: Record<string, LucideIcon> = {
  LinkedIn: Linkedin,
  Email: Mail,
  Instagram,
  YouTube: Youtube,
  WhatsApp: MessageCircle,
  'Google Search': Search,
  SEO: Globe2,
};
export function Channel({ name }: { name: string }) {
  const Icon = icons[name] || Globe2;
  return <Icon size={17} className={'icon ' + name.split(' ')[0]} />;
}
export function Status({ review: r }: { review: Review }) {
  const Icon = r.decision === 'approved' ? Check : r.decision === 'pending' ? Clock3 : RotateCcw;
  return (
    <span className={'tag ' + r.decision}>
      <Icon size={13} />
      {statuses[r.decision]}
    </span>
  );
}
export function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      aria-label={title}
    >
      <div className="row between modalhead">
        <h2>{title}</h2>
        <button className="iconbtn" aria-label="Close" onClick={close}>
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function Empty({ text }: { text: string }) {
  return <div className="card empty">{text}</div>;
}
export function ErrorLine({ error }: { error: string }) {
  return error ? (
    <p className="error" role="alert">
      {error}
    </p>
  ) : null;
}
export function Art() {
  return (
    <svg aria-hidden="true" viewBox="0 0 365 217" className="art" fill="none">
      <defs>
        <linearGradient id="glass" x1="0%" y1="20%" x2="92%" y2="80%">
          <stop stopColor="#d0e7ff" />
          <stop offset=".53" stopColor="#8abaff" />
          <stop offset="1" stopColor="#4d8bff" />
        </linearGradient>
        <linearGradient id="depth">
          <stop stopColor="#82b9ff" />
          <stop offset=".48" stopColor="#2f6af5" />
          <stop offset="1" stopColor="#2055cb" />
        </linearGradient>
        <linearGradient id="face" x2=".85" y2="1">
          <stop stopColor="#81c7ff" />
          <stop offset=".7" stopColor="#386ff9" />
          <stop offset="1" stopColor="#275ce5" />
        </linearGradient>
        <pattern id="pins" width="24" height="16" patternUnits="userSpaceOnUse">
          <circle cx="1" cy="1" r="1" fill="#5596f1" opacity=".45" />
          <circle cx="13" cy="9" r="1" fill="#5596f1" opacity=".45" />
        </pattern>
        <path
          id="tile"
          d="M113 89Q101 82 113 75L193 31Q204 25 216 31L295 75Q308 82 295 89L216 133Q204 139 193 133Z"
        />
        <path
          id="side"
          d="M107 82L107 92Q107 97 114 101L193 145Q204 151 216 145L295 101Q302 97 302 92V82L204 133Z"
        />
      </defs>
      <rect width="365" height="220" fill="url(#pins)" />
      <g stroke="#8ab8fd" strokeWidth="1" opacity=".85">
        <path d="M8 118H51L154 59M364 29L336 45H284L244 66M35 180L138 121M298 136L346 165H365M68 35H108L155 60M260 183H311L336 198" />
        {[
          [51, 118],
          [336, 45],
          [35, 180],
          [346, 165],
          [108, 35],
          [311, 183],
        ].map(([x, y]) => (
          <circle key={x} cx={x} cy={y} r="3.5" fill="white" />
        ))}
      </g>
      {[54, 27, 0].map((n, i) => (
        <g key={n} transform={'translate(0 ' + (n - 4) + ')'} opacity={[0.43, 0.78, 1][i]}>
          <use href="#side" fill="url(#depth)" />
          <use
            href="#tile"
            stroke="white"
            strokeWidth="1.5"
            fill={i === 2 ? 'url(#face)' : 'url(#glass)'}
          />
        </g>
      ))}
      <g stroke="white" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M155 87L188 70 208 82 251 59 M229 59H251L250 74" />
      </g>
      <path d="M156 98L208 114 265 82" stroke="#fff" strokeWidth="1.5" opacity=".38" />
      {[
        [95, 129],
        [287, 37],
        [320, 143],
      ].map(([x, y], i) => (
        <g key={x} transform={'translate(' + x + ' ' + y + ') scale(' + (i ? 0.68 : 1) + ')'}>
          <path d="M0 -11Q1 -1 10 0Q1 1 0 11Q-1 1 -10 0Q-1 -1 0 -11" fill="#417cf4" />
        </g>
      ))}
    </svg>
  );
}

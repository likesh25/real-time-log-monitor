import clsx from "clsx";

export const WINDOW_OPTIONS = [
  { label: "5m", value: 300 },
  { label: "15m", value: 900 },
  { label: "1h", value: 3600 },
];

export default function WindowSelector({
  value,
  onChange,
}: {
  value: number;
  onChange: (value: number) => void;
}) {
  return (
    <div
      className="inline-flex items-center gap-0.5 rounded-md border border-line bg-panel p-0.5"
      role="group"
      aria-label="Time window"
    >
      {WINDOW_OPTIONS.map((option) => (
        <button
          key={option.value}
          type="button"
          onClick={() => onChange(option.value)}
          className={clsx(
            "rounded px-2.5 py-1 text-[0.7rem] font-semibold transition-colors",
            value === option.value
              ? "bg-sage/10 text-sage"
              : "text-muted hover:bg-hover hover:text-ink",
          )}
          aria-pressed={value === option.value}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

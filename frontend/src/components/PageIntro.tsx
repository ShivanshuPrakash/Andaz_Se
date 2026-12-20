import React from "react";

interface Props {
  eyebrow: string;
  title: string;
  description: string;
  actions?: React.ReactNode;
  align?: "left" | "center";
}

export const PageIntro: React.FC<Props> = ({
  eyebrow,
  title,
  description,
  actions,
  align = "left",
}) => {
  const centered = align === "center";
  return (
    <div
      className={`flex flex-col gap-5 ${centered ? "items-center text-center" : "sm:flex-row sm:items-end sm:justify-between"}`}
    >
      <div className={centered ? "max-w-3xl" : "max-w-2xl"}>
        <p className="editorial-kicker">{eyebrow}</p>
        <h1 className="font-display text-4xl sm:text-5xl font-semibold tracking-[-0.025em] text-ink mt-3 leading-[1.02]">
          {title}
        </h1>
        <p className="text-sm sm:text-base text-ink-muted leading-relaxed mt-4 max-w-2xl">
          {description}
        </p>
      </div>
      {actions && <div className={centered ? "" : "shrink-0"}>{actions}</div>}
    </div>
  );
};

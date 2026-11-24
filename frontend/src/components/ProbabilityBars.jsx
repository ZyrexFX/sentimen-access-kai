import { LABEL_COLORS, LABEL_ORDER, LABEL_TEXT, formatPercent } from "../utils/format.js";

export default function ProbabilityBars({ probabilities }) {
  if (!probabilities) return null;
  return (
    <div className="probabilities">
      {LABEL_ORDER.map((label) => {
        const value = Number(probabilities[label] || 0);
        return (
          <div className="probability" key={label}>
            <div className="probability__head">
              <span>{LABEL_TEXT[label]}</span>
              <strong>{formatPercent(value)}</strong>
            </div>
            <div
              className="probability__track"
              role="progressbar"
              aria-label={`Probabilitas ${LABEL_TEXT[label]}`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(value * 100)}
            >
              <span
                className="probability__fill"
                style={{
                  width: `${Math.min(100, Math.max(0, value * 100))}%`,
                  backgroundColor: LABEL_COLORS[label],
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

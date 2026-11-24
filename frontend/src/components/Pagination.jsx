import { formatNumber } from "../utils/format.js";

function buildPages(page, totalPages) {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }
  const pages = new Set([1, totalPages, page, page - 1, page + 1]);
  if (page <= 3) {
    pages.add(2);
    pages.add(3);
    pages.add(4);
  }
  if (page >= totalPages - 2) {
    pages.add(totalPages - 1);
    pages.add(totalPages - 2);
    pages.add(totalPages - 3);
  }
  const sorted = [...pages].filter((item) => item >= 1 && item <= totalPages).sort((a, b) => a - b);
  const output = [];
  sorted.forEach((item, index) => {
    if (index > 0 && item - sorted[index - 1] > 1) {
      output.push(`gap-${item}`);
    }
    output.push(item);
  });
  return output;
}

export default function Pagination({ page, totalPages, total, onPageChange, busy = false }) {
  if (!totalPages || totalPages <= 1) {
    return (
      <div className="pagination pagination--simple">
        <span>{formatNumber(total)} data</span>
      </div>
    );
  }

  return (
    <div className="pagination">
      <span className="pagination__summary">
        Halaman {formatNumber(page)} dari {formatNumber(totalPages)} · {formatNumber(total)} data
      </span>
      <div className="pagination__controls">
        <button
          type="button"
          className="button button--ghost button--sm"
          onClick={() => onPageChange(page - 1)}
          disabled={busy || page <= 1}
        >
          Sebelumnya
        </button>
        {buildPages(page, totalPages).map((item) =>
          typeof item === "number" ? (
            <button
              key={item}
              type="button"
              className={`page-button${item === page ? " is-active" : ""}`}
              aria-current={item === page ? "page" : undefined}
              onClick={() => onPageChange(item)}
              disabled={busy}
            >
              {item}
            </button>
          ) : (
            <span key={item} className="pagination__gap" aria-hidden="true">
              …
            </span>
          ),
        )}
        <button
          type="button"
          className="button button--ghost button--sm"
          onClick={() => onPageChange(page + 1)}
          disabled={busy || page >= totalPages}
        >
          Berikutnya
        </button>
      </div>
    </div>
  );
}

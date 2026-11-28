import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CitationList, renderWithCitations } from "@/features/citations/citations";
import type { Citation } from "@/types/api";

const cite = (label: number, extra: Partial<Citation> = {}): Citation => ({
  id: `c${label}`,
  label,
  document_id: `d${label}`,
  document_name: `doc${label}.pdf`,
  chunk_id: `k${label}`,
  page_number: label + 1,
  quoted_text: `quote ${label}`,
  source_position: 0,
  ...extra,
});

describe("renderWithCitations", () => {
  it("turns known markers into buttons that open the cited place", async () => {
    const onOpen = vi.fn();
    render(<p>{renderWithCitations("Tides follow the moon [1]. The sun matters too [2].", [cite(1), cite(2)], onOpen)}</p>);
    const first = screen.getByRole("button", { name: /Open source 1: doc1.pdf, page 2/ });
    await userEvent.click(first);
    expect(onOpen).toHaveBeenCalledWith({
      documentId: "d1",
      chunkId: "k1",
      page: 2,
      quote: "quote 1",
      label: 1,
    });
    expect(screen.getByRole("button", { name: /Open source 2/ })).toBeInTheDocument();
  });

  it("keeps the surrounding text and leaves unknown markers as plain text", () => {
    render(<p data-testid="t">{renderWithCitations("A [1] and B [9].", [cite(1)], vi.fn())}</p>);
    expect(screen.getByTestId("t")).toHaveTextContent("A 1 and B [9].");
  });

  it("expands grouped markers into one chip per known citation", () => {
    render(<p>{renderWithCitations("Shared [1, 2].", [cite(1), cite(2)], vi.fn())}</p>);
    expect(screen.getAllByRole("button")).toHaveLength(2);
  });

  it("renders plain text untouched when there are no citations", () => {
    render(<p data-testid="t">{renderWithCitations("Nothing cited.", [], vi.fn())}</p>);
    expect(screen.getByTestId("t")).toHaveTextContent("Nothing cited.");
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("CitationList", () => {
  it("lists each source with document, page and quote, and opens on click", async () => {
    const onOpen = vi.fn();
    render(<CitationList citations={[cite(1)]} onOpen={onOpen} />);
    expect(screen.getByText("doc1.pdf")).toBeInTheDocument();
    expect(screen.getByText(/page 2/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button"));
    expect(onOpen).toHaveBeenCalledOnce();
  });

  it("renders nothing for an empty list", () => {
    const { container } = render(<CitationList citations={[]} onOpen={vi.fn()} />);
    expect(container).toBeEmptyDOMElement();
  });
});

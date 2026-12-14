import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { KnowledgePassage } from "../../types/api";
import { KnowledgeTab } from "./KnowledgeTab";

function passage(similarity: number | null | undefined, text: string): KnowledgePassage {
  return { source: "returns.md", heading: "Returns > Window", text, similarity };
}

describe("KnowledgeTab (FR5.4, BR6.1)", () => {
  it("shows each passage's text and its score to two decimals", () => {
    render(<KnowledgeTab passages={[passage(0.8312, "Items can be returned within 30 days.")]} />);

    expect(screen.getByText("Items can be returned within 30 days.")).toBeInTheDocument();
    expect(screen.getByText("0.83")).toBeInTheDocument();
  });

  it.each([
    ["null", null],
    ["NaN", Number.NaN],
    ["missing", undefined],
    ["Infinity", Number.POSITIVE_INFINITY],
  ])("shows n/a when the score is %s", (_label, similarity) => {
    render(<KnowledgeTab passages={[passage(similarity, "Some text.")]} />);

    expect(screen.getByText("n/a")).toBeInTheDocument();
    expect(screen.getByText("Some text.")).toBeInTheDocument();
  });

  it("labels the score for screen readers", () => {
    render(<KnowledgeTab passages={[passage(0.5, "x")]} />);

    expect(screen.getByTitle("Similarity score")).toHaveTextContent("Similarity score 0.50");
  });

  it("shows a hint when there are no passages", () => {
    render(<KnowledgeTab passages={[]} />);

    expect(screen.getByText(/Ask a policy question/)).toBeInTheDocument();
  });
});

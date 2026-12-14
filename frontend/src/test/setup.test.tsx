import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { Composer } from "../components/chat/Composer";
import { SuggestionChips } from "../components/chat/SuggestionChips";

// Proves the frontend test tooling (FR11.5): RTL renders real components in jsdom,
// jest-dom matchers work, trees are cleaned up between tests and userEvent drives input.
describe("frontend test setup", () => {
  it("renders a component and supports jest-dom matchers", () => {
    render(<SuggestionChips visible onPick={() => undefined} />);

    expect(screen.getByRole("button", { name: "Where is my latest order?" })).toBeInTheDocument();
    expect(screen.getAllByRole("button")).toHaveLength(4);
  });

  it("unmounts the previous test's tree before the next test", () => {
    expect(screen.queryByRole("button", { name: "Where is my latest order?" })).toBeNull();
    expect(document.body).toBeEmptyDOMElement();
  });

  it("renders nothing for a hidden component", () => {
    const { container } = render(<SuggestionChips visible={false} onPick={() => undefined} />);

    expect(container).toBeEmptyDOMElement();
  });

  it("types with userEvent and submits the trimmed draft", async () => {
    const user = userEvent.setup();
    const onSend = vi.fn();
    render(<Composer disabled={false} onSend={onSend} onNewChat={() => undefined} />);
    const box = screen.getByPlaceholderText(/Ask about an order/);

    await user.type(box, "  where is E1001?  ");
    expect(box).toHaveValue("  where is E1001?  ");
    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(onSend).toHaveBeenCalledWith("where is E1001?");
    expect(box).toHaveValue("");
  });

  it("keeps the send button disabled for a blank draft", async () => {
    const user = userEvent.setup();
    render(<Composer disabled={false} onSend={vi.fn()} onNewChat={() => undefined} />);

    await user.type(screen.getByPlaceholderText(/Ask about an order/), "   ");

    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });
});

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SupportChatPage } from "./pages/SupportChatPage";
import { axe } from "./test/axe";
import { OPERATOR_TOKEN, stubBackend } from "./test/fakeApi";

const FOCUSABLE = "button, select, textarea, input, a[href], [tabindex]:not([tabindex='-1'])";

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

async function renderPage(enabled: boolean) {
  stubBackend({ enabled });
  const user = userEvent.setup();
  const view = render(<SupportChatPage />);
  await screen.findByRole("option", { name: /Ada/ });
  return { user, container: view.container };
}

function controlsWithoutFocusRing(root: ParentNode) {
  return Array.from(root.querySelectorAll(FOCUSABLE))
    .filter((el) => !el.className.includes("focus-visible:ring-2"))
    .map((el) => el.outerHTML.slice(0, 80));
}

describe("axe, colour contrast off (FR7.5, NFR3.6, NFR3.8)", () => {
  it("finds no violations on the customer view", async () => {
    const { container } = await renderPage(false);

    expect(await axe(container)).toHaveNoViolations();
  });

  it("finds no violations on the sign-in dialog", async () => {
    const { user, container } = await renderPage(true);
    await user.click(await screen.findByRole("button", { name: "Operator sign-in" }));

    expect(await axe(container)).toHaveNoViolations();
  });

  it("finds no violations on the operator view with the inspector open", async () => {
    sessionStorage.setItem("morrow.operatorToken", OPERATOR_TOKEN);
    const { user, container } = await renderPage(true);
    await user.click(await screen.findByRole("button", { name: "Inspector" }));

    expect(await axe(container)).toHaveNoViolations();
  });
});

describe("keyboard (FR7.5, BR5.1)", () => {
  it("picks an account, sends a message and reaches the reply with Tab and Enter only", async () => {
    const { user } = await renderPage(false);

    await user.tab();
    const select = screen.getByLabelText(/account/i);
    expect(select).toHaveFocus();
    await user.selectOptions(select, "bob@example.com");

    const field = screen.getByLabelText("Your message");
    for (let i = 0; i < 10 && document.activeElement !== field; i += 1) await user.tab();
    expect(field).toHaveFocus();
    await user.keyboard("How long do I have to return an item?{Enter}");

    expect(await screen.findByText("Returns are accepted within 30 days.")).toBeInTheDocument();
    expect(screen.getByRole("log", { name: "Conversation" })).toHaveTextContent(
      "Returns are accepted within 30 days.",
    );
  });

  it("gives every control on the customer view a focus-visible ring", async () => {
    const { container } = await renderPage(false);

    expect(container.querySelectorAll(FOCUSABLE).length).toBeGreaterThanOrEqual(6);
    expect(controlsWithoutFocusRing(container)).toEqual([]);
  });

  it("gives every control in the sign-in dialog and the operator view a focus-visible ring", async () => {
    const { user, container } = await renderPage(true);
    await user.click(await screen.findByRole("button", { name: "Operator sign-in" }));
    expect(controlsWithoutFocusRing(container)).toEqual([]);

    await user.type(screen.getByLabelText("Operator token"), `${OPERATOR_TOKEN}{Enter}`);
    await user.click(await screen.findByRole("button", { name: "Inspector" }));
    expect(controlsWithoutFocusRing(container)).toEqual([]);
  });
});

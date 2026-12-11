import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { OPERATOR_TOKEN, stubBackend } from "../test/fakeApi";
import { SupportChatPage } from "./SupportChatPage";

const OPERATOR_CONTROLS = ["Database", "Reset", "Inspector", "Sign out"];

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

async function renderPage() {
  const user = userEvent.setup();
  render(<SupportChatPage />);
  await screen.findByRole("option", { name: /Ada/ });
  return user;
}

function expectNoOperatorTools() {
  for (const name of OPERATOR_CONTROLS) {
    expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
  }
  expect(screen.queryByText(/MCP/)).not.toBeInTheDocument();
  expect(screen.queryByRole("complementary")).not.toBeInTheDocument();
}

/** Every element Tab reaches, in order, until focus wraps back to the body. */
async function tabStops(user: ReturnType<typeof userEvent.setup>) {
  const stops: Element[] = [];
  for (let i = 0; i < 30; i += 1) {
    await user.tab();
    const active = document.activeElement;
    if (!active || active === document.body || stops.includes(active)) break;
    stops.push(active);
  }
  return stops;
}

describe("SupportChatPage: customer view (FR7.3, BR2.1)", () => {
  it("renders no operator control when operator mode is off, and Tab never reaches one", async () => {
    stubBackend({ enabled: false });
    const user = await renderPage();

    expectNoOperatorTools();
    expect(screen.queryByRole("button", { name: "Operator sign-in" })).not.toBeInTheDocument();
    const names = (await tabStops(user)).map(
      (el) => el.getAttribute("aria-label") || el.textContent || "",
    );
    for (const name of [...OPERATOR_CONTROLS, "Operator sign-in"]) {
      expect(names.some((n) => n.includes(name))).toBe(false);
    }
  });

  it("shows only Operator sign-in when operator mode is on and no token is held", async () => {
    stubBackend({ enabled: true });
    await renderPage();

    expect(await screen.findByRole("button", { name: "Operator sign-in" })).toBeInTheDocument();
    expectNoOperatorTools();
  });

  it("builds the page from TopBar, MessageList and Composer (FR1.4)", async () => {
    stubBackend({ enabled: false });
    await renderPage();

    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("log", { name: "Conversation" })).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Send a message" })).toBeInTheDocument();
  });
});

describe("SupportChatPage: operator view (BR2.2, BR2.3)", () => {
  it("renders the operator tools after sign-in and drops them on Sign out", async () => {
    stubBackend({ enabled: true });
    const user = await renderPage();

    await user.click(await screen.findByRole("button", { name: "Operator sign-in" }));
    await user.type(screen.getByLabelText("Operator token"), OPERATOR_TOKEN);
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    for (const name of OPERATOR_CONTROLS) {
      expect(await screen.findByRole("button", { name })).toBeInTheDocument();
    }
    expect(await screen.findByText(/test-model/)).toBeInTheDocument();
    expect(document.body.innerHTML).not.toContain(OPERATOR_TOKEN);

    await user.click(screen.getByRole("button", { name: "Inspector" }));
    expect(screen.getByRole("complementary", { name: "Behind the scenes" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expectNoOperatorTools();
    expect(sessionStorage.length).toBe(0);
  });

  it("returns to the customer view with a notice when the stored token is revoked", async () => {
    sessionStorage.setItem("morrow.operatorToken", "revoked-token");
    stubBackend({ enabled: true });
    await renderPage();

    const banner = screen.getByRole("banner");
    expect(await within(banner).findByRole("status")).toHaveTextContent("Operator session ended.");
    expectNoOperatorTools();
  });

  it("returns to the customer view when an operator call answers 401", async () => {
    sessionStorage.setItem("morrow.operatorToken", OPERATOR_TOKEN);
    stubBackend({
      enabled: true,
      routes: {
        "/api/db": () => new Response('{"detail":"Operator token required."}', { status: 401 }),
      },
    });
    const user = await renderPage();

    await user.click(await screen.findByRole("button", { name: "Database" }));

    await waitFor(() => expectNoOperatorTools());
    expect(screen.getByText("Operator session ended.")).toBeInTheDocument();
  });
});

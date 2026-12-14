import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { OperatorSignIn } from "./OperatorSignIn";

async function openDialog(onSignIn = vi.fn(async () => true), error: string | null = null) {
  const user = userEvent.setup();
  render(<OperatorSignIn error={error} onSignIn={onSignIn} />);
  await user.click(screen.getByRole("button", { name: "Operator sign-in" }));
  return { user, onSignIn };
}

describe("OperatorSignIn", () => {
  it("shows only a sign-in button until it is opened", () => {
    render(<OperatorSignIn error={null} onSignIn={vi.fn()} />);

    expect(screen.getByRole("button", { name: "Operator sign-in" })).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("opens a labelled dialog with a password field that is not autocompleted (NFR3.5)", async () => {
    await openDialog();

    expect(screen.getByRole("dialog", { name: "Operator sign-in" })).toBeInTheDocument();
    const field = screen.getByLabelText("Operator token");
    expect(field).toHaveAttribute("type", "password");
    expect(field).toHaveAttribute("autocomplete", "off");
    expect(field).toHaveFocus();
  });

  it("submits the token and closes when it is accepted", async () => {
    const { user, onSignIn } = await openDialog();

    await user.type(screen.getByLabelText("Operator token"), "secret-token");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(onSignIn).toHaveBeenCalledWith("secret-token");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("stays open and never writes the token into the page when it is refused", async () => {
    const { user } = await openDialog(
      vi.fn(async () => false),
      "That token was not accepted.",
    );

    await user.type(screen.getByLabelText("Operator token"), "wrong-token{Enter}");

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("That token was not accepted.");
    expect(document.body.innerHTML).not.toContain("wrong-token");
  });

  it("closes on Cancel and on Escape without signing in", async () => {
    const { user, onSignIn } = await openDialog();

    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Operator sign-in" }));
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(onSignIn).not.toHaveBeenCalled();
  });
});

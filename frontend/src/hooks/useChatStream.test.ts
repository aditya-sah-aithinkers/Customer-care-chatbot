import { act, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Composer } from "../components/chat/Composer";
import { jsonResponse, sseResponse } from "../test/fakeApi";
import { useChatStream } from "./useChatStream";

const EMAIL = "ada@example.com";
const NOTICE = "Your earlier conversation ended. We started a new one.";
const GONE = {
  detail: { code: "SESSION_NOT_FOUND", message: "This conversation has ended. Start a new one." },
};

/** Stream answers come from `streamAnswers` in order; every start makes a new session id. */
function stubChat(streamAnswers: Array<() => Response>) {
  let sessions = 0;
  const calls = { start: 0, stream: [] as string[] };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/chat/start") {
        calls.start += 1;
        sessions += 1;
        return jsonResponse({ session_id: `s${sessions}`, email: EMAIL });
      }
      if (url === "/api/chat/stream") {
        calls.stream.push(JSON.parse(String(init?.body)).session_id);
        const next = streamAnswers.shift();
        if (!next) throw new Error("unexpected stream call");
        return next();
      }
      return jsonResponse({});
    }),
  );
  return calls;
}

async function startedChat() {
  const hook = renderHook(() => useChatStream());
  await act(async () => {
    await hook.result.current.resetChat(EMAIL);
  });
  return hook;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("useChatStream: session end (BR3.1)", () => {
  it("starts one new session on SESSION_NOT_FOUND, shows the notice, and resends nothing", async () => {
    const calls = stubChat([() => jsonResponse(GONE, 404)]);
    const { result } = await startedChat();

    await act(async () => {
      await result.current.sendMessage(EMAIL, "Where is my order?");
    });

    expect(calls.start).toBe(2);
    expect(calls.stream).toEqual(["s1"]);
    expect(result.current.messages.map((m) => m.text)).toEqual([NOTICE]);
    expect(result.current.messages[0]).toMatchObject({ role: "system", notice: true });
    expect(result.current.restoredDraft?.text).toBe("Where is my order?");
  });

  it("uses the new session for the next message", async () => {
    const reply = { type: "reply", text: "It ships today.", stopped: "end", steps: 1 };
    const calls = stubChat([() => jsonResponse(GONE, 404), () => sseResponse([reply])]);
    const { result } = await startedChat();

    await act(async () => {
      await result.current.sendMessage(EMAIL, "Where is my order?");
    });
    await act(async () => {
      await result.current.sendMessage(EMAIL, "Where is my order?");
    });

    expect(calls.stream).toEqual(["s1", "s2"]);
    expect(result.current.messages.at(-1)?.text).toBe("It ships today.");
  });

  it("shows the error once and stops when the new session also ends (no loop)", async () => {
    const calls = stubChat([() => jsonResponse(GONE, 404), () => jsonResponse(GONE, 404)]);
    const { result } = await startedChat();

    await act(async () => {
      await result.current.sendMessage(EMAIL, "first");
    });
    await act(async () => {
      await result.current.sendMessage(EMAIL, "second");
    });

    expect(calls.start).toBe(2);
    const errors = result.current.messages.filter((m) => m.error);
    expect(errors.map((m) => m.text)).toEqual(["This conversation has ended. Start a new one."]);
    expect(result.current.messages.filter((m) => m.text === NOTICE)).toHaveLength(1);
  });

  it("treats any other stream failure as an error without a new session", async () => {
    const calls = stubChat([() => new Response("busy", { status: 503 })]);
    const { result } = await startedChat();

    await act(async () => {
      await result.current.sendMessage(EMAIL, "hello");
    });

    expect(calls.start).toBe(1);
    expect(result.current.messages.at(-1)).toMatchObject({ text: "busy", error: true });
    expect(result.current.restoredDraft).toBeNull();
  });

  it("shows an error when the new session cannot be started", async () => {
    stubChat([() => jsonResponse(GONE, 404)]);
    const { result } = await startedChat();
    const fetchMock = vi.mocked(fetch);
    const original = fetchMock.getMockImplementation()!;
    fetchMock.mockImplementation(async (input, init) =>
      String(input) === "/api/chat/start"
        ? new Response("database is down", { status: 503 })
        : original(input, init),
    );

    await act(async () => {
      await result.current.sendMessage(EMAIL, "hello");
    });

    expect(result.current.messages.at(-1)).toMatchObject({
      text: "database is down",
      error: true,
    });
    expect(result.current.restoredDraft).toBeNull();
  });
});

describe("Composer: restored draft (BR3.1)", () => {
  const props = { disabled: false, onSend: vi.fn(), onNewChat: vi.fn() };

  it("puts the restored text into an empty composer", () => {
    const { rerender } = render(createElement(Composer, { ...props, restoredDraft: null }));
    rerender(
      createElement(Composer, { ...props, restoredDraft: { id: 1, text: "Where is my order?" } }),
    );

    expect(screen.getByLabelText("Your message")).toHaveValue("Where is my order?");
  });

  it("never overwrites text the customer has typed since", async () => {
    const user = userEvent.setup();
    const { rerender } = render(createElement(Composer, { ...props, restoredDraft: null }));
    await user.type(screen.getByLabelText("Your message"), "new question");

    rerender(createElement(Composer, { ...props, restoredDraft: { id: 1, text: "old text" } }));

    expect(screen.getByLabelText("Your message")).toHaveValue("new question");
  });
});

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, renderHook } from "@testing-library/react";
import { UNDO_MS, useDeferredAction } from "./useDeferredAction";

describe("desfazer", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  const action = (run: () => void) => ({ key: "k", label: "feito", run });

  it("não grava se ela desfizer", () => {
    const run = vi.fn();
    const { result } = renderHook(() => useDeferredAction());
    act(() => result.current.schedule(action(run)));
    act(() => result.current.undo());
    act(() => vi.advanceTimersByTime(UNDO_MS));
    expect(run).not.toHaveBeenCalled();
  });

  it("grava uma vez depois do prazo", () => {
    const run = vi.fn();
    const { result } = renderHook(() => useDeferredAction());
    act(() => result.current.schedule(action(run)));
    expect(run).not.toHaveBeenCalled();
    act(() => vi.advanceTimersByTime(UNDO_MS));
    expect(run).toHaveBeenCalledTimes(1);
  });

  it("sair da tela grava na hora", () => {
    const run = vi.fn();
    const { result, unmount } = renderHook(() => useDeferredAction());
    act(() => result.current.schedule(action(run)));
    unmount();
    expect(run).toHaveBeenCalledTimes(1);
  });
});
